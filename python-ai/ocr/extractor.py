"""Document text extraction & OCR service.
Supports PDF (PyMuPDF), DOCX (python-docx), TXT/CSV/JSON, and images (Tesseract if installed).
Never fabricates OCR output when an OCR engine is unavailable or an image is unreadable.
"""
from __future__ import annotations

import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from vision.analyzer import analyze_image_quality


def find_tesseract_binary() -> str | None:
    found = shutil.which("tesseract")
    if found:
        return found
    for candidate in (
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ):
        if Path(candidate).is_file():
            return candidate
    return None


def extract_text_from_file(file_path: str | Path) -> dict[str, Any]:
    t0 = time.perf_counter()
    path = Path(file_path)
    if not path.exists():
        return {"status": "missing_file", "text": "", "method": "none", "warnings": ["File not found."]}

    ext = path.suffix.lower()

    if ext in (".txt", ".md", ".csv", ".log"):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
            return {
                "status": "extracted" if text.strip() else "empty_document",
                "text": text,
                "pages": [{"page": 1, "text": text}],
                "method": "direct_text_read",
                "confidence_label": "High" if text.strip() else "Unavailable",
                "warnings": [] if text.strip() else ["Text file is empty."],
                "duration_ms": int((time.perf_counter() - t0) * 1000),
            }
        except Exception as exc:
            return {"status": "failed", "text": "", "method": "direct_text_read", "warnings": [str(exc)]}

    if ext == ".pdf":
        try:
            import fitz  # PyMuPDF
            doc = fitz.open(str(path))
            pages = []
            parts = []
            for idx, page in enumerate(doc, start=1):
                txt = page.get_text("text") or ""
                pages.append({"page": idx, "text": txt})
                if txt.strip():
                    parts.append(f"[Page {idx}]\n{txt.strip()}")
            full_text = "\n\n".join(parts)
            warnings = []
            if not full_text.strip():
                # Scanned / image-only PDF fallback: rasterize pages to PNG and run Tesseract OCR
                tess_bin = find_tesseract_binary()
                if tess_bin:
                    ocr_pages = []
                    ocr_parts = []
                    for idx, page in enumerate(doc, start=1):
                        pix = page.get_pixmap(dpi=180)
                        tmp_png = path.with_name(f"{path.stem}_p{idx}_ocr.png")
                        pix.save(str(tmp_png))
                        try:
                            proc = subprocess.run(
                                [tess_bin, str(tmp_png), "stdout", "--psm", "6"],
                                capture_output=True, text=True, timeout=30, check=False,
                            )
                            ptxt = proc.stdout.strip()
                        finally:
                            if tmp_png.exists():
                                tmp_png.unlink(missing_ok=True)
                        ocr_pages.append({"page": idx, "text": ptxt})
                        if ptxt:
                            ocr_parts.append(f"[Page {idx} - Scanned OCR]\n{ptxt}")
                    ocr_full = "\n\n".join(ocr_parts)
                    if ocr_full.strip():
                        return {
                            "status": "extracted",
                            "text": ocr_full,
                            "pages": ocr_pages,
                            "page_count": len(doc),
                            "method": "pymupdf_rasterize_tesseract",
                            "confidence_label": "Medium",
                            "warnings": ["Scanned PDF rasterized and processed via local Tesseract OCR; verify extracted values."],
                            "duration_ms": int((time.perf_counter() - t0) * 1000),
                        }
                warnings.append("PDF contains no embedded text layer (likely scanned image PDF). OCR returned empty text.")
            return {
                "status": "extracted" if full_text.strip() else "needs_ocr",
                "text": full_text,
                "pages": pages,
                "page_count": len(doc),
                "method": "pymupdf_text_layer",
                "confidence_label": "High" if full_text.strip() else "Unavailable",
                "warnings": warnings,
                "duration_ms": int((time.perf_counter() - t0) * 1000),
            }
        except Exception as exc:
            return {"status": "failed", "text": "", "method": "pymupdf", "warnings": [str(exc)]}

    if ext == ".docx":
        try:
            from docx import Document
            doc = Document(str(path))
            lines = [p.text for p in doc.paragraphs if p.text.strip()]
            for table in doc.tables:
                for row in table.rows:
                    lines.append(" | ".join(cell.text.strip() for cell in row.cells))
            full_text = "\n".join(lines)
            return {
                "status": "extracted" if full_text.strip() else "empty_document",
                "text": full_text,
                "pages": [{"page": 1, "text": full_text}],
                "method": "python_docx",
                "confidence_label": "High" if full_text.strip() else "Unavailable",
                "warnings": [],
                "duration_ms": int((time.perf_counter() - t0) * 1000),
            }
        except Exception as exc:
            return {"status": "failed", "text": "", "method": "python_docx", "warnings": [str(exc)]}

    if ext in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"):
        quality = analyze_image_quality(path, save_preprocessed=False)
        issues = set(quality.get("issues", []))
        needs_enhance = bool(issues & {"low_contrast", "poor_lighting_dark", "poor_lighting_bright"})
        ocr_target = path
        cleanup_preprocessed = False
        if needs_enhance:
            enhanced_q = analyze_image_quality(path, save_preprocessed=True)
            pre_path = enhanced_q.get("preprocessed_path")
            if pre_path and Path(pre_path).exists():
                ocr_target = Path(pre_path)
                cleanup_preprocessed = True
                quality = enhanced_q
        tesseract_bin = find_tesseract_binary()
        if not tesseract_bin:
            return {
                "status": "ocr_engine_unavailable",
                "text": "",
                "pages": [],
                "method": "opencv_quality_only (tesseract not installed)",
                "confidence_label": "Unavailable",
                "image_quality": quality,
                "warnings": [
                    *quality.get("warnings", []),
                    "Tesseract OCR executable is not installed on this machine. No OCR text was fabricated. "
                    "Install Tesseract OCR or upload a text/PDF document, or enter values manually for verification.",
                ],
                "duration_ms": int((time.perf_counter() - t0) * 1000),
            }
        try:
            proc = subprocess.run(
                [tesseract_bin, str(ocr_target), "stdout", "--psm", "6"],
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            txt = proc.stdout.strip()
            warnings = list(quality.get("warnings", []))
            if cleanup_preprocessed:
                warnings.append("Applied automatic OpenCV CLAHE contrast enhancement & denoising prior to OCR.")
            if not txt:
                warnings.append("Tesseract returned empty text; image may be unreadable or too blurred.")
            return {
                "status": "extracted" if txt else "unreadable_image",
                "text": txt,
                "pages": [{"page": 1, "text": txt}],
                "method": "tesseract_cli_clahe" if cleanup_preprocessed else "tesseract_cli",
                "confidence_label": "Low" if quality.get("issues") else ("Medium" if txt else "Unavailable"),
                "image_quality": quality,
                "warnings": warnings,
                "duration_ms": int((time.perf_counter() - t0) * 1000),
            }
        except Exception as exc:
            return {
                "status": "failed",
                "text": "",
                "method": "tesseract_cli",
                "image_quality": quality,
                "warnings": [str(exc)],
                "duration_ms": int((time.perf_counter() - t0) * 1000),
            }
        finally:
            if cleanup_preprocessed and ocr_target.exists():
                ocr_target.unlink(missing_ok=True)

    return {
        "status": "unsupported_format",
        "text": "",
        "method": "none",
        "confidence_label": "Unavailable",
        "warnings": [f"Unsupported file format: {ext}"],
        "duration_ms": int((time.perf_counter() - t0) * 1000),
    }
