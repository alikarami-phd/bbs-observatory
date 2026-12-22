# BBS-SCJ Global Behavioral Risk Observatory — December 2026 Edition (`v2026.12` / Unified RC1)

[[https://img.shields.io/badge/Live_Observatory-GitHub_Pages-0b6e4f?style=flat-square]](https://alikarami-phd.github.io/bbs-observatory/)
[[https://img.shields.io/badge/DOI-10.5281%2Fzenodo.25060425-1d4ed8?style=flat-square]](https://doi.org/10.5281/zenodo.25060425)
[[https://img.shields.io/badge/Release-v2026.12_(Unified_RC1]-0f172a?style=flat-square)](https://github.com/alikarami-phd/bbs-observatory/releases/tag/v2026.12)

> **Live Interactive Observatory (100% offline in your browser, English & Persian):**  
> **[https://alikarami-phd.github.io/bbs-observatory/](https://alikarami-phd.github.io/bbs-observatory/)**

## Overview

**Version `v2026.12` (Unified RC1, published December 22, 2026)** is the current flagship release of the **BBS-SCJ Global Behavioral Risk Observatory**. It delivers a standalone, bilingual (English LTR / Persian RTL), 100% client-side web application (`index.html` / `BBS-SCJ-Observatory-Unified-RC1.html`) together with a verified supporting audit package (`BBS-SCJ-Observatory-RC1-Supporting-Package.zip`, including `SHA256SUMS.txt` and `observatory_universal_ingestor.py`).

This release builds on the parent open-source engine [`bbs-scj` v2.0.0](https://github.com/alikarami-phd/bbs-scj) (Zenodo Concept DOI: `10.5281/zenodo.25021020`) and supersedes the earlier `v1.1.3` pilot layout while retaining the original Python 3.10+ package in `src/bbs_observatory/` for backward reproducibility.

## Key Features & Empirical Benchmarks (`v2026.12`)

- **Dual-Path Offline Data Ingestion:** Direct local parsing of `.xlsx`, `.docx`, `.csv`, `.tsv`, `.json`, `.txt`, and standard text `.pdf` files plus smart raw-text paste — feeding both the Financial Bank Screener and the 9-Module Behavioral Ledger with zero external data transmission.
- **Guided Monitoring Wizard & Bilingual Interface:** Step-by-step indicator guidance with full English/Persian switching and mobile-responsive layout.
- **Financial Early-Warning Audit (`BBS-5-vs-GB-Audit.csv`, 38 scenarios):** At a `0.5%` alert cap, `Combo`/`v5` retain `26/32` events (`98.99%` of assets, 0–12m) and `36/42` events (`98.85%` of assets vs. `4.33%` for GB, `p = 0.0039`, 0–24m); `v5` added `0` detections over `Combo` across `590–661` swaps.
- **Enforcement & Self-Correction Ledger (`timing_by_docket.csv`, 52 official FDIC orders, 2016–2025):** Includes the transparent self-correction of `FDIC-24-0063b` (`CERT 15519` → `Citizens State Bank`, Buffalo TX, `CERT 12501`), raising `4.3 Core` ≥90-day recall on 26 prudential orders to `88.46%` (`23/26`). Among 12 banks starting below their leverage target, `11/12` had a ≥90-day Core warning, `3/12` (`25.00%`) met target at observation 1, and `2/12` (`16.67%`) sustained it across both checkpoints.

## Pre-Registered 12-Quarter Prospective Calendar (`RC1 / F1`)

- **Local `FQ3` Hash Lock:** `2026-12-21`
- **First Prospective Baseline:** `2026-12-31`
- **First `F1` Decision:** `2027-03-01`
- **Last `F1` Decision:** `2029-11-29`
- **ED&O Evaluation:** `2031-05-29`
- **Failure Evaluation:** `2032-05-29`

## Archived Companion Python Package (`v1.1.3`)

The `src/bbs_observatory/`, `protocol/`, and `tests/` directories preserve the earlier zero-dependency Python 3.10+ companion package (`v1.1.3`, Zenodo DOI `10.5281/zenodo.25115805`) implementing the initial 10-bank 4-quarter pilot specification (baseline `2027-03-31`, observation window `2027-04-01` to `2028-03-31`), including zero-lookahead schema guards, human-in-the-loop candidate passage screening, and the 8-state 0–100 BBS/SCJ scoring rubric. It is kept intact here for full historical reproducibility.

## Authors, Citation & Attribution

**Authors:**  
- **Ali Karami** ([ORCID: 0009-0009-7251-4194](https://orcid.org/0009-0009-7251-4194)) — Central Bank of Iran  
- **Soroush Heydarpour** — Central Bank of Iran  
- **Fatemeh Mosadegh** — Central Bank of Iran  

**How to Cite:**  
Use GitHub's **Cite this repository** button (`CITATION.cff`) or cite the permanent Zenodo Concept DOI:  
> Karami, A., Heydarpour, S., & Mosadegh, F. (2026). *BBS-SCJ Global Behavioral Risk Observatory — December 2026 Edition (Unified RC1)* (Version v2026.12). Zenodo. https://doi.org/10.5281/zenodo.25060425

Attribution to the authors and DOI is required for any academic, analytical, or derivative use under the repository license.

*Disclaimer: This repository is an independent academic research instrument analyzing public filings. It does not constitute investment advice, credit ratings, or official positions of the Central Bank of Iran.*
