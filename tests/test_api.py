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
