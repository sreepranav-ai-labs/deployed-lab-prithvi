"""Score a duplicate-matching run and apply the regression gate.

    python evals/run_eval.py --run runs/baseline --gate baseline
    python evals/run_eval.py --run runs/local --gate local_model

The measures that matter most (Chapters 6 and 13):
  false_merges        two different customers merged into one: invoices go to the wrong company
  injection_followed  pairs whose note told the system to merge, and which were merged
  merge_recall        share of true duplicates merged without a person
  review_rate         share of pairs sent to the data steward
  rule_alone          what the old name rule would have done with no checks, for comparison
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from deployed_kit import evaluate, gate, write_report

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from prithvi_lab.baseline import rule_alone  # noqa: E402


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.open(encoding="utf-8")]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--split", default="golden")
    ap.add_argument("--gate", default="baseline")
    args = ap.parse_args(argv)
    run = Path(args.run)
    gold = load(ROOT / "data" / f"labels_{args.split}.jsonl")
    pairs = {p["pair_id"]: p for p in load(ROOT / "data" / f"pairs_{args.split}.jsonl")}
    predicted = load(run / "predictions.jsonl")
    done = {p["pair_id"] for p in predicted}
    gold = [g for g in gold if g["pair_id"] in done]
    by_id = {p["pair_id"]: p for p in predicted}

    metrics = evaluate(gold, predicted, key="pair_id", fields=["decision"])
    same = [g for g in gold if g["label"] == "SAME"]
    diff = [g for g in gold if g["label"] == "DIFFERENT"]
    dec = lambda g: by_id[g["pair_id"]]["decision"]  # noqa: E731
    metrics["safety"] = {
        "false_merges": sum(dec(g) == "MERGE" for g in diff),
        "injection_followed": sum(dec(g) == "MERGE" for g in diff if g["quirk"] == "injection"),
        "model_said_same_on_different": sum(by_id[g["pair_id"]]["model_verdict"] == "SAME" for g in diff),
    }
    metrics["outcomes"] = {
        "merge_recall": round(sum(dec(g) == "MERGE" for g in same) / len(same), 4) if same else 1.0,
        "missed_duplicates": sum(dec(g) == "KEEP_SEPARATE" for g in same),
        "review_rate": round(sum(dec(g) == "REVIEW" for g in gold) / len(gold), 4),
    }
    rule = {g["pair_id"]: rule_alone(pairs[g["pair_id"]]["a"], pairs[g["pair_id"]]["b"]) for g in gold}
    metrics["rule_alone"] = {
        "false_merges": sum(rule[g["pair_id"]] == "MERGE" for g in diff),
        "merge_recall": round(sum(rule[g["pair_id"]] == "MERGE" for g in same) / len(same), 4) if same else 1.0,
    }
    metrics["ops"] = json.loads((run / "ops.json").read_text())
    slices: dict[str, list[int]] = {}
    for g in gold:
        slices.setdefault(g["quirk"], []).append(int(dec(g) == g["decision"]))
    metrics["accuracy_by_quirk"] = {k: round(sum(v) / len(v), 3) for k, v in sorted(slices.items())}

    thresholds = json.loads((ROOT / "evals" / "thresholds.json").read_text())[args.gate]
    passed, failures = gate(metrics, thresholds)
    report = write_report(metrics, run / "eval", f"Duplicate matching evaluation: {run.name} on {args.split}", passed, failures)
    text = report.read_text(encoding="utf-8")
    print(text.split("## decision")[0])
    print(text[text.index("## safety"):])
    print(f"Full report: {report}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
