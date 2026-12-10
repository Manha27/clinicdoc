
import logging
from pathlib import Path
from tempfile import NamedTemporaryFile

from fastapi import FastAPI, File, HTTPException, UploadFile

from .config import settings
from .pipeline import process_document


logger = logging.getLogger(__name__)

app = FastAPI(
    title="ClinicDoc API",
    version="0.1.0",
    description="Prototype OCR and structured extraction for synthetic healthcare documents.",
)


@app.get("/health")
def health():
    return {"status": "ok", "service": "clinicdoc"}


@app.post("/documents/extract")
async def extract_document(file: UploadFile = File(...), use_llm: bool = False):
    allowed = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".pdf", ".txt"}
    suffix = Path(file.filename or "").suffix.lower()

    if suffix not in allowed:
        raise HTTPException(status_code=415, detail="Unsupported file type")

    max_size = settings.max_upload_mb * 1024 * 1024
    content = await file.read(max_size + 1)

    if len(content) > max_size:
        await file.close()
        raise HTTPException(status_code=413, detail="File exceeds upload limit")

    temp_path = None

    try:
        with NamedTemporaryFile(delete=False, suffix=suffix) as temp:
            temp.write(content)
            temp_path = Path(temp.name)

        result = process_document(temp_path, use_llm=use_llm)

        payload = result.model_dump()
        payload["filename"] = file.filename or "uploaded-document"

        return payload

    except ValueError as exc:
        # Unreadable or unsupported content: the client sent something we cannot process.
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        # Missing server-side setup, e.g. GEMINI_API_KEY not configured.
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        # Anything else is our bug, not the client's: do not echo internals back.
        logger.exception("Document processing failed for %s", file.filename)
        raise HTTPException(status_code=500, detail="Document processing failed") from exc

    finally:
        if temp_path and temp_path.exists():
            temp_path.unlink()

        await file.close()
