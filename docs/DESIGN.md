# Design notes

## Why separate OCR, classification, extraction and validation?

Each stage has a distinct failure mode. OCR may misread characters; classification may select the wrong document type; extraction may miss or mislabel a field; schema validation checks shape and types but cannot prove that a value is clinically correct. Keeping stages separate makes errors easier to inspect and test.

## Baseline versus optional models

The default classifier and extractor are deliberately transparent rule-based baselines. The optional Hugging Face component uses a generic zero-shot model to compare document labels; it is not a fine-tuned healthcare model. Gemini extraction is optional and uses a Pydantic-derived JSON schema, followed by Pydantic validation.

## Evaluation protocol

The included JSON examples are synthetic. The benchmark calculates document-type accuracy, field-level exact-match accuracy, and local pipeline latency. It does not measure OCR quality because the fixture contains text, and it does not compare Gemini because API availability, model version, and cost configuration vary.

For a defensible study:
1. Collect permissioned, de-identified documents under an approved process.
2. Define field annotation rules and have a second reviewer adjudicate ambiguous labels.
3. Split at patient/source level before model development.
4. Freeze the test set and avoid tuning on it.
5. Report per-field precision, recall, F1, exact match, missing-field rate, and confidence/calibration where applicable.
6. Measure OCR separately (e.g. character/word error rate), and record model/API versions, latency, token usage and actual billed cost.
7. Keep a human-review step for uncertain or high-impact fields.
