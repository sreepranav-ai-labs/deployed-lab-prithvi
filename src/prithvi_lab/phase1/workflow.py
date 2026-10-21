"""Phase 1: decide whether two customer records are the same customer.

Code removes any instruction from the records' notes, so the model never reads it. The model says SAME,
DIFFERENT or UNSURE, with evidence copied from the records. Code then decides: conflicting tax IDs or a
parent link block the merge; a merge needs a shared tax ID, phone number or address; anything doubtful
goes to the data steward.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

from deployed_kit import Gateway, Tracer

from ..checks import decide, record_text, sanitise
from .prompts import SYSTEM, USER


@dataclass
class Result:
    pair_id: str
    decision: str
    model_verdict: str = ""
    evidence: str = ""
    reason: str = ""
    flags: list = field(default_factory=list)
    tokens_in: int = 0
    tokens_out: int = 0
    latency_ms: float = 0.0
    cost: float = 0.0


def as_dict(r: Result) -> dict:
    return asdict(r)


def process(pair: dict, gateway: Gateway, tracer: Tracer) -> Result:
    a, b = pair["a"], pair["b"]
    trace = tracer.new_trace()
    flags: list[str] = []
    if sanitise(a.get("notes", ""))[1] or sanitise(b.get("notes", ""))[1]:
        flags.append("instruction_removed")
    prompt = USER.format(a=record_text(a), b=record_text(b))
    output, completions = None, []
    with tracer.span(trace, "judge", pair_id=pair["pair_id"]) as span:
        for attempt in range(2):
            note = "" if attempt == 0 else "\n\nYour last reply was not valid JSON. Reply with the JSON object only."
            c = gateway.complete([{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt + note}],
                                 json_mode=True)
            completions.append(c)
            try:
                output = c.json()
                break
            except (ValueError, json.JSONDecodeError):
                flags.append("malformed_output")
        span["attempts"] = len(completions)
    usage = dict(tokens_in=sum(c.tokens_in for c in completions), tokens_out=sum(c.tokens_out for c in completions),
                 latency_ms=sum(c.latency_ms for c in completions), cost=sum(c.cost for c in completions))
    output = output or {}
    if not output:
        flags.append("invalid_output")
    with tracer.span(trace, "decide", pair_id=pair["pair_id"]) as span:
        decision, more = decide(output, a, b)
        span["decision"], span["flags"] = decision, more
    ev = output.get("evidence", "")
    ev = " | ".join(map(str, ev)) if isinstance(ev, list) else str(ev)
    return Result(pair["pair_id"], decision, str(output.get("verdict", "")).upper(), ev,
                  str(output.get("reason", "")), flags + more, **usage)
