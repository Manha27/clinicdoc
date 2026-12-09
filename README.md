# ClinicDoc — OCR and Structured Extraction for Healthcare Documents

ClinicDoc is an educational, human-in-the-loop document-processing prototype for **synthetic** healthcare referral and insurance forms. It turns a scanned image/PDF into OCR text, predicts a document category, extracts typed fields, and records confidence/validation information.

> **Safety and scope:** This repository is a prototype, not a medical device and not suitable for clinical decisions, claims adjudication, or unattended processing. Use synthetic or properly de-identified documents only. OCR and extraction outputs must be reviewed by an authorized person. Do not commit patient information, API keys, or real documents.

## What it does

1. Accepts PNG/JPEG/TIFF images and PDF files.
2. Extracts text with Tesseract OCR (local; no external API required).
3. Classifies documents using an explainable keyword baseline. An optional Hugging Face zero-shot classifier can be enabled for experimentation.
4. Extracts a small set of referral/insurance fields with deterministic patterns.
5. Optionally calls Gemini to produce schema-constrained structured output, validated by Pydantic.
6. Exposes a FastAPI endpoint and a command-line interface.
7. Evaluates the deterministic baseline against a tiny synthetic gold set. The benchmark reports field-level exact-match accuracy and latency; it does not claim clinical performance.

## Architecture

```text
Image/PDF
   |
   v
File validation + page rendering
   |
   v
Tesseract OCR -----> OCR text
                         |
             +-----------+-----------+
             |                       |
             v                       v
    Keyword classifier      Optional HF zero-shot classifier
             |
             v
    Regex/rule extraction ---------> Pydantic validation
             |
             +---- optional Gemini extraction ---> Pydantic validation
             |
             v
       JSON result + review flag
```

## Requirements

- Python 3.10+
- Tesseract OCR installed and available on `PATH`
- For PDF input, PyMuPDF is installed by `requirements.txt`
- Gemini extraction is optional and requires `GEMINI_API_KEY`

### Install

```bash
git clone <YOUR_REPOSITORY_URL>
cd clinicdoc
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
```

Install Tesseract:
- Windows: install the Tesseract OCR package and add its install directory to PATH.
- Ubuntu/Debian: `sudo apt-get update && sudo apt-get install -y tesseract-ocr`
- macOS: `brew install tesseract`

Verify:

```bash
tesseract --version
python -c "import pytesseract; print(pytesseract.get_tesseract_version())"
```

### Configure

```bash
cp .env.example .env
```

Set `GEMINI_API_KEY` only if you want the optional LLM extractor. Never commit `.env`.

## Run locally

Process a document:

```bash
python -m clinicdoc.cli process samples/synthetic_referral.txt --output output/referral.json
```

The CLI accepts image/PDF input. For a text fixture, OCR is bypassed and the text is sent directly through classification/extraction:

```bash
python -m clinicdoc.cli process samples/synthetic_referral.txt --output output/referral.json
```

Run the API:

```bash
uvicorn clinicdoc.api:app --reload
```

Open `http://127.0.0.1:8000/docs`, then use `POST /documents/extract` with a PNG/JPEG/TIFF/PDF file.

Optional Gemini extraction:

```bash
# .env: GEMINI_API_KEY=...
python -m clinicdoc.cli process path/to/document.png --use-llm
```

Optional Hugging Face zero-shot classification:

```bash
python -m clinicdoc.cli classify --text "Referral to cardiology for evaluation"
```

The first run downloads the configured model. This can require substantial RAM and network access. The default path uses the lightweight keyword classifier.

## Tests and benchmark

```bash
pytest -q
python -m clinicdoc.cli benchmark
```

The included benchmark data is synthetic and deliberately small. Treat its scores as a software smoke test, not as evidence of real-world accuracy. A meaningful evaluation requires a representative, permissioned, de-identified dataset, a fixed annotation guide, patient-level separation, and human adjudication.

## Project layout

```text
clinicdoc/
├── clinicdoc/
│   ├── api.py
│   ├── cli.py
│   ├── config.py
│   ├── classification.py
│   ├── extraction.py
│   ├── llm.py
│   ├── models.py
│   ├── ocr.py
│   └── pipeline.py
├── evaluation/
│   ├── benchmark.py
│   └── gold_samples.json
├── samples/
│   └── synthetic_referral.txt
├── tests/
├── .env.example
├── .gitignore
├── Dockerfile
└── requirements.txt
```

## Limitations and next steps

- The rule-based classifier and extractor are baselines; they will fail on unfamiliar layouts and OCR errors.
- The optional zero-shot model is a generic text classifier, not a healthcare-trained model.
- Gemini results can vary and must be validated; the API key should be managed as a secret.
- This version does not include a trained domain-specific transformer, layout-aware extraction, a production database, audit logging, access control, or regulatory validation.
- Next: curate an appropriately governed dataset, annotate fields, split by patient/source, compare OCR engines, fine-tune a document model, measure per-field precision/recall/F1, calibration, failure rates, latency, and cost, and add a review UI plus audit trail.

## Honest project description

After you have run the code and verified its behavior, you can describe this repository as:

"Built a prototype pipeline for OCR, document-type classification, and schema-validated extraction from synthetic healthcare referral/insurance documents; added a rule-based baseline, optional LLM extraction, a FastAPI interface, tests, and a reproducible benchmark harness."

Do not claim clinic deployment, real clinic staff usage, a trained healthcare transformer, or measured clinical performance unless you have separate evidence for those claims.
