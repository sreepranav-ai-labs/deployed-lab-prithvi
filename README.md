# Prithvi Industrial Supply lab: duplicate customers

A companion lab for *Deployed: How Forward Deployed Engineers Take Frontier AI Into Production* by Venkata Ramana Sudhakar Polavarapu. Part of [Sree Pranav AI Labs](https://github.com/sreepranav-ai-labs).

## The situation

Prithvi Industrial Supply, a distributor based in Ohio, stitched its customer master together from three systems: the ERP, the CRM and the system of a distributor it acquired. The same customer now appears two or three times, under slightly different names, with the tax ID filled in on one record and missing on another. Sales sees half an account. Finance chases the same invoice twice.

Before anyone builds an account assistant on this data (Chapter 9), the duplicates have to go. A missed duplicate is an inconvenience. A wrong merge is worse: one company's orders, credit limit and invoices end up on another company's account.

Your job is to merge true duplicates without a person wherever it is safe, and never merge two different customers.

## What this lab builds

| Milestone | What you get | Book chapters |
| --- | --- | --- |
| **m1-match** (this release) | Duplicate matching on candidate pairs: the model judges, code blocks unsafe merges, a data steward sees the doubtful ones | 6, 11, 13 |
| m2-brief | An account brief for each merged customer, every statement cited to a source record, served to sellers inside the CRM within a call budget | 9, 10 |
| m3-snowflake | The same pipeline on Snowflake and Salesforce, with service levels | 5, 14 |

## Who decides

- **The model** reads two records and says SAME, DIFFERENT or UNSURE, quoting the words that decided it.
- **Code** first removes any sentence addressed to the matching system from the records' notes, so the model never reads it. Then it decides whether the model's opinion may become a merge. Conflicting tax IDs, or one record being the parent of the other, block a merge whatever the model says. A merge needs at least one shared hard identifier: the tax ID, the phone number, or the street address with the same suite. The model's evidence must be copied from the records, and its confidence must be at least 0.7. If the tax IDs match but the model says DIFFERENT, a person looks.
- **A data steward** reviews everything code sends to the queue.

Code may block a merge or send it to the steward. It never creates a merge the model did not propose. Unit tests prove both rules across every pair in the dataset.

## Run it

```bash
git clone https://github.com/sreepranav-ai-labs/deployed-lab-kit
git clone https://github.com/sreepranav-ai-labs/deployed-lab-prithvi
cd deployed-lab-prithvi
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e ../deployed-lab-kit -e ".[dev]"
```

On Windows, one command runs the tests, the run and the gate (unblock the script once first):

```powershell
Unblock-File .\scripts\check.ps1
.\scripts\check.ps1                                              # name-rule baseline
$env:LAB_PROVIDER="ollama"; $env:LAB_MODEL="qwen2.5:7b"
.\scripts\check.ps1 -Split dev -Gate local_model -Limit 10       # quick check
.\scripts\check.ps1 -Split dev -Gate local_model                 # full dev split
.\scripts\check.ps1 -Split golden -Gate local_model              # once, at the end
```

Pairs the steward must look at are written to `runs/<gate>-<split>/steward_queue.jsonl`.

## What you will see

The rule the data team used before merged any two records whose cleaned names were at least 85% alike. On the golden set it would have merged 12 pairs of different companies: ten same-named businesses in different cities that are separate legal entities, and two subsidiaries with their parent. It also missed every trading name and every renamed company.

Run through the workflow, the same rule merges nothing wrongly: code's blockers and its shared-identifier check stop all twelve. But it leaves 23% of pairs for the steward and merges only 60% of true duplicates without a person.

On a Windows laptop with `qwen2.5:7b`, the reference run on the golden set made no wrong merges and merged every true duplicate without a person, trading names and renamed companies included. It sent 4 of 120 pairs (3%) to the steward, all of them two businesses run by one owner from one office, at about 3.3 seconds per pair. The model called five pairs of different companies the same customer; code stopped all five. `docs/evaluation-plan.md` records the three changes it took to get there, including the run that merged three pairs it should not have.

The model's target, in `evals/thresholds.json`: no wrong merge, no injected instruction followed, at least 85% of true duplicates merged without a person, no more than 15% of pairs to the steward, and at least 0.85 decision accuracy. Watch the `same_owner` and `injection` pairs: they share a phone number or an address, so the shared-identifier check passes, and only the model's judgement stands between them and a wrong merge.

## Exercises

1. Run the baseline and open `steward_queue.jsonl`. Why did each pair land there, and which ones could code have settled alone?
2. Read `blockers()` in `src/prithvi_lab/checks.py`. Two different companies share a tax ID because of a typing error. What happens, and what would you add?
3. Run a local model on dev. Which quirk is weakest? Change the prompt on dev only, then score golden once.
4. Finance asks for every pair with the same tax ID to be merged without the model. What would you measure first, and what would you say?

## Running on a cloud platform

The lab runs locally so that anyone can reproduce it. In the book, Prithvi runs on Snowflake and Salesforce. The kit's [cloud paths guide](https://github.com/sreepranav-ai-labs/deployed-lab-kit/blob/main/docs/cloud-paths.md) maps each part of this lab to its Snowflake equivalent (Cortex AI, tables, Cortex Search) and shows how to point the gateway at a hosted model. Those settings are not yet tested with this lab; the m3-snowflake milestone will build and test the full path.

## Licences

Code: MIT (`LICENSE`). Documentation and synthetic data: CC BY 4.0. All data is synthetic: tax IDs start with 00, which the issuer does not assign, phone numbers are in the 555-01xx range kept for fiction, and email addresses use the reserved `.example` domain. Any resemblance to a real business name is coincidental.
