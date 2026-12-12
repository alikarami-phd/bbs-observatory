"""Strict data schemas for the Pre-Registered Global Behavioral Risk Observatory (v1.1.3).

Enforces:
1. Zero Lookahead Bias on Baseline Evidence: all `documents` and citations must have
   public_availability_date <= assessment_date.
2. Separate Follow-Up Evidence Channel (`post_alert_documents`): allows auditable post-assessment
   filings (e.g., June 2027 remediation filings) strictly dated AFTER assessment_date without
   contaminating the initial baseline record.
3. Exact 4-Quarter Prospective Horizon: evaluation_horizon_date must equal the exact 12-month
   anniversary of assessment_date (e.g., 2027-03-31 -> 2028-03-31).
4. Orthogonal Two-Column Alert Fate Ledger: separates `interim_review_status` from
   `horizon_outcome_status`, preserving all initial Top-K alerts in the final denominator.
"""

from __future__ import annotations

import calendar
from dataclasses import asdict, dataclass, field
from datetime import date
import json
from typing import Any, Dict, List, Tuple

DISCLOSURE_TIERS: Tuple[str, ...] = (
    "T1_HIGH_TRANSPARENCY",
    "T2_STANDARD_DISCLOSURE",
    "T3_OPAQUE_OR_SILENT",
)

INTERIM_REVIEW_STATUSES: Tuple[str, ...] = (
    "NONE_OPEN",
    "POST_ALERT_REMEDIATION",
    "INITIAL_ASSESSMENT_ERROR",
)

HORIZON_OUTCOME_STATUSES: Tuple[str, ...] = (
    "PENDING_HORIZON",
    "CONFIRMED_ADVERSE_EVENT",
    "NO_ADVERSE_EVENT",
)

_GENERIC_LOCATORS = {
    "",
    "extracted filing excerpt",
    "tbd",
    "n/a",
    "unknown",
    "excerpt",
}


class LookaheadBiasError(ValueError):
    """Raised when a baseline document's public_availability_date is later than assessment_date."""


def parse_iso_date(value: str, field_name: str) -> date:
    if not isinstance(value, str):
        raise ValueError(f"'{field_name}' must be an ISO date string (YYYY-MM-DD), got {value!r}.")
    try:
        return date.fromisoformat(value.strip())
    except ValueError as exc:
        raise ValueError(f"'{field_name}' must be valid YYYY-MM-DD, got {value!r}.") from exc


def exact_four_quarter_horizon(assessment_date: date) -> date:
    """Return the exact 12-month anniversary date (handling leap years cleanly)."""
    target_year = assessment_date.year + 1
    last_day = calendar.monthrange(target_year, assessment_date.month)[1]
    return date(target_year, assessment_date.month, min(assessment_date.day, last_day))


@dataclass(frozen=True)
class PublicDocument:
    """Metadata for a publicly accessible regulatory or financial filing."""

    document_id: str
    institution_name: str
    filing_type: str
    document_date: str
    public_availability_date: str
    source_url: str

    def __post_init__(self) -> None:
        doc_d = parse_iso_date(self.document_date, "document_date")
        pub_d = parse_iso_date(self.public_availability_date, "public_availability_date")
        if pub_d < doc_d:
            raise ValueError(
                f"public_availability_date ({pub_d}) cannot precede document_date ({doc_d})."
            )
        url = (self.source_url or "").strip()
        if not (url.startswith("https://") or url.startswith("http://")):
            raise ValueError(
                "PublicDocument.source_url must be a verifiable public HTTP(S) URL "
                f"(e.g., SEC EDGAR or Pillar 3 link), got {self.source_url!r}."
            )

    def assert_available_on(self, assessment_date: str) -> None:
        """Prevent SVB-style hindsight leakage (e.g., Aug-2022 memo released Apr-2023)."""
        assess_d = parse_iso_date(assessment_date, "assessment_date")
        pub_d = parse_iso_date(self.public_availability_date, "public_availability_date")
        if pub_d > assess_d:
            raise LookaheadBiasError(
                f"Lookahead bias detected: document '{self.document_id}' became public on "
                f"{pub_d.isoformat()}, after assessment_date {assess_d.isoformat()}."
            )

    def assert_post_assessment(self, assessment_date: str) -> None:
        """Verify that a follow-up document was publicly released strictly after assessment_date."""
        assess_d = parse_iso_date(assessment_date, "assessment_date")
        pub_d = parse_iso_date(self.public_availability_date, "public_availability_date")
        if pub_d <= assess_d:
            raise ValueError(
                f"Post-alert follow-up document '{self.document_id}' became public on "
                f"{pub_d.isoformat()} (on or before assessment_date {assess_d.isoformat()}). "
                "Pre-existing documents belong in baseline `documents` or indicate INITIAL_ASSESSMENT_ERROR."
            )


@dataclass(frozen=True)
class EvidenceCitation:
    """Auditable text citation tied to a specific proxy or SCJ commitment."""

    proxy_or_dimension: str
    document_id: str
    page_or_section: str
    quote: str
    public_availability_date: str
    polarity: str = "supporting"  # 'supporting' or 'counter'

    def __post_init__(self) -> None:
        parse_iso_date(self.public_availability_date, "public_availability_date")
        if self.polarity not in ("supporting", "counter"):
            raise ValueError(f"polarity must be 'supporting' or 'counter', got {self.polarity!r}.")
        if not self.quote.strip():
            raise ValueError("EvidenceCitation.quote must be non-empty.")
        if not self.page_or_section.strip():
            raise ValueError("EvidenceCitation.page_or_section must be non-empty.")


@dataclass(frozen=True)
class AlertAccountabilityRecord:
    """Pre-registered, auditable supervisory alert entry with separate follow-up provenance."""

    alert_id: str
    bank_id: str
    institution_name: str
    assessment_date: str
    evaluation_horizon_date: str
    stated_commitment: str
    observed_deviation: str
    supporting_evidence: List[EvidenceCitation]
    counter_evidence: List[EvidenceCitation]
    counter_evidence_finding: str
    disclosure_quality: str
    bbs_signal_tier: str
    scj_justification_status: str
    board_question: str
    falsification_criteria: str
    interim_review_status: str = "NONE_OPEN"
    horizon_outcome_status: str = "PENDING_HORIZON"
    fate_notes: str = ""
    documents: List[PublicDocument] = field(default_factory=list)
    post_alert_documents: List[PublicDocument] = field(default_factory=list)

    def __post_init__(self) -> None:
        assess_d = parse_iso_date(self.assessment_date, "assessment_date")
        horizon_d = parse_iso_date(self.evaluation_horizon_date, "evaluation_horizon_date")
        expected_horizon = exact_four_quarter_horizon(assess_d)
        if horizon_d != expected_horizon:
            raise ValueError(
                f"evaluation_horizon_date ({horizon_d.isoformat()}) must match the exact 4-quarter "
                f"anniversary ({expected_horizon.isoformat()}) of assessment_date ({assess_d.isoformat()})."
            )
        if self.disclosure_quality not in DISCLOSURE_TIERS:
            raise ValueError(
                f"disclosure_quality must be one of {DISCLOSURE_TIERS}, got {self.disclosure_quality!r}."
            )
        if self.interim_review_status not in INTERIM_REVIEW_STATUSES:
            raise ValueError(
                f"interim_review_status must be one of {INTERIM_REVIEW_STATUSES}, "
                f"got {self.interim_review_status!r}."
            )
        if self.horizon_outcome_status not in HORIZON_OUTCOME_STATUSES:
            raise ValueError(
                f"horizon_outcome_status must be one of {HORIZON_OUTCOME_STATUSES}, "
                f"got {self.horizon_outcome_status!r}."
            )
        if not self.documents:
            raise ValueError("AlertAccountabilityRecord must link at least one baseline PublicDocument.")
        baseline_doc_ids = {doc.document_id for doc in self.documents}
        for doc in self.documents:
            doc.assert_available_on(self.assessment_date)
        for pdoc in self.post_alert_documents:
            pdoc.assert_post_assessment(self.assessment_date)
        if self.interim_review_status == "POST_ALERT_REMEDIATION" and not self.post_alert_documents:
            raise ValueError(
                "interim_review_status='POST_ALERT_REMEDIATION' requires at least one verifiable "
                "follow-up PublicDocument in `post_alert_documents`."
            )
        for ev in list(self.supporting_evidence) + list(self.counter_evidence):
            if ev.document_id not in baseline_doc_ids:
                raise ValueError(
                    f"Referential integrity error: citation document_id '{ev.document_id}' "
                    f"is not registered in baseline `documents` ({sorted(baseline_doc_ids)})."
                )
            ev_d = parse_iso_date(ev.public_availability_date, "public_availability_date")
            if ev_d > assess_d:
                raise LookaheadBiasError(
                    f"Lookahead bias in citation from '{ev.document_id}': public on "
                    f"{ev_d.isoformat()}, after assessment_date {assess_d.isoformat()}."
                )
            if ev.page_or_section.strip().lower() in _GENERIC_LOCATORS:
                raise ValueError(
                    f"Citation from '{ev.document_id}' requires a specific page/item/paragraph "
                    f"locator for independent replication; got generic {ev.page_or_section!r}."
                )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent)
