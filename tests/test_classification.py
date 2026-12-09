from clinicdoc.classification import classify_keywords


def test_referral_classification():
    label, method = classify_keywords("Referral to cardiology for consultation")
    assert label == "referral"
    assert method == "keyword_baseline"


def test_insurance_classification():
    label, _ = classify_keywords("Insurance coverage and member ID")
    assert label == "insurance"


def test_unknown_classification():
    label, _ = classify_keywords("A page with unrelated content")
    assert label == "unknown"
