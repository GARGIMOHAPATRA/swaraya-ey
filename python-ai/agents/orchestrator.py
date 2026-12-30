"""Single-service modular Orchestrator coordinating 9 logical processing stages.
Architecture note: This is a deterministic staged pipeline inside one FastAPI service
(NOT autonomous self-directing LLM agents). Every stage logs structured input, output,
status, timing, and errors for full auditability.
"""
from __future__ import annotations

import time
from typing import Any

from explainability.explainer import build_explanation_bundle
from extraction.field_extractor import extract_fields_from_text
from ocr.extractor import extract_text_from_file
from prediction.engine import predict_workflow_delay_risk
from rag.engine import query_rag
from speech.service import transcribe_audio
from validation.engine import run_validation
from vision.analyzer import analyze_image_quality


def _default_rag_query(domain: str) -> str:
    return {
        "nursing": "course end date discharge continuation instruction escalation",
        "veterinary": "vaccination booster deworming reminder licensed veterinarian escalation",
        "agriculture": "leaf image yellowing disease escalation agricultural officer",
        "healthcare": "multi-speciality record documentation reference range",
    }.get(domain, "escalation evidence quality")


def orchestrate_evidence_pipeline(
    domain: str,
    evidence_items: list[dict[str, Any]],
    required_fields: list[dict[str, Any]],
    validation_rules: list[dict[str, Any]],
    rag_query: str | None = None,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    trace: list[dict[str, Any]] = []
    extracted_all: list[dict[str, Any]] = []
    quality_warnings = 0
    uncertain_audio = False

    def log_step(agent: str, action: str, status: str, input_sum: str, output_sum: str, dur_ms: int, error: str | None = None):
        trace.append({
            "agent": agent,
            "action": action,
            "status": status,
            "input": input_sum,
            "output": output_sum,
            "summary": f"{action} [{status}]: {output_sum}",
            "duration_ms": dur_ms,
            "error": error,
        })

    # 1. TaskPlanningAgent
    st = time.perf_counter()
    log_step(
        "TaskPlanningAgent",
        "load_plan",
        "ok",
        f"domain={domain}, evidence={len(evidence_items)}",
        f"Planned {len(required_fields)} field(s) and {len(validation_rules)} deterministic rule(s).",
        int((time.perf_counter() - st) * 1000),
    )

    # 2-4. SpeechAgent / VisionAgent / DocumentExtractionAgent
    for item in evidence_items:
        etype = item.get("evidence_type", "document")
        path = item.get("storage_path", "")
        fname = item.get("original_filename", "evidence")
        ev_id = item.get("id")

        st = time.perf_counter()
        if etype == "audio":
            res = transcribe_audio(path, language_hint=item.get("language_hint", "auto"))
            status = "ok" if res.get("status") == "transcribed" else "warning"
            if res.get("requires_human_confirmation") or res.get("status") != "transcribed":
                uncertain_audio = True
            text = res.get("transcript", "")
            # Also extract from already-saved verified transcript files (.txt)
            if not text and str(path).lower().endswith(".txt"):
                ocr_txt = extract_text_from_file(path)
                text = ocr_txt.get("text", "")
                status = "ok" if text.strip() else status
            log_step(
                "SpeechAgent",
                "transcribe_and_quality",
                status,
                fname,
                f"status={res.get('status')}, confidence={res.get('confidence_label')}, chars={len(text)}",
                int((time.perf_counter() - st) * 1000),
            )
            if text:
                for f in extract_fields_from_text(text, required_fields, source_name=fname):
                    f["evidence_id"] = ev_id
                    f["source_type"] = "audio_transcript"
                    if f["extracted_value"] is not None:
                        extracted_all.append(f)

        elif etype == "image":
            q = analyze_image_quality(path, save_preprocessed=False)
            if q.get("warnings"):
                quality_warnings += 1
            log_step(
                "VisionAgent",
                "image_quality_check",
                "warning" if q.get("warnings") else "ok",
                fname,
                f"status={q.get('quality_status')}, blur_var={q.get('metrics', {}).get('laplacian_blur_variance')}, score={q.get('image_quality_score')}",
                int((time.perf_counter() - st) * 1000),
            )
            st2 = time.perf_counter()
            ocr = extract_text_from_file(path)
            log_step(
                "DocumentExtractionAgent",
                "image_ocr",
                "ok" if ocr.get("text") else "warning",
                fname,
                f"method={ocr.get('method')}, status={ocr.get('status')}",
                int((time.perf_counter() - st2) * 1000),
            )
            if ocr.get("text"):
                for f in extract_fields_from_text(ocr["text"], required_fields, source_name=fname):
                    f["evidence_id"] = ev_id
                    f["source_type"] = "image_ocr"
                    if f["extracted_value"] is not None:
                        extracted_all.append(f)
        else:
            ocr = extract_text_from_file(path)
            if ocr.get("warnings"):
                quality_warnings += 1
            found_count = 0
            if ocr.get("text"):
                for f in extract_fields_from_text(ocr["text"], required_fields, source_name=fname):
                    f["evidence_id"] = ev_id
                    f["source_type"] = etype
                    if f["extracted_value"] is not None:
                        extracted_all.append(f)
                        found_count += 1
            log_step(
                "DocumentExtractionAgent",
                "extract_text_and_fields",
                "ok" if ocr.get("text") else "warning",
                fname,
                f"method={ocr.get('method')}, status={ocr.get('status')}, extracted={found_count}",
                int((time.perf_counter() - st) * 1000),
            )

    # 5. ValidationAgent (deterministic)
    st = time.perf_counter()
    val_out = run_validation(validation_rules, extracted_all, evidence_items)
    s = val_out["summary"]
    log_step(
        "ValidationAgent",
        "run_deterministic_rules",
        "warning" if (s["failed_count"] or s["conflict_count"] or s["review_count"] or s["missing_count"]) else "ok",
        f"{len(validation_rules)} rule(s), {len(extracted_all)} extracted field(s)",
        f"Passed={s['passed_count']}, Missing={s['missing_count']}, Conflicts={s['conflict_count']}, HumanReview={s['review_count']}",
        int((time.perf_counter() - st) * 1000),
    )

    # 6. RagRetrievalAgent (domain-isolated)
    st = time.perf_counter()
    eff_query = (rag_query or "").strip() or _default_rag_query(domain)
    rag_out = query_rag(domain, eff_query)
    log_step(
        "RagRetrievalAgent",
        "retrieve_approved_sop",
        "ok" if rag_out.get("found") else "warning",
        f"domain={domain}, query='{eff_query[:48]}'",
        f"found={rag_out.get('found')}, sources={len(rag_out.get('sources', []))}",
        int((time.perf_counter() - st) * 1000),
    )

    # 7. PredictiveIntelligenceAgent (synthetic demo logistic risk)
    st = time.perf_counter()
    present_keys = {f["field_key"] for f in extracted_all}
    missing_fields_count = sum(1 for rf in required_fields if rf.get("is_required") and rf["field_key"] not in present_keys)
    pred_out = predict_workflow_delay_risk({
        "missing_fields_count": missing_fields_count,
        "conflict_count": s["conflict_count"],
        "quality_warnings_count": quality_warnings,
        "checklist_incomplete_ratio": min(1.0, missing_fields_count / max(1, len(required_fields))),
        "has_uncertain_audio": uncertain_audio,
    })
    log_step(
        "PredictiveIntelligenceAgent",
        "delay_risk_estimate",
        "ok",
        f"missing={missing_fields_count}, conflicts={s['conflict_count']}, warnings={quality_warnings}",
        pred_out["prediction_output"],
        int((time.perf_counter() - st) * 1000),
    )

    # 8. WorkflowManagementAgent
    st = time.perf_counter()
    if s["review_count"] > 0:
        next_status = "Escalated"
    elif s["conflict_count"] > 0:
        next_status = "Conflict Detected"
    elif s["failed_count"] > 0 or s["missing_count"] > 0:
        next_status = "Validation Failed"
    else:
        next_status = "Ready for Review"
    log_step(
        "WorkflowManagementAgent",
        "recommend_state",
        "ok",
        f"summary={s}",
        f"Recommended next workflow state: {next_status}",
        int((time.perf_counter() - st) * 1000),
    )

    # 9. Explainability & Reporting prep
    st = time.perf_counter()
    explain = build_explanation_bundle(domain, extracted_all, val_out, pred_out, rag_out, next_status)
    log_step(
        "ReportingAgent",
        "prepare_explainability_bundle",
        "ok",
        f"fields={len(extracted_all)}",
        f"Prepared explanation bundle ({explain['field_count_explained']} fields, {len(explain['escalation_reasons'])} flags).",
        int((time.perf_counter() - st) * 1000),
    )

    return {
        "architecture_note": "Deterministic 9-stage orchestrated pipeline (not autonomous LLM agents).",
        "next_status": next_status,
        "extracted_fields": extracted_all,
        "validation": val_out,
        "rag": rag_out,
        "prediction": pred_out,
        "explainability": explain,
        "agent_trace": trace,
        "duration_ms": int((time.perf_counter() - t0) * 1000),
    }
