"""Deterministic structured field extraction with exact source line/location provenance.
Never fabricates missing values. Marks unreadable/absent fields explicitly.
"""
from __future__ import annotations

import re
from typing import Any

# Pattern bank for primary nursing / medication documentation + generic key:value docs
_FIELD_PATTERNS: dict[str, list[tuple[str, str]]] = {
    "patient_ref": [
        (r"(?:patient\s*(?:id|ref(?:erence)?|no\.?))\s*[:\-]\s*([A-Z0-9\-_/]+)", "labeled_regex"),
        (r"\b(PT-[A-Z0-9\-]+)\b", "id_pattern"),
    ],
    "medication_name": [
        (r"(?:medication(?:\s*name)?|medicine(?:\s*name)?|drug|rx|tab\.?|cap\.?)\s*[:\-]\s*([A-Za-z][A-Za-z0-9\s\-]{2,40}?)(?=\s*(?:\d+\s*(?:mg|ml|mcg|g)|,|\n|$))", "labeled_regex"),
        (r"(?:tab\.?|cap\.?)\s+([A-Za-z][A-Za-z0-9\s\-]{2,40}?)(?=\s*(?:\d+\s*(?:mg|ml|mcg|g)|,|\n|$))", "prefix_regex"),
    ],
    "dosage": [
        (r"(?:dosage|dose)\s*[:\-]\s*([^\n,;]{2,30})", "labeled_regex"),
        (r"\b(\d+(?:\.\d+)?\s*(?:mg|mcg|ml|g|iu|units))\b", "unit_pattern"),
    ],
    "route": [
        (r"(?:route)\s*[:\-]\s*([A-Za-z\s]{2,25})", "labeled_regex"),
        (r"\b(oral|po|intravenous|iv|intramuscular|im|subcutaneous|sc|topical)\b", "keyword_pattern"),
    ],
    "frequency": [
        (r"(?:frequency|freq)\s*[:\-]\s*([^\n,;]{2,35})", "labeled_regex"),
        (r"\b(once\s+daily|twice\s+daily|three\s+times\s+daily|od|bd|tid|qid|prn|hs|every\s+\d+\s+hours)\b", "keyword_pattern"),
    ],
    "prescription_date": [
        (r"(?:prescription\s*date|rx\s*date|date\s*prescribed|prescribed\s*on)\s*[:\-]\s*(\d{4}-\d{2}-\d{2}|\d{2}[/\-]\d{2}[/\-]\d{4})", "labeled_date"),
    ],
    "course_duration_days": [
        (r"(?:course\s*duration|duration|course)\s*[:\-]?\s*(\d{1,3})\s*(?:day|days)\b", "labeled_duration"),
        (r"\bfor\s+(\d{1,3})\s*(?:day|days)\b", "phrase_duration"),
    ],
    "course_end_date": [
        (r"(?:course\s*end(?:\s*date)?|ends?\s*(?:on)?)\s*[:\-]?\s*(\d{4}-\d{2}-\d{2}|\d{2}[/\-]\d{2}[/\-]\d{4})", "labeled_date"),
    ],
    "discharge_date": [
        (r"(?:planned\s*discharge(?:\s*date)?|discharge\s*date|discharge\s*(?:on|planned))\s*[:\-]?\s*(\d{4}-\d{2}-\d{2}|\d{2}[/\-]\d{2}[/\-]\d{4})", "labeled_date"),
    ],
    "continuation_instruction": [
        (r"(?:continuation(?:\s*instruction)?|discharge\s*instruction|post[\-\s]course)\s*[:\-]\s*([^\n]{3,140})", "labeled_regex"),
    ],
    "last_administered_date": [
        (r"(?:last\s*administered(?:\s*date)?|administered\s*(?:on|date))\s*[:\-]\s*(\d{4}-\d{2}-\d{2}|\d{2}[/\-]\d{2}[/\-]\d{4})", "labeled_date"),
    ],
    # Veterinary domain fields
    "animal_ref": [
        (r"(?:animal\s*(?:reference|id|tag)(?:\s*id)?)\s*[:\-]\s*([A-Z0-9\-_/]+)", "labeled_regex"),
        (r"\b(VET-[A-Z0-9\-]+)\b", "id_pattern"),
    ],
    "species": [
        (r"(?:species)\s*[:\-]\s*([A-Za-z\s]{2,40})", "labeled_regex"),
    ],
    "breed": [
        (r"(?:breed)\s*[:\-]\s*([A-Za-z0-9\s\-]{2,40})", "labeled_regex"),
    ],
    "vaccine_name": [
        (r"(?:vaccine(?:\s*name)?|dewormer)\s*[:\-]\s*([^\n]{2,60})", "labeled_regex"),
    ],
    "last_vaccine_date": [
        (r"(?:last\s*vaccination(?:\s*date)?|vaccinated\s*(?:on|date))\s*[:\-]\s*(\d{4}-\d{2}-\d{2}|\d{2}[/\-]\d{2}[/\-]\d{4})", "labeled_date"),
    ],
    "observed_symptom": [
        (r"(?:observed\s*symptom(?:\s*/\s*note)?|symptom)\s*[:\-]\s*([^\n]{3,160})", "labeled_regex"),
    ],
    # Plant / Agriculture domain fields
    "plot_ref": [
        (r"(?:plot\s*(?:reference|id)|field\s*(?:reference|id))\s*[:\-]\s*([A-Z0-9\-_/]+)", "labeled_regex"),
        (r"\b(CROP-[A-Z0-9\-]+)\b", "id_pattern"),
    ],
    "crop_name": [
        (r"(?:crop(?:\s*name)?)\s*[:\-]\s*([A-Za-z0-9\s\(\)\-]{2,50})", "labeled_regex"),
    ],
    "growth_stage": [
        (r"(?:growth\s*stage|stage)\s*[:\-]\s*([A-Za-z0-9\s\-]{2,40})", "labeled_regex"),
    ],
    "visible_symptom": [
        (r"(?:visible\s*symptom(?:\s*description)?|symptom)\s*[:\-]\s*([^\n]{3,160})", "labeled_regex"),
    ],
    "observation_date": [
        (r"(?:observation\s*date|date\s*observed)\s*[:\-]\s*(\d{4}-\d{2}-\d{2}|\d{2}[/\-]\d{2}[/\-]\d{4})", "labeled_date"),
    ],
    "location": [
        (r"(?:location|village|district)\s*[:\-]\s*([^\n]{2,80})", "labeled_regex"),
    ],
}


def _normalize_date(raw: str) -> str:
    raw = raw.strip()
    m_iso = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", raw)
    if m_iso:
        return raw
    m_dmy = re.match(r"^(\d{2})[/\-](\d{2})[/\-](\d{4})$", raw)
    if m_dmy:
        return f"{m_dmy.group(3)}-{m_dmy.group(2)}-{m_dmy.group(1)}"
    return raw


def extract_fields_from_text(
    text: str,
    required_fields: list[dict[str, Any]] | None = None,
    source_name: str = "document",
) -> list[dict[str, Any]]:
    lines = text.splitlines()
    target_keys = (
        [f["field_key"] for f in required_fields]
        if required_fields
        else list(_FIELD_PATTERNS.keys())
    )
    label_map = {
        f["field_key"]: f.get("field_label", f["field_key"].replace("_", " ").title())
        for f in (required_fields or [])
    }
    type_map = {f["field_key"]: f.get("data_type", "string") for f in (required_fields or [])}

    results: list[dict[str, Any]] = []
    for key in target_keys:
        label = label_map.get(key, key.replace("_", " ").title())
        dtype = type_map.get(key, "string")
        patterns = _FIELD_PATTERNS.get(key, [])

        # Generic fallback for custom task templates: look for "Field Label: value"
        if not patterns:
            escaped = re.escape(label)
            patterns = [(rf"{escaped}\s*[:\-]\s*([^\n]{{1,120}})", "generic_label_regex")]

        found = None
        for idx, line in enumerate(lines, start=1):
            for pat, method in patterns:
                m = re.search(pat, line, flags=re.IGNORECASE)
                if m:
                    val = m.group(1).strip().rstrip(".,;")
                    if dtype == "date":
                        val = _normalize_date(val)
                    found = {
                        "field_key": key,
                        "field_label": label,
                        "extracted_value": val,
                        "data_type": dtype,
                        "source_location": f"{source_name} (line {idx})",
                        "excerpt": line.strip()[:180],
                        "extraction_method": method,
                        "confidence_score": None,  # Deterministic regex has no calibrated probability
                        "confidence_label": "Awaiting confirmation",
                        "verification_status": "extracted",
                    }
                    break
            if found:
                break

        if found:
            results.append(found)
        else:
            results.append({
                "field_key": key,
                "field_label": label,
                "extracted_value": None,
                "data_type": dtype,
                "source_location": f"{source_name} (not found)",
                "excerpt": None,
                "extraction_method": "not_found",
                "confidence_score": None,
                "confidence_label": "Unavailable",
                "verification_status": "missing",
            })
    return results
