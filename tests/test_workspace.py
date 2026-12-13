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
    assert response.json()["max_upload_mb"] > 0
    assert "test-secret" not in response.text


def test_public_document_upload_without_token(monkeypatch):
    monkeypatch.setattr(settings, "access_token", "private-llm-key")
    response = client.post(
        "/documents/extract",
        files={"file": ("custom-referral.txt", b"Client Name: Alex Morgan\nDepartment: Neurology", "text/plain")},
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
