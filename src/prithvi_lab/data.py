"""Load the synthetic candidate pairs and answer keys."""

from __future__ import annotations

import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data"


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.open(encoding="utf-8")]


def pairs(split: str) -> list[dict]:
    return read_jsonl(DATA / f"pairs_{split}.jsonl")


def labels(split: str) -> list[dict]:
    return read_jsonl(DATA / f"labels_{split}.jsonl")
