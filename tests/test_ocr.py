
from PIL import Image
import pytest

from clinicdoc.ocr import preprocess_image


def test_original_preprocessing_preserves_rgb(monkeypatch):
    monkeypatch.setenv("OCR_PREPROCESSING", "original")
    image = Image.new("RGB", (100, 100), "white")

    result = preprocess_image(image)

    assert result.mode == "RGB"
    assert result.size == image.size


def test_grayscale_preprocessing_converts_to_grayscale(monkeypatch):
    monkeypatch.setenv("OCR_PREPROCESSING", "grayscale")
    image = Image.new("RGB", (100, 100), "white")

    result = preprocess_image(image)

    assert result.mode == "L"
    assert result.size == image.size


def test_grayscale_preserves_image_dimensions(monkeypatch):
    monkeypatch.setenv("OCR_PREPROCESSING", "grayscale")
    image = Image.new("RGB", (250, 150), "white")

    result = preprocess_image(image)

    assert result.size == (250, 150)


def test_unsupported_preprocessing_raises_error(monkeypatch):
    monkeypatch.setenv("OCR_PREPROCESSING", "invalid")
    image = Image.new("RGB", (100, 100), "white")

    with pytest.raises(ValueError, match="Unsupported OCR preprocessing"):
        preprocess_image(image)
