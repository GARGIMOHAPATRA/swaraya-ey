"""SAARTHI AI — Python FastAPI Intelligence Service.
Runs internally on 127.0.0.1:8001 behind the PHP 8.2 application backend.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

# Ensure python-ai root is on sys.path
_AI_ROOT = Path(__file__).resolve().parents[1]
if str(_AI_ROOT) not in sys.path:
    sys.path.insert(0, str(_AI_ROOT))

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from agents.copilot import build_copilot_response
from agents.orchestrator import orchestrate_evidence_pipeline
from agents.tool_agent import TOOL_SCHEMAS, run_tool_agent
from audio_quality.analyzer import analyze_audio_quality
from extraction.field_extractor import extract_fields_from_text
from llm.provider import LLMProviderStatus, generate_grounded_response
from ocr.extractor import extract_text_from_file
from prediction.engine import predict_workflow_delay_risk
from rag.engine import list_kb_documents, query_rag, save_kb_document
from reporting.pdf_generator import generate_dossier_pdf
from speech.service import transcribe_audio
from validation.engine import run_validation
from vision.analyzer import analyze_image_quality

app = FastAPI(
    title="SAARTHI AI Intelligence Service",
    version="1.0.0",
    description="Multimodal speech, vision, OCR, extraction, deterministic validation, RAG, prediction & PDF dossier service.",
)

INTERNAL_KEY = os.getenv("PYTHON_AI_KEY", "saarthi-internal-dev-key-change-me")


def _check_key(x_saarthi_key: str | None) -> None:
    if x_saarthi_key and x_saarthi_key != INTERNAL_KEY:
        raise HTTPException(status_code=403, detail="Invalid internal service key.")


class PathRequest(BaseModel):
    file_path: str
    language_hint: str = "auto"
    task: str = "transcribe"
    save_preprocessed: bool = False


class ExtractFieldsRequest(BaseModel):
    text: str
    required_fields: list[dict[str, Any]] = Field(default_factory=list)
    source_name: str = "document"


class ValidationRequest(BaseModel):
    rules: list[dict[str, Any]]
    extracted_fields: list[dict[str, Any]]
    evidence_items: list[dict[str, Any]] = Field(default_factory=list)


class RagQueryRequest(BaseModel):
    domain: str
    query: str
    top_k: int = 3


class PredictionRequest(BaseModel):
    missing_fields_count: int = 0
    conflict_count: int = 0
    quality_warnings_count: int = 0
    checklist_incomplete_ratio: float = 0.0
    has_uncertain_audio: bool = False


class ReportRequest(BaseModel):
    output_path: str
    payload: dict[str, Any]


class OrchestrateRequest(BaseModel):
    domain: str = "nursing"
    evidence_items: list[dict[str, Any]]
    required_fields: list[dict[str, Any]]
    validation_rules: list[dict[str, Any]]
    rag_query: str | None = None


class CopilotRequest(BaseModel):
    message: str
    task: dict[str, Any] = Field(default_factory=dict)
    checklist: list[dict[str, Any]] = Field(default_factory=list)
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    issues: list[dict[str, Any]] = Field(default_factory=list)
    validation_results: list[dict[str, Any]] = Field(default_factory=list)


class TranscriptExtractRequest(BaseModel):
    transcript: str
    language_hint: str = "hi-en"
    required_fields: list[dict[str, Any]] = Field(default_factory=list)
    source_name: str = "voice_note"


class KbUploadRequest(BaseModel):
    domain: str
    filename: str
    content: str


class AgentExecuteRequest(BaseModel):
    message: str
    domain: str = "nursing"
    task: dict[str, Any] = Field(default_factory=dict)
    checklist: list[dict[str, Any]] = Field(default_factory=list)
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    issues: list[dict[str, Any]] = Field(default_factory=list)
    validation_results: list[dict[str, Any]] = Field(default_factory=list)
    conversation_history: list[dict[str, str]] = Field(default_factory=list)


@app.get("/llm/status")
def api_llm_status(x_saarthi_key: str | None = Header(default=None)):
    _check_key(x_saarthi_key)
    return {"llm": LLMProviderStatus.probe(), "tools": TOOL_SCHEMAS}


@app.post("/agent/execute")
def api_agent_execute(req: AgentExecuteRequest, x_saarthi_key: str | None = Header(default=None)):
    _check_key(x_saarthi_key)
    return run_tool_agent(
        message=req.message,
        domain=req.domain,
        task=req.task,
        checklist=req.checklist,
        evidence=req.evidence,
        issues=req.issues,
        validation_results=req.validation_results,
        conversation_history=req.conversation_history,
    )


@app.post("/rag/documents/upload")
def api_rag_upload(req: KbUploadRequest, x_saarthi_key: str | None = Header(default=None)):
    _check_key(x_saarthi_key)
    return save_kb_document(req.domain, req.filename, req.content)


@app.get("/health")
def health() -> dict[str, Any]:
    from ocr.extractor import find_tesseract_binary
    return {
        "status": "ok",
        "service": "swaraya-python-ai",
        "version": "2.0.0",
        "capabilities": {
            "opencv_image_quality": True,
            "clahe_denoising_integrated": True,
            "scanned_pdf_ocr": True,
            "pymupdf_pdf": True,
            "python_docx": True,
            "tesseract_ocr_installed": find_tesseract_binary() is not None,
            "faster_whisper_installed": True,
            "whisper_model_default": os.getenv("WHISPER_MODEL", "tiny"),
            "rag_hybrid_bm25_tfidf_rrf": True,
            "llm_provider": LLMProviderStatus.probe(),
            "tool_calling_agent": True,
            "deterministic_validation": True,
            "reportlab_pdf": True,
            "sklearn_prediction_demo": True,
        },
    }


@app.post("/audio/quality")
def api_audio_quality(req: PathRequest, x_saarthi_key: str | None = Header(default=None)):
    _check_key(x_saarthi_key)
    return analyze_audio_quality(req.file_path)


@app.post("/speech/transcribe")
def api_transcribe(req: PathRequest, x_saarthi_key: str | None = Header(default=None)):
    _check_key(x_saarthi_key)
    return transcribe_audio(req.file_path, language_hint=req.language_hint, task=req.task)


@app.post("/vision/analyse")
def api_vision(req: PathRequest, x_saarthi_key: str | None = Header(default=None)):
    _check_key(x_saarthi_key)
    return analyze_image_quality(req.file_path, save_preprocessed=req.save_preprocessed)


@app.post("/ocr/extract")
def api_ocr(req: PathRequest, x_saarthi_key: str | None = Header(default=None)):
    _check_key(x_saarthi_key)
    return extract_text_from_file(req.file_path)


@app.post("/extraction/fields")
def api_extract_fields(req: ExtractFieldsRequest, x_saarthi_key: str | None = Header(default=None)):
    _check_key(x_saarthi_key)
    return {"fields": extract_fields_from_text(req.text, req.required_fields, req.source_name)}


@app.post("/validation/run")
def api_validation(req: ValidationRequest, x_saarthi_key: str | None = Header(default=None)):
    _check_key(x_saarthi_key)
    return run_validation(req.rules, req.extracted_fields, req.evidence_items)


@app.get("/rag/documents")
def api_rag_docs(domain: str | None = None, x_saarthi_key: str | None = Header(default=None)):
    _check_key(x_saarthi_key)
    return {"documents": list_kb_documents(domain)}


@app.post("/rag/query")
def api_rag_query(req: RagQueryRequest, x_saarthi_key: str | None = Header(default=None)):
    _check_key(x_saarthi_key)
    return query_rag(req.domain, req.query, top_k=req.top_k)


@app.post("/prediction/run")
def api_prediction(req: PredictionRequest, x_saarthi_key: str | None = Header(default=None)):
    _check_key(x_saarthi_key)
    return predict_workflow_delay_risk(req.model_dump())


@app.post("/report/pdf")
def api_report_pdf(req: ReportRequest, x_saarthi_key: str | None = Header(default=None)):
    _check_key(x_saarthi_key)
    out = generate_dossier_pdf(req.payload, req.output_path)
    return {"ok": True, "path": out}


@app.post("/orchestrate")
def api_orchestrate(req: OrchestrateRequest, x_saarthi_key: str | None = Header(default=None)):
    _check_key(x_saarthi_key)
    return orchestrate_evidence_pipeline(
        domain=req.domain,
        evidence_items=req.evidence_items,
        required_fields=req.required_fields,
        validation_rules=req.validation_rules,
        rag_query=req.rag_query,
    )


@app.post("/copilot/ask")
def api_copilot_ask(req: CopilotRequest, x_saarthi_key: str | None = Header(default=None)):
    _check_key(x_saarthi_key)
    return build_copilot_response(
        message=req.message,
        task=req.task,
        checklist=req.checklist,
        evidence=req.evidence,
        issues=req.issues,
        validation_results=req.validation_results,
    )


@app.post("/speech/transcript-extract")
def api_transcript_extract(req: TranscriptExtractRequest, x_saarthi_key: str | None = Header(default=None)):
    _check_key(x_saarthi_key)
    text = (req.transcript or "").strip()
    if not text:
        return {"ok": False, "fields": [], "warning": "Transcript is empty; nothing extracted."}
    fields = extract_fields_from_text(text, req.required_fields, source_name=req.source_name)
    lower = text.lower()
    note_flags = []
    if any(k in lower for k in ["kal", "sunday", "tomorrow", "discharge", "chhutti", "chutti"]):
        note_flags.append("Possible discharge/timing mention detected in code-mixed speech — verify exact YYYY-MM-DD date with worker.")
    if any(k in lower for k in ["blur", "unclear", "dhundhla", "samajh nahi", "saaf nahi"]):
        note_flags.append("Worker indicated unclear/blurred source document.")
    if any(k in lower for k in ["band kar", "continue", "stop", "chalu rakh"]):
        note_flags.append("Medication continuation/stop phrase mentioned — DO NOT decide autonomously; escalate to authorised doctor.")
    return {
        "ok": True,
        "language_hint": req.language_hint,
        "fields": [f for f in fields if f.get("extracted_value") is not None],
        "note_flags": note_flags,
        "requires_human_confirmation": True,
    }
