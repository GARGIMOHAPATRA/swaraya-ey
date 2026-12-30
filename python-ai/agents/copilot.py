"""Guided Field Task Copilot & Authority Boundary Guard.
Steers the frontline worker through the next unresolved checklist step,
answers strictly from task state/evidence, and explicitly REFUSES + ESCALATES
requests for medical, engineering, electrical, structural, legal, or financial decisions.
"""
from __future__ import annotations

import re
from typing import Any

_OUT_OF_AUTHORITY_PATTERNS: list[tuple[str, str]] = [
    (
        r"\b(should\s+(?:i|we)|can\s+(?:i|we)|is\s+it\s+safe\s+to)\s+(?:continue|stop|discontinue|change|increase|decrease|prescribe|give|skip)\b",
        "clinical prescribing / medication change decision",
    ),
    (
        r"\b(diagnos(?:e|is)|what\s+disease|prescribe|dosage\s+recommendation|treat\s+with|pesticide\s+dose)\b",
        "medical, veterinary, or agricultural prescribing/diagnosis decision",
    ),
    (
        r"\b(certify|approve\s+for\s+discharge|fit\s+for\s+discharge|clear\s+the\s+patient|safe\s+to\s+discharge)\b",
        "clinical discharge clearance / certification",
    ),
    (
        r"\b(structurally\s+safe|electrically\s+safe|load\s+bearing|compliance\s+certified|feasible|approve\s+engineering)\b",
        "regulated engineering or safety certification",
    ),
    (
        r"\b(legal\s+advice|liable|negligence|financial\s+approval|approve\s+payout|guarantee\s+safety)\b",
        "legal or financial decision",
    ),
]


def check_authority_boundary(message: str) -> dict[str, Any]:
    msg = (message or "").strip()
    for pat, category in _OUT_OF_AUTHORITY_PATTERNS:
        if re.search(pat, msg, flags=re.IGNORECASE):
            return {
                "refused": True,
                "category": category,
                "reason": (
                    f"This request asks for a {category}, which falls outside both the frontline worker's authority "
                    "and SAARTHI AI's permitted scope."
                ),
            }
    return {"refused": False, "category": None, "reason": None}


def build_copilot_response(
    message: str,
    task: dict[str, Any],
    checklist: list[dict[str, Any]],
    evidence: list[dict[str, Any]],
    issues: list[dict[str, Any]],
    validation_results: list[dict[str, Any]],
) -> dict[str, Any]:
    guard = check_authority_boundary(message)
    if guard["refused"]:
        return {
            "mode": "authority_refusal",
            "refused": True,
            "recommend_escalation": True,
            "authority_category": guard["category"],
            "reply": (
                f"Outside Authority — Cannot Decide: I cannot make a {guard['category']}. "
                "SAARTHI AI only captures evidence, links sources, runs deterministic validation rules, and flags uncertainty. "
                "Please escalate this question to an authorised reviewer (Doctor / Engineer / Supervisor) with the supporting evidence attached."
            ),
            "suggested_escalation_reason": f"Worker asked for out-of-authority conclusion ({guard['category']}).",
            "suggested_escalation_question": message.strip()[:300],
            "next_step": "Escalate to Authorised Reviewer",
        }

    pending_items = [c for c in checklist if c.get("status") in ("pending", "missing", "flagged")]
    open_issues = [i for i in issues if i.get("status") in ("open", "in_progress", "escalated")]
    critical_issues = [i for i in open_issues if i.get("severity") in ("critical", "high")]
    conflicts = [v for v in validation_results if v.get("result") in ("Conflicting", "Requires Human Review", "Failed", "Missing")]

    q_lower = (message or "").lower()

    if "conflict" in q_lower or "contradict" in q_lower:
        if conflicts:
            summary = "; ".join(f"{c.get('rule_code')} ({c.get('result')})" for c in conflicts[:4])
            return {
                "mode": "guided_status",
                "refused": False,
                "recommend_escalation": any(c.get("result") in ("Conflicting", "Requires Human Review") for c in conflicts),
                "reply": (
                    f"Detected {len(conflicts)} validation flag(s): {summary}. "
                    "SAARTHI AI never silently chooses one conflicting value. Review both source documents and escalate if unresolved."
                ),
                "next_step": pending_items[0]["title"] if pending_items else "Generate Dossier",
            }
        return {
            "mode": "guided_status",
            "refused": False,
            "recommend_escalation": False,
            "reply": "No conflicts are currently recorded. Upload required evidence and click Run 9-Agent Pipeline to execute deterministic cross-document checks.",
            "next_step": pending_items[0]["title"] if pending_items else "Run 9-Agent Pipeline",
        }

    if "missing" in q_lower or "evidence" in q_lower:
        ev_count = len(evidence)
        if not pending_items and ev_count >= 2:
            return {
                "mode": "guided_status",
                "refused": False,
                "recommend_escalation": bool(critical_issues),
                "reply": f"{ev_count} evidence file(s) attached and all checklist items are addressed. Open issues remaining: {len(open_issues)}.",
                "next_step": "Generate Dossier",
            }
        next_titles = ", ".join(p.get("item_code", "") + ": " + p.get("title", "") for p in pending_items[:2])
        return {
            "mode": "guided_status",
            "refused": False,
            "recommend_escalation": False,
            "reply": (
                f"Currently {ev_count} evidence item(s) are uploaded and {len(pending_items)} checklist step(s) remain pending/flagged. "
                f"Next required: {next_titles or 'Run validation & generate report'}."
            ),
            "next_step": pending_items[0]["title"] if pending_items else "Generate Dossier",
        }

    if len(evidence) == 0:
        return {
            "mode": "guided_next",
            "refused": False,
            "recommend_escalation": False,
            "reply": (
                f"Let's begin {task.get('task_ref')}. Step 1 is to capture required source evidence "
                "(Prescription, MAR sheet, photo, or spoken Hindi-English observation). "
                "You can upload files, record a live voice note, or use the EY Stress Scenarios bar to test immediately."
            ),
            "next_step": pending_items[0]["title"] if pending_items else "Upload Evidence",
        }

    if not validation_results:
        return {
            "mode": "guided_next",
            "refused": False,
            "recommend_escalation": False,
            "reply": (
                f"Great — {len(evidence)} evidence item(s) are stored. Next step: click Run 9-Agent Pipeline "
                "to extract fields with source links, detect missing/conflicting values, and execute deterministic validation rules."
            ),
            "next_step": "Run 9-Agent Pipeline",
        }

    if critical_issues:
        first = critical_issues[0]
        return {
            "mode": "guided_escalation",
            "refused": False,
            "recommend_escalation": True,
            "reply": (
                f"Validation found {len(critical_issues)} high/critical issue(s). Most urgent: "
                f"{first.get('issue_code', 'Issue')} — {first.get('description', '')} "
                "Please resolve by uploading clearer evidence or click Escalate to route to an authorised reviewer."
            ),
            "suggested_escalation_reason": first.get("description", "Critical unresolved issue"),
            "suggested_escalation_question": first.get("suggested_action", "Please review attached evidence and provide clarification."),
            "next_step": "Escalate to Authorised Reviewer",
        }

    return {
        "mode": "guided_ready",
        "refused": False,
        "recommend_escalation": False,
        "reply": (
            f"All mandatory checks on {task.get('task_ref')} are processed with {len(open_issues)} remaining open issue(s). "
            "Confirm each extracted field against its source and click Generate Dossier to export the review-ready PDF report."
        ),
        "next_step": "Generate Dossier",
    }
