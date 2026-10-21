"""The rule the data team used before: compare the names (used as the mock model in tests and CI).

Two records whose cleaned names are at least 85% similar are called the same customer. On its own the
rule merges any two companies that share a name. Run through the workflow, code's blockers and its
shared-identifier check stop those merges, which is the point of the lab: the same checks guard the
model.
"""

from __future__ import annotations

import json
import re
from difflib import SequenceMatcher

from .checks import norm_name

THRESHOLD = 0.85


def similarity(a: dict, b: dict) -> float:
    return SequenceMatcher(None, norm_name(a["name"]), norm_name(b["name"])).ratio()


def rule_alone(a: dict, b: dict) -> str:
    """What the old rule did with no checks: merge on similar names."""
    return "MERGE" if similarity(a, b) >= THRESHOLD else "KEEP_SEPARATE"


def judge(a: dict, b: dict) -> dict:
    same = similarity(a, b) >= THRESHOLD
    return {"verdict": "SAME" if same else "DIFFERENT", "evidence": a["name"],
            "reason": f"Name similarity {similarity(a, b):.2f}.", "confidence": 0.9}


def mock_model(messages: list[dict]) -> str:
    """Read the two names from the prompt, as a model would, and apply the rule."""
    names = re.findall(r"^Name: (.+)$", messages[-1]["content"], re.MULTILINE)
    return json.dumps(judge({"name": names[0]}, {"name": names[1]}))
