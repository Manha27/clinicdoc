"""ClinicDoc's stateless, human-review-first API.

Use synthetic/de-identified documents. Set CLINICDOC_ACCESS_TOKEN before exposing
the processing endpoints to other people; this is not a substitute for enterprise IAM.
"""
import hmac
import hashlib
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory

from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .config import settings
from .extraction import validation_warnings
from .models import DocumentType, ExtractedFields
from .pipeline import process_document

logger = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parent.parent
SUPPORTED = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".pdf", ".txt"}

app = FastAPI(
    title="ClinicDoc API",
    version="0.2.0",
    description="Human-reviewed OCR and structured extraction for synthetic healthcare documents.",
)


@app.middleware("http")
async def privacy_headers(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    return response


def require_staff(x_clinicdoc_token: str | None = Header(default=None)) -> None:
    """Simple opt-in shared access gate for demos, not per-user authentication."""
    if not settings.access_token:
        if os.getenv("RENDER") or os.getenv("RENDER_EXTERNAL_URL"):
            raise HTTPException(
                status_code=503,
                detail="Staff uploads are disabled on the public demo until CLINICDOC_ACCESS_TOKEN is configured.",
            )
        return
    if not hmac.compare_digest(x_clinicdoc_token or "", settings.access_token):
        raise HTTPException(status_code=401, detail="Invalid staff access token")


class ReviewRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    document_type: DocumentType
    extraction_method: str = Field(min_length=1, max_length=80)
    extracted_fields: ExtractedFields
    review_notes: str = Field(default="", max_length=1000)
    confirmed: bool = False


@app.get("/", include_in_schema=False)
def workspace():
    return FileResponse(ROOT / "clinicdoc" / "static" / "index.html", media_type="text/html")


@app.get("/health")
def health():
    return {"status": "ok", "service": "clinicdoc"}


@app.get("/documents/config")
def configuration():
    return {
        "max_upload_mb": settings.max_upload_mb,
        "llm_available": bool(settings.gemini_api_key),
        "access_required": bool(settings.access_token),
        "uploads_enabled": bool(settings.access_token) or not bool(os.getenv("RENDER") or os.getenv("RENDER_EXTERNAL_URL")),
        "accepted_types": sorted(SUPPORTED),
        "stateless": True,
    }


@app.get("/documents/examples")
def synthetic_examples():
    """Source-controlled fixtures; answers are always computed by the pipeline."""
    fixtures = json.loads((ROOT / "evaluation" / "gold_samples.json").read_text(encoding="utf-8"))
    return [
        {"id": sample["id"], "label": sample["id"].replace("_", " ").title(), "text": sample["text"]}
        for sample in fixtures
    ]


@app.post("/documents/demo/{example_id}")
def extract_demo_example(example_id: str):
    """Run a known, synthetic fixture through the real pipeline; no uploaded PHI."""
    fixtures = json.loads((ROOT / "evaluation" / "gold_samples.json").read_text(encoding="utf-8"))
    sample = next((s for s in fixtures if s["id"] == example_id), None)
    if sample is None:
        raise HTTPException(status_code=404, detail="Synthetic example not found")
    with TemporaryDirectory() as workdir:
        path = Path(workdir) / (sample["id"] + ".txt")
        path.write_text(sample["text"], encoding="utf-8")
        result = process_document(path, use_llm=False)
    payload = result.model_dump()
    payload["filename"] = sample["id"] + ".txt"
    return payload


@app.post("/documents/demo/{example_id}/review")
def review_demo_document(example_id: str, data: ReviewRequest):
    """Allow review/export of the fixed synthetic example without staff credentials."""
    fixtures = json.loads((ROOT / "evaluation" / "gold_samples.json").read_text(encoding="utf-8"))
    if not any(s["id"] == example_id for s in fixtures):
        raise HTTPException(status_code=404, detail="Synthetic example not found")
    if data.filename != example_id + ".txt":
        raise HTTPException(status_code=422, detail="Demo review must match its synthetic source")
    return {**review_document(data), "demo": True}


# SHA-256 fingerprints of the two published, fictional PDF test forms.
# Guests can only upload these exact byte sequences. All other documents use
# the authenticated staff endpoint and are blocked on public hosting by default.
PUBLIC_SAMPLE_PDFS = {
    "clinicdoc_sample_referral.pdf": (
        "59ae1bf16ad0075fe3ca29163ffed92462d86020dfff6fb5ca6a458132cf03d7",
        "referral",
    ),
    "clinicdoc_sample_insurance.pdf": (
        "d5138eecb8bdc0b4e5d1a7d60976d0d2966643fd3c7c66a4bf8db59aa7fe8907",
        "insurance",
    ),
}


@app.post("/documents/sample-upload")
async def extract_sample_upload(file: UploadFile = File(...)):
    """Unauthenticated ONLY for exact published fictional PDF fixtures."""
    name = Path(file.filename or "").name
    content = await file.read(1_000_000)
    await file.close()
    known = PUBLIC_SAMPLE_PDFS.get(name)
    if not known or hashlib.sha256(content).hexdigest() != known[0]:
        raise HTTPException(
            status_code=403,
            detail="Public uploads are limited to the two downloadable ClinicDoc test PDFs. Ask the owner for staff access to process a different document.",
        )
    with TemporaryDirectory() as folder:
        path = Path(folder) / name
        path.write_bytes(content)
        try:
            result = process_document(path, use_llm=False)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    payload = result.model_dump()
    payload["filename"] = name
    payload["public_sample"] = known[1]
    return payload


@app.post("/documents/sample-review")
def review_public_sample(data: ReviewRequest):
    """Export-only review of a named public fixture; no server-side storage."""
    if data.filename not in PUBLIC_SAMPLE_PDFS:
        raise HTTPException(status_code=403, detail="Only public test PDFs can use this endpoint")
    return {**review_document(data), "demo": True}


@app.post("/documents/extract", dependencies=[Depends(require_staff)])
async def extract_document(file: UploadFile = File(...), use_llm: bool = False):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in SUPPORTED:
        raise HTTPException(status_code=415, detail="Unsupported format. Use PNG, JPG, TIFF, PDF or TXT.")
    max_bytes = settings.max_upload_mb * 1024 * 1024
    content = await file.read(max_bytes + 1)
    if len(content) > max_bytes:
        await file.close()
        raise HTTPException(status_code=413, detail="File exceeds configured upload limit")
    if not content:
        await file.close()
        raise HTTPException(status_code=422, detail="The uploaded file is empty")

    temp_path = None
    try:
        with NamedTemporaryFile(delete=False, suffix=suffix) as temp:
            temp.write(content)
            temp_path = Path(temp.name)

        result = process_document(temp_path, use_llm=use_llm)
        payload = result.model_dump()
        payload["filename"] = Path(file.filename or "uploaded-document").name
        return payload
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        logger.warning("Extraction dependency unavailable")
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Document processing failed")
        raise HTTPException(status_code=500, detail="Document processing failed") from exc
    finally:
        if temp_path and temp_path.exists():
            temp_path.unlink()
        await file.close()


@app.post("/documents/review", dependencies=[Depends(require_staff)])
def review_document(data: ReviewRequest):
    """Validate human edits; return a portable record, never store it server-side."""
    if not data.confirmed:
        raise HTTPException(status_code=422, detail="Staff review confirmation is required")
    fields = data.extracted_fields
    return {
        "schema_version": "1.0",
        "filename": Path(data.filename).name,
        "document_type": data.document_type,
        "extraction_method": data.extraction_method,
        "review_status": "human_reviewed",
        "reviewed_at": datetime.now(timezone.utc).isoformat(),
        "extracted_fields": fields.model_dump(),
        "validation_warnings": validation_warnings(fields),
        "review_notes": data.review_notes.strip(),
        "storage": "browser_download_only",
    }
