#!/usr/bin/env python3
"""Convert Label Studio export JSON into sentence-correction training pairs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def read_export(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        cwd = Path.cwd()
        candidates = sorted(p.name for p in cwd.glob("*.json"))
        nearby = ", ".join(candidates[:10]) if candidates else "none"
        raise FileNotFoundError(
            f"Input file not found: {path}. "
            f"Current directory: {cwd}. "
            f"JSON files in current directory: {nearby}. "
            "Use --input with the exported Label Studio JSON path."
        )

    # Some exports include a UTF-8 BOM; utf-8-sig handles both BOM and plain UTF-8.
    payload = json.loads(path.read_text(encoding="utf-8-sig"))
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict) and isinstance(payload.get("tasks"), list):
        return payload["tasks"]
    raise ValueError("Export JSON must be a list of tasks or an object with a 'tasks' list")


def choose_annotation(task: dict[str, Any]) -> dict[str, Any] | None:
    annotations = task.get("annotations") or []
    if not annotations:
        return None

    def sort_key(item: dict[str, Any]) -> str:
        return str(item.get("updated_at") or item.get("created_at") or "")

    return sorted(annotations, key=sort_key)[-1]


def extract_textarea(result: list[dict[str, Any]], textarea_name: str) -> str:
    for item in result:
        if item.get("type") != "textarea":
            continue
        if item.get("from_name") != textarea_name:
            continue

        text = item.get("value", {}).get("text", [])
        if isinstance(text, list) and text:
            return str(text[0]).strip()

    return ""


def extract_choices(result: list[dict[str, Any]], choices_name: str) -> set[str]:
    labels: set[str] = set()

    for item in result:
        if item.get("type") != "choices":
            continue
        if item.get("from_name") != choices_name:
            continue

        choices = item.get("value", {}).get("choices", [])
        if isinstance(choices, list):
            labels.update(str(value) for value in choices)

    return labels


def build_pairs(
    tasks: list[dict[str, Any]],
    input_key: str,
    textarea_name: str,
    choices_name: str,
    no_choice_label: str,
    fallback_to_source: bool,
    keep_empty: bool,
) -> list[dict[str, str]]:
    records: list[dict[str, str]] = []

    for task in tasks:
        data = task.get("data") or {}
        source = str(data.get(input_key, "")).strip()
        if not source:
            continue

        annotation = choose_annotation(task)
        if annotation is None:
            continue

        result = annotation.get("result") or []
        corrected = extract_textarea(result, textarea_name)
        choices = extract_choices(result, choices_name)

        if corrected:
            target = corrected
        elif no_choice_label in choices or fallback_to_source:
            target = source
        elif keep_empty:
            target = ""
        else:
            continue

        row: dict[str, str] = {"input": source, "output": target}

        task_id = data.get("id") or task.get("id")
        if task_id is not None:
            row["task_id"] = str(task_id)

        records.append(row)

    return records


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert Label Studio export JSON into {input, output} pairs"
    )
    parser.add_argument("--input", required=True, type=Path, help="Path to Label Studio export JSON")
    parser.add_argument("--output", required=True, type=Path, help="Path for converted output")
    parser.add_argument(
        "--output-format",
        choices=("json", "jsonl"),
        default="jsonl",
        help="Output file format (default: jsonl)",
    )
    parser.add_argument("--input-key", default="original_sentence", help="Task data field used as source text")
    parser.add_argument("--textarea-name", default="corrected_text", help="Textarea result name")
    parser.add_argument("--choices-name", default="needs_correction", help="Choices result name")
    parser.add_argument("--no-choice-label", default="No", help="Label treated as no correction needed")
    parser.add_argument(
        "--fallback-to-source",
        action="store_true",
        help="Use source sentence when corrected text is empty",
    )
    parser.add_argument(
        "--keep-empty",
        action="store_true",
        help="Keep rows with empty output if no correction is provided",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    tasks = read_export(args.input)
    pairs = build_pairs(
        tasks=tasks,
        input_key=args.input_key,
        textarea_name=args.textarea_name,
        choices_name=args.choices_name,
        no_choice_label=args.no_choice_label,
        fallback_to_source=args.fallback_to_source,
        keep_empty=args.keep_empty,
    )

    if args.output_format == "json":
        args.output.write_text(json.dumps(pairs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    else:
        lines = "\n".join(json.dumps(item, ensure_ascii=False) for item in pairs)
        args.output.write_text(lines + ("\n" if lines else ""), encoding="utf-8")

    print(f"Wrote {len(pairs)} training pairs to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
