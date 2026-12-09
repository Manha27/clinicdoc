
import os
from PIL import Image
import fitz
import pytesseract
from pathlib import Path

pytesseract.pytesseract.tesseract_cmd = os.getenv(
    "TESSERACT_CMD",
    "tesseract"
)
SUPPORTED_IMAGES = {".png", ".jpg", ".jpeg", ".tif", ".tiff"}


def extract_text(path: str | Path) -> str:
    path = Path(path)
    suffix = path.suffix.lower()

    if suffix == ".txt":
        return path.read_text(encoding="utf-8")

    if suffix == ".pdf":
        pages_text: list[str] = []
        with fitz.open(path) as pdf:
            for page in pdf:
                pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
                image = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                pages_text.append(pytesseract.image_to_string(image))
        return "\n\n".join(pages_text).strip()

    if suffix in SUPPORTED_IMAGES:
        with Image.open(path) as image:
            return pytesseract.image_to_string(image).strip()

    raise ValueError(f"Unsupported file type: {suffix or 'no extension'}")
