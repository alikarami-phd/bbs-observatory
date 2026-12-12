from bbs_observatory import BankBaselineMetrics, ForecastOutcome, evaluate_matched_alert_comparison, rank_and_select_top_k


def bank(i, score=50):
    return BankBaselineMetrics(f"OBS-{i:02d}", f"Bank {i}", 100 + i * 10, i, i, score)


def rejects(action):
    try:
        action()
    except ValueError:
        return
    raise AssertionError("Expected ValueError")


def test_constant_behavioral_scores_and_missing_bank():
    rows = [bank(1, None)] + [bank(i) for i in range(2, 11)]
    ranking = rank_and_select_top_k(rows, 3)
    assert ranking["baseline_alerted_bank_ids"] == ranking["bbs_scj_alerted_bank_ids"] == ["OBS-02", "OBS-03", "OBS-04"]
    assert ranking["excluded_bank_ids"] == ["OBS-01"]
    row = ranking["rankings"][0]
    assert row["baseline_risk_index"] is None and row["augmented_risk_index"] is None
    assert row["exclusion_reasons"] == ["missing_behavioral_score"]
    assert ranking["financially_eligible_bank_ids"] == [b.bank_id for b in rows]


def test_excluded_rows_cannot_shift_standardization():
    eligible = [bank(2), bank(3), bank(4)]
    excluded = BankBaselineMetrics("outside", "Outside", -9999, -500, 300, None)
    a = rank_and_select_top_k(eligible, 2)
    b = rank_and_select_top_k([excluded] + eligible, 2)
    assert a["rankings"] == b["rankings"][1:]


def test_coverage_gate_and_zero_weight():
    rows = [bank(i, None) for i in range(1, 5)]
    result = rank_and_select_top_k(rows, 3, bbs_weight=0)
    assert result["baseline_alerted_bank_ids"] == result["bbs_scj_alerted_bank_ids"]
    rejects(lambda: rank_and_select_top_k(rows, 3))
    rejects(lambda: rank_and_select_top_k([bank(1), bank(2), bank(3, None)], 3))


def test_score_boundaries_and_discrete_parameters():
    bank(1, 0)
    bank(1, 100)
    for value in [-1, 101]:
        rejects(lambda: bank(1, value))
    for value in [False, 1.5]:
        rejects(lambda: rank_and_select_top_k([bank(1), bank(2)], value))
        rejects(lambda: rank_and_select_top_k([bank(1), bank(2)], 1, min_baseline_fields=value))


def test_full_roster_retained_but_excluded_events_are_reported_separately():
    rows = [ForecastOutcome("A", "A", True, False, False),
            ForecastOutcome("B", "B", False, True, True)]
    result = evaluate_matched_alert_comparison(rows, expected_bank_ids=["A", "B"],
                                              expected_baseline_alert_ids=["B"],
                                              expected_bbs_scj_alert_ids=["B"],
                                              common_eligible_bank_ids=["B"])
    assert result["roster_lock_verified"] and result["roster_size"] == 2
    assert result["sample_size"] == result["excluded_outcome_count"] == 1
    assert result["total_adverse_events"] == 0 and result["full_roster_adverse_events"] == 1
    assert not result["baseline_model"]["recall_defined"]
    for ids in [[], ["C"], ["A"], ["B", "B"]]:
        rejects(lambda: evaluate_matched_alert_comparison(rows, common_eligible_bank_ids=ids))
    rejects(lambda: evaluate_matched_alert_comparison(rows[1:], expected_bank_ids=["A", "B"],
                                                      common_eligible_bank_ids=["B"]))
