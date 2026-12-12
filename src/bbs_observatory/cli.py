"""Command-line interface for the Global Behavioral Risk Observatory (bbs-obs)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import List, Optional

from . import __version__
from .evaluator import load_pilot_roster
from .extractor import extract_governance_evidence
from .schema import PublicDocument


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="bbs-obs",
        description="Global Behavioral Risk Observatory — Pilot Roster & Candidate Passage Screener",
    )
    parser.add_argument("--pilot-roster", action="store_true", help="Print the pre-registered 10-bank pilot roster")
    parser.add_argument("--scan-text", type=Path, default=None, help="Plain-text filing excerpt to screen")
    parser.add_argument("--institution", type=str, default="Sample Bank", help="Institution name for --scan-text")
    parser.add_argument("--source-url", type=str, default=None, help="Required official public HTTP(S) URL (e.g., SEC EDGAR)")
    parser.add_argument("--section", type=str, default=None, help="Required specific page/item/paragraph locator")
    parser.add_argument("--doc-date", type=str, default="2026-10-31", help="Filing date (YYYY-MM-DD)")
    parser.add_argument("--public-date", type=str, default="2026-11-05", help="Public availability date (YYYY-MM-DD)")
    parser.add_argument("--assess-date", type=str, default="2027-03-31", help="Assessment date (YYYY-MM-DD)")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args(argv)

    if args.pilot_roster:
        roster = load_pilot_roster()
        for row in roster:
            print(f"{row['bank_id']} | {row['cohort']:<17} | {row['ticker']:<6} | {row['name']} ({row['jurisdiction']})")
        return 0

    if args.scan_text is not None:
        if not args.source_url:
            parser.error("--source-url (official public HTTP/HTTPS filing URL) is required with --scan-text.")
        if not args.section:
            parser.error("--section (exact page/item/paragraph locator) is required with --scan-text.")
        text = args.scan_text.read_text(encoding="utf-8")
        doc = PublicDocument(
            document_id=args.scan_text.stem,
            institution_name=args.institution,
            filing_type="Public Filing Excerpt",
            document_date=args.doc_date,
            public_availability_date=args.public_date,
            source_url=args.source_url,
        )
        result = extract_governance_evidence(
            text,
            doc,
            assessment_date=args.assess_date,
            page_or_section=args.section,
        )
        print(json.dumps(result, indent=2))
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
