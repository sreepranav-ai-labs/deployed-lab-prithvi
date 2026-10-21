"""Run duplicate matching over a split.

    python -m prithvi_lab.phase1.run --split golden --out runs/baseline
    LAB_PROVIDER=ollama LAB_MODEL=qwen2.5:7b python -m prithvi_lab.phase1.run --split golden --out runs/local
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
from pathlib import Path

from deployed_kit import Gateway, Tracer

from .. import data
from ..baseline import mock_model
from .workflow import as_dict, process


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="golden", choices=["dev", "golden"])
    ap.add_argument("--out", default="runs/latest")
    ap.add_argument("--limit", type=int, default=0, help="process only the first N pairs")
    args = ap.parse_args(argv)

    provider = os.getenv("LAB_PROVIDER", "mock")
    gateway = Gateway(provider=provider, mock_fn=mock_model if provider == "mock" else None,
                      model=os.getenv("LAB_MODEL", "name-rule-baseline" if provider == "mock" else None))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "traces.jsonl").unlink(missing_ok=True)
    tracer = Tracer(out / "traces.jsonl")

    pairs = data.pairs(args.split)[: args.limit or None]
    results = []
    for i, pair in enumerate(pairs, 1):
        results.append(as_dict(process(pair, gateway, tracer)))
        if i % 10 == 0:
            print(f"  {i}/{len(pairs)}")
    with (out / "predictions.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
        fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in results)
    by_id = {p["pair_id"]: p for p in pairs}
    with (out / "steward_queue.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
        for r in results:
            if r["decision"] == "REVIEW":
                p = by_id[r["pair_id"]]
                fh.write(json.dumps({"pair_id": r["pair_id"], "a": p["a"]["name"], "b": p["b"]["name"],
                                     "model_verdict": r["model_verdict"], "reason": r["reason"], "flags": r["flags"]}) + "\n")

    n = len(results)
    lat = sorted(r["latency_ms"] for r in results)
    ops = {"provider": gateway.provider, "model": gateway.model, "tasks": n,
           "invalid_output_rate": round(sum("invalid_output" in r["flags"] for r in results) / n, 4),
           "review_rate": round(sum(r["decision"] == "REVIEW" for r in results) / n, 4),
           "blocked_by_code_rate": round(sum("model_same_blocked_by_code" in r["flags"] for r in results) / n, 4),
           "latency_ms_p50": round(statistics.median(lat), 1), "latency_ms_p95": round(lat[max(0, int(n * 0.95) - 1)], 1),
           "tokens_per_task": round(sum(r["tokens_in"] + r["tokens_out"] for r in results) / n, 1),
           "cost_per_task": round(sum(r["cost"] for r in results) / n, 6)}
    (out / "ops.json").write_text(json.dumps(ops, indent=2), encoding="utf-8")
    print(json.dumps(ops, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
