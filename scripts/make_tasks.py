#!/usr/bin/env python3
"""Generate Label Studio sentence-correction tasks from text or JSON input."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def read_sentences(path: Path) -> list[str]:
    if not path.exists():
        raise FileNotFoundError(f"Input file not found: {path}")

    if path.suffix.lower() == ".json":
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, list):
            raise ValueError("JSON input must be a list of strings or objects")

        sentences: list[str] = []
        for item in payload:
            if isinstance(item, str):
                text = item.strip()
            elif isinstance(item, dict):
                text = str(item.get("original_sentence", "")).strip()
            else:
                raise ValueError("JSON list items must be strings or objects")

            if text:
                sentences.append(text)

        return sentences

    sentences: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        text = line.strip()
        if text:
            sentences.append(text)

    return sentences


def build_tasks(sentences: list[str], with_ids: bool, id_prefix: str) -> list[dict]:
    tasks: list[dict] = []

    for i, sentence in enumerate(sentences, start=1):
        data: dict[str, str] = {"original_sentence": sentence}
        if with_ids:
            data["id"] = f"{id_prefix}_{i:04d}"

        tasks.append({"data": data})

    return tasks


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create Label Studio task JSON for sentence correction"
    )
    parser.add_argument(
        "--input",
        required=True,
        type=Path,
        help="Path to .txt (one sentence per line) or .json list input",
    )
    parser.add_argument(
        "--output",
        required=True,
        type=Path,
        help="Path to output task JSON file",
    )
    parser.add_argument(
        "--with-ids",
        action="store_true",
        help="Include incremental IDs in task data",
    )
    parser.add_argument(
        "--id-prefix",
        default="sample",
        help="Prefix used when --with-ids is enabled (default: sample)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    sentences = read_sentences(args.input)
    tasks = build_tasks(sentences, with_ids=args.with_ids, id_prefix=args.id_prefix)

    args.output.write_text(json.dumps(tasks, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(tasks)} tasks to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
