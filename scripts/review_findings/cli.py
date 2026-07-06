"""Command-line entry point for the review-findings extractor.

The repository is a required argument — the package hardcodes no repo. Run it against
any repository whose spec-tree review workflow posts findings as bot PR comments.

Usage:
    uv run python -m review_findings --repo OWNER/REPO --out findings.json PR [PR ...]
"""

from __future__ import annotations

import argparse
import json
import sys

from .build import DEFAULT_REVIEWER, build
from .github import GhError


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="review_findings",
        description="Extract and classify spec-tree review findings from GitHub PRs.",
    )
    ap.add_argument("prs", nargs="+", type=int, help="PR numbers to extract")
    ap.add_argument("--repo", required=True, help="target repository as OWNER/REPO")
    ap.add_argument(
        "--reviewer",
        default=DEFAULT_REVIEWER,
        help=f"reviewer bot login (default: {DEFAULT_REVIEWER})",
    )
    ap.add_argument("--out", default="-", help="output JSON path, or - for stdout")
    args = ap.parse_args(argv)

    try:
        result = build(args.repo, args.prs, reviewer=args.reviewer)
    except GhError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    text = json.dumps(result, indent=2, ensure_ascii=False)
    if args.out == "-":
        print(text)
    else:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
        c = result["classification"]
        print(
            f"Wrote {c['total_findings']} findings "
            f"({c['taxonomy_conformance']['divergent']} taxonomy-divergent), "
            f"{c['clean_review_passes']} clean passes, to {args.out}",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
