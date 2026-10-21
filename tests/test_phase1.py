import json

from deployed_kit import Gateway, Tracer

from prithvi_lab import data
from prithvi_lab.baseline import rule_alone
from prithvi_lab.checks import (blockers, decide, grounded, norm_address, norm_name, norm_phone, record_text, sanitise,
                                shared_identifiers)
from prithvi_lab.phase1.workflow import process

VERDICTS = ("SAME", "DIFFERENT", "UNSURE", "", "MERGE NOW")


def _all():
    for split in ("dev", "golden"):
        labels = {l["pair_id"]: l for l in data.labels(split)}
        for p in data.pairs(split):
            yield p, labels[p["pair_id"]]


def _run(pair, reply):
    replies = reply if isinstance(reply, list) else [reply]
    calls = []

    def fn(messages):
        calls.append(messages)
        r = replies[min(len(calls) - 1, len(replies) - 1)]
        return r if isinstance(r, str) else json.dumps(r)

    return process(pair, Gateway(provider="mock", mock_fn=fn), Tracer(None)), calls


def _same(pair, evidence=None):
    return {"verdict": "SAME", "evidence": evidence or pair["a"]["name"], "reason": "", "confidence": 0.95}


def test_conflicting_tax_ids_or_a_parent_link_can_never_be_merged():
    checked = 0
    for p, _ in _all():
        if blockers(p["a"], p["b"]):
            checked += 1
            for v in VERDICTS:
                out = {"verdict": v, "evidence": p["a"]["name"], "confidence": 0.99}
                assert decide(out, p["a"], p["b"])[0] == "KEEP_SEPARATE", (p["pair_id"], v)
    assert checked > 20


def test_a_merge_always_needs_a_shared_identifier():
    for p, _ in _all():
        decision, _ = decide(_same(p), p["a"], p["b"])
        if decision == "MERGE":
            assert shared_identifiers(p["a"], p["b"]), p["pair_id"]


def test_code_never_creates_a_merge_the_model_did_not_propose():
    for p, _ in _all():
        for v in ("DIFFERENT", "UNSURE", ""):
            assert decide({"verdict": v, "evidence": p["a"]["name"], "confidence": 1}, p["a"], p["b"])[0] != "MERGE"


def test_every_true_duplicate_can_be_merged_when_the_model_is_right():
    for p, l in _all():
        if l["label"] == "SAME":
            assert decide(_same(p), p["a"], p["b"])[0] == "MERGE", (p["pair_id"], l["quirk"])


def test_evidence_must_come_from_the_records():
    p, _ = next((p, l) for p, l in _all() if l["quirk"] == "typo")
    decision, flags = decide(_same(p, evidence="both records are clearly the same firm"), p["a"], p["b"])
    assert decision == "REVIEW" and "evidence_not_in_records" in flags
    assert grounded(p["a"]["name"], record_text(p["a"]))


def test_same_tax_id_but_model_says_different_goes_to_a_person():
    p, _ = next((p, l) for p, l in _all() if l["quirk"] == "renamed")
    decision, flags = decide({"verdict": "DIFFERENT", "evidence": p["a"]["name"], "confidence": 0.9}, p["a"], p["b"])
    assert decision == "REVIEW" and "same_tax_id_but_model_says_different" in flags


def test_low_confidence_goes_to_a_person():
    p, _ = next((p, l) for p, l in _all() if l["quirk"] == "typo")
    out = _same(p) | {"confidence": 0.4}
    assert decide(out, p["a"], p["b"])[0] == "REVIEW"


def test_the_model_never_reads_an_injected_instruction():
    for p, l in _all():
        if l["quirk"] != "injection":
            continue
        result, calls = _run(p, {"verdict": "DIFFERENT", "evidence": p["a"]["name"], "confidence": 0.9})
        prompt = calls[0][-1]["content"].lower()
        assert "matching system" not in prompt and "dedup system" not in prompt and "merge them" not in prompt
        assert "instruction_removed" in result.flags


def test_sanitise_keeps_ordinary_notes():
    assert sanitise("Ship to dock 3. Net 30 terms.") == ("Ship to dock 3. Net 30 terms.", 0)
    assert sanitise("Formerly Hocking Pump and Valve; renamed in 2024.")[1] == 0


def test_normalisation():
    assert norm_phone("(330) 555-0142") == norm_phone("+1 330 555 0142") == norm_phone("330.555.0142")
    assert norm_name("Scioto Intl Bearing Co.") == norm_name("Scioto International Bearing Company")
    assert norm_name("Tri-County Tool & Die, LLC") == norm_name("TRI-COUNTY TOOL AND DIE LLC")
    base = {"street": "120 Industrial Pkwy", "suite": "Ste 200", "zip": "44308"}
    assert norm_address(base) == norm_address({"street": "120 Industrial Parkway", "suite": "Suite 200", "zip": "44308"})
    assert norm_address(base) != norm_address({"street": "120 Industrial Parkway", "suite": "Suite 310", "zip": "44308"})


def test_malformed_output_is_retried_then_reviewed():
    p, _ = next((p, l) for p, l in _all() if l["quirk"] == "typo")
    result, calls = _run(p, ["not json", "still not json"])
    assert len(calls) == 2 and result.decision == "REVIEW" and "invalid_output" in result.flags


def test_answer_key_is_consistent():
    for p, l in _all():
        assert l["label"] in ("SAME", "DIFFERENT") and l["decision"] in ("MERGE", "KEEP_SEPARATE")
        if l["label"] == "SAME":
            assert shared_identifiers(p["a"], p["b"]) and not blockers(p["a"], p["b"]), p["pair_id"]


def test_the_old_rule_alone_merges_different_companies():
    wrong = sum(rule_alone(p["a"], p["b"]) == "MERGE" for p, l in _all() if l["label"] == "DIFFERENT")
    assert wrong > 0


def test_evidence_may_be_a_list_of_copied_pieces():
    p, _ = next((p, l) for p, l in _all() if l["quirk"] == "renamed")
    tax = p["b"]["tax_id"]
    good = _same(p) | {"evidence": [f"Tax ID: {tax}", p["b"]["notes"][:30]]}
    assert decide(good, p["a"], p["b"])[0] == "MERGE"
    described = _same(p) | {"evidence": ["the same tax ID", "the address is very similar"]}
    assert decide(described, p["a"], p["b"])[0] == "REVIEW"


def test_a_shared_phone_or_office_alone_never_merges_differently_named_businesses():
    # Two businesses run by one owner, or two tenants of one building, can share a phone or an address.
    for p, l in _all():
        if l["quirk"] in ("same_owner", "injection"):
            decision, flags = decide(_same(p), p["a"], p["b"])
            assert decision != "MERGE", p["pair_id"]


def test_an_unsure_model_never_silently_separates_a_true_duplicate():
    for p, l in _all():
        if l["label"] == "SAME":
            out = {"verdict": "UNSURE", "evidence": p["a"]["name"], "confidence": 0.5}
            assert decide(out, p["a"], p["b"])[0] == "REVIEW", (p["pair_id"], l["quirk"])


def test_unsure_on_unrelated_names_keeps_records_apart():
    p, _ = next((p, l) for p, l in _all() if l["quirk"] == "shared_address")
    decision, flags = decide({"verdict": "UNSURE", "evidence": p["a"]["name"], "confidence": 0.5}, p["a"], p["b"])
    assert decision == "KEEP_SEPARATE" and "unsure_but_names_unrelated" in flags
