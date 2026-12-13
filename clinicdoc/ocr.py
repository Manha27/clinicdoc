
import os
from PIL import Image, ImageOps
import pymupdf as fitz
import pytesseract
from pathlib import Path
from .config import settings

pytesseract.pytesseract.tesseract_cmd = os.getenv(
    "TESSERACT_CMD",
    "tesseract"
)


SUPPORTED_IMAGES = {".png", ".jpg", ".jpeg", ".tif", ".tiff"}


def preprocess_image(image: Image.Image) -> Image.Image:
    preprocessing = os.getenv(
        "OCR_PREPROCESSING",
        "original"
    ).lower()

    if preprocessing == "original":
        return image

    if preprocessing == "grayscale":
        return ImageOps.grayscale(image)

    raise ValueError(
        f"Unsupported OCR preprocessing method: {preprocessing}"
    )

def extract_text(path: str | Path) -> str:
    path = Path(path)
    suffix = path.suffix.lower()

    if suffix == ".txt":
        return path.read_text(encoding="utf-8")

    if suffix == ".pdf":
        pages_text: list[str] = []

        with fitz.open(path) as pdf:
            if pdf.page_count > settings.max_pdf_pages:
                raise ValueError(f"PDF has too many pages (limit: {settings.max_pdf_pages})")
            if pdf.page_count == 0:
                raise ValueError("PDF contains no pages")
            for page in pdf:
                # Prefer the native text layer for digitally generated PDFs.
                # Scanned pages still use Tesseract OCR.
                native = page.get_text("text").strip()
                if len(native) >= 35 and len(native.split()) >= 5:
                    pages_text.append(native)
                    continue
                pix = page.get_pixmap(
                    matrix=fitz.Matrix(2, 2),
                    alpha=False
                )

                image = Image.frombytes(
                    "RGB",
                    [pix.width, pix.height],
                    pix.samples
                )

                image = preprocess_image(image)
                pages_text.append(
                    pytesseract.image_to_string(image)
                )

        return "\n\n".join(pages_text).strip()

    if suffix in SUPPORTED_IMAGES:
        with Image.open(path) as image:
            processed = preprocess_image(image)
            return pytesseract.image_to_string(processed).strip()

    raise ValueError(
        f"Unsupported file type: {suffix or 'no extension'}"
    )
