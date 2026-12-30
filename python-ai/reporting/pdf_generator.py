"""Task-Completion Quality Dossier PDF generator using ReportLab.
Produces all 9 EY mandatory sections with explicit evidence provenance and authority disclaimers.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

NAVY = colors.HexColor("#14243A")
ROYAL = colors.HexColor("#315EAB")
TEAL = colors.HexColor("#16A6A0")
BG_LIGHT = colors.HexColor("#F5F7FA")
BORDER = colors.HexColor("#CBD5E1")
TEXT = colors.HexColor("#202B3C")
MUTED = colors.HexColor("#64748B")


def _make_table(rows: list[list[Any]], col_widths: list[float]) -> Table:
    tbl = Table(rows, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8),
        ("FONTSIZE", (0, 1), (-1, -1), 7.5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_LIGHT]),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return tbl


def generate_dossier_pdf(payload: dict[str, Any], output_path: str | Path) -> str:
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(out),
        pagesize=A4,
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
        title="SAARTHI AI Task-Completion Quality Dossier",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("SaarthiTitle", parent=styles["Heading1"], textColor=NAVY, fontSize=16, spaceAfter=2)
    sub_style = ParagraphStyle("SaarthiSub", parent=styles["Normal"], textColor=MUTED, fontSize=8.5, spaceAfter=10)
    h2 = ParagraphStyle("SaarthiH2", parent=styles["Heading2"], textColor=ROYAL, fontSize=11, spaceBefore=10, spaceAfter=4)
    body = ParagraphStyle("SaarthiBody", parent=styles["Normal"], textColor=TEXT, fontSize=8.5, leading=11)
    warn = ParagraphStyle("SaarthiWarn", parent=styles["Normal"], textColor=colors.HexColor("#92400E"), fontSize=7.8, leading=10)

    story: list[Any] = []
    task = payload.get("task", {})
    report_code = payload.get("report_code", "RPT-DEMO")

    story.append(Paragraph("SAARTHI AI — Task-Completion Quality Dossier", title_style))
    story.append(Paragraph(
        f"EY Techathon 7.0 · Problem Statement 2 · Report {report_code} · Generated {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        sub_style,
    ))
    story.append(Paragraph(
        "<b>Authority Notice:</b> This dossier organizes captured evidence, deterministic validation results, "
        "and unresolved questions for authorised human review. It does NOT certify clinical, structural, "
        "electrical, legal, or safety conclusions.",
        warn,
    ))
    story.append(Spacer(1, 8))

    # Section 1 — Task Information
    story.append(Paragraph("1. Task Information", h2))
    info_rows = [
        ["Field", "Value", "Field", "Value"],
        ["Task Ref", task.get("task_ref", "-"), "Domain", task.get("domain_name", "-")],
        ["Title", str(task.get("title", "-"))[:40], "Subject Ref", task.get("subject_ref", "-")],
        ["Worker", task.get("worker_name", "-"), "Current Status", task.get("status", "-")],
        ["Created", str(task.get("created_at", "-"))[:19], "Final Dossier Status", payload.get("final_status", task.get("status", "-"))],
    ]
    story.append(_make_table(info_rows, [2.6 * cm, 6.4 * cm, 3.0 * cm, 6.0 * cm]))

    # Section 2 — Checklist
    story.append(Paragraph("2. Task Checklist Progress", h2))
    chk_rows = [["Code", "Checklist Item", "Required Evidence", "Status", "Note"]]
    for c in payload.get("checklist", []):
        chk_rows.append([
            c.get("item_code", ""),
            str(c.get("title", ""))[:42],
            c.get("required_evidence_type", ""),
            c.get("status", "pending"),
            str(c.get("worker_note", "") or "")[:40],
        ])
    if len(chk_rows) == 1:
        chk_rows.append(["-", "No checklist items recorded", "-", "-", "-"])
    story.append(_make_table(chk_rows, [1.8 * cm, 6.2 * cm, 2.8 * cm, 2.3 * cm, 4.9 * cm]))

    # Section 3 — Evidence Summary
    story.append(Paragraph("3. Evidence Summary", h2))
    ev_rows = [["Evidence ID", "Type", "Filename", "Quality", "Status"]]
    for e in payload.get("evidence", []):
        ev_rows.append([
            e.get("evidence_code", ""),
            e.get("evidence_type", ""),
            str(e.get("original_filename", ""))[:42],
            str(e.get("quality_score") if e.get("quality_score") is not None else "N/A"),
            f"{e.get('processing_status', '')} / {e.get('verification_status', '')}",
        ])
    if len(ev_rows) == 1:
        ev_rows.append(["-", "-", "No evidence uploaded yet", "-", "-"])
    story.append(_make_table(ev_rows, [2.8 * cm, 1.8 * cm, 6.6 * cm, 2.0 * cm, 4.8 * cm]))

    # Section 4 — Extracted Information
    story.append(Paragraph("4. Extracted Fields & Source Provenance", h2))
    ex_rows = [["Field", "Extracted Value", "Source Location", "Confidence", "Status"]]
    for f in payload.get("extracted_fields", []):
        val = f.get("extracted_value")
        ex_rows.append([
            str(f.get("field_label", f.get("field_key", "")))[:28],
            str(val if val not in (None, "") else "[MISSING / UNREADABLE]")[:34],
            str(f.get("source_location", "-"))[:34],
            f.get("confidence_label", "Unavailable"),
            f.get("verification_status", "extracted"),
        ])
    if len(ex_rows) == 1:
        ex_rows.append(["-", "No extracted fields recorded", "-", "-", "-"])
    story.append(_make_table(ex_rows, [3.6 * cm, 4.4 * cm, 4.4 * cm, 2.8 * cm, 2.8 * cm]))

    # Section 5 — Deterministic Validation Results
    story.append(Paragraph("5. Deterministic Validation Results", h2))
    vr_rows = [["Rule", "Result", "Explanation"]]
    for v in payload.get("validation_results", []):
        vr_rows.append([
            str(v.get("rule_name", v.get("rule_code", "")))[:34],
            v.get("result", ""),
            str(v.get("explanation", ""))[:110],
        ])
    if len(vr_rows) == 1:
        vr_rows.append(["-", "Not run", "Validation engine has not been executed on this task yet."])
    story.append(_make_table(vr_rows, [4.6 * cm, 3.0 * cm, 10.4 * cm]))

    # Section 6 — Missing & Contradictory Information
    story.append(Paragraph("6. Missing, Unreadable & Contradictory Issues", h2))
    is_rows = [["Issue ID", "Category", "Severity", "Description", "Status"]]
    for i in payload.get("issues", []):
        is_rows.append([
            i.get("issue_code", ""),
            i.get("category", ""),
            i.get("severity", ""),
            str(i.get("description", ""))[:75],
            i.get("status", "open"),
        ])
    if len(is_rows) == 1:
        is_rows.append(["-", "-", "-", "No unresolved issues recorded.", "-"])
    story.append(_make_table(is_rows, [2.6 * cm, 3.4 * cm, 1.8 * cm, 8.2 * cm, 2.0 * cm]))

    # Section 7 — Escalations
    story.append(Paragraph("7. Authorised Review & Escalations", h2))
    es_rows = [["Escalation ID", "Question for Reviewer", "Status", "Reviewer Comment"]]
    for es in payload.get("escalations", []):
        es_rows.append([
            es.get("escalation_code", ""),
            str(es.get("question_for_reviewer", ""))[:65],
            es.get("status", "open"),
            str(es.get("reviewer_comment", "") or "Pending")[:50],
        ])
    if len(es_rows) == 1:
        es_rows.append(["-", "No escalations raised.", "-", "-"])
    story.append(_make_table(es_rows, [2.8 * cm, 7.6 * cm, 2.3 * cm, 5.3 * cm]))

    # Section 8 — Audit / Workflow History
    story.append(Paragraph("8. Workflow & Audit History", h2))
    wf_rows = [["Timestamp", "Actor / Agent", "Event", "Summary"]]
    for w in payload.get("workflow_events", [])[:20]:
        actor = w.get("agent_name") or w.get("actor_type", "system")
        wf_rows.append([
            str(w.get("created_at", ""))[:19],
            str(actor)[:22],
            str(w.get("event_type", ""))[:22],
            str(w.get("summary", ""))[:70],
        ])
    if len(wf_rows) == 1:
        wf_rows.append(["-", "-", "-", "No workflow events logged."])
    story.append(_make_table(wf_rows, [3.2 * cm, 3.2 * cm, 3.4 * cm, 8.2 * cm]))

    # Section 9 — Final Status
    story.append(Paragraph("9. Final Status & Sign-Off Boundary", h2))
    story.append(Paragraph(
        f"<b>Status:</b> {payload.get('final_status', task.get('status', 'Ready for Review'))}<br/>"
        "All AI-extracted values retain links to their original sources. Confirmed human review is required "
        "before any professional, medical, engineering, or regulated decision.",
        body,
    ))

    doc.build(story)
    return str(out)
