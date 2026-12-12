# Amendment to the matched-alert comparison

**Version 1.1.3 | Adopted 12 December 2026 | Author-approved prospective amendment**

This document records a prospective amendment to section 5.2 of the supplied version 1.0 protocol, approved and adopted by the authors (Ali Karami, Soroush Heydarpour, and Fatemeh Mosaddegh) on 12 December 2026 prior to prospective scoring or horizon outcomes. Public deposit of this release with its timestamp establishes prospective registration alongside the original protocol. Report prior access to scores or outcomes, the adoption date (12 December 2026), and the software version alongside any study that uses this rule. Keep previously locked outputs identifiable by version.

## Study population and evidence dates

Retain the original ten bank IDs and both outcome/status columns. The December 10, 2026 23:59:59 UTC evidence snapshot is an interim coding exercise. The registered baseline in the supplied PDF closes on March 31, 2027. Record the evidence cutoff and public availability for every scored input. For the official pilot the four-quarter observation window is April 1, 2027 through March 31, 2028 and final data lock is May 31, 2028. Score the protocol's four outcome families and distinguish interim remediation from horizon outcomes. Keep independent coding records and adjudications.

## Lock eligibility before ranking or seeing outcomes

For the primary comparison set K=3, behavioral weight 0.50 and minimum observed financial fields 2 of 3 (CET1 buffer, four-quarter deposit growth and twelve-month equity return). A bank enters **both** rankings only if it meets this requirement and has an observed behavioral score in [0,100]. Distinguish a verified zero from missing evidence. If fewer than three banks qualify, record that the primary comparison could not be computed. Do not lower K or impute behavioral eligibility. Weight zero is available for diagnostics and requires financial coverage alone.

Fit all medians, means and population standard deviations on the common pool alone. Fill a missing financial value with its pool median. A wholly missing or constant column contributes zero standardized risk to every member. The baseline averages the three sign-inverted financial z-scores. The augmented index is 0.50 times baseline plus 0.50 times the behavioral z-score. Rank in descending full-precision index order, then by lower observed CET1 buffer (missing last), then by bank ID. Display scores to six decimals. Earlier versions used rounded indices during selection, so historical near-ties can change.

## Lock and report

Archive the original roster, parameters, eligibility IDs, exclusion reasons, input data, both alert lists and the software version with the baseline record. Exclusions have null index values and both alert flags false. The full ledger separately lists the financially eligible population. This reports potential operational coverage lost because behavioral evidence is missing.

At horizon close pass outcomes for the full roster and the frozen common pool plus both locked alert lists to the evaluator. Primary precision, recall and incremental true positives refer to the common pool. Publish full-roster event and exclusion counts alongside them. The 1.1.x numeric API uses 0.0 for recall when there are zero eligible events. When recall_defined is false, report recall and its change as undefined. Counts describe a ten-bank pilot. They do not establish forecasting validity in other populations.

## Reproduce the comparison

Run the following with the installed package. The example uses fabricated observations.

```python
from bbs_observatory import BankBaselineMetrics, ForecastOutcome
from bbs_observatory import rank_and_select_top_k, evaluate_matched_alert_comparison

banks = [BankBaselineMetrics(f"B{i}", f"Bank {i}", 100+10*i, i, i,
                             None if i == 1 else 50) for i in range(1, 11)]
lock = rank_and_select_top_k(banks, 3)
base = lock["baseline_alerted_bank_ids"]
aug = lock["bbs_scj_alerted_bank_ids"]
assert base == aug == ["B2", "B3", "B4"]

outcomes = [ForecastOutcome(b.bank_id, b.institution_name, b.bank_id in {"B1", "B2"},
                            b.bank_id in base, b.bank_id in aug) for b in banks]
scorecard = evaluate_matched_alert_comparison(
    outcomes, expected_bank_ids=[b.bank_id for b in banks],
    expected_baseline_alert_ids=base, expected_bbs_scj_alert_ids=aug,
    common_eligible_bank_ids=lock["common_eligible_bank_ids"])
assert scorecard["roster_size"] == 10 and scorecard["sample_size"] == 9
assert scorecard["full_roster_adverse_events"] == 2
assert scorecard["total_adverse_events"] == 1
```
