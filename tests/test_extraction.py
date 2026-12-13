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


def test_referral_from_specialty_clinic_with_alternate_labels():
    text = (
        "NEW PATIENT CONSULTATION REQUEST\n"
        "Client Name: Jordan Ellis\n"
        "DOB: 1988-03-09\n"
        "Referred By: Dr Priya Kapoor\n"
        "Department: Dermatology\n"
        "Date Referred: 2026-12-05\n"
        "Chief Complaint: Persistent skin irritation\n"
    )
    result = extract_rules(text)
    assert result.patient_name == "Jordan Ellis"
    assert result.date_of_birth == "1988-03-09"
    assert result.provider_name == "Dr Priya Kapoor"
    assert result.referral_specialty == "Dermatology"
    assert result.referral_date == "2026-12-05"
    assert result.diagnosis_or_reason == "Persistent skin irritation"


def test_multiline_referral_field_is_detected():
    text = "Patient Full Name\nJamie Lee\nRequested Service:\nPhysical Therapy\n"
    result = extract_rules(text)
    assert result.patient_name == "Jamie Lee"
    assert result.referral_specialty == "Physical Therapy"


def test_missing_value_is_not_fabricated():
    fields = extract_rules("Referral Form\nPatient Name:\nSpecialty:\n")
    assert fields.patient_name is None
    assert fields.referral_specialty is None


def test_extra_labeled_fields_are_preserved():
    text = (
        "REFERRAL FORM\nPatient Name: Taylor Brooks\n"
        "Specialty: Neurology\nPriority: Urgent\n"
        "Preferred Language: Spanish\n"
    )
    fields = extract_rules(text)
    assert fields.patient_name == "Taylor Brooks"
    assert fields.additional_fields["Priority"] == "Urgent"
    assert fields.additional_fields["Preferred Language"] == "Spanish"


def test_unlabeled_free_text_is_not_guessed_into_fields():
    fields = extract_rules("Please assess this patient for an unusual condition.")
    assert fields.patient_name is None
    assert fields.diagnosis_or_reason is None
    assert fields.additional_fields == {}


def test_blank_custom_label_does_not_create_empty_field():
    fields = extract_rules("Patient Name: Jamie Lee\nUnspecified Condition:\n")
    assert fields.patient_name == "Jamie Lee"
    assert "Unspecified Condition" not in fields.additional_fields
