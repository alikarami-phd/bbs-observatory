# Versioned Protocol & Scale Alignment Table

To eliminate any ambiguity across the pre-registered prospective pilot (`bbs-observatory`) and the companion theoretical paper (Karami, Heydarpour & Mosaddegh 2026, v6.3), the table below specifies the exact scope of each analytical wave:

| Analysis Wave | Document / Package | Baseline Cutoff | Observation Horizon | Baseline Financial Model | Target Outcome & Primary Metric |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Wave 1: Locked 10-Bank Pilot** | `original protocol v1.0; adopted analysis amendment v1.1.3 (12 Dec 2026)` (Zenodo `10.5281/zenodo.25060426`) | Interim evidence cutoff (`2026-12-10T23:59:59Z`; full baseline lock by `2027-03-31`) | 4 Quarters (`2027-04-01` to `2028-03-31`) | `CET1 buffer (bps)` + `4Q deposit growth (%)` + `12M equity return (%)` | Independent human inter-rater agreement (kappa or alpha) + matched Top-3 alert precision/recall & orthogonal two-column Alert Fate ledger |
| **Wave 2: Extended Multi-Year Validation** | Theoretical Paper v6.3, Section 6 (*Retention-Concealment Bifurcation*) | Multi-year historical & prospective matched cohorts | 8 Quarters ($H = 8$) | `CET1` + `LCR` + `uninsured deposit share` | Policy-inclusive adverse supervisory realization $Y_i \in \{0,1\}$ evaluated via out-of-sample strictly proper logarithmic score $S_{\log}(\hat{p}, Y)$ |

## Scale Convention Disambiguation (`bbs-scj` vs. `bbs-observatory`)

| Package | Field Name | Range | Direction | Components |
| :--- | :--- | :---: | :--- | :--- |
| `bbs-scj` | `scj_score` | `0 - 100` | **Higher = Stronger** continuation justification | SCJ strength pillar only |
| `bbs-observatory` | `bbs_scj_score` / `bbs_scj_risk_score` | `0 - 100` | **Higher = Weaker** governance (higher risk) | 4 BBS dimensions (`0-60`) + 8-state SCJ deficit (`0-40`) |

Use the full roster to document coverage and the frozen common-eligible pool for paired metrics. See [the adopted amendment](PROTOCOL_AMENDMENT.md). Report predictive log scores only with probability forecasts estimated on separate data.
