"""Pre-registered 8-state BBS/SCJ scoring rubric, deterministic Top-K ranking, and roster-locked evaluator (v1.1.3).

Implements:
  1. Unambiguous 8-State 0-100 Behavioral Score Rubric (`compute_bbs_scj_score`):
       - Part A (0-60 pts): 15 pts per verified active BBS dimension (LOI, CRD, V_WR, tau_IS).
       - Part B (0-40 pts): Additive SCJ Deficit across 3 explicit binary pillars (2^3 = 8 states)
         when `has_active_deviation=True` (0 pts if `has_active_deviation=False`):
           * Missing continuation rationale (`not has_rationale`): +10 pts
           * Missing quantified domain-aligned stop-loss cap (`not has_stop_loss`): +15 pts
           * Missing explicit dated board review (`not has_review_date`): +15 pts
         Zero boundary ambiguity across all 8 combinations (0, 10, 15, 25, 30, 40 pts).
       - Disclosure transparency (`T1/T2/T3`) is NEVER added to or subtracted from `bbs_scj_score`.
  2. Deterministic Top-K Ranking Engine (`rank_and_select_top_k`).
  3. Roster-Locked & Matched-Alert Head-to-Head Evaluator (`evaluate_matched_alert_comparison`).
"""

from __future__ import annotations

from dataclasses import dataclass
import csv
from importlib import resources
import io
import math
from statistics import median
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCJ_8_STATE_DEFICIT_TABLE: Dict[Tuple[bool, bool, bool], int] = {
    # (has_rationale, has_stop_loss, has_review_date) -> deficit points (0 to 40)
    (True, True, True): 0,
    (False, True, True): 10,
    (True, True, False): 15,
    (True, False, True): 15,
    (False, True, False): 25,
    (False, False, True): 25,
    (True, False, False): 30,
    (False, False, False): 40,
}


def compute_bbs_scj_score(
    active_loi: bool,
    active_crd: bool,
    active_v_wr: bool,
    active_tau_is: bool,
    has_active_deviation: bool,
    has_rationale: bool = False,
    has_stop_loss: bool = False,
    has_review_date: bool = False,
) -> Dict[str, Any]:
    """Compute the deterministic 0-100 BBS/SCJ governance weakness score from 8-state SCJ pillars.

    Disclosure quality (T1/T2/T3) is tracked strictly separately so candid disclosure of weak
    controls is neither penalized nor artificially rewarded in the control-weakness score.
    """
    dims = {
        "LOI": _validate_strict_bool(active_loi, "active_loi"),
        "CRD": _validate_strict_bool(active_crd, "active_crd"),
        "V_WR": _validate_strict_bool(active_v_wr, "active_v_wr"),
        "tau_IS": _validate_strict_bool(active_tau_is, "active_tau_is"),
    }
    has_dev = _validate_strict_bool(has_active_deviation, "has_active_deviation")
    rat = _validate_strict_bool(has_rationale, "has_rationale")
    sl = _validate_strict_bool(has_stop_loss, "has_stop_loss")
    br = _validate_strict_bool(has_review_date, "has_review_date")
    active_count = sum(1 for v in dims.values() if v)
    bbs_points = active_count * 15

    if not has_dev:
        scj_points = 0
        scj_state = "NO_ACTIVE_DEVIATION"
    else:
        key = (rat, sl, br)
        scj_points = SCJ_8_STATE_DEFICIT_TABLE[key]
        scj_state = (
            f"R={int(key[0])}_SL={int(key[1])}_BR={int(key[2])}"
        )

    total_score = bbs_points + scj_points
    return {
        "active_dimensions": dims,
        "active_bbs_count": active_count,
        "bbs_dimension_points": bbs_points,
        "has_active_deviation": has_dev,
        "scj_pillars": {
            "has_rationale": rat,
            "has_stop_loss": sl,
            "has_review_date": br,
        },
        "scj_state_code": scj_state,
        "scj_deficit_points": scj_points,
        "bbs_scj_score": total_score,
    }


def _validate_strict_bool(value: Any, field_name: str) -> bool:
    """Strictly require an actual Python bool (rejects strings like 'False' whose bool('False') is True)."""
    if not isinstance(value, bool):
        raise TypeError(
            f"'{field_name}' must be a Python bool (True/False), got {type(value).__name__} ({value!r}). "
            "Parse CSV/spreadsheet strings explicitly before passing."
        )
    return value


def _validate_finite_optional(value: Optional[float], field_name: str) -> Optional[float]:
    """Validate optional numeric metric, strictly rejecting bool, NaN, and +/-Inf."""
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError(f"'{field_name}' must be a finite number or None, not bool.")
    try:
        num = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"'{field_name}' must be a finite number or None, got {value!r}.") from exc
    if not math.isfinite(num):
        raise ValueError(
            f"'{field_name}' must be finite (NaN/Inf rejected; use None for missing values), got {value!r}."
        )
    return num


@dataclass(frozen=True)
class BankBaselineMetrics:
    """Raw pre-horizon inputs for deterministic Baseline vs. BBS/SCJ-Augmented ranking.

    Note: `bbs_scj_risk_score` (0-100) is the composite governance-weakness index from
    `compute_bbs_scj_score` (HIGHER = weaker governance), NOT `scj_score` from `bbs-scj`.
    """

    bank_id: str
    institution_name: str
    cet1_buffer_bps: Optional[float]
    deposit_growth_4q_pct: Optional[float]
    equity_return_12m_pct: Optional[float]
    bbs_scj_risk_score: Optional[float]

    def __post_init__(self) -> None:
        if not isinstance(self.bank_id, str) or not self.bank_id.strip():
            raise ValueError("'bank_id' must be a non-empty string.")
        _validate_finite_optional(self.cet1_buffer_bps, "cet1_buffer_bps")
        _validate_finite_optional(self.deposit_growth_4q_pct, "deposit_growth_4q_pct")
        _validate_finite_optional(self.equity_return_12m_pct, "equity_return_12m_pct")
        risk = _validate_finite_optional(self.bbs_scj_risk_score, "bbs_scj_risk_score")
        if risk is not None and not 0 <= risk <= 100:
            raise ValueError("bbs_scj_risk_score must be between 0 and 100.")


@dataclass(frozen=True)
class ForecastOutcome:
    """Single bank-horizon observation for pre-registered out-of-sample evaluation."""

    bank_id: str
    institution_name: str
    adverse_event_occurred: bool
    baseline_alerted: bool
    bbs_scj_alerted: bool
    baseline_lead_quarters: Optional[float] = None
    bbs_scj_lead_quarters: Optional[float] = None

    def __post_init__(self) -> None:
        _validate_strict_bool(self.adverse_event_occurred, "adverse_event_occurred")
        _validate_strict_bool(self.baseline_alerted, "baseline_alerted")
        _validate_strict_bool(self.bbs_scj_alerted, "bbs_scj_alerted")
        _validate_finite_optional(self.baseline_lead_quarters, "baseline_lead_quarters")
        _validate_finite_optional(self.bbs_scj_lead_quarters, "bbs_scj_lead_quarters")


def _impute_and_zscore(values: List[Optional[float]], invert: bool = False) -> List[float]:
    clean_vals = [_validate_finite_optional(v, "metric_value") for v in values]
    observed = [v for v in clean_vals if v is not None]
    fill = float(median(observed)) if observed else 0.0
    filled = [v if v is not None else fill for v in clean_vals]
    mean_v = math.fsum(filled) / len(filled)
    var_v = math.fsum((x - mean_v) ** 2 for x in filled) / len(filled)
    std_v = math.sqrt(var_v)
    if std_v == 0.0:
        return [0.0 for _ in filled]
    sign = -1.0 if invert else 1.0
    return [sign * ((x - mean_v) / std_v) for x in filled]


def rank_and_select_top_k(
    banks: Sequence[BankBaselineMetrics],
    k_alerts: int,
    bbs_weight: float = 0.50,
    min_baseline_fields: int = 2,
) -> Dict[str, Any]:
    """Fit both indices on the same eligible banks. Keep every input bank in the audit ledger."""
    if not banks:
        raise ValueError("banks must contain at least one BankBaselineMetrics entry.")
    if type(k_alerts) is not int or not 0 <= k_alerts <= len(banks):
        raise ValueError("k_alerts must be an integer between zero and the roster size.")
    if type(min_baseline_fields) is not int or not 1 <= min_baseline_fields <= 3:
        raise ValueError("min_baseline_fields must be an integer between 1 and 3.")
    weight = _validate_finite_optional(bbs_weight, "bbs_weight")
    if weight is None or not 0 <= weight <= 1:
        raise ValueError("bbs_weight must be between 0 and 1.")
    if len({b.bank_id for b in banks}) != len(banks):
        raise ValueError("Duplicate bank_id entries detected in banks input.")

    financial = ("cet1_buffer_bps", "deposit_growth_4q_pct", "equity_return_12m_pct")
    coverage = {}
    common = []
    baseline_eligible_ids = []
    for bank in banks:
        missing = [field for field in financial if getattr(bank, field) is None]
        reasons = []
        if len(financial) - len(missing) < min_baseline_fields:
            reasons.append("insufficient_baseline_fields")
        else:
            baseline_eligible_ids.append(bank.bank_id)
        if bank.bbs_scj_risk_score is None:
            missing.append("bbs_scj_risk_score")
            if weight > 0:
                reasons.append("missing_behavioral_score")
        coverage[bank.bank_id] = (missing, reasons)
        if not reasons:
            common.append(bank)

    if not common or len(common) < k_alerts:
        raise ValueError(f"Insufficient data for ranking: {len(common)} common eligible bank(s) "
                         f"for k_alerts={k_alerts} and minimum {min_baseline_fields}/3 financial fields.")
    columns = [_impute_and_zscore([getattr(b, field) for b in common], invert=True)
               for field in financial]
    behavioral = _impute_and_zscore([b.bbs_scj_risk_score for b in common])
    base = {}
    augmented = {}
    for idx, bank in enumerate(common):
        score = math.fsum(column[idx] for column in columns) / len(columns)
        base[bank.bank_id] = score
        augmented[bank.bank_id] = (1 - weight) * score + weight * behavioral[idx]

    def select(scores):
        def order(bank):
            buffer = bank.cet1_buffer_bps
            return (-scores[bank.bank_id], float(buffer) if buffer is not None else math.inf, bank.bank_id)
        return [bank.bank_id for bank in sorted(common, key=order)[:k_alerts]]

    baseline_alerts = select(base)
    augmented_alerts = select(augmented)
    ledger = []
    for bank in banks:
        bank_id = bank.bank_id
        missing, reasons = coverage[bank_id]
        ledger.append({
            "bank_id": bank_id, "institution_name": bank.institution_name,
            "eligible_for_comparison": not reasons, "exclusion_reasons": reasons,
            "missing_fields": missing,
            "imputed_fields": [field for field in missing if field in financial] if not reasons else [],
            "baseline_risk_index": round(base[bank_id], 6) if not reasons else None,
            "augmented_risk_index": round(augmented[bank_id], 6) if not reasons else None,
            "baseline_alerted": bank_id in baseline_alerts,
            "bbs_scj_alerted": bank_id in augmented_alerts,
        })
    return {
        "k_alerts": k_alerts, "bbs_weight": weight, "min_baseline_fields": min_baseline_fields,
        "comparison_population": "common_eligible",
        "common_eligible_bank_ids": sorted(base),
        "financially_eligible_bank_ids": sorted(baseline_eligible_ids),
        "excluded_bank_ids": sorted(set(coverage) - set(base)),
        "missing_data_rule": "within_common_pool_median_imputation",
        "tie_break_rule": "higher_unrounded_risk_index -> lower_observed_cet1 -> alphabetical_bank_id",
        "baseline_alerted_bank_ids": baseline_alerts, "bbs_scj_alerted_bank_ids": augmented_alerts,
        "rankings": ledger,
    }


def _compute_metrics(
    outcomes: Sequence[ForecastOutcome],
    use_bbs: bool,
) -> Dict[str, Any]:
    tp = fp = fn = tn = 0
    leads: List[float] = []
    for o in outcomes:
        alerted = o.bbs_scj_alerted if use_bbs else o.baseline_alerted
        lead = o.bbs_scj_lead_quarters if use_bbs else o.baseline_lead_quarters
        if alerted and o.adverse_event_occurred:
            tp += 1
            if lead is not None:
                leads.append(float(lead))
        elif alerted and not o.adverse_event_occurred:
            fp += 1
        elif not alerted and o.adverse_event_occurred:
            fn += 1
        else:
            tn += 1

    total_alerts = tp + fp
    total_events = tp + fn
    precision = round(tp / total_alerts, 4) if total_alerts else 0.0
    recall = round(tp / total_events, 4) if total_events else 0.0
    mean_lead = round(sum(leads) / len(leads), 2) if leads else None

    return {
        "total_alerts_issued": total_alerts,
        "true_positives": tp,
        "false_alarms": fp,
        "missed_events": fn,
        "true_negatives": tn,
        "precision": precision,
        "recall": recall,
        "recall_defined": total_events > 0,
        "mean_lead_quarters": mean_lead,
    }


def evaluate_matched_alert_comparison(
    outcomes: Sequence[ForecastOutcome],
    strict_matched_alerts: bool = True,
    expected_bank_ids: Optional[Sequence[str]] = None,
    expected_baseline_alert_ids: Optional[Sequence[str]] = None,
    expected_bbs_scj_alert_ids: Optional[Sequence[str]] = None,
    common_eligible_bank_ids: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """Compare Baseline vs. Baseline+BBS/SCJ with optional locked-roster & locked-alert verification.

    Passing `expected_bank_ids`, `expected_baseline_alert_ids`, and `expected_bbs_scj_alert_ids`
    guarantees that no pre-registered pilot bank or initial Top-K alert can be silently dropped.
    """
    if not outcomes:
        raise ValueError("outcomes must contain at least one ForecastOutcome.")

    actual_ids = [o.bank_id for o in outcomes]
    if len(set(actual_ids)) != len(actual_ids):
        raise ValueError("Duplicate bank_id entries detected in outcomes.")

    if expected_bank_ids is not None:
        if set(actual_ids) != set(expected_bank_ids):
            missing = sorted(set(expected_bank_ids) - set(actual_ids))
            extra = sorted(set(actual_ids) - set(expected_bank_ids))
            raise ValueError(
                f"Pre-registered roster mismatch: missing={missing}, unexpected={extra}. "
                "All pre-registered banks must remain in the official scorecard."
            )

    if expected_baseline_alert_ids is not None:
        actual_base_alerts = {o.bank_id for o in outcomes if o.baseline_alerted}
        if actual_base_alerts != set(expected_baseline_alert_ids):
            raise ValueError(
                f"Locked Baseline alert set mismatch: expected {sorted(expected_baseline_alert_ids)}, "
                f"got {sorted(actual_base_alerts)}."
            )

    if expected_bbs_scj_alert_ids is not None:
        actual_bbs_alerts = {o.bank_id for o in outcomes if o.bbs_scj_alerted}
        if actual_bbs_alerts != set(expected_bbs_scj_alert_ids):
            raise ValueError(
                f"Locked BBS/SCJ alert set mismatch: expected {sorted(expected_bbs_scj_alert_ids)}, "
                f"got {sorted(actual_bbs_alerts)}."
            )

    paired = outcomes
    if common_eligible_bank_ids is not None:
        eligible = set(common_eligible_bank_ids)
        if not eligible or len(eligible) != len(common_eligible_bank_ids) or not eligible.issubset(actual_ids):
            raise ValueError("The locked common pool must contain unique known bank IDs and be nonempty.")
        if any((o.baseline_alerted or o.bbs_scj_alerted) and o.bank_id not in eligible for o in outcomes):
            raise ValueError("An alerted bank is outside the locked common pool.")
        paired = [o for o in outcomes if o.bank_id in eligible]
    base = _compute_metrics(paired, use_bbs=False)
    bbs = _compute_metrics(paired, use_bbs=True)
    matched = base["total_alerts_issued"] == bbs["total_alerts_issued"]

    if strict_matched_alerts and not matched:
        raise ValueError(
            "Matched-alert-count discipline violated: "
            f"baseline issued {base['total_alerts_issued']} alert(s), while "
            f"BBS/SCJ-augmented issued {bbs['total_alerts_issued']} alert(s). "
            "Use rank_and_select_top_k() with an equal k_alerts threshold."
        )

    return {
        "sample_size": len(paired),
        "roster_size": len(outcomes),
        "excluded_outcome_count": len(outcomes) - len(paired),
        "full_roster_adverse_events": sum(o.adverse_event_occurred for o in outcomes),
        "comparison_population": "common_eligible" if common_eligible_bank_ids is not None else "supplied_outcomes",
        "total_adverse_events": base["true_positives"] + base["missed_events"],
        "matched_alert_count_satisfied": matched,
        "roster_lock_verified": expected_bank_ids is not None,
        "baseline_model": base,
        "bbs_scj_augmented_model": bbs,
        "incremental_true_positives": (
            bbs["true_positives"] - base["true_positives"] if matched else None
        ),
        "incremental_precision": (
            round(bbs["precision"] - base["precision"], 4) if matched else None
        ),
        "incremental_recall": (
            round(bbs["recall"] - base["recall"], 4) if matched else None
        ),
    }


def load_pilot_roster() -> List[Dict[str, str]]:
    """Load the pre-registered 10-bank pilot roster bundled in the package."""
    csv_text = (
        resources.files("bbs_observatory.data")
        .joinpath("pilot_10_banks_q4_2026.csv")
        .read_text(encoding="utf-8")
    )
    return list(csv.DictReader(io.StringIO(csv_text)))
