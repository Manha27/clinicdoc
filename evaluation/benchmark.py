import json
import statistics
from pathlib import Path
from time import perf_counter
from clinicdoc.classification import classify_keywords
from clinicdoc.extraction import extract_rules


DATA_PATH = Path(__file__).with_name("gold_samples.json")


def run_benchmark() -> dict:
    samples = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    type_correct = 0
    field_correct = 0
    field_total = 0
    latencies = []

    for sample in samples:
        start = perf_counter()
        predicted_type, _ = classify_keywords(sample["text"])
        predicted_fields = extract_rules(sample["text"]).model_dump()
        latencies.append((perf_counter() - start) * 1000)

        type_correct += predicted_type == sample["expected_type"]
        for field, expected in sample["expected_fields"].items():
            field_total += 1
            field_correct += predicted_fields[field] == expected

    return {
        "dataset": "synthetic_gold_samples",
        "sample_count": len(samples),
        "document_type_accuracy": round(type_correct / len(samples), 4),
        "field_exact_match_accuracy": round(field_correct / field_total, 4),
        "field_count": field_total,
        "mean_pipeline_latency_ms": round(statistics.mean(latencies), 3),
        "note": "Tiny synthetic smoke-test only; not a clinical or real-world performance estimate."
    }


if __name__ == "__main__":
    print(json.dumps(run_benchmark(), indent=2))
