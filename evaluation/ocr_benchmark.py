
import csv
import json
import time
from pathlib import Path

import pytesseract
from PIL import Image

# Import ClinicDoc's OCR module so its Tesseract configuration is applied.
from clinicdoc import ocr as clinicdoc_ocr


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATASET_ROOT = PROJECT_ROOT / "data" / "ClinOCR-Bench"

SCANS_DIR = DATASET_ROOT / "scans"
GROUND_TRUTH_DIR = DATASET_ROOT / "ground_truth"

CATEGORIES = [
    "normal",
    "handwriting",
    "poor",
    "rotated",
    "tables",
    "mixed",
]

OUTPUT_DIR = PROJECT_ROOT / "evaluation" / "results"


def normalize_text(text):
    """Normalize case and whitespace before comparison."""
    return " ".join(text.lower().split())


def edit_distance(reference, prediction):
    """Calculate Levenshtein edit distance."""
    previous_row = list(range(len(prediction) + 1))

    for i, ref_char in enumerate(reference, start=1):
        current_row = [i]

        for j, pred_char in enumerate(prediction, start=1):
            insert_cost = current_row[j - 1] + 1
            delete_cost = previous_row[j] + 1
            substitute_cost = (
                previous_row[j - 1]
                + (ref_char != pred_char)
            )

            current_row.append(
                min(insert_cost, delete_cost, substitute_cost)
            )

        previous_row = current_row

    return previous_row[-1]


def calculate_error_rates(reference, prediction):
    """Calculate CER and WER for one document."""
    ref_text = normalize_text(reference)
    pred_text = normalize_text(prediction)

    char_errors = edit_distance(ref_text, pred_text)
    word_errors = edit_distance(
        ref_text.split(),
        pred_text.split()
    )

    cer = char_errors / max(1, len(ref_text))
    wer = word_errors / max(1, len(ref_text.split()))

    return {
        "char_errors": char_errors,
        "reference_chars": len(ref_text),
        "word_errors": word_errors,
        "reference_words": len(ref_text.split()),
        "cer": cer,
        "wer": wer,
    }


def run_ocr(image_path):
    """Run Tesseract on one document image."""
    with Image.open(image_path) as image:
        start_time = time.perf_counter()

        extracted_text = pytesseract.image_to_string(
            image,
            lang="eng",
            config="--psm 6"
        )

        elapsed_ms = (time.perf_counter() - start_time) * 1000

    return extracted_text, elapsed_ms


def main():
    if not SCANS_DIR.exists() or not GROUND_TRUTH_DIR.exists():
        raise FileNotFoundError(
            f"Dataset folders not found: {DATASET_ROOT}"
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    results = []
    missing_pairs = []

    print("Starting ClinOCR-Bench evaluation...")
    print(f"Dataset: {DATASET_ROOT}")

    for category in CATEGORIES:
        category_scan_dir = SCANS_DIR / category
        category_gt_dir = GROUND_TRUTH_DIR / category

        if not category_scan_dir.exists():
            print(f"Skipping missing category: {category}")
            continue

        image_files = sorted(category_scan_dir.glob("*.jpg"))

        print(f"\nCategory: {category}")
        print(f"Images found: {len(image_files)}")

        for image_path in image_files:
            gt_path = category_gt_dir / f"{image_path.stem}.txt"

            if not gt_path.exists():
                missing_pairs.append(str(image_path))
                continue

            reference_text = gt_path.read_text(
                encoding="utf-8-sig"
            )

            try:
                predicted_text, latency_ms = run_ocr(image_path)

                metrics = calculate_error_rates(
                    reference_text,
                    predicted_text
                )

                results.append({
                    "category": category,
                    "filename": image_path.name,
                    "cer": metrics["cer"],
                    "wer": metrics["wer"],
                    "latency_ms": latency_ms,
                    "char_errors": metrics["char_errors"],
                    "reference_chars": metrics["reference_chars"],
                    "word_errors": metrics["word_errors"],
                    "reference_words": metrics["reference_words"],
                })

            except Exception as error:
                print(f"Error processing {image_path.name}: {error}")

        print(
            f"Completed {category}: "
            f"{sum(r['category'] == category for r in results)} "
            "documents processed"
        )

    if not results:
        raise RuntimeError("No documents were successfully evaluated.")

    total_char_errors = sum(r["char_errors"] for r in results)
    total_reference_chars = sum(r["reference_chars"] for r in results)

    total_word_errors = sum(r["word_errors"] for r in results)
    total_reference_words = sum(r["reference_words"] for r in results)

    summary = {
        "dataset": "ClinOCR-Bench",
        "documents_evaluated": len(results),
        "missing_pairs": len(missing_pairs),
        "overall": {
            "cer": total_char_errors / max(1, total_reference_chars),
            "wer": total_word_errors / max(1, total_reference_words),
            "mean_latency_ms": (
                sum(r["latency_ms"] for r in results) / len(results)
            ),
        },
        "categories": {},
        "note": (
            "CER and WER are calculated after lowercasing and "
            "collapsing whitespace. Latency measures the Tesseract "
            "OCR call, excluding image loading and ground-truth reading. "
            "Results are specific to this dataset and configuration."
        ),
    }

    for category in CATEGORIES:
        category_results = [
            r for r in results if r["category"] == category
        ]

        if not category_results:
            continue

        char_errors = sum(r["char_errors"] for r in category_results)
        ref_chars = sum(r["reference_chars"] for r in category_results)

        word_errors = sum(r["word_errors"] for r in category_results)
        ref_words = sum(r["reference_words"] for r in category_results)

        summary["categories"][category] = {
            "documents": len(category_results),
            "cer": char_errors / max(1, ref_chars),
            "wer": word_errors / max(1, ref_words),
            "mean_latency_ms": (
                sum(r["latency_ms"] for r in category_results)
                / len(category_results)
            ),
        }

    csv_path = OUTPUT_DIR / "ocr_results.csv"
    json_path = OUTPUT_DIR / "ocr_summary.json"

    with csv_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=list(results[0].keys())
        )
        writer.writeheader()
        writer.writerows(results)

    with json_path.open("w", encoding="utf-8") as file:
        json.dump(summary, file, indent=4)

    print("\n========== OCR BENCHMARK SUMMARY ==========")
    print(json.dumps(summary, indent=4))

    print("\nResults saved:")
    print(csv_path)
    print(json_path)

    if missing_pairs:
        print("\nMissing image/reference pairs:")
        for item in missing_pairs:
            print(item)


if __name__ == "__main__":
    main()
