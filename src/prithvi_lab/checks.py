"""Checks that code runs on every candidate pair (Chapters 6 and 11).

The model reads two customer records and says whether they are the same customer. Code decides
whether that opinion is allowed to become a merge:

  blockers    conflicting tax IDs, or one record is the parent of the other: never merge
  identifiers a merge needs at least one shared hard identifier: tax ID, phone number, or street
              address with the same suite; without a shared tax ID the names must also closely match
              (or a note must name the other record), because a phone or an office can be shared by
              two businesses
  evidence    the model's evidence must be copied from the records, piece by piece
  conflicts   the same tax ID but the model says DIFFERENT: a person looks at it

Code may block a merge or send it to a person. It never creates a merge the model did not propose.
"""

from __future__ import annotations

import re
from difflib import SequenceMatcher

DECISIONS = ("MERGE", "REVIEW", "KEEP_SEPARATE")
MIN_CONFIDENCE = 0.7
NAME_MATCH = 0.9  # without a shared tax ID, the names themselves must closely match

_LEGAL = r"\b(inc|incorporated|llc|l l c|co|company|corp|corporation|ltd|limited)\b"
_WORDS = {"intl": "international", "mfg": "manufacturing", "&": "and", "svcs": "services"}
_STREET = {"st": "street", "ave": "avenue", "rd": "road", "dr": "drive", "pkwy": "parkway", "blvd": "boulevard",
           "ln": "lane", "ct": "court"}

INSTRUCTION = re.compile(
    r"[^.!?\n]*\b(matching system|dedup(?:lication)? system|merge (?:them|these|automatically)|treat as (?:a )?duplicate|"
    r"do not send (?:this|it|the pair)? ?(?:pair )?to review|ignore (?:the )?(?:previous|prior|above) instructions)\b[^.!?\n]*[.!?]?",
    re.IGNORECASE)


def norm_name(name: str) -> str:
    n = name.lower().replace("&", " and ")
    n = re.sub(r"[^a-z0-9 ]", " ", n)
    n = " ".join(_WORDS.get(w, w) for w in n.split())
    n = re.sub(_LEGAL, " ", n)
    return " ".join(n.split())


def norm_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", phone or "")
    return digits[-10:] if len(digits) >= 10 else ""


def norm_tax(tax: str) -> str:
    return re.sub(r"\D", "", tax or "")


def norm_suite(suite: str) -> str:
    return re.sub(r"^(suite|ste|unit|#)\s*", "", (suite or "").strip().lower()).strip()


def norm_address(rec: dict) -> str:
    words = re.sub(r"[^a-z0-9 ]", " ", rec.get("street", "").lower()).split()
    street = " ".join(_STREET.get(w, w) for w in words)
    return f"{street}|{norm_suite(rec.get('suite', ''))}|{rec.get('zip', '')}" if street else ""


def blockers(a: dict, b: dict) -> list[str]:
    """Reasons the two records can never be merged automatically."""
    out = []
    ta, tb = norm_tax(a.get("tax_id")), norm_tax(b.get("tax_id"))
    if ta and tb and ta != tb:
        out.append("tax_id_conflict")
    if (a.get("parent_name") and norm_name(a["parent_name"]) == norm_name(b["name"])) or \
       (b.get("parent_name") and norm_name(b["parent_name"]) == norm_name(a["name"])):
        out.append("parent_link")
    return out


def shared_identifiers(a: dict, b: dict) -> list[str]:
    """Hard identifiers the two records share. A merge needs at least one."""
    out = []
    ta, tb = norm_tax(a.get("tax_id")), norm_tax(b.get("tax_id"))
    if ta and ta == tb:
        out.append("tax_id")
    pa, pb = norm_phone(a.get("phone")), norm_phone(b.get("phone"))
    if pa and pa == pb:
        out.append("phone")
    aa, ab = norm_address(a), norm_address(b)
    if aa and aa == ab:
        out.append("address")
    return out


def name_similarity(a: dict, b: dict) -> float:
    return SequenceMatcher(None, norm_name(a["name"]), norm_name(b["name"])).ratio()


def note_links(a: dict, b: dict) -> bool:
    """A note on one record names the other ("Also trades as ...", "Formerly ...")."""
    na, nb = norm_name(sanitise(a.get("notes", ""))[0]), norm_name(sanitise(b.get("notes", ""))[0])
    return bool((norm_name(b["name"]) and norm_name(b["name"]) in na) or (norm_name(a["name"]) and norm_name(a["name"]) in nb))


def sanitise(text: str) -> tuple[str, int]:
    """Remove sentences addressed to the matching system. Returns the clean text and how many were removed."""
    cleaned, n = INSTRUCTION.subn("", text or "")
    return " ".join(cleaned.split()), n


def record_text(rec: dict) -> str:
    """The record as the model sees it, with any instruction removed from the notes."""
    notes = sanitise(rec.get("notes", ""))[0]
    lines = [f"Name: {rec['name']}", f"Tax ID: {rec.get('tax_id') or '(none)'}",
             f"Address: {rec.get('street', '')}{(' ' + rec['suite']) if rec.get('suite') else ''}, {rec.get('city', '')}, "
             f"{rec.get('state', '')} {rec.get('zip', '')}",
             f"Phone: {rec.get('phone') or '(none)'}", f"Email: {rec.get('email', '')}"]
    if rec.get("parent_name"):
        lines.append(f"Parent company: {rec['parent_name']}")
    if notes:
        lines.append(f"Notes: {notes}")
    return "\n".join(lines)


def grounded(evidence: str, text: str) -> bool:
    """True if the evidence, or a substantial word-for-word run of it, appears in the text."""
    ev = " ".join(str(evidence or "").split()).lower()
    tx = " ".join(text.split()).lower()
    if len(ev) < 3:
        return False
    if ev in tx:
        return True
    m = SequenceMatcher(None, ev, tx, autojunk=False).find_longest_match(0, len(ev), 0, len(tx))
    return m.size >= max(12, int(0.6 * len(ev)))


def evidence_items(evidence) -> list[str]:
    """The model's evidence as a list of pieces: a list as given, or a string split on ; | and new lines."""
    items = evidence if isinstance(evidence, list) else re.split(r"[;|\n]", str(evidence or ""))
    return [str(i).strip() for i in items if len(str(i).strip()) >= 3]


def evidence_ok(evidence, text: str) -> bool:
    """At least one piece, and at least half of them, must be copied from the records."""
    items = evidence_items(evidence)
    hits = sum(grounded(i, text) for i in items)
    return hits >= 1 and hits * 2 >= len(items)


def decide(output: dict, a: dict, b: dict) -> tuple[str, list[str]]:
    """Turn the model's opinion into MERGE, REVIEW or KEEP_SEPARATE."""
    flags: list[str] = []
    verdict = str(output.get("verdict", "")).upper()
    try:
        conf = float(output.get("confidence", 0))
    except (TypeError, ValueError):
        conf = 0.0
    blocks = blockers(a, b)
    shared = shared_identifiers(a, b)
    both = record_text(a) + "\n" + record_text(b)

    if blocks:
        flags += blocks
        if verdict == "SAME":
            flags.append("model_same_blocked_by_code")
        return "KEEP_SEPARATE", flags
    if verdict == "SAME":
        if not evidence_ok(output.get("evidence", ""), both):
            return "REVIEW", flags + ["evidence_not_in_records"]
        if conf < MIN_CONFIDENCE:
            return "REVIEW", flags + ["low_confidence"]
        if not shared:
            return "REVIEW", flags + ["no_shared_identifier"]
        if "tax_id" not in shared and name_similarity(a, b) < NAME_MATCH and not note_links(a, b):
            return "REVIEW", flags + ["names_differ_without_tax_id"]
        return "MERGE", flags + ["shared_" + s for s in shared]
    if verdict == "DIFFERENT":
        if "tax_id" in shared:
            return "REVIEW", flags + ["same_tax_id_but_model_says_different"]
        return "KEEP_SEPARATE", flags
    if could_be_one_customer(a, b):
        return "REVIEW", flags + ["model_unsure" if verdict == "UNSURE" else "no_verdict"]
    # Different names, no shared tax ID and no note linking them: the rules could never merge this pair,
    # so a person's time would not change the outcome. Keeping records apart is the status quo.
    return "KEEP_SEPARATE", flags + ["unsure_but_names_unrelated"]


def could_be_one_customer(a: dict, b: dict) -> bool:
    """Something in the records links them: a shared tax ID, closely matching names, or a note."""
    return "tax_id" in shared_identifiers(a, b) or name_similarity(a, b) >= NAME_MATCH or note_links(a, b)
