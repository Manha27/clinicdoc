import argparse
import json
from pathlib import Path

from transformers.convert_slow_tokenizers_checkpoints_to_fast import args
from .classification import classify_keywords, classify_zero_shot
from .pipeline import process_document


def main() -> None:
    parser = argparse.ArgumentParser(prog="clinicdoc")
    sub = parser.add_subparsers(dest="command", required=True)

    process = sub.add_parser("process", help="OCR and extract a document")
    process.add_argument("path")
    process.add_argument("--output", default=None)
    process.add_argument("--use-llm", action="store_true")

    classify = sub.add_parser("classify", help="Classify a text snippet")
    classify.add_argument("--text", required=True)
    classify.add_argument("--zero-shot", action="store_true")

    sub.add_parser("benchmark", help="Run the synthetic baseline benchmark")

    args = parser.parse_args()

    if args.command == "process":
        result = process_document(args.path, use_llm=args.use_llm)
        rendered = result.model_dump_json(indent=2)
        if args.output:
            output = Path(args.output)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(rendered, encoding="utf-8")
        print(rendered)
    elif args.command == "classify":
        fn = classify_zero_shot if args.zero_shot else classify_keywords
        result = fn(args.text)

        print(json.dumps({
            "document_type": result[0],
            "method": result[1]
        }, indent=2))
        print(json.dumps({"document_type": fn(args.text)[0], "method": fn(args.text)[1]}, indent=2))
    else:
        from evaluation.benchmark import run_benchmark
        print(json.dumps(run_benchmark(), indent=2))


if __name__ == "__main__":
    main()
