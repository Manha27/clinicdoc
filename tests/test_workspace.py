import json

from fastapi.testclient import TestClient

from clinicdoc.api import app
from clinicdoc.config import settings

client = TestClient(app)


def test_workspace_renders():
    response = client.get("/")
    assert response.status_code == 200
    assert "ClinicDoc" in response.text
    assert "reviewForm" in response.text
    assert response.headers["cache-control"] == "no-store"


def test_config_does_not_disclose_credentials(monkeypatch):
    monkeypatch.setattr(settings, "access_token", "test-secret")
    response = client.get("/documents/config")
    assert response.status_code == 200
    assert response.json()["access_required"] is True
    assert "test-secret" not in response.text


def test_synthetic_examples_are_available():
    response = client.get("/documents/examples")
    assert response.status_code == 200
    examples = response.json()
    assert len(examples) >= 2
    assert "Patient Name:" in examples[0]["text"]


def test_public_document_upload_without_token(monkeypatch):
    monkeypatch.setattr(settings, "access_token", "private-llm-key")
    response = client.post(
        "/documents/extract",
        files={"file": ("custom-referral.txt", b"Client Name: Alex Morgan\\nDepartment: Neurology", "text/plain")},
    )
    assert response.status_code == 200
    assert response.json()["extracted_fields"]["patient_name"] == "Alex Morgan"


def test_llm_processing_still_requires_staff_key(monkeypatch):
    monkeypatch.setattr(settings, "access_token", "private-llm-key")
    response = client.post(
        "/documents/extract?use_llm=true",
        files={"file": ("custom-referral.txt", b"Client Name: Alex Morgan", "text/plain")},
    )
    assert response.status_code == 403


def test_review_requires_explicit_confirmation(monkeypatch):
    monkeypatch.setattr(settings, "access_token", None)
    body = {
        "filename": "../referral.txt",
        "document_type": "referral",
        "extraction_method": "regex_baseline",
        "extracted_fields": {"patient_name": "Alex Morgan", "member_id": None},
        "confirmed": False,
    }
    rejected = client.post("/documents/review", json=body)
    assert rejected.status_code == 422
    body["confirmed"] = True
    body["review_notes"] = "Verified against synthetic example."
    reviewed = client.post("/documents/review", json=body)
    assert reviewed.status_code == 200
    data = reviewed.json()
    assert data["review_status"] == "human_reviewed"
    assert data["filename"] == "referral.txt"
    assert data["extracted_fields"]["patient_name"] == "Alex Morgan"
    assert "Field not found: member_id" in data["validation_warnings"]
    assert "reviewed_at" in data


def test_upload_empty_and_oversized(monkeypatch):
    monkeypatch.setattr(settings, "access_token", None)
    empty = client.post("/documents/extract", files={"file": ("empty.txt", b"", "text/plain")})
    assert empty.status_code == 422
    monkeypatch.setattr(settings, "max_upload_mb", 0)
    huge = client.post("/documents/extract", files={"file": ("large.txt", b"x", "text/plain")})
    assert huge.status_code == 413


def test_public_synthetic_demo_extracts_without_staff_token(monkeypatch):
    monkeypatch.setattr(settings, "access_token", "configured-private-token")
    response = client.post("/documents/demo/synthetic_referral_001")
    assert response.status_code == 200
    assert response.json()["extracted_fields"]["patient_name"] == "Alex Morgan"
    assert response.json()["document_type"] == "referral"


def test_public_synthetic_review_is_scoped_to_fixture(monkeypatch):
    monkeypatch.setattr(settings, "access_token", "configured-private-token")
    body = {
        "filename": "synthetic_referral_001.txt",
        "document_type": "referral",
        "extraction_method": "regex_baseline",
        "extracted_fields": {"patient_name": "Alex Morgan"},
        "confirmed": True,
    }
    ok = client.post("/documents/demo/synthetic_referral_001/review", json=body)
    assert ok.status_code == 200
    assert ok.json()["demo"] is True
    body["filename"] = "anything.txt"
    invalid = client.post("/documents/demo/synthetic_referral_001/review", json=body)
    assert invalid.status_code == 422
    assert client.post("/documents/demo/nonexistent/review", json=body).status_code == 404


def test_public_upload_rejects_other_documents(monkeypatch):
    monkeypatch.setattr(settings, "access_token", None)
    response = client.post(
        "/documents/sample-upload",
        files={"file": ("someone_else.pdf", b"%PDF-1.4 fake", "application/pdf")},
    )
    assert response.status_code == 403
    spoof = client.post(
        "/documents/sample-upload",
        files={"file": ("clinicdoc_sample_referral.pdf", b"%PDF-1.4 fake", "application/pdf")},
    )
    assert spoof.status_code == 403



def test_arbitrary_review_record_does_not_require_key(monkeypatch):
    monkeypatch.setattr(settings, "access_token", "private-llm-key")
    response = client.post("/documents/review", json={
        "filename": "different-specialty.txt",
        "document_type": "referral",
        "extraction_method": "regex_baseline",
        "extracted_fields": {"patient_name": "Alex Morgan"},
        "confirmed": True
    })
    assert response.status_code == 200
    assert response.json()["review_status"] == "human_reviewed"
