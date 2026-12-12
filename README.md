# bbs-observatory (Version 1.1.3)

**Pre-Registered Global Behavioral Risk Observatory — Candidate Passage Screener, 8-State 0–100 BBS/SCJ Scoring Rubric, Orthogonal Alert Fate Ledger, and Roster-Locked Prospective Evaluator**

`bbs-observatory` is the zero-dependency Python 3.10+ companion package to [`bbs-scj v2.0.0`](https://github.com/alikarami-phd/bbs-scj) (Zenodo Concept DOI: `10.5281/zenodo.25021020`). It operationalizes the pre-registered prospective pilot (10 publicly listed US and European banks) with:
- **Baseline Cutoff & Publication:** March 31, 2027
- **Exact 4-Quarter Observation Window:** April 1, 2027 – March 31, 2028 (enforced programmatically via `exact_four_quarter_horizon()`)
- **Final Data-Lock & Scorecard Publication:** May 31, 2028 (61-day post-quarter filing buffer accommodating 40/45-day SEC Form 10-Q and EU Pillar 3 lags)

## Core Methodological Safeguards

1. **Zero Lookahead Bias & Separate Follow-Up Evidence (`schema.py`):** Baseline `documents` enforce `public_availability_date <= assessment_date` (`LookaheadBiasError`), while `post_alert_documents` stores auditable follow-up filings (e.g., June 2027 Form 8-K remediation proof) strictly dated after `assessment_date`.
2. **Human-in-the-Loop Candidate Passage Screener (`extractor.py`):** Equipped with a resolution/termination filter, bidirectional negation guard (covering both negated breaches and candid admissions of missing stop-loss/review controls), domain-scoped guardrail binding (`equity/equities trading` vs. `CRE`), and separate disclosure transparency tiers (`T1/T2/T3`).
3. **Unambiguous 8-State 0–100 Behavioral Score (`compute_bbs_scj_score`):** `15 pts` per verified active BBS dimension (`LOI`, `CRD`, `V_WR`, `tau_IS`; max `60 pts`) + additive SCJ deficit across 3 binary pillars (`not has_rationale`: `+10`, `not has_stop_loss`: `+15`, `not has_review_date`: `+15`; max `40 pts`), completely decoupled from disclosure candor.
4. **Orthogonal Two-Column Alert Fate Ledger (`schema.py`):** Separates `interim_review_status` (`NONE_OPEN`, `POST_ALERT_REMEDIATION`, `INITIAL_ASSESSMENT_ERROR`) from `horizon_outcome_status` (`PENDING_HORIZON`, `CONFIRMED_ADVERSE_EVENT`, `NO_ADVERSE_EVENT`).
5. **Deterministic Top-K Ranking & Roster-Locked Evaluation (`evaluator.py`):** `rank_and_select_top_k()` with median imputation and deterministic tie-breaking, plus locked 10-bank roster and locked Top-3 alert-set verification in `evaluate_matched_alert_comparison()`.

## Install and reproduce

Use Python 3.10 or later. From the extracted project root run:

```sh
python -m pip install .
bbs-obs --version
bbs-obs --pilot-roster
python -m pip install ".[dev]"
python -m pytest -q
```

Version 1.1.3 uses the same eligible banks for both indices and their standardization. The ranking output preserves a full-roster ledger and records missing fields, exclusions and the eligible bank IDs. A bank outside the common pool has null index values. Callers evaluating horizon outcomes can supply the frozen common IDs along with the full roster and locked alerts. See [the adopted amendment (12 December 2026) and worked Python example](PROTOCOL_AMENDMENT.md) for formulas, dates, scorecard denominators and migration of 1.1.2 analyses. The original protocol and the formatted author-adopted amendment are included in `protocol/`. The distribution ZIP also contains an installable wheel in `dist/`. An offline installation can use `python -m pip install --no-index dist/bbs_observatory-1.1.3-py3-none-any.whl`.

## License

MIT License — Ali Karami, Ph.D. (ORCID: `0009-0009-7251-4194`), Soroush Heydarpour, and Fatemeh Mosaddegh (2026).

## Protocol & Scale Alignment
See `PROTOCOL_ALIGNMENT.md` for the explicit Wave 1 vs. Wave 2 specification table and the scale-direction distinction between `bbs-observatory` (`bbs_scj_score`, higher = weaker) and `bbs-scj` (`scj_score`, higher = stronger).
