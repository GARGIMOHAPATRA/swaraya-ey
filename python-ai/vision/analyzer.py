"""Real OpenCV image quality analyzer & preprocessor.
Detects blur (Laplacian variance), low resolution, poor lighting, low contrast, and cropped edges.
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np


def analyze_image_quality(file_path: str | Path, save_preprocessed: bool = False) -> dict[str, Any]:
    t0 = time.perf_counter()
    path = Path(file_path)
    if not path.exists():
        return {"ok": False, "quality_status": "missing_file", "warnings": ["Image file not found."]}

    img = cv2.imread(str(path))
    if img is None:
        return {"ok": False, "quality_status": "unreadable_image", "warnings": ["File could not be decoded as an image."]}

    height, width = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Real sharpness metric: Variance of Laplacian
    blur_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    mean_brightness = float(np.mean(gray))
    contrast_std = float(np.std(gray))

    edges = cv2.Canny(gray, 80, 160)
    edge_density = float(np.mean(edges > 0))

    # Border edge heuristic (checks if text/content runs hard into edge)
    border_band = max(4, min(width, height) // 50)
    top_edges = float(np.mean(edges[:border_band, :] > 0))
    bottom_edges = float(np.mean(edges[-border_band:, :] > 0))
    left_edges = float(np.mean(edges[:, :border_band] > 0))
    right_edges = float(np.mean(edges[:, -border_band:] > 0))
    crop_risk = max(top_edges, bottom_edges, left_edges, right_edges) > 0.12

    warnings: list[str] = []
    issues: list[str] = []

    if width < 480 or height < 480:
        warnings.append(f"Low resolution ({width}x{height}px). Small printed text may be unreadable.")
        issues.append("low_resolution")

    if blur_var < 60.0:
        warnings.append(f"Severe blur detected (Laplacian variance={blur_var:.1f}, threshold >= 60). Request a clearer photo.")
        issues.append("blurred_image")
    elif blur_var < 120.0:
        warnings.append(f"Mild blur detected (Laplacian variance={blur_var:.1f}). Verify extracted text manually.")
        issues.append("mild_blur")

    if mean_brightness < 65.0:
        warnings.append(f"Underexposed / dark image (mean brightness={mean_brightness:.1f}/255).")
        issues.append("poor_lighting_dark")
    elif mean_brightness > 225.0:
        warnings.append(f"Overexposed / washed-out image (mean brightness={mean_brightness:.1f}/255).")
        issues.append("poor_lighting_bright")

    if contrast_std < 28.0:
        warnings.append(f"Low contrast detected (std={contrast_std:.1f}). Text separation may be poor.")
        issues.append("low_contrast")

    if crop_risk:
        warnings.append("High edge density touching image border — document may be cropped or incomplete.")
        issues.append("possible_crop")

    # Heuristic quality score (0-100) for UI visual cue — explicitly labeled image quality, not OCR accuracy
    score = 100.0
    if blur_var < 60:
        score -= 45.0
    elif blur_var < 120:
        score -= 20.0
    if width < 480 or height < 480:
        score -= 20.0
    if mean_brightness < 65 or mean_brightness > 225:
        score -= 20.0
    if contrast_std < 28:
        score -= 15.0
    if crop_risk:
        score -= 10.0
    score = round(max(0.0, min(100.0, score)), 1)

    if "blurred_image" in issues or "unreadable_image" in issues or score < 45:
        status = "poor_quality_retake_recommended"
    elif warnings:
        status = "quality_warning"
    else:
        status = "good"

    preprocessed_path = None
    if save_preprocessed:
        # Grayscale -> CLAHE contrast enhancement -> light denoising
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(gray)
        denoised = cv2.fastNlMeansDenoising(enhanced, None, 8, 7, 21)
        out_path = path.with_name(f"{path.stem}_preprocessed.png")
        cv2.imwrite(str(out_path), denoised)
        preprocessed_path = str(out_path)

    return {
        "ok": True,
        "quality_status": status,
        "image_quality_score": score,
        "issues": issues,
        "warnings": warnings,
        "metrics": {
            "width": width,
            "height": height,
            "laplacian_blur_variance": round(blur_var, 2),
            "mean_brightness": round(mean_brightness, 2),
            "contrast_std": round(contrast_std, 2),
            "edge_density": round(edge_density, 4),
            "crop_risk": crop_risk,
        },
        "preprocessed_path": preprocessed_path,
        "duration_ms": int((time.perf_counter() - t0) * 1000),
    }
