# Discovery Brief: Prithvi Industrial Supply Customer Master

*Template: Appendix B.1.*

## The situation
Three systems feed the customer master: the ERP, the CRM and the acquired distributor's system. The same customer appears more than once, and a name rule written years ago merges some records that should never have been merged. Sales and finance have stopped trusting the account view.

## What the sponsor asked for
"Use AI to clean up the customer master before we build the seller assistant."

## What we agreed
Matching runs on candidate pairs. The model judges whether two records are the same customer. Code blocks any merge that conflicts with a tax ID or a parent link, and requires a shared hard identifier for every merge. Doubtful pairs go to the data steward. No merge is ever made that the model did not propose.

## Who decides what
| Decision | Who |
| --- | --- |
| Whether two records describe the same customer, with quoted evidence | The model |
| Blockers, shared identifiers, evidence, confidence | Code |
| Doubtful pairs | The data steward |
| The merge itself, in the master | The master-data process, from the approved list |

## Measures of success
- No wrong merge
- At least 85% of true duplicates merged without a person
- No more than 15% of pairs to the steward
