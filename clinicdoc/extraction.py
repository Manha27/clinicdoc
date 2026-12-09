import re
from .models import ExtractedFields


PATTERNS = {
    "patient_name": [
        r"(?im)^\s*(?:patient\s*name|name of patient)\s*[:#-]\s*(.+?)\s*$",
    ],
    "date_of_birth": [
        r"(?im)^\s*(?:date of birth|dob)\s*[:#-]\s*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\s*$",
    ],
    "member_id": [
        r"(?im)^\s*(?:member\s*id|policy\s*(?:number|no\.?))\s*[:#-]\s*([A-Z0-9-]+)\s*$",
    ],
    "provider_name": [
        r"(?im)^\s*(?:referring\s*provider|provider\s*name|physician)\s*[:#-]\s*(.+?)\s*$",
    ],
    "referral_specialty": [
        r"(?im)^\s*(?:specialty|referred\s*to)\s*[:#-]\s*(.+?)\s*$",
    ],
    "referral_date": [
        r"(?im)^\s*(?:referral\s*date|date\s*of\s*referral)\s*[:#-]\s*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\s*$",
    ],
    "diagnosis_or_reason": [
        r"(?im)^\s*(?:reason\s*for\s*referral|diagnosis|clinical\s*reason)\s*[:#-]\s*(.+?)\s*$",
    ],
}


def extract_rules(text: str) -> ExtractedFields:
    values: dict[str, str | None] = {}
    for field, patterns in PATTERNS.items():
        value = None
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                value = match.group(1).strip()
                break
        values[field] = value
    return ExtractedFields(**values)


def validation_warnings(fields: ExtractedFields) -> list[str]:
    warnings: list[str] = []
    for name, value in fields.model_dump().items():
        if value is None:
            warnings.append(f"Field not found: {name}")
    return warnings
