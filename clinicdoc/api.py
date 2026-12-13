"""Stateless OCR, extraction and human-reviewed JSON export API.

Public baseline uploads are intentionally unauthenticated. Do not send patient PHI.
Optional paid-model calls require a configured shared access token.
"""
import logging
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

from fastapi import FastAPI, File, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool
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
        "accepted_types": sorted(SUPPORTED),
        "stateless": True,
    }


@app.post("/documents/extract")
async def extract_document(
    file: UploadFile = File(...),
    use_llm: bool = False,
    x_clinicdoc_token: str | None = Header(default=None),
):
    # Public uploads always use the local baseline to avoid unbounded
    # third-party model spending. Model-assisted extraction remains staff-only.
    if use_llm:
        import hmac
        if not settings.access_token or not hmac.compare_digest(
            x_clinicdoc_token or "", settings.access_token
        ):
            raise HTTPException(403, "Model-assisted extraction requires staff authorization")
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

        result = await run_in_threadpool(process_document, temp_path, use_llm=use_llm)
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


@app.post("/documents/review")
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
