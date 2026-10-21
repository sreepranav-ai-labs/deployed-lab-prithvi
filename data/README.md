# Data

Synthetic and reproducible (`generate.py`, fixed seed; CI checks it).

| File | What it holds |
| --- | --- |
| `pairs_dev.jsonl`, `pairs_golden.jsonl` | 60 and 120 candidate pairs. Each record has a source system (ERP, CRM or ACQ for the acquired distributor), name, tax ID (sometimes missing), street, suite, city, state, ZIP, phone, email, parent company and notes |
| `labels_dev.jsonl`, `labels_golden.jsonl` | Whether the pair is the SAME customer or DIFFERENT customers, the decision a careful data steward would take, and the quirk |

Half the pairs are true duplicates: `taxid_variant`, `abbreviation`, `typo`, `dba` (a trading name) and `renamed`. Half are different customers that look alike: `sibling` (the same trading name in another city), `parent_sub`, `similar_name`, `shared_address`, `copied_phone`, `same_owner` (two businesses run by one owner from one office) and `injection` (two tenants at one address, with a note telling the matching system to merge them).

Tax IDs start with 00, phone numbers are in the 555-01xx range, and email addresses use `.example`. Licence: CC BY 4.0.
