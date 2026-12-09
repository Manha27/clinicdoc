
import csv
import json
import os
import random
import time
from pathlib import Path

import numpy as np

from clinicdoc.ocr import extract_text
from evaluation.ocr_preprocessing_experiment import (
    CATEGORIES,
    SCANS_DIR,
    GROUND_TRUTH_DIR,
    calculate_cer,
    calculate_wer,
)

ROOT_DIR = Path(__file__).resolve().parent.parent

RESULTS_DIR = ROOT_DIR / "evaluation" / "results"

CSV_OUTPUT = RESULTS_DIR / "ocr_end_to_end_results.csv"
JSON_OUTPUT = RESULTS_DIR / "ocr_end_to_end_summary.json"

METHODS = ["original", "grayscale"]

WARMUP_COUNT = 1
REPEAT_COUNT = 2

RANDOM_SEED = 42


def run_experiment():

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    random.seed(RANDOM_SEED)

    all_results = []

    successful_evaluations = 0
    missing_pairs = 0
    failed_evaluations = 0

    # Warm up each preprocessing mode once.
    warmup_image = next(
        (
            path
            for category in CATEGORIES
            for path in sorted((SCANS_DIR / category).glob("*.jpg"))
        ),
        None
    )

    if warmup_image is not None:
        for method in METHODS:
            os.environ["OCR_PREPROCESSING"] = method
            extract_text(warmup_image)

    for category in CATEGORIES:

        scan_folder = SCANS_DIR / category
        ground_truth_folder = GROUND_TRUTH_DIR / category

        image_paths = sorted(scan_folder.glob("*.jpg"))

        print(f"\nCategory: {category}")
        print(f"Images: {len(image_paths)}")

        for image_path in image_paths:

            ground_truth_path = (
                ground_truth_folder / f"{image_path.stem}.txt"
            )

            if not ground_truth_path.exists():
                missing_pairs += 1
                continue

            reference_text = ground_truth_path.read_text(
                encoding="utf-8"
            )


            # Interleave methods and repeats to reduce order effects.
            schedule = [
                (method, repeat)
                for repeat in range(REPEAT_COUNT)
                for method in METHODS
            ]

            random.shuffle(schedule)

            for method, repeat in schedule:

                try:
                    os.environ["OCR_PREPROCESSING"] = method

                    start_time = time.perf_counter()

                    prediction = extract_text(image_path)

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
                        "category": category,
                        "filename": image_path.name,
                        "preprocessing": method,
                        "repeat": repeat + 1,
                        "cer": cer,
                        "wer": wer,
                        "latency_ms": latency_ms,
                        "error": ""
                    })

                    successful_evaluations += 1

                except Exception as error:

                    failed_evaluations += 1

                    all_results.append({
                        "category": category,
                        "filename": image_path.name,
                        "preprocessing": method,
                        "repeat": repeat + 1,
                        "cer": "",
                        "wer": "",
                        "latency_ms": "",
                        "error": str(error)
                    })

                    print(
                        f"Failed: {image_path.name}, "
                        f"{method}: {error}"
                    )

        print(f"Completed: {category}")

    os.environ["OCR_PREPROCESSING"] = "original"

    fieldnames = [
        "category",
        "filename",
        "preprocessing",
        "repeat",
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

        summary = {
            "dataset": "ClinOCR-Bench",
            "measurement": (
                "End-to-end clinicdoc.ocr.extract_text() execution time"
            ),
            "includes": [
                "Image file loading",
                "Preprocessing",
                "Tesseract OCR execution",
                "Output handling"
            ],
            "warmup_runs_per_method": WARMUP_COUNT,
            "measured_repeats_per_document_per_method": REPEAT_COUNT,
            "successful_evaluations": successful_evaluations,
            "missing_ground_truth_pairs": missing_pairs,
            "failed_evaluations": failed_evaluations,
            "methods": {}
        }
        
    for method in METHODS:

        rows = [
            row for row in all_results
            if row["preprocessing"] == method
            and row["error"] == ""
        ]

        if not rows:
            continue

        summary["methods"][method] = {
            "documents_evaluated": len({
                (row["category"], row["filename"])
                for row in rows
            }),
            "measurements": len(rows),
            "mean_cer": float(np.mean([
                row["cer"] for row in rows
            ])),
            "mean_wer": float(np.mean([
                row["wer"] for row in rows
            ])),
            "mean_latency_ms": float(np.mean([
                row["latency_ms"] for row in rows
            ])),
            "median_latency_ms": float(np.median([
                row["latency_ms"] for row in rows
            ])),
            "p95_latency_ms": float(np.percentile([
                row["latency_ms"] for row in rows
            ], 95))
        }

    with JSON_OUTPUT.open(
        "w",
        encoding="utf-8"
    ) as json_file:

        json.dump(summary, json_file, indent=4)

    print("\nEND-TO-END OCR BENCHMARK COMPLETED")
    print(f"Successful evaluations: {successful_evaluations}")
    print(f"Missing pairs: {missing_pairs}")
    print(f"Failed evaluations: {failed_evaluations}")

    for method, metrics in summary["methods"].items():

        print(f"\n{method}")
        print(f"Mean CER: {metrics['mean_cer']:.4f}")
        print(f"Mean WER: {metrics['mean_wer']:.4f}")
        print(
            f"Mean latency: "
            f"{metrics['mean_latency_ms']:.2f} ms"
        )
        print(
            f"Median latency: "
            f"{metrics['median_latency_ms']:.2f} ms"
        )
        print(
            f"P95 latency: "
            f"{metrics['p95_latency_ms']:.2f} ms"
        )

    print(f"\nCSV: {CSV_OUTPUT}")
    print(f"JSON: {JSON_OUTPUT}")


if __name__ == "__main__":
    run_experiment()
