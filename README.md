# ClinicDoc

**Healthcare document OCR, structured extraction, and human review**

[Live document-review workspace](https://clinicdoc-mq7h.onrender.com) · [API documentation](https://clinicdoc-mq7h.onrender.com/docs) · [OCR evaluation results](evaluation/results/ocr_end_to_end_summary.json)

ClinicDoc converts uploaded referral and insurance forms into editable structured records. It combines Tesseract OCR, keyword-based document classification, deterministic field extraction, Pydantic validation, and a human review step before JSON export. An optional, authenticated Gemini extraction path is available through the API and CLI.

This is a **software demonstration using synthetic or de-identified documents**, not a medical device, clinical decision system, or production patient-records platform. The public site accepts uploaded files without authentication; **do not upload identifiable patient information**.

## Try the live demo

**https://clinicdoc-mq7h.onrender.com**

1. Upload a PNG, JPEG, TIFF, PDF or TXT document (maximum 15 MB by default; PDFs are limited to 12 pages by default).
2. Select **Extract document**. The default public workflow runs local OCR and rule-based extraction, without sending content to an external LLM.
3. Inspect **Review fields** and **Extracted text**, correct any errors, and supply optional review notes.
4. Confirm that the values have been reviewed, then export the structured JSON file.

There are **no sample buttons, Pipeline or Benchmarks tabs, access-key input, or model-selection controls** in the current web interface. Research results are available in the repository instead.

The extraction schema covers patient name, date of birth, member/policy ID, referring provider, referral specialty, referral date and diagnosis/referral reason. Alternate field labels are recognized where possible; other clearly labeled values can appear under editable `additional_fields`. Missing or unclear information is left for review rather than invented.

**Important:** This is not a universal referral-form reader. Scanned or handwritten documents, tables, multi-column layouts and unfamiliar labels may produce missing or incorrect values. All outputs require human verification.

## How it works

```text
Uploaded document (PDF / image / TXT)
              |
     File and size checks
              |
   PDF text layer or Tesseract OCR
              |
     Keyword classification
              |
 Rule-based field extraction
              |
    Pydantic schema validation
              |
 Editable staff review + source text
              |
    Reviewed JSON download
```

- **PDF processing:** PyMuPDF extracts native text from digital PDFs. Pages without adequate text are rendered and passed through Tesseract.
- **Image processing:** Tesseract reads supported image formats. Original and grayscale preprocessing can be compared experimentally.
- **Extraction:** The baseline uses explicit label patterns and does not infer undocumented fields. Optional Gemini JSON-schema extraction is available separately.
- **Review/export:** Staff edit the extracted fields, compare with OCR text and explicitly confirm review. Exports contain the edited fields, review notes, warnings and a timestamp.
- **Storage:** Files are written to temporary storage for processing and removed after the request. ClinicDoc does not provide permanent document storage, user accounts or a review database.

### Core stack

| Area | Technology |
| --- | --- |
| Backend / UI | Python 3.11, FastAPI, HTML, CSS, JavaScript |
| OCR | Tesseract, pytesseract, Pillow |
| PDF text and rendering | PyMuPDF |
| Extraction and validation | Python regular expressions, Pydantic |
| Optional model extraction | Google Gemini API |
| Optional zero-shot classifier | Hugging Face Transformers |
| Testing and deployment | Pytest, GitHub Actions, Docker, Render |

OpenCV and NumPy are needed for certain **offline preprocessing experiments**, not for the default hosted API.

## Local development

Install Python 3.11, Git and Tesseract OCR. Ensure `tesseract --version` works from the command line.

```bash
git clone https://github.com/Manha27/clinicdoc.git
cd clinicdoc
python -m venv .venv
```

Activate the environment: `.venv\\Scripts\\Activate.ps1` in PowerShell or `source .venv/bin/activate` on macOS/Linux. Then:

```bash
pip install -r requirements.txt
python -m uvicorn clinicdoc.api:app --reload --port 8000
```

Open `http://127.0.0.1:8000/` for the workbench or `http://127.0.0.1:8000/docs` for the API. Unlike the older standalone Streamlit screenshot, the maintained web application runs through FastAPI on port 8000.

For an optional local configuration, copy `.env.example` to `.env`. The default web flow does not require API keys. To enable optional Gemini processing through the API/CLI, configure `GEMINI_API_KEY`; a model-assisted **public API** request additionally requires `CLINICDOC_ACCESS_TOKEN` sent via `X-Clinicdoc-Token`. The HTML interface does not expose that control. The optional zero-shot classifier requires additional packages:

```bash
pip install "transformers>=4.40" "torch>=2.2"
```

### CLI

```bash
python -m clinicdoc.cli process samples/synthetic_referral.txt --output output/referral.json
python -m clinicdoc.cli process path/to/referral.pdf --output output/referral.json
python -m clinicdoc.cli classify --text "Referral to cardiology for evaluation"
python -m clinicdoc.cli benchmark
```

For authenticated/locally configured Gemini processing, add `--use-llm` to the `process` command. Do not commit secrets or documents containing patient identifiers.

## API

| Endpoint | Behavior |
| --- | --- |
| `GET /` | Single-page document review workspace |
| `GET /health` | Service health |
| `GET /documents/config` | Public upload settings and supported file extensions |
| `POST /documents/extract` | Public, bounded OCR and baseline extraction; optional authenticated LLM mode |
| `POST /documents/review` | Validate staff-edited fields and return reviewed JSON; no persistence |

The API rejects unsupported extensions, empty files and uploads exceeding the configured size. Scanned PDFs have a page-count limit. Unexpected processing failures are returned without internal exception details.

## Evaluation

The repository includes a tiny synthetic functional benchmark and separate OCR experiments. The recorded **end-to-end OCR experiment** on the synthetic ClinOCR-Bench dataset compared original versus grayscale preprocessing:

| Metric | Original | Grayscale |
| --- | ---: | ---: |
| Documents evaluated per method | 384 | 384 |
| Measured repetitions per method | 768 | 768 |
| Mean character error rate (CER) | 0.4543 | 0.4499 |
| Mean word error rate (WER) | 0.5705 | 0.5678 |
| Mean extraction latency | 752.66 ms | 698.15 ms |

Grayscale lowered mean latency by about **7.2%** in this recorded setup, with a modest reduction in aggregate error rates. **These error rates are substantial and do not establish accuracy on real clinic documents.** Dataset composition and preprocessing make the results unsuitable for general clinical claims. See [the raw summary](evaluation/results/ocr_end_to_end_summary.json), [experimental code](evaluation/ocr_end_to_end_experiment.py), and [design notes](docs/DESIGN.md).

To reproduce OCR experiments you need the separate ClinOCR-Bench data under `data/ClinOCR-Bench/`, which is **not included** in this repository. Certain experimental scripts additionally require `numpy` and `opencv-python`; install those only for offline evaluation. The checked-in `evaluation/results/` directory retains the recorded outputs.

Run the automated software tests:

```bash
python -m pytest -q
```

GitHub Actions runs these tests on push and pull request.

## Repository layout

```text
clinicdoc/
├── clinicdoc/
│   ├── api.py, cli.py, config.py
│   ├── ocr.py, classification.py, extraction.py, llm.py
│   ├── models.py, pipeline.py
│   └── static/index.html
├── evaluation/
│   ├── benchmark.py, gold_samples.json
│   ├── ocr_*_experiment.py, ocr_benchmark.py
│   └── results/                 # recorded benchmark outputs
├── tests/
├── docs/DESIGN.md
├── samples/synthetic_referral.txt
├── Dockerfile
├── render.yaml
├── requirements.txt
└── .github/workflows/ci.yml
```

## Scope and limitations

The Render deployment is publicly accessible and deliberately **does not authenticate baseline uploads or review requests**. It is a portfolio demonstration, not a secure clinical operations service. There is no user-specific audit trail, retention policy, malware scanning, per-user rate limiting, or compliance certification. Arbitrary public uploads can consume infrastructure resources; deployed capacity and operational costs should be monitored.

Only upload synthetic or properly de-identified documents. Any operational clinical use would require strong authentication and authorization, secure patient-data handling, document retention controls, audit logging, security testing, and extensive real-world extraction validation.
