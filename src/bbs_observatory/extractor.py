"""Deterministic, human-in-the-loop candidate passage screener for public bank filings (v1.0.0).

Role in Observatory Protocol:
  This module acts as an auditable **Candidate Passage Screener** that surfaces relevant sentences
  for dual-rater human verification. Final bank-level alerts always require independent rater sign-off.

Safeguards implemented:
  1. Zero Lookahead Bias: blocks documents where public_availability_date > assessment_date.
  2. Resolution/Termination Filter: excludes terminated/lifted/closed consent orders from active breaches.
  3. Bidirectional Negation Guard: prevents explicit negative statements both for breaches
     ("no limit overrides") AND for missing controls ("no stop-loss limit and no scheduled review").
  4. Domain-Scoped Guardrail Binding: prevents cross-domain leakage (e.g., equity/equities trading
     controls cannot justify a commercial real estate breach).
  5. Separate Disclosure Transparency Tier: ensures frank risk reporting is never penalized.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Set

from .schema import EvidenceCitation, PublicDocument

GOVERNANCE_PATTERNS: Dict[str, List[str]] = {
    "LOI": [
        r"limit\s+(?:override|exception|breach|waiver)s?",
        r"exceeded\s+(?:internal|risk|concentration|board)\s+(?:limit|appetite|threshold)s?",
        r"temporary\s+waiver\s+of\s+(?:policy|limit|guideline)s?",
        r"concentration\s+(?:above|exceeding)\s+(?:our\s+)?(?:policy|target|guideline)",
    ],
    "CRD": [
        r"consent\s+order",
        r"remediation\s+(?:delay|extended|behind\s+schedule|ongoing|overdue)",
        r"matter[s]?\s+requiring\s+(?:immediate\s+)?attention",
        r"delayed\s+(?:implementation|remediation|closure)",
    ],
    "V_WR": [
        r"unresolved\s+(?:audit|risk|supervisory|control)\s+(?:finding|issue|deficienc)",
        r"material\s+weakness(?:es)?\s+in\s+internal\s+control",
        r"significant\s+deficienc(?:y|ies)",
        r"repeat\s+(?:audit|examination|supervisory)\s+(?:finding|issue)s?",
    ],
    "tau_IS": [
        r"escalation\s+(?:delay|lag|gap|failure)s?",
        r"not\s+timely\s+(?:reported|escalated)\s+to\s+the\s+board",
        r"data\s+aggregation\s+(?:deficienc|gap|weakness)",
        r"reporting\s+(?:lag|delay|deficienc)",
    ],
    "SCJ_DEVIATION": [
        r"above\s+(?:our\s+)?(?:stated|announced|target)\s+(?:target|limit|cap|ratio)",
        r"missed\s+(?:our\s+)?(?:target|deadline|milestone)",
        r"remained\s+elevated\s+at\s+\d+(?:\.\d+)?%",
        r"exceeded\s+the\s+\d+(?:\.\d+)?%\s+(?:target|threshold|cap)",
    ],
}

COUNTER_EVIDENCE_PATTERNS: List[str] = [
    r"stop[-\s]loss\s+(?:limit|cap|trigger|threshold)",
    r"scheduled\s+(?:board|committee)?\s*review(?:\s+(?:on|in|by))?",
    r"explicit\s+review\s+date",
    r"orderly\s+(?:run[-\s]off|reduction|disposition)\s+(?:to\s+avoid|minimizes?)\s+(?:fire[-\s]sale|excessive)\s+loss",
    r"binding\s+(?:cap|ceiling|remediation\s+plan)\s+approved\s+by\s+the\s+board",
    r"quantified\s+(?:downside|loss|stress)\s+(?:cap|limit|tolerance)",
]

RESOLVED_ACTION_PATTERNS: List[str] = [
    r"\b(?:terminated|lifted|closed|resolved|removed|satisfied|expired|concluded|rescinded)\b",
    r"\btermination\s+of\s+(?:the\s+)?(?:consent\s+order|enforcement\s+action|order)\b",
    r"\bfully\s+(?:remediated|addressed|resolved|closed)\b",
    r"\bno\s+longer\s+subject\s+to\s+(?:the\s+)?(?:consent\s+order|order)\b",
]

NEGATION_PREFIX_PATTERN = re.compile(
    r"\b(?:no|none|zero|without|never|neither|nor|absence\s+of|lack\s+of|lacks?|free\s+of|"
    r"has\s+not\s+(?:set|established|adopted|scheduled)|"
    r"have\s+not\s+(?:set|established|adopted|scheduled)|"
    r"did\s+not\s+(?:experience|occur|have|identify|report|set|establish|schedule)|"
    r"does\s+not\s+have|do\s+not\s+have|were\s+no|was\s+no|not\s+occur)\b",
    flags=re.IGNORECASE,
)

DOMAIN_KEYWORDS: Dict[str, List[str]] = {
    "cre_real_estate": [
        r"commercial\s+real\s+estate",
        r"\bcre\b",
        r"real\s+estate\s+loan",
        r"office\s+propert",
        r"multifamily",
    ],
    "equity_trading": [
        r"equit(?:y|ies)\s+(?:trading|desk|book|market|derivatives?)",
        r"stock\s+trading",
        r"trading\s+book",
        r"market\s+making",
    ],
    "liquidity_deposits": [
        r"uninsured\s+deposit",
        r"deposit\s+(?:outflow|run|concentration)",
        r"liquidity\s+coverage",
        r"\blcr\b",
        r"funding\s+concentration",
    ],
    "interest_rate_htm": [
        r"held[-\s]to[-\s]maturity",
        r"\bhtm\b",
        r"unrealized\s+loss",
        r"duration\s+risk",
        r"interest\s+rate\s+risk",
    ],
    "internal_controls_audit": [
        r"internal\s+audit",
        r"consent\s+order",
        r"internal\s+control",
        r"data\s+aggregation",
    ],
}


def _split_sentences(text: str) -> List[str]:
    cleaned = re.sub(r"\s+", " ", text).strip()
    if not cleaned:
        return []
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", cleaned) if s.strip()]


def _detect_domains(sentence: str) -> Set[str]:
    found: Set[str] = set()
    for domain, patterns in DOMAIN_KEYWORDS.items():
        if any(re.search(pat, sentence, flags=re.IGNORECASE) for pat in patterns):
            found.add(domain)
    return found


def _is_negated_match(sentence: str, match_start: int) -> bool:
    """Check if a negation cue appears in the clause immediately preceding the match."""
    prefix = sentence[:match_start]
    clause = re.split(r"[;:]|\b(?:but|however|although|yet)\b", prefix, flags=re.IGNORECASE)[-1]
    window = clause[-65:]
    return bool(NEGATION_PREFIX_PATTERN.search(window))


def _is_resolved_sentence(sentence: str) -> bool:
    return any(re.search(pat, sentence, flags=re.IGNORECASE) for pat in RESOLVED_ACTION_PATTERNS)


def extract_governance_evidence(
    text: str,
    document: PublicDocument,
    assessment_date: str,
    page_or_section: str = "Item / Page Locator Pending Verification",
) -> Dict[str, Any]:
    """Screen filing text for auditable supporting, counter, resolved, and negated passages.

    Raises LookaheadBiasError immediately if document.public_availability_date > assessment_date.
    """
    document.assert_available_on(assessment_date)
    sentences = _split_sentences(text)

    supporting: List[EvidenceCitation] = []
    counter_candidates: List[Dict[str, Any]] = []
    resolved_events: List[Dict[str, str]] = []
    negated_mentions: List[Dict[str, str]] = []
    negated_controls: List[Dict[str, str]] = []
    proxy_hits: Dict[str, int] = {k: 0 for k in GOVERNANCE_PATTERNS}
    active_breach_domains: Set[str] = set()

    for sent in sentences:
        sent_domains = _detect_domains(sent)
        is_resolved = _is_resolved_sentence(sent)

        for dim, patterns in GOVERNANCE_PATTERNS.items():
            matched_active = False
            matched_negated = False
            for pat in patterns:
                for m in re.finditer(pat, sent, flags=re.IGNORECASE):
                    if _is_negated_match(sent, m.start()):
                        matched_negated = True
                    else:
                        matched_active = True
                        break
                if matched_active:
                    break

            if matched_active:
                if is_resolved and dim in ("CRD", "V_WR", "LOI"):
                    resolved_events.append(
                        {
                            "dimension": dim,
                            "document_id": document.document_id,
                            "page_or_section": page_or_section,
                            "quote": sent,
                            "note": "Terminated/resolved regulatory or audit item; excluded from active breach count.",
                        }
                    )
                else:
                    proxy_hits[dim] += 1
                    active_breach_domains.update(sent_domains)
                    supporting.append(
                        EvidenceCitation(
                            proxy_or_dimension=dim,
                            document_id=document.document_id,
                            page_or_section=page_or_section,
                            quote=sent,
                            public_availability_date=document.public_availability_date,
                            polarity="supporting",
                        )
                    )
            elif matched_negated:
                negated_mentions.append(
                    {
                        "dimension": dim,
                        "document_id": document.document_id,
                        "quote": sent,
                        "note": "Explicitly negated statement; excluded from active breach count.",
                    }
                )

        # Apply bidirectional negation guard to counter-evidence guardrails as well
        positive_counter_pats: List[str] = []
        had_negated_counter = False
        for pat in COUNTER_EVIDENCE_PATTERNS:
            for m in re.finditer(pat, sent, flags=re.IGNORECASE):
                if _is_negated_match(sent, m.start()):
                    had_negated_counter = True
                else:
                    positive_counter_pats.append(pat)
                    break

        if had_negated_counter and not positive_counter_pats:
            negated_controls.append(
                {
                    "document_id": document.document_id,
                    "quote": sent,
                    "note": "Bank explicitly disclosed absence of stop-loss or board review control; NOT credited as counter-evidence.",
                }
            )
        if positive_counter_pats:
            counter_candidates.append(
                {
                    "sentence": sent,
                    "domains": sent_domains,
                    "patterns": positive_counter_pats,
                }
            )

    counter: List[EvidenceCitation] = []
    unmatched_domain_counter: List[Dict[str, Any]] = []
    matched_counter_patterns: Set[str] = set()

    for cand in counter_candidates:
        cand_domains: Set[str] = cand["domains"]
        domain_aligned = (
            not active_breach_domains
            or not cand_domains
            or bool(active_breach_domains & cand_domains)
        )
        if domain_aligned:
            matched_counter_patterns.update(cand["patterns"])
            counter.append(
                EvidenceCitation(
                    proxy_or_dimension="SCJ_COUNTER_MITIGATION",
                    document_id=document.document_id,
                    page_or_section=page_or_section,
                    quote=cand["sentence"],
                    public_availability_date=document.public_availability_date,
                    polarity="counter",
                )
            )
        else:
            unmatched_domain_counter.append(
                {
                    "quote": cand["sentence"],
                    "counter_domains": sorted(cand_domains),
                    "active_breach_domains": sorted(active_breach_domains),
                    "note": "Disjoint risk domain; not credited as justification for the active breach.",
                }
            )

    distinct_counter_guardrails = len(matched_counter_patterns)
    has_quant_metrics = bool(re.search(r"\b\d+(?:\.\d+)?%", text))
    has_governance_rationale = distinct_counter_guardrails >= 1

    if len(supporting) == 0:
        disclosure_tier = "T1_HIGH_TRANSPARENCY" if resolved_events else "T2_STANDARD_DISCLOSURE"
        scj_status = "NO_DEVIATION_SIGNAL_DETECTED"
        counter_finding = (
            "Terminated/resolved supervisory action noted with no active governance breach detected."
            if resolved_events
            else "No active behavioral governance breach signal detected in examined text."
        )
    elif distinct_counter_guardrails >= 2 and has_quant_metrics:
        disclosure_tier = "T1_HIGH_TRANSPARENCY"
        scj_status = "JUSTIFIED_WITH_GUARDRAILS"
        counter_finding = (
            "Domain-aligned continuation rationale with explicit stop-loss/board review guardrails "
            "identified in public filings."
        )
    elif has_governance_rationale:
        disclosure_tier = "T2_STANDARD_DISCLOSURE"
        scj_status = "PARTIALLY_JUSTIFIED_MONITOR"
        counter_finding = (
            "Partial domain-aligned rationale found; verify quantitative stop-loss limits and "
            "next board review milestone."
        )
    else:
        disclosure_tier = "T1_HIGH_TRANSPARENCY" if negated_controls else "T3_OPAQUE_OR_SILENT"
        scj_status = "NO_TRACEABLE_CONTINUATION_RATIONALE"
        if negated_controls:
            counter_finding = (
                "Bank candidly disclosed absence of a stop-loss limit or scheduled board review "
                "(high candor, weak continuation control)."
            )
        elif unmatched_domain_counter:
            counter_finding = (
                "No domain-aligned continuation rationale found for the active breach "
                "(guardrails cited in text pertained to a disjoint risk domain)."
            )
        else:
            counter_finding = (
                "No traceable continuation rationale, stop-loss limit, or board review date was found "
                "in the examined public filings as of the assessment date."
            )

    active_bbs_dims = sum(1 for k in ("LOI", "CRD", "V_WR", "tau_IS") if proxy_hits[k] > 0)
    if active_bbs_dims >= 2 and scj_status == "NO_TRACEABLE_CONTINUATION_RATIONALE":
        signal_tier = "ELEVATED_UNEXPLAINED_ALERT"
    elif active_bbs_dims >= 2 or (len(supporting) > 0 and scj_status != "JUSTIFIED_WITH_GUARDRAILS"):
        signal_tier = "WATCH_VERIFY_RATIONALE"
    else:
        signal_tier = "ALIGNED_OR_MITIGATED"

    return {
        "screening_role": "CANDIDATE_PASSAGE_SCREENER_REQUIRES_DUAL_RATER_VERIFICATION",
        "human_verification_required": True,
        "institution_name": document.institution_name,
        "document_id": document.document_id,
        "source_url": document.source_url,
        "assessment_date": assessment_date,
        "public_availability_date": document.public_availability_date,
        "proxy_hit_counts": proxy_hits,
        "active_bbs_dimensions": active_bbs_dims,
        "active_breach_domains": sorted(active_breach_domains),
        "supporting_evidence_count": len(supporting),
        "counter_evidence_count": len(counter),
        "distinct_counter_guardrails": distinct_counter_guardrails,
        "resolved_events_count": len(resolved_events),
        "negated_mentions_count": len(negated_mentions),
        "negated_controls_count": len(negated_controls),
        "unmatched_domain_counter_count": len(unmatched_domain_counter),
        "disclosure_quality": disclosure_tier,
        "scj_justification_status": scj_status,
        "bbs_signal_tier": signal_tier,
        "counter_evidence_finding": counter_finding,
        "supporting_evidence": [e.__dict__ for e in supporting],
        "counter_evidence": [e.__dict__ for e in counter],
        "resolved_events": resolved_events,
        "negated_mentions": negated_mentions,
        "negated_controls": negated_controls,
        "unmatched_domain_counter": unmatched_domain_counter,
    }
