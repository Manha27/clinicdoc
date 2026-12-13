from fastapi.testclient import TestClient
from clinicdoc.api import app


client = TestClient(app)


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_extract_text_fixture(tmp_path):
    path = tmp_path / "fixture.txt"
    path.write_text("REFERRAL\nPatient Name: Alex Morgan\nSpecialty: Cardiology", encoding="utf-8")
    with path.open("rb") as handle:
        response = client.post(
            "/documents/extract",
            files={"file": ("fixture.txt", handle, "text/plain")},
        )
    assert response.status_code == 200
    assert response.json()["extracted_fields"]["patient_name"] == "Alex Morgan"


def test_unsupported_file_type_is_rejected():
    response = client.post(
        "/documents/extract",
        files={"file": ("notes.docx", b"not supported", "application/octet-stream")},
    )
    assert response.status_code == 415


def test_unexpected_error_returns_500_without_internals(tmp_path, monkeypatch):
    def broken(*args, **kwargs):
        raise KeyError("internal detail")

    monkeypatch.setattr("clinicdoc.api.process_document", broken)
    response = client.post(
        "/documents/extract",
        files={"file": ("fixture.txt", b"Patient Name: A", "text/plain")},
    )
    assert response.status_code == 500
    assert "internal detail" not in response.text


def test_missing_llm_key_returns_503(monkeypatch):
    def no_key(*args, **kwargs):
        raise RuntimeError("GEMINI_API_KEY is not configured")

    monkeypatch.setattr("clinicdoc.api.process_document", no_key)
    from clinicdoc.config import settings
    monkeypatch.setattr(settings, "access_token", "test-access-token")
    response = client.post(
        "/documents/extract",
        files={"file": ("fixture.txt", b"Patient Name: A", "text/plain")},
        params={"use_llm": "true"},
        headers={"X-Clinicdoc-Token": "test-access-token"},
    )
    assert response.status_code == 503
