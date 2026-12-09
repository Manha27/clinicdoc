from pathlib import Path
from time import perf_counter
from .classification import classify_keywords
from .extraction import extract_rules, validation_warnings
from .models import DocumentResult
from .ocr import extract_text


def process_document(path: str | Path, use_llm: bool = False) -> DocumentResult:
    started = perf_counter()
    path = Path(path)
    text = extract_text(path)
    doc_type, classification_method = classify_keywords(text)

    if use_llm:
        from .llm import extract_with_gemini
        fields = extract_with_gemini(text)
        extraction_method = "gemini_schema_extraction"
    else:
        fields = extract_rules(text)
        extraction_method = "regex_baseline"

    elapsed_ms = (perf_counter() - started) * 1000
    return DocumentResult(
        filename=path.name,
        document_type=doc_type,
        classification_method=classification_method,
        extraction_method=extraction_method,
        extracted_fields=fields,
        ocr_text=text,
        needs_human_review=True,
        validation_warnings=validation_warnings(fields),
        processing_ms=round(elapsed_ms, 2),
    )
