"""Predictive Intelligence & Explainability module.
Uses a transparent scikit-learn logistic model trained on synthetic operational documentation metrics
to illustrate incomplete-task / review-delay risk.
Explicitly tags synthetic demo data, clamps invalid inputs, and reports honest model limitations.
"""
from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score

# Synthetic operational demo matrix (n=12) — NOT real clinical/patient/farm data
_X_DEMO = np.array([
    [0, 0, 0, 0.0, 0],
    [0, 0, 0, 0.1, 0],
    [0, 0, 1, 0.2, 0],
    [1, 0, 0, 0.25, 0],
    [1, 0, 1, 0.3, 1],
    [2, 0, 1, 0.5, 0],
    [2, 1, 0, 0.4, 1],
    [3, 1, 1, 0.6, 1],
    [1, 1, 1, 0.5, 0],
    [4, 2, 2, 0.8, 1],
    [0, 1, 0, 0.2, 0],
    [3, 0, 2, 0.7, 1],
], dtype=float)
_Y_DEMO = np.array([0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1], dtype=int)

_MODEL = LogisticRegression(random_state=42)
_MODEL.fit(_X_DEMO, _Y_DEMO)
_TRAIN_ACC = float(accuracy_score(_Y_DEMO, _MODEL.predict(_X_DEMO)))
_FEATURE_NAMES = [
    "missing_fields_count",
    "conflict_count",
    "quality_warnings_count",
    "checklist_incomplete_ratio",
    "has_uncertain_audio",
]


def _safe_nonneg_float(val: Any, default: float = 0.0, max_val: float = 100.0) -> float:
    try:
        num = float(val)
        if np.isnan(num) or np.isinf(num):
            return default
        return max(0.0, min(max_val, num))
    except (TypeError, ValueError):
        return default


def predict_workflow_delay_risk(inputs: dict[str, Any]) -> dict[str, Any]:
    missing = _safe_nonneg_float(inputs.get("missing_fields_count", 0))
    conflicts = _safe_nonneg_float(inputs.get("conflict_count", 0))
    warnings = _safe_nonneg_float(inputs.get("quality_warnings_count", 0))
    incomplete_ratio = _safe_nonneg_float(inputs.get("checklist_incomplete_ratio", 0.0), max_val=1.0)
    uncertain_audio = 1.0 if inputs.get("has_uncertain_audio") else 0.0

    vec = np.array([[missing, conflicts, warnings, incomplete_ratio, uncertain_audio]], dtype=float)
    prob = float(_MODEL.predict_proba(vec)[0][1])

    coefs = _MODEL.coef_[0]
    contributions = []
    for name, val, w in zip(_FEATURE_NAMES, vec[0], coefs):
        contributions.append({
            "feature": name,
            "value": round(float(val), 2),
            "weight": round(float(w), 3),
            "contribution": round(float(val * w), 3),
        })
    contributions.sort(key=lambda c: abs(c["contribution"]), reverse=True)

    band = "High" if prob >= 0.7 else ("Medium" if prob >= 0.4 else "Low")
    return {
        "record_kind": "ml_prediction",
        "data_source": "synthetic_demo",
        "category": "Documentation / Review Delay Risk",
        "model_name": "saarthi_ops_delay_logreg",
        "model_version": "0.2-synthetic-demo",
        "training_sample_count": int(len(_Y_DEMO)),
        "in_sample_fit_note": f"In-sample fit on synthetic demo matrix only: {round(_TRAIN_ACC, 3)} (NOT a real-world accuracy claim).",
        "prediction_output": f"{band} delay risk (model probability: {prob * 100:.1f}%)",
        "risk_probability": round(prob, 4),
        "risk_band": band,
        "time_horizon": "Next shift / review cycle",
        "inputs_used": dict(zip(_FEATURE_NAMES, [float(v) for v in vec[0]])),
        "explanation": {
            "method": "exact_logistic_coefficients",
            "intercept": round(float(_MODEL.intercept_[0]), 3),
            "feature_contributions": contributions,
        },
        "uncertainty_note": (
            "Synthetic demonstration model only (n=12). Separated from scheduled reminders and deterministic rules. "
            "NOT validated for real clinical, veterinary, agricultural, or staffing decisions."
        ),
        "recommended_followup": (
            "Prioritise resolving missing fields, conflicts, or uncertain audio before review submission."
            if band in ("High", "Medium")
            else "Proceed with standard checklist submission."
        ),
    }
