"""Deterministic validation engine & cross-document contradiction detector.
Never delegates mandatory rule evaluation or calculations to an LLM.
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timedelta
from typing import Any


def _parse_date(val: str | None) -> datetime | None:
    if not val:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(str(val).strip(), fmt)
        except ValueError:
            continue
    return None


def _index_fields(fields: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    idx: dict[str, list[dict[str, Any]]] = {}
    for f in fields:
        key = f.get("field_key", "")
        idx.setdefault(key, []).append(f)
    return idx


def _first_present(field_map: dict[str, list[dict[str, Any]]], key: str) -> dict[str, Any] | None:
    for item in field_map.get(key, []):
        val = item.get("extracted_value")
        status = item.get("verification_status", "")
        if val is not None and str(val).strip() != "" and status not in ("missing", "unreadable"):
            return item
    return None


def run_validation(
    rules: list[dict[str, Any]],
    extracted_fields: list[dict[str, Any]],
    evidence_items: list[dict[str, Any]],
) -> dict[str, Any]:
    t0 = time.perf_counter()
    field_map = _index_fields(extracted_fields)
    results: list[dict[str, Any]] = []
    contradictions: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []

    for rule in rules:
        code = rule.get("rule_code", "RULE")
        name = rule.get("rule_name", code)
        rtype = rule.get("rule_type", "")
        cfg = rule.get("config_json", {})
        if isinstance(cfg, str):
            try:
                cfg = json.loads(cfg)
            except json.JSONDecodeError:
                cfg = {}

        if rtype == "required_fields":
            req_keys = cfg.get("fields", [])
            missing = []
            refs = []
            for k in req_keys:
                hit = _first_present(field_map, k)
                if hit:
                    refs.append(hit.get("source_location") or f"evidence#{hit.get('evidence_id')}")
                else:
                    missing.append(k)
            if not missing:
                results.append({
                    "rule_code": code,
                    "rule_name": name,
                    "result": "Passed",
                    "evidence_refs": sorted(set(refs)),
                    "explanation": f"All {len(req_keys)} mandatory fields are present in captured evidence.",
                    "unresolved_detail": None,
                })
            else:
                results.append({
                    "rule_code": code,
                    "rule_name": name,
                    "result": "Missing",
                    "evidence_refs": sorted(set(refs)),
                    "explanation": f"Missing mandatory fields: {', '.join(missing)}.",
                    "unresolved_detail": "Upload clearer documents or confirm missing values manually.",
                })
                issues.append({
                    "category": "missing_evidence",
                    "severity": "high",
                    "affected_field": ", ".join(missing),
                    "description": f"Mandatory field(s) missing after extraction: {', '.join(missing)}.",
                    "suggested_action": "Attach supporting evidence or record confirmed observation.",
                })

        elif rtype == "evidence_presence":
            min_count = int(cfg.get("min_count", 1))
            count = len(evidence_items)
            if count >= min_count:
                results.append({
                    "rule_code": code,
                    "rule_name": name,
                    "result": "Passed",
                    "evidence_refs": [e.get("original_filename", f"ev#{e.get('id')}") for e in evidence_items],
                    "explanation": f"{count} evidence item(s) attached (minimum required: {min_count}).",
                    "unresolved_detail": None,
                })
            else:
                results.append({
                    "rule_code": code,
                    "rule_name": name,
                    "result": "Missing",
                    "evidence_refs": [e.get("original_filename", "") for e in evidence_items],
                    "explanation": f"Only {count} evidence item(s) attached; minimum {min_count} required.",
                    "unresolved_detail": "Upload remaining required documents/photos/audio.",
                })

        elif rtype == "cross_doc_match":
            key = cfg.get("field", "")
            vals = []
            for item in field_map.get(key, []):
                v = item.get("extracted_value")
                if v is not None and str(v).strip() != "" and item.get("verification_status") not in ("missing", "unreadable"):
                    vals.append((str(v).strip(), item.get("source_location") or "unknown source"))
            norm_set = {v.lower() for v, _ in vals}
            if len(vals) < 2:
                results.append({
                    "rule_code": code,
                    "rule_name": name,
                    "result": "Not Applicable",
                    "evidence_refs": [s for _, s in vals],
                    "explanation": f"Fewer than 2 sources contain '{key}'; cross-document comparison skipped.",
                    "unresolved_detail": None,
                })
            elif len(norm_set) == 1:
                results.append({
                    "rule_code": code,
                    "rule_name": name,
                    "result": "Passed",
                    "evidence_refs": [s for _, s in vals],
                    "explanation": f"All {len(vals)} sources agree on '{key}' = '{vals[0][0]}'.",
                    "unresolved_detail": None,
                })
            else:
                detail = "; ".join(f"'{v}' ({s})" for v, s in vals)
                results.append({
                    "rule_code": code,
                    "rule_name": name,
                    "result": "Conflicting",
                    "evidence_refs": [s for _, s in vals],
                    "explanation": f"Contradictory values detected for '{key}': {detail}. System did NOT choose one silently.",
                    "unresolved_detail": "Verify original records or escalate for authorised clarification.",
                })
                contradictions.append({"field": key, "values": [{"value": v, "source": s} for v, s in vals]})
                issues.append({
                    "category": "conflicting_records",
                    "severity": "critical",
                    "affected_field": key,
                    "description": f"Conflicting '{key}' across sources: {detail}.",
                    "suggested_action": "Inspect both original source documents and obtain reviewer confirmation.",
                })

        elif rtype == "date_order":
            f_early = _first_present(field_map, cfg.get("earlier", ""))
            f_late = _first_present(field_map, cfg.get("later", ""))
            d_early = _parse_date(f_early.get("extracted_value") if f_early else None)
            d_late = _parse_date(f_late.get("extracted_value") if f_late else None)
            if not d_early or not d_late:
                results.append({
                    "rule_code": code,
                    "rule_name": name,
                    "result": "Missing",
                    "evidence_refs": [],
                    "explanation": "One or both dates required for ordering check are missing/unparseable.",
                    "unresolved_detail": None,
                })
            elif d_late >= d_early:
                results.append({
                    "rule_code": code,
                    "rule_name": name,
                    "result": "Passed",
                    "evidence_refs": [f_early.get("source_location"), f_late.get("source_location")],
                    "explanation": f"{d_late.date()} is on or after {d_early.date()}.",
                    "unresolved_detail": None,
                })
            else:
                results.append({
                    "rule_code": code,
                    "rule_name": name,
                    "result": "Failed",
                    "evidence_refs": [f_early.get("source_location"), f_late.get("source_location")],
                    "explanation": f"Date order violation: {d_late.date()} precedes {d_early.date()}.",
                    "unresolved_detail": "Verify dates against original prescription and MAR.",
                })
                issues.append({
                    "category": "validation_failure",
                    "severity": "high",
                    "affected_field": f"{cfg.get('earlier')} / {cfg.get('later')}",
                    "description": f"Recorded date {d_late.date()} is earlier than {d_early.date()}.",
                    "suggested_action": "Confirm document dates with issuing clinician or ward staff.",
                })

        elif rtype == "course_vs_discharge":
            f_start = _first_present(field_map, cfg.get("start_field", "prescription_date"))
            f_dur = _first_present(field_map, cfg.get("duration_field", "course_duration_days"))
            f_end = _first_present(field_map, cfg.get("end_field", "course_end_date"))
            f_dis = _first_present(field_map, cfg.get("discharge_field", "discharge_date"))
            f_inst = _first_present(field_map, cfg.get("instruction_field", "continuation_instruction"))

            d_end = _parse_date(f_end.get("extracted_value") if f_end else None)
            calc_note = ""
            if not d_end and f_start and f_dur:
                d_start = _parse_date(f_start.get("extracted_value"))
                try:
                    days = int(float(str(f_dur.get("extracted_value"))))
                    if d_start and days > 0:
                        d_end = d_start + timedelta(days=days - 1)
                        calc_note = f" (computed from {d_start.date()} + {days}-day course = {d_end.date()})"
                except ValueError:
                    pass

            d_dis = _parse_date(f_dis.get("extracted_value") if f_dis else None)
            refs = [
                x.get("source_location")
                for x in (f_start, f_dur, f_end, f_dis, f_inst)
                if x and x.get("source_location")
            ]

            if d_end and d_dis and d_dis > d_end and not f_inst:
                results.append({
                    "rule_code": code,
                    "rule_name": name,
                    "result": "Requires Human Review",
                    "evidence_refs": refs,
                    "explanation": (
                        f"Course end date is {d_end.date()}{calc_note}, planned discharge is {d_dis.date()}, "
                        "and no documented continuation/stop instruction was found. "
                        "SAARTHI AI must NOT recommend continuing or stopping medication."
                    ),
                    "unresolved_detail": "Escalate to authorised Doctor/Reviewer for documented discharge instruction.",
                })
                issues.append({
                    "category": "professional_clarification",
                    "severity": "critical",
                    "affected_field": "continuation_instruction",
                    "description": f"Planned discharge ({d_dis.date()}) occurs after course end ({d_end.date()}) without written continuation instructions.",
                    "suggested_action": "Create escalation for authorised Doctor/Reviewer.",
                })
            elif not d_dis:
                results.append({
                    "rule_code": code,
                    "rule_name": name,
                    "result": "Not Applicable",
                    "evidence_refs": refs,
                    "explanation": "No planned discharge date documented; continuation check deferred.",
                    "unresolved_detail": None,
                })
            else:
                results.append({
                    "rule_code": code,
                    "rule_name": name,
                    "result": "Passed",
                    "evidence_refs": refs,
                    "explanation": f"Course end ({d_end.date() if d_end else 'N/A'}){calc_note} and discharge instruction documentation appear consistent.",
                    "unresolved_detail": None,
                })

    summary = {
        "passed_count": sum(1 for r in results if r["result"] == "Passed"),
        "failed_count": sum(1 for r in results if r["result"] == "Failed"),
        "missing_count": sum(1 for r in results if r["result"] in ("Missing", "Unreadable")),
        "conflict_count": sum(1 for r in results if r["result"] == "Conflicting"),
        "review_count": sum(1 for r in results if r["result"] == "Requires Human Review"),
    }

    return {
        "summary": summary,
        "results": results,
        "contradictions": contradictions,
        "suggested_issues": issues,
        "duration_ms": int((time.perf_counter() - t0) * 1000),
    }
