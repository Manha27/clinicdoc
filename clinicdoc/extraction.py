"""Conservative, layout-tolerant referral and insurance field extraction.

Only values explicitly printed beside recognized labels are extracted.
Unrecognized fields are left null for human review, rather than guessed.
"""
import re
import unicodedata

from .models import ExtractedFields

ALIASES = {
    "patient_name": (
        "patient name", "name of patient", "patient full name",
        "patient's name", "full name", "client name", "service user",
        "recipient name",
    ),
    "date_of_birth": (
        "date of birth", "birth date", "dob", "d.o.b", "patient dob",
    ),
    "member_id": (
        "member id", "member number", "member no", "policy number",
        "policy no", "policy id", "insurance id", "insurance number",
        "subscriber id", "subscriber number", "health plan id",
    ),
    "provider_name": (
        "referring provider", "referring physician", "referring doctor",
        "referring clinician", "referrer", "referred by", "provider name",
        "physician name", "doctor name", "clinician name", "sender",
    ),
    "referral_specialty": (
        "specialty", "speciality", "referred to", "refer to", "referred specialty",
        "department", "service requested", "requested service",
        "destination department", "receiving clinic", "consultant specialty",
    ),
    "referral_date": (
        "referral date", "date of referral", "date referred", "request date",
        "date of request", "date issued",
    ),
    "diagnosis_or_reason": (
        "reason for referral", "referral reason", "reason for consult",
        "reason for consultation", "reason for visit", "clinical reason",
        "presenting complaint", "chief complaint", "clinical indication",
        "indication", "diagnosis", "provisional diagnosis", "clinical notes",
    ),
}

LABELS = {}
for field, aliases in ALIASES.items():
    for alias in aliases:
        LABELS[alias] = field

DATE_FIELDS = {"date_of_birth", "referral_date"}
DATE_PATTERN = re.compile(
    r"^(?:\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}|\d{4}[/.-]\d{1,2}[/.-]\d{1,2}|"
    r"\d{1,2}\s+[A-Za-z]{3,12}\s+\d{4}|[A-Za-z]{3,12}\s+\d{1,2},?\s+\d{4})$"
)


def _normalize_label(label: str) -> str:
    label = unicodedata.normalize("NFKC", label).lower()
    label = re.sub(r"[^\w\s]", " ", label)
    return " ".join(label.split())


_NORMALIZED = {_normalize_label(alias): field for alias, field in LABELS.items()}


def _field_for(label: str) -> str | None:
    cleaned = _normalize_label(label)
    if cleaned in _NORMALIZED:
        return _NORMALIZED[cleaned]
    # OCR often prints labels with a trailing instruction or required-field mark.
    for alias in sorted(_NORMALIZED, key=len, reverse=True):
        if cleaned.startswith(alias + " ") and len(cleaned) - len(alias) <= 12:
            return _NORMALIZED[alias]
    return None


def _clean_value(value: str, field: str) -> str | None:
    value = re.sub(r"\s+", " ", value).strip(" \t:|–—-")
    if not value or value.lower() in {"n a", "n/a", "none", "unknown", "not provided", "blank", "-"}:
        return None
    if field in DATE_FIELDS:
        match = re.match(r"^(.+?)(?:\s+(?:time|at)\b.*)?$", value, re.I)
        value = match.group(1).strip() if match else value
        if not DATE_PATTERN.fullmatch(value):
            return None
    if len(value) > 280:
        return None
    # Never consume the next labeled field when OCR merges two columns.
    if re.search(r"\s{2,}[A-Za-z][A-Za-z .]{2,30}\s*[:|]", value):
        value = re.split(r"\s{2,}[A-Za-z][A-Za-z .]{2,30}\s*[:|]", value)[0]
    return value or None


def extract_rules(text: str) -> ExtractedFields:
    values: dict[str, str | None] = {key: None for key in ALIASES}
    lines = text.replace("\r", "\n").split("\n")
    for i, raw in enumerate(lines):
        line = raw.strip(" \t|")
        if not line:
            continue
        # Label: value, Label - value, Label | value, or Label<TAB>value.
        match = re.match(r"^(.{2,55}?)\s*(?:[:：]|\s+[–—-]\s+|\s*\|\s*|\t+)\s*(.*)$", line)
        if match:
            field = _field_for(match.group(1))
            if field and values[field] is None:
                value = _clean_value(match.group(2), field)
                if not value:
                    # Some form templates put the answer on the following line.
                    for following in lines[i + 1:i + 3]:
                        candidate = following.strip()
                        if candidate and not _field_for(candidate.rstrip(":")):
                            value = _clean_value(candidate, field)
                            break
                if value:
                    values[field] = value
            continue
        # Single-field labels on their own line.
        field = _field_for(line.rstrip(":"))
        if field and values[field] is None:
            for following in lines[i + 1:i + 3]:
                candidate = following.strip()
                if not candidate:
                    continue
                if _field_for(candidate.rstrip(":")):
                    break
                value = _clean_value(candidate, field)
                if value:
                    values[field] = value
                break
    # Preserve unknown, clearly labelled fields so different specialties remain
    # inspectable without pretending that they belong to the fixed schema.
    additional: dict[str, str] = {}
    for index, raw in enumerate(lines):
        match = re.match(r"^\s*([A-Za-z][A-Za-z /()\-]{2,48})\s*[:：|]\s*(.*?)\s*$", raw)
        if not match:
            continue
        label = " ".join(match.group(1).split())
        value = match.group(2).strip()
        if not value:
            for subsequent in lines[index + 1:index + 3]:
                candidate = subsequent.strip()
                if not candidate:
                    continue
                if candidate.endswith(":") or _field_for(candidate.rstrip(":")):
                    break
                value = candidate
                break
        if not value or _field_for(label) or len(value) > 280 or len(label) > 48:
            continue
        normalized = _normalize_label(label)
        if normalized in {"notes", "instructions", "referral form", "insurance form"}:
            continue
        if len(additional) < 20 and label not in additional:
            additional[label] = value
    values["additional_fields"] = additional
    return ExtractedFields(**values)


def validation_warnings(fields: ExtractedFields) -> list[str]:
    return [f"Field not found: {name}" for name, value in fields.model_dump().items() if value is None]
