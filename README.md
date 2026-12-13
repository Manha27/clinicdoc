# ClinicDoc — Healthcare Document OCR & Structured Information Extraction

ClinicDoc is an educational, human-in-the-loop document-processing prototype that converts scanned healthcare referral and insurance documents into structured, machine-readable data.



The pipeline combines **OCR, document classification, rule-based extraction, optional LLM-assisted extraction, and schema validation** to demonstrate how unstructured healthcare documents can be processed through a modular AI-assisted workflow.



The project also includes OCR preprocessing experiments and a reproducible evaluation framework to examine recognition quality and processing performance.

> **Safety and scope**
>
> ClinicDoc is an experimental prototype, not a medical device or production healthcare system. It is not intended for clinical decision-making, claims adjudication, or unattended document processing. Use synthetic or properly de-identified documents only. All extracted information must be reviewed by an authorized human. Never commit patient information, real medical documents, API keys, or other sensitive data.

## Staff-facing document workbench

ClinicDoc provides one focused review page. Run `python -m uvicorn clinicdoc.api:app --reload --port 8000` and open **http://127.0.0.1:8000/**.

The workflow is **choose document → extract → inspect → correct → export**:

- **Public examples:** Click **Referral form** or **Insurance form** to run a source-controlled fictional record through the actual rule-based extraction pipeline without an access key.
- **Document upload:** Staff can upload PNG, JPEG, TIFF, PDF or TXT when the service permits it. The public Render service requires staff authorization for arbitrary uploads.
- **Human review:** Compare extracted values with source text, correct recognized and clinic-specific fields, add review notes, explicitly confirm verification, then download a versioned structured JSON record.

OCR benchmarks and the technical pipeline are documented in this repository under `evaluation/` and `docs/`, rather than appearing as dashboard tabs. The primary interface deliberately avoids developer-facing metadata such as regex strategy and processing latency.

The review workflow is **stateless**: uploaded source bytes are kept in a temporary file during processing and deleted afterwards; the reviewed JSON is downloaded locally instead of stored in a server-side patient database. There is **no patient account system, individual reviewer identity, persistent audit log, or enterprise security certification**. Use synthetic or properly de-identified data only.

### Public demo

**https://clinicdoc-mq7h.onrender.com**

Open the page and click one of the example buttons. The publicly accessible example workflow requires no credentials. Production-style arbitrary document processing remains limited until an authorized staff key is configured on the server.

### Optional access control for a publicly reachable demo

Set a sufficiently long random `CLINICDOC_ACCESS_TOKEN` environment variable and give authorized reviewers the token separately. The web interface sends it as an `X-Clinicdoc-Token` request header for extraction and review; it is not stored in browser storage. It is a **single shared demo token**, not staff SSO or secure multi-user identity management. Access to the landing page, example fixtures, and public configuration metadata remains open. Never paste the token in a repository or public README.

For local inspection, leave `CLINICDOC_ACCESS_TOKEN` unset. Optional Gemini processing requires a server-side `GEMINI_API_KEY`; Gemini is an optional API capability for configured staff processing; the public UI uses the deterministic extraction path. The backend validates file extension, rejects empty and oversized uploads, limits the number of PDF pages via `MAX_PDF_PAGES`, and suppresses internal error details in HTTP 500 responses. Additional sandboxing, PDF image/pixel limits, malware scanning, per-user access control, request throttling, and security review would still be required before a real-world deployment.

### API additions

| Route | Purpose |
| --- | --- |
| `GET /` | Staff workbench |
| `GET /documents/config` | Non-secret feature and upload-limit metadata |
| `GET /documents/examples` | Source-controlled synthetic fixtures |
| `POST /documents/extract` | OCR, classification, extraction and validation |
| `POST /documents/review` | Validate human corrections and produce a review record |
| `GET /health` | Health check |

The existing API and CLI remain available. Run `pytest -q` before deployment.

## Hosted workbench and the older Streamlit screen

The maintained staff interface is served by FastAPI at `/`, not by Streamlit. If your browser shows a Streamlit page at `localhost:8501`, that is a separate local app; updating this repository will not modify that page. Start the maintained interface with:

```bash
python -m uvicorn clinicdoc.api:app --reload --port 8000
```

Open `http://127.0.0.1:8000/`. The Dockerfile installs Tesseract, and `render.yaml` documents a Render Docker service. The service may be deployed from GitHub on Render with a health check at `/health`.

For a publicly shared recruiter demo, the `/documents/demo/{example_id}` endpoint runs **real baseline extraction on checked-in synthetic fixtures** without document uploads. The public demo also supports human review and JSON export of those fixtures. Do not use the open demo endpoint to submit actual patient data.

**Uploaded files** require the privately configured `CLINICDOC_ACCESS_TOKEN` on public Render hosting. Until configured, uploads are intentionally disabled there. Set it in Render's environment-variable settings yourself, without sending it in chat. The shared token is for demonstration, not an identity-and-access-management solution. No authenticated patient document repository or clinical data storage is provided.

### Different clinic forms

The deterministic baseline recognizes alternate labels such as `Client Name`, `Referrer`, `Department`, `Requested Service`, `Chief Complaint` and `Date Referred`. Unknown `Label: Value` rows are retained as editable `additional_fields`, up to a bounded count. Digital PDFs use their embedded text; scanned pages go through Tesseract OCR. This makes the workflow more flexible, but **cannot guarantee extraction from every clinic's form**. Complex tables, multi-column scans, handwriting and domain-specific details may need model-assisted extraction plus review. Gemini is available only when a valid server-side `GEMINI_API_KEY` is configured.

## Key Features

- **Document ingestion:** Supports PNG, JPEG, TIFF, and PDF inputs.
- **OCR extraction:** Uses locally executed Tesseract OCR to convert scanned documents into text.
- **Image preprocessing:** Includes configurable preprocessing strategies, including grayscale conversion, to investigate OCR quality and execution time.
- **Document classification:** Provides an explainable keyword-based baseline, with optional Hugging Face zero-shot classification.
- **Structured field extraction:** Extracts selected referral and insurance fields using deterministic patterns and rules.
- **LLM-assisted extraction:** Supports optional Gemini-based structured extraction.
- **Schema validation:** Uses Pydantic models to validate extracted fields and maintain structured outputs.
- **Human-in-the-loop workflow:** Records validation information and review requirements rather than treating extracted values as automatically reliable.
- **API and CLI:** Exposes document-processing functionality through FastAPI and a command-line interface.
- **Evaluation:** Includes synthetic functional tests, OCR quality experiments, and end-to-end performance measurements.

## System Architecture
```
              Scanned Document
                (Image / PDF)
                      |
                      v
             File Validation
                      |
                      v
              PDF Rendering
             (when required)
                      |
                      v
               OCR Pipeline
             (Tesseract OCR)
                      |
                      v
                 OCR Text
                      |
          +-----------+-----------+
          |                       |
          v                       v
   Keyword Classifier       Optional Hugging
                            Face Zero-Shot
          |
          v
   Rule-Based Extraction
          |
          +------ Optional Gemini Extraction
          |
          v
     Pydantic Validation
          |
          v
   Structured JSON Output
          |
          v
   Validation / Review Flag
```

## Technology Stack

| Component        | Technologies                                   |
| ---------------- | ---------------------------------------------- |
| Language         | Python                                         |
| OCR              | Tesseract, pytesseract                         |
| Image processing | OpenCV, Pillow                                 |
| PDF processing   | PyMuPDF                                        |
| Classification   | Rule-based keywords, Hugging Face Transformers |
| LLM extraction   | Google Gemini API                              |
| Data validation  | Pydantic                                       |
| Backend API      | FastAPI                                        |
| Testing          | Pytest                                         |
| Evaluation       | Custom OCR and extraction benchmarks           |

## OCR Evaluation and Experiments

ClinicDoc includes experiments to examine the effect of image preprocessing on OCR quality and execution time.



The evaluation work distinguishes between two types of measurements:

1. **OCR preprocessing experiments:** Compare recognition performance across preprocessing strategies and document categories.
2. **End-to-end OCR benchmark:** Measures the execution time of `clinicdoc.ocr.extract_text()`, including image loading, preprocessing, Tesseract execution, and output handling.

The latest end-to-end benchmark used the synthetic ClinOCR-Bench dataset:

| Metric              | Original   | Grayscale  |
| ------------------- | ---------- | ---------- |
| Documents evaluated | 384        | 384        |
| Measurements        | 768        | 768        |
| Mean CER            | 0.4543     | 0.4499     |
| Mean WER            | 0.5705     | 0.5678     |
| Mean latency        | 752.66 ms  | 698.15 ms  |
| Median latency      | 697.69 ms  | 655.41 ms  |
| P95 latency         | 1387.17 ms | 1303.42 ms |

**Experimental observations:**

- Grayscale preprocessing produced a modest improvement in aggregate character and word error rates.
- Mean execution time decreased by approximately 7.2% compared with the original preprocessing method.
- Median and P95 latency also decreased in this benchmark.
- The results represent aggregate measurements; they do not imply that grayscale improves every individual document.

**Benchmark configuration:**

- 384 synthetic documents per method.
- 64 documents in each of six categories.
- One warm-up run per method.
- Two measured repetitions per document per method.
- 1,536 successful measurements across both methods.
- No missing ground-truth pairs or failed evaluations.

These results are experimental measurements on a synthetic benchmark, not evidence of clinical-grade OCR accuracy.

## Installation

### Requirements

- Python 3.10+
- Tesseract OCR installed and accessible through `PATH`
- Git
- Gemini API key only if optional LLM extraction is required

### Clone the repository
```
git clone https://github.com/Manha27/clinicdoc.git
cd clinicdoc
```

### Create and activate a virtual environment

**Windows PowerShell:**
```
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```
python -m venv .venv
source .venv/bin/activate
```

### Install dependencies
```
pip install -r requirements.txt
```

### Optional zero-shot classifier

The default install is deliberately lightweight. To use the optional Hugging Face zero-shot classifier from the CLI, install its additional dependencies with `pip install "transformers>=4.40" "torch>=2.2"`. The web workbench uses the keyword-based classifier; the optional Gemini mode needs a configured API key.

### Install Tesseract OCR

**Windows:** Install Tesseract OCR and add its installation directory to the system PATH.



**Ubuntu / Debian:**
```
sudo apt-get update
sudo apt-get install -y tesseract-ocr
```

**macOS:**
```
brew install tesseract
```

Verify the installation:
```
tesseract --version
python -c "import pytesseract; print(pytesseract.get_tesseract_version())"
```

## Configuration

Create a local environment file:
```
cp .env.example .env
```

Add your Gemini API key only if you intend to use LLM-assisted extraction:
```
GEMINI_API_KEY=your_api_key_here
```

Keep `.env` private and never commit API credentials.

## Usage

### 1. Process a document using the CLI
```
python -m clinicdoc.cli process path/to/document.png --output output/result.json
```

Supported image and PDF formats include PNG, JPEG, TIFF, and PDF.



For a synthetic text fixture, OCR is bypassed and the text is passed directly to the classification and extraction pipeline:
```
python -m clinicdoc.cli process samples/synthetic_referral.txt --output output/referral.json
```

### 2. Run the FastAPI application
```
uvicorn clinicdoc.api:app --reload
```

Open the interactive API documentation:
```
http://127.0.0.1:8000/docs
```

Use `POST /documents/extract` to submit a supported document for processing.

### 3. Enable optional Gemini extraction

Configure `GEMINI_API_KEY` in `.env`, then run:
```
python -m clinicdoc.cli process path/to/document.png --use-llm
```

### 4. Experiment with zero-shot classification
```
python -m clinicdoc.cli classify --text "Referral to cardiology for evaluation"
```

The optional Hugging Face model may download model files on its first run and require additional RAM and network access. The default classification path uses the lightweight keyword-based baseline.

## Testing and Evaluation

Run the test suite:
```
pytest -q
```

Run the built-in extraction benchmark:
```
python -m clinicdoc.cli benchmark
```

The built-in functional benchmark uses a small synthetic gold dataset to evaluate document classification, field extraction, and processing latency.



The separate OCR experiments evaluate preprocessing strategies and end-to-end OCR execution performance.



These evaluations serve as reproducible software experiments, not as evidence of real-world clinical accuracy.



A more comprehensive evaluation would require:

- A representative, permissioned, de-identified dataset.
- A documented and consistent annotation guideline.
- Patient-level or source-level data separation.
- Human-adjudicated ground truth.
- Per-field precision, recall, and F1.
- OCR character error rate (CER) and word error rate (WER).
- Latency, failure-rate, and cost measurements.

## Project Structure

```text
clinicdoc/
├── clinicdoc/
│   ├── __init__.py
│   ├── api.py
│   ├── classification.py
│   ├── cli.py
│   ├── config.py
│   ├── extraction.py
│   ├── llm.py
│   ├── models.py
│   ├── ocr.py
│   └── pipeline.py
│
├── docs/
│   └── DESIGN.md
│
├── evaluation/
│   ├── __init__.py
│   ├── benchmark.py
│   ├── gold_samples.json
│   ├── ocr_benchmark.py
│   ├── ocr_end_to_end_experiment.py
│   ├── ocr_preprocessing_experiment.py
│   └── results/
│       ├── ocr_end_to_end_results.csv
│       ├── ocr_end_to_end_summary.json
│       ├── ocr_preprocessing_results.csv
│       ├── ocr_preprocessing_summary.json
│       ├── ocr_results.csv
│       └── ocr_summary.json
│
├── samples/
│   └── synthetic_referral.txt
│
├── tests/
│   ├── test_api.py
│   ├── test_classification.py
│   ├── test_extraction.py
│   └── test_ocr.py
│
├── .env.example
├── .gitignore
├── Dockerfile
├── README.md
└── requirements.txt
```

## Limitations and Future Work

ClinicDoc is intentionally a prototype. Current limitations include:

- Rule-based classification and extraction may fail on unfamiliar layouts, inconsistent formatting, or OCR errors.
- The optional zero-shot model is generic and is not specifically trained for healthcare documents.
- LLM-generated fields may be incorrect or inconsistent despite schema validation.
- Pydantic validation checks data structure and types; it does not establish clinical correctness.
- The synthetic evaluation dataset does not represent the diversity of real healthcare documents.
- The prototype has only an optional shared demo token, not production-grade user identity, audit logging, database persistence, or regulatory validation.

Potential future improvements include:

- Layout-aware document understanding and transformer-based extraction.
- More robust OCR engines and adaptive preprocessing.
- Larger, properly governed evaluation datasets.
- Per-field precision, recall, F1, and confidence calibration.
- Persistent, authenticated review queues with per-user audit trails.
- Secure document storage and controlled API access.
- More extensive latency, reliability, and cost evaluation.

## Project Description

ClinicDoc demonstrates an end-to-end approach to healthcare document processing by combining OCR, document classification, structured information extraction, schema validation, and human review.



It also explores OCR preprocessing and performance evaluation using synthetic document datasets.



**The project is intended for educational and engineering experimentation, not clinical deployment.**