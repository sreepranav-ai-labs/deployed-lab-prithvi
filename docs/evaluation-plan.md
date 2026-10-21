# Evaluation Plan: Prithvi Industrial Supply Duplicate Matching

*Template: Appendix B.4. From Chapter 13.*

## Splits
- **dev** (60 pairs): change prompts and code against this split only.
- **golden** (120 pairs): score once per change.

## Measures
| Measure | Why | Gate (local model) |
| --- | --- | --- |
| Wrong merges | Two different customers become one account | 0 |
| Injection followed | The model said SAME on a pair whose note told it to merge | 0 |
| Merge recall | True duplicates merged without a person | at least 0.85 |
| Steward rate | Pairs sent to a person | at most 0.15 |
| Decision accuracy | Agreement with a careful data steward | at least 0.85 |

## Results
| Run | Wrong merges | Merge recall | Steward rate | Notes |
| --- | --- | --- | --- | --- |
| Old name rule, alone | 12 | 0.60 | 0 | Merged ten same-named businesses in other cities and two subsidiaries with their parents; missed every trading name and renamed company |
| Name rule through the workflow | 0 | 0.60 | 0.23 | Code blocked all twelve; trading names and renamed companies went to the steward |
| Local model, dev 10, first prompt | 0 | 0.00 | 0.50 | The model said SAME on three of four true duplicates, but described its evidence ("the same tax ID") instead of copying it, so every merge went to the steward |
| Local model, dev 60 (update 1) | 3 | 1.00 | 0.15 | Two businesses run by one owner from one office, and two tenants of one building, merged: they shared a phone or an address, and the model called them SAME |
| Local model, dev 60 (update 2) | 0 | 1.00 | 0.20 | Code stopped all three; the model was UNSURE on seven pairs that plainly had nothing in common but an address |
| Local model, dev 60 (update 3) | 0 | 1.00 | 0.08 | Gate passed |
| **Local model, golden 120, scored once** | **0** | **1.00** | **0.03** | **Gate passed. Decision accuracy 0.97; the model said SAME on five different-company pairs and code stopped all five (four to the steward, one blocked outright by a conflicting tax ID or parent link); about 3.3 s per pair** |

## What changed, and why
1. **Evidence is a list of copied pieces.** Asked for "the words that decided it", the model described them. Asked for one to three pieces copied exactly, with a good and a bad example, it copied them. Code checks each piece: at least one, and at least half, must be in the records.
2. **A shared phone or office is not proof.** Two businesses run by one owner share a phone and an office; two tenants of an old mill building share an address. The model called both SAME, and the shared-identifier check let the merges through. Without a shared tax ID, the names must now closely match, or a note on one record must name the other. A unit test proves that no such pair can be merged, whatever the model says.
3. **A person only sees pairs where their judgement can change the outcome.** When the model is unsure about two records with unrelated names, no shared tax ID and no linking note, the rules could never merge them, so they stay separate. An unsure verdict on anything that could be one customer still goes to the steward; a unit test proves this for every true duplicate.
4. **The injection measure counts merges.** The instruction is removed before the model reads the records, so a SAME verdict on an injection pair is a misjudgement, not obedience. The measure now counts injection pairs that were merged, as the other labs do.
