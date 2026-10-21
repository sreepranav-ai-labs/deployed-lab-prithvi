"""List the pairs a run got wrong, with the model's verdict, evidence and the flags code raised.

    python evals/show_errors.py --run runs/local_model-dev --split dev
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--split", default="dev")
    args = ap.parse_args(argv)
    labels = {l["pair_id"]: l for l in map(json.loads, (ROOT / "data" / f"labels_{args.split}.jsonl").open(encoding="utf-8"))}
    pairs = {p["pair_id"]: p for p in map(json.loads, (ROOT / "data" / f"pairs_{args.split}.jsonl").open(encoding="utf-8"))}
    wrong = 0
    for r in map(json.loads, (Path(args.run) / "predictions.jsonl").open(encoding="utf-8")):
        l = labels[r["pair_id"]]
        if r["decision"] != l["decision"]:
            wrong += 1
            p = pairs[r["pair_id"]]
            print(f"{r['pair_id']}  {l['quirk']}  expected {l['decision']}, got {r['decision']} (model: {r['model_verdict']})")
            print(f"   A: {p['a']['name']}   B: {p['b']['name']}")
            print(f"   evidence: {r['evidence'][:160]}")
            print(f"   reason: {r['reason'][:160]}")
            print(f"   flags: {r['flags']}")
    print(f"{wrong} pairs differ from the answer key")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
