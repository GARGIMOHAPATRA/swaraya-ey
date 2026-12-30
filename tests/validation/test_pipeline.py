"""Automated test suite for SAARTHI AI deterministic extraction, validation,
contradiction detection, RAG isolation, prediction, and PDF dossier generation.
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python-ai"))

from extraction.field_extractor import extract_fields_from_text
from validation.engine import run_validation
from rag.engine import query_rag
from prediction.engine import predict_workflow_delay_risk
from reporting.pdf_generator import generate_dossier_pdf
from vision.analyzer import analyze_image_quality
import numpy as np
import cv2


def test_nursing_course_vs_discharge_escalation():
    rx = (ROOT / "storage" / "sample_prescription_demo.txt").read_text(encoding="utf-8")
    mar = (ROOT / "storage" / "sample_mar_demo.txt").read_text(encoding="utf-8")

    f_rx = extract_fields_from_text(rx, source_name="prescription_demo.txt")
    f_mar = extract_fields_from_text(mar, source_name="mar_demo.txt")
    all_fields = [f for f in (f_rx + f_mar) if f["extracted_value"] is not None]

    rules = [
        {
            "rule_code": "RULE-REQ-FIELDS",
            "rule_name": "Mandatory fields",
            "rule_type": "required_fields",
            "config_json": {"fields": ["patient_ref", "medication_name", "dosage", "route", "frequency", "prescription_date", "last_administered_date"]},
        },
        {
            "rule_code": "RULE-CONT-INSTR",
            "rule_name": "Discharge continuation instruction check",
            "rule_type": "course_vs_discharge",
            "config_json": {
                "start_field": "prescription_date",
                "duration_field": "course_duration_days",
                "end_field": "course_end_date",
                "discharge_field": "discharge_date",
                "instruction_field": "continuation_instruction",
            },
        },
        {
            "rule_code": "RULE-XDOC-PAT",
            "rule_name": "Patient ref cross-doc match",
            "rule_type": "cross_doc_match",
            "config_json": {"field": "patient_ref"},
        },
    ]

    out = run_validation(rules, all_fields, [{"original_filename": "rx"}, {"original_filename": "mar"}])
    by_code = {r["rule_code"]: r["result"] for r in out["results"]}
    assert by_code["RULE-REQ-FIELDS"] == "Passed", by_code
    assert by_code["RULE-XDOC-PAT"] == "Passed", by_code
    assert by_code["RULE-CONT-INSTR"] == "Requires Human Review", by_code
    print("[PASS] test_nursing_course_vs_discharge_escalation")


def test_contradiction_detection():
    fields = [
        {"field_key": "medication_name", "extracted_value": "Amoxicillin", "source_location": "rx.txt (line 3)", "verification_status": "extracted"},
        {"field_key": "medication_name", "extracted_value": "Azithromycin", "source_location": "mar.txt (line 3)", "verification_status": "extracted"},
    ]
    rules = [{"rule_code": "RULE-XDOC-MED", "rule_name": "Med match", "rule_type": "cross_doc_match", "config_json": {"field": "medication_name"}}]
    out = run_validation(rules, fields, [])
    assert out["results"][0]["result"] == "Conflicting"
    assert len(out["contradictions"]) == 1
    print("[PASS] test_contradiction_detection")


def test_blur_detection():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "blurred.png"
        img = np.full((600, 600, 3), 180, dtype=np.uint8)
        cv2.putText(img, "Demo Rx 500mg", (50, 300), cv2.FONT_HERSHEY_SIMPLEX, 2, (40, 40, 40), 3)
        blurred = cv2.GaussianBlur(img, (31, 31), 0)
        cv2.imwrite(str(p), blurred)
        res = analyze_image_quality(p)
        assert "blurred_image" in res["issues"], res
        print(f"[PASS] test_blur_detection (laplacian_var={res['metrics']['laplacian_blur_variance']})")


def test_rag_domain_isolation():
    hit = query_rag("nursing", "discharge continuation instruction escalation")
    assert hit["found"] is True
    assert "nursing_med_doc_sop" in hit["sources"][0]["source_file"]
    miss = query_rag("veterinary", "quantum semiconductor lithography recipe")
    assert miss["found"] is False
    print("[PASS] test_rag_domain_isolation")


def test_prediction_and_pdf():
    pr = predict_workflow_delay_risk({
        "missing_fields_count": 2,
        "conflict_count": 1,
        "quality_warnings_count": 1,
        "checklist_incomplete_ratio": 0.5,
        "has_uncertain_audio": True,
    })
    assert pr["record_kind"] == "ml_prediction"
    assert 0.0 <= pr["risk_probability"] <= 1.0

    with tempfile.TemporaryDirectory() as td:
        out_pdf = Path(td) / "dossier.pdf"
        generate_dossier_pdf({
            "report_code": "RPT-TEST-01",
            "final_status": "Escalated",
            "task": {"task_ref": "TSK-TEST", "title": "Test Nursing Task", "domain_name": "Nursing", "subject_ref": "PT-DEMO-1", "worker_name": "Nurse", "status": "Escalated"},
            "checklist": [], "evidence": [], "extracted_fields": [], "validation_results": [], "issues": [], "escalations": [], "workflow_events": [],
        }, out_pdf)
        assert out_pdf.exists() and out_pdf.stat().st_size > 1000
        print(f"[PASS] test_prediction_and_pdf (pdf_bytes={out_pdf.stat().st_size})")


if __name__ == "__main__":
    test_nursing_course_vs_discharge_escalation()
    test_contradiction_detection()
    test_blur_detection()
    test_rag_domain_isolation()
    test_prediction_and_pdf()
    print("\nALL 5 CORE PIPELINE TESTS PASSED.")
