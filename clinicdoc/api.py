
from pathlib import Path
from tempfile import NamedTemporaryFile

from fastapi import FastAPI, File, HTTPException, UploadFile

from .config import settings
from .pipeline import process_document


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

    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    finally:
        if temp_path and temp_path.exists():
            temp_path.unlink()

        await file.close()
