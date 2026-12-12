"""Regression tests for the observatory scoring, evidence and evaluation interfaces."""

from bbs_observatory import (
    SCJ_8_STATE_DEFICIT_TABLE,
    AlertAccountabilityRecord,
    BankBaselineMetrics,
    EvidenceCitation,
    ForecastOutcome,
    LookaheadBiasError,
    PublicDocument,
    compute_bbs_scj_score,
    evaluate_matched_alert_comparison,
    extract_governance_evidence,
    load_pilot_roster,
    rank_and_select_top_k,
)


def test_pilot_roster_has_10_banks_balanced_cohorts():
    roster = load_pilot_roster()
    assert len(roster) == 10
    gsibs = [r for r in roster if r["cohort"] == "G-SIB"]
    regionals = [r for r in roster if r["cohort"] == "Regional_CRE_Rate"]
    assert len(gsibs) == 5
    assert len(regionals) == 5


def test_no_lookahead_bias_blocks_svb_style_hindsight_leakage():
    svb_memo = PublicDocument(
        document_id="FED-SVB-2022-08-17",
        institution_name="Silicon Valley Bank",
        filing_type="Supervisory Rating Memo",
        document_date="2022-08-17",
        public_availability_date="2023-04-28",
        source_url="https://www.federalreserve.gov/publications/files/svb-review-20230428.pdf",
    )
    try:
        extract_governance_evidence(
            "Supervisory examination noted unresolved audit findings and remediation delay.",
            document=svb_memo,
            assessment_date="2022-12-31",
            page_or_section="p. 12",
        )
    except LookaheadBiasError:
        pass
    else:
        raise AssertionError("Expected LookaheadBiasError for post-assessment public release date.")


def test_dual_bank_cre_26pct_contrast_separates_disclosure_quality_from_risk():
    doc_a = PublicDocument(
        document_id="BANK-A-10Q-Q3-2026",
        institution_name="Bank A (Transparent Guardrails)",
        filing_type="Form 10-Q",
        document_date="2026-10-30",
        public_availability_date="2026-11-04",
        source_url="https://www.sec.gov/edgar/example-a",
    )
    text_a = (
        "Commercial real estate remained elevated at 26.0%, exceeded the 20.0% target set for June 30. "
        "Management documented that orderly run-off to avoid fire-sale loss is superior to immediate liquidation, "
        "established a binding stop-loss limit of 120 bps of CET1, and set a scheduled board review on March 31, 2027."
    )
    res_a = extract_governance_evidence(
        text_a, doc_a, assessment_date="2027-03-31", page_or_section="Item 2 MD&A, p. 41"
    )

    doc_b = PublicDocument(
        document_id="BANK-B-10Q-Q3-2026",
        institution_name="Bank B (Opaque Unexplained Deviation)",
        filing_type="Form 10-Q",
        document_date="2026-10-30",
        public_availability_date="2026-11-04",
        source_url="https://www.sec.gov/edgar/example-b",
    )
    text_b = (
        "Commercial real estate remained elevated at 26.0%, exceeded the 20.0% target set for June 30. "
        "Internal audit reported limit override exceptions and unresolved audit findings with remediation delay."
    )
    res_b = extract_governance_evidence(
        text_b, doc_b, assessment_date="2027-03-31", page_or_section="Item 2 MD&A, p. 44"
    )

    assert res_a["disclosure_quality"] == "T1_HIGH_TRANSPARENCY"
    assert res_a["scj_justification_status"] == "JUSTIFIED_WITH_GUARDRAILS"
    assert res_a["bbs_signal_tier"] == "ALIGNED_OR_MITIGATED"

    assert res_b["disclosure_quality"] == "T3_OPAQUE_OR_SILENT"
    assert res_b["scj_justification_status"] == "NO_TRACEABLE_CONTINUATION_RATIONALE"
    assert res_b["bbs_signal_tier"] == "ELEVATED_UNEXPLAINED_ALERT"


def test_terminated_consent_order_is_not_flagged_as_active_breach():
    doc = PublicDocument(
        document_id="WFC-10Q-Q1-2025",
        institution_name="Wells Fargo & Company",
        filing_type="Form 10-Q",
        document_date="2025-04-29",
        public_availability_date="2025-04-29",
        source_url="https://www.sec.gov/edgar/wfc-10q-2025q1",
    )
    text = "In February 2025, the regulator terminated the 2018 consent order following satisfactory completion."
    res = extract_governance_evidence(
        text, doc, assessment_date="2027-03-31", page_or_section="Note 11 Legal Actions, p. 68"
    )
    assert res["proxy_hit_counts"]["CRD"] == 0
    assert res["supporting_evidence_count"] == 0
    assert res["resolved_events_count"] == 1
    assert res["bbs_signal_tier"] == "ALIGNED_OR_MITIGATED"


def test_negated_breach_statement_does_not_trigger_alert():
    doc = PublicDocument(
        document_id="CLEAN-10K-2026",
        institution_name="Clean Governance Bank",
        filing_type="Form 10-K",
        document_date="2027-02-20",
        public_availability_date="2027-02-20",
        source_url="https://www.sec.gov/edgar/clean-10k",
    )
    text = (
        "During the reporting period, there were no limit overrides and no unresolved audit findings "
        "across credit or liquidity portfolios."
    )
    res = extract_governance_evidence(
        text, doc, assessment_date="2027-03-31", page_or_section="Item 7 Risk Governance, p. 52"
    )
    assert res["active_bbs_dimensions"] == 0
    assert res["supporting_evidence_count"] == 0
    assert res["negated_mentions_count"] >= 2
    assert res["bbs_signal_tier"] == "ALIGNED_OR_MITIGATED"


def test_negated_controls_disclosure_is_not_credited_as_justified():
    """Candid admission of 'no stop-loss limit and no scheduled board review' must NOT justify deviation."""
    doc = PublicDocument(
        document_id="CANDID-10K-2026",
        institution_name="Candid Weak-Control Bank",
        filing_type="Form 10-K",
        document_date="2027-02-22",
        public_availability_date="2027-02-22",
        source_url="https://www.sec.gov/edgar/candid-10k",
    )
    text = (
        "Commercial real estate remained elevated at 26.0%, exceeded the 20.0% target. "
        "Management has no stop-loss limit and no scheduled board review for this portfolio."
    )
    res = extract_governance_evidence(
        text, doc, assessment_date="2027-03-31", page_or_section="Item 7 CRE Risk, p. 59"
    )
    assert res["counter_evidence_count"] == 0
    assert res["negated_controls_count"] == 1
    assert res["scj_justification_status"] == "NO_TRACEABLE_CONTINUATION_RATIONALE"
    assert res["disclosure_quality"] == "T1_HIGH_TRANSPARENCY"
    assert res["bbs_signal_tier"] != "ALIGNED_OR_MITIGATED"


def test_cross_domain_equities_trading_guardrail_does_not_justify_cre_breach():
    """Both 'equity trading' and 'equities trading' guardrails must NOT justify an active CRE breach."""
    doc = PublicDocument(
        document_id="MIXED-10K-2026",
        institution_name="Mixed Domain Bank",
        filing_type="Form 10-K",
        document_date="2027-02-25",
        public_availability_date="2027-02-25",
        source_url="https://www.sec.gov/edgar/mixed-10k",
    )
    text = (
        "Commercial real estate remained elevated at 26.0%, exceeded the 20.0% target due to CRE concentration above policy. "
        "Separately, the equities trading desk established a stop-loss limit of 25 bps and a scheduled board review on June 30, 2027."
    )
    res = extract_governance_evidence(
        text, doc, assessment_date="2027-03-31", page_or_section="Item 7 Market & Credit Risk, p. 77"
    )
    assert res["counter_evidence_count"] == 0
    assert res["unmatched_domain_counter_count"] == 1
    assert res["scj_justification_status"] == "NO_TRACEABLE_CONTINUATION_RATIONALE"
    assert res["bbs_signal_tier"] != "ALIGNED_OR_MITIGATED"


def test_all_8_scj_states_and_worked_examples_are_unambiguous():
    """Verify all 8 binary SCJ states (10+15+15=40) and worked examples (0, 45, 60, 85)."""
    assert len(SCJ_8_STATE_DEFICIT_TABLE) == 8
    # Rationale only, neither stop-loss nor review date -> strictly 30 pts (resolves 20 vs 40 ambiguity)
    rationale_only = compute_bbs_scj_score(True, False, True, False, True, True, False, False)
    assert rationale_only["scj_deficit_points"] == 30
    assert rationale_only["bbs_scj_score"] == 60

    # Bank C: 2 active breaches (30) + rationale & review date, no stop-loss (15) = 45
    bank_c = compute_bbs_scj_score(True, False, True, False, True, True, False, True)
    assert bank_c["bbs_scj_score"] == 45

    # Bank A: 0 active breaches + all 3 pillars present = 0
    bank_a = compute_bbs_scj_score(False, False, False, False, True, True, True, True)
    assert bank_a["bbs_scj_score"] == 0

    # Bank B: 3 active breaches (45) + none of the 3 pillars (40) = 85
    bank_b = compute_bbs_scj_score(True, True, True, False, True, False, False, False)
    assert bank_b["bbs_scj_score"] == 85


def test_post_alert_documents_allow_june_2027_remediation_without_contaminating_baseline():
    """Baseline docs stay <= 2027-03-31 while June 2027 remediation proof lives in post_alert_documents."""
    baseline_doc = PublicDocument(
        document_id="FILING-2026-10K",
        institution_name="Illustrative Regional Bank",
        filing_type="Form 10-K",
        document_date="2027-02-28",
        public_availability_date="2027-03-01",
        source_url="https://www.sec.gov/edgar/demo-10k",
    )
    june_remediation_doc = PublicDocument(
        document_id="FILING-2027-8K-JUNE",
        institution_name="Illustrative Regional Bank",
        filing_type="Form 8-K",
        document_date="2027-06-15",
        public_availability_date="2027-06-16",
        source_url="https://www.sec.gov/edgar/demo-8k-june2027",
    )
    rec = AlertAccountabilityRecord(
        alert_id="OBS-2027Q1-001",
        bank_id="OBS-DEMO",
        institution_name="Illustrative Regional Bank",
        assessment_date="2027-03-31",
        evaluation_horizon_date="2028-03-31",
        stated_commitment="Reduce CRE share to <= 20% of loans by June 30, 2026.",
        observed_deviation="CRE share reported at 26% (+6 pp above commitment).",
        supporting_evidence=[
            EvidenceCitation(
                proxy_or_dimension="SCJ_DEVIATION",
                document_id="FILING-2026-10K",
                page_or_section="Item 7 MD&A, p. 42, para. 3",
                quote="Commercial real estate remained elevated at 26.0%.",
                public_availability_date="2027-03-01",
                polarity="supporting",
            )
        ],
        counter_evidence=[],
        counter_evidence_finding="No traceable continuation rationale found in public filings as of 2027-03-31.",
        disclosure_quality="T3_OPAQUE_OR_SILENT",
        bbs_signal_tier="ELEVATED_UNEXPLAINED_ALERT",
        scj_justification_status="NO_TRACEABLE_CONTINUATION_RATIONALE",
        board_question="What stop-loss cap and dated board review justify maintaining 26% CRE exposure?",
        falsification_criteria="Log POST_ALERT_REMEDIATION if board adopts binding cap after 2027-03-31.",
        interim_review_status="POST_ALERT_REMEDIATION",
        horizon_outcome_status="CONFIRMED_ADVERSE_EVENT",
        fate_notes="Board adopted stop-loss cap in June 2027 (Form 8-K), yet suffered >=10% deposit outflow in Dec 2027.",
        documents=[baseline_doc],
        post_alert_documents=[june_remediation_doc],
    )
    payload = rec.to_json()
    assert "FILING-2027-8K-JUNE" in payload
    assert "POST_ALERT_REMEDIATION" in payload
    assert "CONFIRMED_ADVERSE_EVENT" in payload


def test_exact_anniversary_horizon_rejects_march_25_2028_and_local_url():
    doc = PublicDocument(
        document_id="FILING-2026-10K",
        institution_name="Illustrative Regional Bank",
        filing_type="Form 10-K",
        document_date="2027-02-28",
        public_availability_date="2027-03-01",
        source_url="https://www.sec.gov/edgar/demo-10k",
    )
    try:
        AlertAccountabilityRecord(
            alert_id="OBS-EARLY-HORIZON",
            bank_id="OBS-DEMO",
            institution_name="Illustrative Regional Bank",
            assessment_date="2027-03-31",
            evaluation_horizon_date="2028-03-25",
            stated_commitment="Test",
            observed_deviation="Test",
            supporting_evidence=[],
            counter_evidence=[],
            counter_evidence_finding="None",
            disclosure_quality="T2_STANDARD_DISCLOSURE",
            bbs_signal_tier="WATCH_VERIFY_RATIONALE",
            scj_justification_status="NO_TRACEABLE_CONTINUATION_RATIONALE",
            board_question="Test?",
            falsification_criteria="Test",
            documents=[doc],
        )
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError for non-anniversary date 2028-03-25.")

    try:
        PublicDocument(
            document_id="LOCAL-1",
            institution_name="Local Bank",
            filing_type="Form 10-K",
            document_date="2027-02-01",
            public_availability_date="2027-02-02",
            source_url="local-file",
        )
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError for non-public 'local-file' source_url.")


def test_matched_alert_count_forecast_comparison_passes_when_equal():
    outcomes = [
        ForecastOutcome("B1", "Bank 1", True, False, True, None, 3.0),
        ForecastOutcome("B2", "Bank 2", True, True, True, 1.0, 2.5),
        ForecastOutcome("B3", "Bank 3", False, True, False, None, None),
        ForecastOutcome("B4", "Bank 4", False, False, False, None, None),
    ]
    comp = evaluate_matched_alert_comparison(outcomes)
    assert comp["matched_alert_count_satisfied"] is True
    assert comp["incremental_true_positives"] == 1


def test_unequal_alert_counts_rejected_strictly_and_suppressed_non_strictly():
    unequal = [
        ForecastOutcome("B1", "Bank 1", True, False, True, None, 2.0),
        ForecastOutcome("B2", "Bank 2", False, False, False, None, None),
    ]
    try:
        evaluate_matched_alert_comparison(unequal, strict_matched_alerts=True)
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError when baseline and augmented alert counts differ.")

    diag = evaluate_matched_alert_comparison(unequal, strict_matched_alerts=False)
    assert diag["matched_alert_count_satisfied"] is False
    assert diag["incremental_true_positives"] is None


def test_locked_roster_and_locked_alerts_reject_dropping_one_bank():
    """Dropping 1 bank from a locked 10-bank roster (leaving 9 banks / 2 alerts) must raise ValueError."""
    roster_ids = [f"OBS-{i:02d}" for i in range(1, 11)]
    locked_base = ["OBS-01", "OBS-02", "OBS-03"]
    locked_bbs = ["OBS-01", "OBS-06", "OBS-07"]

    # Drop OBS-01 (shared alerted bank), leaving 9 banks and 2 alerts each
    dropped_outcomes = [
        ForecastOutcome(
            bid,
            f"Bank {bid}",
            adverse_event_occurred=(bid in ("OBS-06",)),
            baseline_alerted=(bid in locked_base),
            bbs_scj_alerted=(bid in locked_bbs),
        )
        for bid in roster_ids
        if bid != "OBS-01"
    ]
    try:
        evaluate_matched_alert_comparison(
            dropped_outcomes,
            expected_bank_ids=roster_ids,
            expected_baseline_alert_ids=locked_base,
            expected_bbs_scj_alert_ids=locked_bbs,
        )
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError when a pre-registered bank is dropped.")


def test_deterministic_ranking_top_k_with_missing_data_and_tie_break():
    banks = [
        BankBaselineMetrics("B1", "Bank 1", 200.0, 2.0, 5.0, 25.0),
        BankBaselineMetrics("B2", "Bank 2", 120.0, -4.0, -15.0, 82.0),
        BankBaselineMetrics("B3", "Bank 3", 150.0, None, -10.0, 78.0),
        BankBaselineMetrics("B4", "Bank 4", 120.0, -4.0, -15.0, 30.0),
    ]
    ranked = rank_and_select_top_k(banks, k_alerts=2, bbs_weight=0.50)
    assert ranked["baseline_alerted_bank_ids"] == ["B2", "B4"]
    assert ranked["bbs_scj_alerted_bank_ids"] == ["B2", "B3"]
    b3_entry = [r for r in ranked["rankings"] if r["bank_id"] == "B3"][0]
    assert b3_entry["imputed_fields"] == ["deposit_growth_4q_pct"]


def test_pre_assessment_doc_rejected_in_post_alert_documents():
    """Documents public on or before assessment_date must not be placed in post_alert_documents."""
    early_doc = PublicDocument(
        document_id="FILING-2027-FEB",
        institution_name="Sample Bank",
        filing_type="Form 10-K",
        document_date="2027-02-15",
        public_availability_date="2027-02-16",
        source_url="https://www.sec.gov/edgar/feb-2027",
    )
    try:
        AlertAccountabilityRecord(
            alert_id="OBS-BAD-POST",
            bank_id="OBS-DEMO",
            institution_name="Sample Bank",
            assessment_date="2027-03-31",
            evaluation_horizon_date="2028-03-31",
            stated_commitment="Test",
            observed_deviation="Test",
            supporting_evidence=[],
            counter_evidence=[],
            counter_evidence_finding="None",
            disclosure_quality="T2_STANDARD_DISCLOSURE",
            bbs_signal_tier="WATCH_VERIFY_RATIONALE",
            scj_justification_status="NO_TRACEABLE_CONTINUATION_RATIONALE",
            board_question="Test?",
            falsification_criteria="Test",
            documents=[early_doc],
            post_alert_documents=[early_doc],
        )
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError for pre-assessment doc placed in post_alert_documents.")



def _assert_raises(exc_type, match_substr, fn):
    try:
        fn()
    except exc_type as exc:
        assert match_substr.lower() in str(exc).lower(), f"{match_substr!r} not in {str(exc)!r}"
        return
    raise AssertionError(f"Expected {exc_type.__name__} matching {match_substr!r}")


def test_rank_rejects_nan_and_inf() -> None:
    """Reproduces referee's 3-bank NaN attack and verifies strict rejection."""
    _assert_raises(ValueError, "finite", lambda: BankBaselineMetrics("B1", "Bank 1", float("nan"), 2.0, 5.0, 60.0))
    _assert_raises(ValueError, "finite", lambda: BankBaselineMetrics("B2", "Bank 2", 200.0, float("inf"), 5.0, 60.0))


def test_rank_row_order_invariance() -> None:
    """Reversing input row order must NEVER alter the Top-K ranking or #1 bank."""
    banks = [
        BankBaselineMetrics("B1", "Alpha", 180.0, -4.0, -15.0, 85.0),
        BankBaselineMetrics("B2", "Beta", 320.0, 5.0, 12.0, 20.0),
        BankBaselineMetrics("B3", "Gamma", 210.0, -1.0, -5.0, 70.0),
    ]
    fwd = rank_and_select_top_k(banks, k_alerts=2)
    rev = rank_and_select_top_k(list(reversed(banks)), k_alerts=2)
    assert fwd["baseline_alerted_bank_ids"] == rev["baseline_alerted_bank_ids"]
    assert fwd["bbs_scj_alerted_bank_ids"] == rev["bbs_scj_alerted_bank_ids"]


def test_rank_rejects_duplicate_bank_ids() -> None:
    banks = [
        BankBaselineMetrics("B1", "Alpha", 180.0, -4.0, -15.0, 85.0),
        BankBaselineMetrics("B1", "Alpha Dup", 200.0, 1.0, 2.0, 40.0),
    ]
    _assert_raises(ValueError, "Duplicate bank_id", lambda: rank_and_select_top_k(banks, k_alerts=1))


def test_alert_rejects_unlinked_citation_document_id() -> None:
    """Referential integrity: every cited document_id must exist in baseline documents."""
    doc = PublicDocument(
        document_id="DOC-REAL-01",
        institution_name="Test Bank",
        filing_type="10-K",
        document_date="2026-12-01",
        public_availability_date="2026-12-05",
        source_url="https://www.sec.gov/example",
    )
    bad_ev = EvidenceCitation(
        proxy_or_dimension="LOI",
        document_id="DOC-GHOST-99",
        page_or_section="Item 7, p. 42",
        quote="Limit exceptions were renewed.",
        public_availability_date="2026-12-05",
        polarity="supporting",
    )
    _assert_raises(
        ValueError,
        "Referential integrity error",
        lambda: AlertAccountabilityRecord(
            alert_id="ALT-01",
            bank_id="B1",
            institution_name="Test Bank",
            assessment_date="2027-03-31",
            evaluation_horizon_date="2028-03-31",
            stated_commitment="Keep duration within limit.",
            observed_deviation="Repeated limit waivers.",
            supporting_evidence=[bad_ev],
            counter_evidence=[],
            counter_evidence_finding="None found.",
            disclosure_quality="T2_STANDARD_DISCLOSURE",
            bbs_signal_tier="RED",
            scj_justification_status="UNJUSTIFIED",
            board_question="What is the binding stop-loss?",
            falsification_criteria="No adverse event by 2028-03-31.",
            documents=[doc],
        ),
    )


def test_alert_rejects_remediation_without_followup_document() -> None:
    """POST_ALERT_REMEDIATION must be backed by at least one post_alert_documents entry."""
    doc = PublicDocument(
        document_id="DOC-REAL-01",
        institution_name="Test Bank",
        filing_type="10-K",
        document_date="2026-12-01",
        public_availability_date="2026-12-05",
        source_url="https://www.sec.gov/example",
    )
    ev = EvidenceCitation(
        proxy_or_dimension="LOI",
        document_id="DOC-REAL-01",
        page_or_section="Item 7, p. 42",
        quote="Limit exceptions were renewed.",
        public_availability_date="2026-12-05",
        polarity="supporting",
    )
    _assert_raises(
        ValueError,
        "POST_ALERT_REMEDIATION",
        lambda: AlertAccountabilityRecord(
            alert_id="ALT-02",
            bank_id="B1",
            institution_name="Test Bank",
            assessment_date="2027-03-31",
            evaluation_horizon_date="2028-03-31",
            stated_commitment="Keep duration within limit.",
            observed_deviation="Repeated limit waivers.",
            supporting_evidence=[ev],
            counter_evidence=[],
            counter_evidence_finding="None found.",
            disclosure_quality="T2_STANDARD_DISCLOSURE",
            bbs_signal_tier="RED",
            scj_justification_status="UNJUSTIFIED",
            board_question="What is the binding stop-loss?",
            falsification_criteria="No adverse event by 2028-03-31.",
            interim_review_status="POST_ALERT_REMEDIATION",
            documents=[doc],
            post_alert_documents=[],
        ),
    )


def test_string_false_rejected_in_scoring_and_outcomes() -> None:
    """Reproduces referee's string 'False' bug and verifies strict TypeError rejection."""
    _assert_raises(
        TypeError,
        "Python bool",
        lambda: compute_bbs_scj_score("False", "False", "False", "False", "False", "False", "False", "False"),  # type: ignore[arg-type]
    )
    _assert_raises(
        TypeError,
        "Python bool",
        lambda: ForecastOutcome("B1", "Bank 1", "False", True, True),  # type: ignore[arg-type]
    )


def test_all_missing_metrics_rejected_instead_of_alphabetical_alerts() -> None:
    """Reproduces referee's 10-bank all-missing attack: must reject, never pick OBS-01..03."""
    empty_banks = [
        BankBaselineMetrics(f"OBS-{i:02d}", f"Bank {i}", None, None, None, None)
        for i in range(1, 11)
    ]
    _assert_raises(
        ValueError,
        "Insufficient data",
        lambda: rank_and_select_top_k(empty_banks, k_alerts=3),
    )


def test_nine_empty_one_populated_rejected_for_top3() -> None:
    """Reproduces referee's 10-bank sparse attack (only OBS-10 populated, 9 empty -> must reject)."""
    sparse_banks = [
        BankBaselineMetrics(f"OBS-{i:02d}", f"Bank {i}", None, None, None, None)
        for i in range(1, 10)
    ] + [
        BankBaselineMetrics("OBS-10", "Bank 10", 200.0, None, None, 80.0)
    ]
    _assert_raises(
        ValueError,
        "Insufficient data",
        lambda: rank_and_select_top_k(sparse_banks, k_alerts=3),
    )
