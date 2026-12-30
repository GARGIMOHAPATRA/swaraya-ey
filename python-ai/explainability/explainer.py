"""Explainable AI module — produces transparent, non-fabricated explanations
linking every extracted field, validation result, prediction factor, and escalation reason
directly to its real evidence and deterministic rule.
"""
from __future__ import annotations

from typing import Any


def build_explanation_bundle(
    domain: str,
    extracted_fields: list[dict[str, Any]],
    validation_out: dict[str, Any],
    prediction: dict[str, Any] | None,
    rag_out: dict[str, Any] | None,
    next_status: str,
) -> dict[str, Any]:
    val_results = validation_out.get("results", [])
    contradictions = validation_out.get("contradictions", [])
    suggested_issues = validation_out.get("suggested_issues", [])

    field_explanations = []
    for f in extracted_fields:
        val = f.get("extracted_value")
        status = f.get("verification_status", "extracted")
        why = (
            f"Matched via deterministic '{f.get('extraction_method', 'pattern')}' at {f.get('source_location', 'unknown source')}."
            if val not in (None, "")
            else "No matching text was found in any readable evidence file; value left blank rather than guessed."
        )
        field_explanations.append({
            "field": f.get("field_label") or f.get("field_key"),
            "value": val if val not in (None, "") else "[MISSING / UNREADABLE]",
            "source": f.get("source_location", "unknown"),
            "status": status,
            "confidence_label": f.get("confidence_label", "Unavailable"),
            "reason": why,
        })

    escalation_reasons = [
        {
            "rule": r.get("rule_code"),
            "result": r.get("result"),
            "why": r.get("explanation"),
            "next_action": r.get("unresolved_detail") or "Review original source documents.",
        }
        for r in val_results
        if r.get("result") in ("Requires Human Review", "Conflicting", "Failed", "Missing")
    ]

    pred_summary = None
    if prediction:
        top_factors = (prediction.get("explanation", {}).get("feature_contributions") or [])[:3]
        pred_summary = {
            "output": prediction.get("prediction_output"),
            "data_source": prediction.get("data_source", "synthetic_demo"),
            "top_factors": top_factors,
            "limitation": prediction.get("uncertainty_note"),
        }

    return {
        "domain": domain,
        "recommended_status": next_status,
        "field_count_explained": len(field_explanations),
        "field_explanations": field_explanations,
        "contradiction_count": len(contradictions),
        "contradictions": contradictions,
        "escalation_reasons": escalation_reasons,
        "missing_or_flagged_count": len(suggested_issues),
        "prediction_explanation": pred_summary,
        "sop_sources_used": [s.get("source_file") for s in (rag_out or {}).get("sources", [])],
        "authority_boundary_note": (
            "All explanations are derived from actual extracted text, deterministic Python rules, "
            "and transparent logistic weights. No independent medical, veterinary, agricultural, or safety conclusion was made."
        ),
    }
