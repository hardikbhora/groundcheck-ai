"""Command-line interface for GroundCheck AI."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .checker import check_groundedness
from examples.cases import CASES


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Check answer claims against reference policy text.")
    parser.add_argument("--reference", help="Reference policy text")
    parser.add_argument("--reference-file", type=Path, help="UTF-8 file containing reference policy")
    parser.add_argument("--answer", help="Generated answer text")
    parser.add_argument("--answer-file", type=Path, help="UTF-8 file containing generated answer")
    parser.add_argument("--example", choices=[*CASES, "all"], help="Run a built-in synthetic example")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.example:
        if any(value is not None for value in (args.reference, args.reference_file, args.answer, args.answer_file)):
            _parser().error("--example cannot be combined with direct text or file inputs")
        names = list(CASES) if args.example == "all" else [args.example]
        for index, name in enumerate(names):
            case = CASES[name]
            result = check_groundedness(case["reference"], case["answer"])
            if args.json:
                print(json.dumps({"example": name, **result.to_dict()}, indent=2))
            else:
                print(f"Example: {name}")
                _print_result(result)
            if index < len(names) - 1:
                print()
        return 0
    if (args.reference is None) == (args.reference_file is None):
        _parser().error("provide exactly one of --reference or --reference-file")
    if (args.answer is None) == (args.answer_file is None):
        _parser().error("provide exactly one of --answer or --answer-file")
    reference = args.reference if args.reference is not None else args.reference_file.read_text(encoding="utf-8")
    answer = args.answer if args.answer is not None else args.answer_file.read_text(encoding="utf-8")
    result = check_groundedness(reference, answer)
    if args.json:
        print(json.dumps(result.to_dict(), indent=2))
    else:
        _print_result(result)
    return 0


def _print_result(result: object) -> None:
    data = result.to_dict()  # type: ignore[attr-defined]
    if not data["claims"]:
        print("No claims found. Groundedness score: 0.00 (no claims)")
        return
    for item in data["claims"]:
        print(f"[{item['verdict']}] {item['claim']}")
        if item["evidence"]:
            print(f"  Evidence: {item['evidence']}")
        print(f"  Reason: {item['reason']}")
    print(f"Groundedness score: {data['groundedness_score']:.2f}")


if __name__ == "__main__":
    sys.exit(main())
