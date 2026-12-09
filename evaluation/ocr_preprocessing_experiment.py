
import csv
import json
import re
import time
from pathlib import Path

import cv2
import numpy as np
import pytesseract
from PIL import Image

# Import the project's OCR module to apply Tesseract configuration.
from clinicdoc import ocr as clinicdoc_ocr


ROOT_DIR = Path(__file__).resolve().parent.parent

DATASET_DIR = ROOT_DIR / "data" / "ClinOCR-Bench"
SCANS_DIR = DATASET_DIR / "scans"
GROUND_TRUTH_DIR = DATASET_DIR / "ground_truth"

RESULTS_DIR = ROOT_DIR / "evaluation" / "results"

CSV_OUTPUT = RESULTS_DIR / "ocr_preprocessing_results.csv"
JSON_OUTPUT = RESULTS_DIR / "ocr_preprocessing_summary.json"

CATEGORIES = [
    "normal",
    "handwriting",
    "poor",
    "rotated",
    "tables",
    "mixed",
]


def normalize_text(text):
    """Normalize text before calculating OCR error metrics."""
    text = text.lower()
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def levenshtein_distance(reference, prediction):
    """Calculate edit distance using dynamic programming."""

    previous_row = list(range(len(prediction) + 1))

    for i, ref_char in enumerate(reference, start=1):
        current_row = [i]

        for j, pred_char in enumerate(prediction, start=1):
            insertions = current_row[j - 1] + 1
            deletions = previous_row[j] + 1
            substitutions = previous_row[j - 1] + (
                ref_char != pred_char
            )

            current_row.append(
                min(insertions, deletions, substitutions)
            )

        previous_row = current_row

    return previous_row[-1]


def calculate_cer(reference, prediction):
    """Character Error Rate."""

    reference = normalize_text(reference)
    prediction = normalize_text(prediction)

    if not reference:
        return 0.0 if not prediction else 1.0

    distance = levenshtein_distance(reference, prediction)

    return distance / len(reference)


def calculate_wer(reference, prediction):
    """Word Error Rate."""

    reference_words = normalize_text(reference).split()
    prediction_words = normalize_text(prediction).split()

    if not reference_words:
        return 0.0 if not prediction_words else 1.0

    distance = levenshtein_distance(
        reference_words,
        prediction_words
    )

    return distance / len(reference_words)


def preprocess_image(image, method):
    """Apply the selected preprocessing method."""

    image_array = np.array(image.convert("RGB"))

    if method == "original":
        return image

    grayscale = cv2.cvtColor(
        image_array,
        cv2.COLOR_RGB2GRAY
    )

    if method == "grayscale":
        return Image.fromarray(grayscale)

    if method == "clahe":
        clahe = cv2.createCLAHE(
            clipLimit=2.0,
            tileGridSize=(8, 8)
        )

        enhanced = clahe.apply(grayscale)

        return Image.fromarray(enhanced)

    if method == "adaptive_threshold":
        height, width = grayscale.shape

        block_size = min(31, min(height, width))

        if block_size % 2 == 0:
            block_size -= 1

        if block_size < 3:
            raise ValueError(
                "Image is too small for adaptive thresholding."
            )

        thresholded = cv2.adaptiveThreshold(
            grayscale,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            block_size,
            11
        )

        return Image.fromarray(thresholded)

    raise ValueError(f"Unknown preprocessing method: {method}")


EXPERIMENTS = [
    {
        "name": "baseline_original_psm6",
        "preprocessing": "original",
        "psm": 6
    },
    {
        "name": "grayscale_psm6",
        "preprocessing": "grayscale",
        "psm": 6
    },
    {
        "name": "clahe_psm6",
        "preprocessing": "clahe",
        "psm": 6
    },
    {
        "name": "adaptive_threshold_psm6",
        "preprocessing": "adaptive_threshold",
        "psm": 6
    },
    {
        "name": "original_psm3",
        "preprocessing": "original",
        "psm": 3
    }
]


def run_experiment():

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    all_results = []

    total_documents = 0
    missing_pairs = 0
    failed_evaluations = 0

    for category in CATEGORIES:

        scan_folder = SCANS_DIR / category
        ground_truth_folder = GROUND_TRUTH_DIR / category

        image_paths = sorted(scan_folder.glob("*.jpg"))

        print(f"\nProcessing category: {category}")
        print(f"Images found: {len(image_paths)}")

        for image_path in image_paths:

            ground_truth_path = (
                ground_truth_folder / f"{image_path.stem}.txt"
            )

            if not ground_truth_path.exists():
                missing_pairs += 1
                print(f"Missing ground truth: {image_path.name}")
                continue

            try:
                reference_text = ground_truth_path.read_text(
                    encoding="utf-8"
                )

                with Image.open(image_path) as source_image:
                    original_image = source_image.convert("RGB")

                    for experiment in EXPERIMENTS:

                        try:
                            processed_image = preprocess_image(
                                original_image,
                                experiment["preprocessing"]
                            )

                            config = (
                                f"--psm {experiment['psm']}"
                            )

                            start_time = time.perf_counter()

                            prediction = pytesseract.image_to_string(
                                processed_image,
                                lang="eng",
                                config=config
                            )

                            latency_ms = (
                                time.perf_counter() - start_time
                            ) * 1000

                            cer = calculate_cer(
                                reference_text,
                                prediction
                            )

                            wer = calculate_wer(
                                reference_text,
                                prediction
                            )

                            all_results.append({
                                "experiment": experiment["name"],
                                "category": category,
                                "filename": image_path.name,
                                "cer": cer,
                                "wer": wer,
                                "latency_ms": latency_ms,
                                "error": ""
                            })

                            total_documents += 1

                        except Exception as error:
                            failed_evaluations += 1

                            all_results.append({
                                "experiment": experiment["name"],
                                "category": category,
                                "filename": image_path.name,
                                "cer": "",
                                "wer": "",
                                "latency_ms": "",
                                "error": str(error)
                            })

                            print(
                                f"Failed: {image_path.name} "
                                f"({experiment['name']}): {error}"
                            )

            except Exception as error:
                failed_evaluations += len(EXPERIMENTS)

                print(f"Could not process {image_path.name}: {error}")

        print(f"Completed category: {category}")

    # Save individual document results.

    fieldnames = [
        "experiment",
        "category",
        "filename",
        "cer",
        "wer",
        "latency_ms",
        "error"
    ]

    with CSV_OUTPUT.open(
        "w",
        newline="",
        encoding="utf-8"
    ) as csv_file:

        writer = csv.DictWriter(
            csv_file,
            fieldnames=fieldnames
        )

        writer.writeheader()
        writer.writerows(all_results)

    # Generate summary metrics.

    summary = {
        "dataset": "ClinOCR-Bench",
        "experiment_count": len(EXPERIMENTS),
        "successful_evaluations": total_documents,
        "missing_ground_truth_pairs": missing_pairs,
        "failed_evaluations": failed_evaluations,
        "metrics": {
            "cer": "Character Error Rate; lower is better",
            "wer": "Word Error Rate; lower is better",
            "latency_ms": "Tesseract OCR call time; lower is faster"
        },
        "normalization": (
            "Lowercase text and collapse consecutive whitespace."
        ),
        "experiments": {}
    }

    for experiment in EXPERIMENTS:

        experiment_name = experiment["name"]

        experiment_rows = [
            row for row in all_results
            if row["experiment"] == experiment_name
            and row["error"] == ""
        ]

        experiment_summary = {
            "documents_evaluated": len(experiment_rows)
        }

        if experiment_rows:

            experiment_summary["overall"] = {
                "mean_cer": float(np.mean([
                    row["cer"] for row in experiment_rows
                ])),
                "mean_wer": float(np.mean([
                    row["wer"] for row in experiment_rows
                ])),
                "mean_latency_ms": float(np.mean([
                    row["latency_ms"] for row in experiment_rows
                ])),
                "median_latency_ms": float(np.median([
                    row["latency_ms"] for row in experiment_rows
                ]))
            }

            experiment_summary["categories"] = {}

            for category in CATEGORIES:

                category_rows = [
                    row for row in experiment_rows
                    if row["category"] == category
                ]

                if not category_rows:
                    continue

                experiment_summary["categories"][category] = {
                    "documents_evaluated": len(category_rows),
                    "mean_cer": float(np.mean([
                        row["cer"] for row in category_rows
                    ])),
                    "mean_wer": float(np.mean([
                        row["wer"] for row in category_rows
                    ])),
                    "mean_latency_ms": float(np.mean([
                        row["latency_ms"] for row in category_rows
                    ]))
                }

        summary["experiments"][experiment_name] = (
            experiment_summary
        )

    with JSON_OUTPUT.open("w", encoding="utf-8") as json_file:

        json.dump(
            summary,
            json_file,
            indent=4
        )

    print("\n" + "=" * 55)
    print("OCR PREPROCESSING EXPERIMENT COMPLETED")
    print("=" * 55)

    print(f"Successful evaluations: {total_documents}")
    print(f"Missing ground-truth pairs: {missing_pairs}")
    print(f"Failed evaluations: {failed_evaluations}")

    for name, details in summary["experiments"].items():

        print(f"\n{name}")

        if "overall" not in details:
            print("No successful evaluations.")
            continue

        metrics = details["overall"]

        print(f"Mean CER: {metrics['mean_cer']:.4f}")
        print(f"Mean WER: {metrics['mean_wer']:.4f}")
        print(
            f"Mean latency: "
            f"{metrics['mean_latency_ms']:.2f} ms"
        )

    print(f"\nCSV saved to: {CSV_OUTPUT}")
    print(f"Summary saved to: {JSON_OUTPUT}")


if __name__ == "__main__":
    run_experiment()
