"""Pre-Registered Global Behavioral Risk Observatory & Candidate Passage Screener (v1.1.3)."""

from .evaluator import (
    SCJ_8_STATE_DEFICIT_TABLE,
    BankBaselineMetrics,
    ForecastOutcome,
    compute_bbs_scj_score,
    evaluate_matched_alert_comparison,
    load_pilot_roster,
    rank_and_select_top_k,
)
from .extractor import extract_governance_evidence
from .schema import (
    DISCLOSURE_TIERS,
    HORIZON_OUTCOME_STATUSES,
    INTERIM_REVIEW_STATUSES,
    AlertAccountabilityRecord,
    EvidenceCitation,
    LookaheadBiasError,
    PublicDocument,
    exact_four_quarter_horizon,
)

__version__ = "1.1.3"
__all__ = [
    "DISCLOSURE_TIERS",
    "HORIZON_OUTCOME_STATUSES",
    "INTERIM_REVIEW_STATUSES",
    "SCJ_8_STATE_DEFICIT_TABLE",
    "AlertAccountabilityRecord",
    "BankBaselineMetrics",
    "EvidenceCitation",
    "ForecastOutcome",
    "LookaheadBiasError",
    "PublicDocument",
    "compute_bbs_scj_score",
    "evaluate_matched_alert_comparison",
    "exact_four_quarter_horizon",
    "extract_governance_evidence",
    "load_pilot_roster",
    "rank_and_select_top_k",
    "__version__",
]
