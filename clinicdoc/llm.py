import json
from google import genai
from google.genai import types
from .config import settings
from .models import ExtractedFields


PROMPT = '''Extract only information explicitly present in the supplied OCR text.
Do not infer missing values. Return null for absent or uncertain fields.
Dates should be copied as written; do not normalize them.
This is a synthetic healthcare document used for software testing.

OCR TEXT:
'''


def extract_with_gemini(text: str) -> ExtractedFields:
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured")

    client = genai.Client(api_key=settings.gemini_api_key)
    schema = ExtractedFields.model_json_schema()
    response = client.models.generate_content(
        model=settings.gemini_model,
        contents=PROMPT + text[:12000],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=schema,
            temperature=0,
        ),
    )
    data = json.loads(response.text)
    return ExtractedFields.model_validate(data)
