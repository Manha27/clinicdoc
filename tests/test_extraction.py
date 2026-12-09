from clinicdoc.extraction import extract_rules, validation_warnings


def test_extract_referral_fields():
    text = (
        "Patient Name: Alex Morgan\n"
        "Date of Birth: 02/14/1980\n"
        "Referring Provider: Dr Taylor Reed\n"
        "Specialty: Cardiology\n"
        "Referral Date: 05/10/2026\n"
        "Reason for Referral: Follow-up evaluation"
    )
    fields = extract_rules(text)
    assert fields.patient_name == "Alex Morgan"
    assert fields.date_of_birth == "02/14/1980"
    assert fields.provider_name == "Dr Taylor Reed"
    assert fields.referral_specialty == "Cardiology"
    assert fields.referral_date == "05/10/2026"
    assert fields.diagnosis_or_reason == "Follow-up evaluation"


def test_missing_fields_are_reported():
    fields = extract_rules("Patient Name: Alex Morgan")
    warnings = validation_warnings(fields)
    assert "Field not found: member_id" in warnings
