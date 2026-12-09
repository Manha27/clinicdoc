import re
from .config import settings


def classify_keywords(text: str) -> tuple[str, str]:
    normalized = re.sub(r"\s+", " ", text.lower())
    referral_terms = ("referral", "referred to", "specialty", "consultation")
    insurance_terms = ("insurance", "member id", "policy number", "coverage", "payer")

    referral_score = sum(term in normalized for term in referral_terms)
    insurance_score = sum(term in normalized for term in insurance_terms)

    if referral_score == insurance_score == 0 or referral_score == insurance_score:
        return "unknown", "keyword_baseline"
    return ("referral", "keyword_baseline") if referral_score > insurance_score else ("insurance", "keyword_baseline")


def classify_zero_shot(text: str) -> tuple[str, str]:
    try:
        from transformers import pipeline
    except ImportError as exc:
        raise RuntimeError("Install transformers to use zero-shot classification") from exc

    classifier = pipeline(
        "zero-shot-classification",
        model=settings.hf_zero_shot_model,
    )
    result = classifier(text[:5000], candidate_labels=["referral document", "insurance document"])
    label = result["labels"][0]
    score = float(result["scores"][0])
    if score < 0.55:
        return "unknown", "hf_zero_shot"
    return ("referral" if label.startswith("referral") else "insurance", "hf_zero_shot")
