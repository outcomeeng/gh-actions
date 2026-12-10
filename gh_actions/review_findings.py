"""Extract and classify review-gate findings from pull-request comments.

The review gate posts each review as a pull-request comment in one of two formats:

- the sealed Review run the verification host posts, a comment under the workflow
  token's login that holds the run as a JSON block;
- the retired format, a bot comment whose body holds zero or more
  `### SEVERITY [concern]: location` finding entries.

This module fetches those comments, parses each finding into a record, and
summarises the set by severity, concern, cited-path kind, and pull request.

It records whatever severity and concern labels a finding comment carries, and
reports a label the comment does not carry as absent. The review the gate runs is
governed where that review is defined, and this module neither restates it nor
validates findings against it.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from enum import StrEnum
from pathlib import Path
from typing import Any, Final

# The login that posts the retired format, as the REST API reports it.
# `fetch_pr_comments` reads `repos/{repo}/issues/{pr}/comments`, and REST names a
# GitHub App author in `user.login` *with* the `[bot]` suffix. GraphQL
# (`gh pr view --json comments`) names the same actor `claude`, *without* the
# suffix — so a login sampled from GraphQL does not match what this module filters
# on, and substituting it here silently yields zero findings against real data.
# `gh_actions_testing/fixtures/rest_comment.json` is a real captured REST payload
# carrying this suffixed login; the scenario lane runs `build()` over it with this
# default, so the two cannot drift apart unnoticed.
DEFAULT_REVIEWER: Final = "claude[bot]"

# The login that posts a Review run: the verification host comments with the
# workflow token, whose actor REST reports under this name. Every workflow of a
# repository comments under it, so a comment counts as a Review run only in the
# shape `REVIEW_RUN_RE` describes.
DEFAULT_REVIEW_RUN_REVIEWER: Final = "github-actions[bot]"

# The comment the verification host's `post-verdict` job writes: the run's status
# and token, its scope, the workflow run that holds its journal, and the run
# itself. The host serializes the run through `jq`, which escapes every line break
# inside a string, so no value in the run can close the block early.
REVIEW_RUN_RE: Final = re.compile(
    r"\A## Outcome Engineering Verification\n"
    r"\n"
    r"- Review run: \*\*(?P<status>[a-z-]+)\*\*\n"
    r"- Run token: `(?P<token>[0-9a-f_-]+)`\n"
    r"- Scope: `[^`\n]+`\n"
    r"- Journal: \S+\n"
    r"\n"
    r"```json\n(?P<run>\{.*\})\n```\s*\Z",
    re.DOTALL,
)

# The status an approved Review run seals with.
APPROVED_STATUS: Final = "approved"

# What the summaries count a finding under when it carries no such label. The
# parentheses keep it apart from every concern a finding header can carry.
ABSENT_LABEL: Final = "(absent)"

# A finding header: "### SEVERITY [concern]: location" (2-4 leading hashes seen in
# the wild). The shape is read off the reviewer's emitted output; no contract is
# shared with the review that writes it, which is governed where that review is
# defined. Should that prompt's wording, hash count, or field
# labels drift, a comment parses to no findings rather than raising.
HEADER_RE: Final = re.compile(
    r"^#{2,4}\s+([A-Z][A-Z-]+)\s+\[([a-z][a-z-]*)\]\s*:\s*(.*)$"
)

# The same header opening the body of a Review run's finding, where the reviewer
# may write it and leaves off the hashes. The run has no field for a concern, so
# this line is where such a finding states one.
BODY_HEADER_RE: Final = re.compile(
    r"^(?:#{2,4}\s+)?[A-Z][A-Z-]+\s+\[(?P<concern>[a-z][a-z-]*)\]\s*:\s*(?P<location>.*)$"
)

# Labelled body fields a finding entry may carry. Which labels an entry uses
# follows from the reviewer's own format, which this module reads rather than
# defines. The set spans every shape the captured comments carry, including
# entries whose format a reviewer has since stopped emitting — the extractor
# reads pull requests as far back as they go, so a retired label still has
# history to parse.
FIELD_LABELS: Final = (
    "Reference",
    "Evidence",
    "Required",
    "Issue",
    "Track under",
    "Track",
)
FIELD_RE: Final = re.compile(
    r"^(%s)\s*:\s*(.*)$" % "|".join(re.escape(x) for x in FIELD_LABELS)
)

NO_FINDINGS_RE: Final = re.compile(r"^\s*no findings\b", re.IGNORECASE)

# Product-tree path conventions `classify_path` buckets a cited path by.
ADR_SUFFIX: Final = ".adr.md"
PDR_SUFFIX: Final = ".pdr.md"
TEST_MARKERS: Final = (".test.", "/tests/")
TREE_ROOT: Final = "spx/"
SPEC_SUFFIX: Final = ".md"
# `src/` for most product-tree products, `gh_actions/` for this repository's own
# package.
CODE_ROOTS: Final = ("src/", "gh_actions/")

# A language's test-infrastructure home, which holds harnesses, generators, and
# inert fixtures: `testing/` at the root for TypeScript, `<package>_testing/` for
# Python (this repository's own `gh_actions_testing/`).
TEST_HOME_DIR: Final = "testing"
TEST_HOME_RE: Final = re.compile(
    rf"^({TEST_HOME_DIR}|[A-Za-z_][A-Za-z0-9_]*_{TEST_HOME_DIR})/"
)

# A trailing "path:line" or "path:line-range" on a location string. A reviewer
# cites `path/to/file:42` — the only line-bearing shape the review format emits,
# across every finding on outcomeeng/spx#366 and #137. A lint-tool `path:line:col`
# location is not part of that format and is deliberately not parsed as one. A
# reviewer who cites several locations separates them with a comma or a
# semicolon, and the first one is the finding's.
LOC_LINE_RE: Final = re.compile(
    r"^(?P<file>[^\s`]+?):(?P<line>\d+(?:[-,]\d+)*)[,;]?(?:\s|$)"
)
LOC_FILE_RE: Final = re.compile(r"^(?P<file>[^\s`]+)")


class PathKind(StrEnum):
    """Artifact kind a finding's cited path resolves to."""

    DECISION_ADR = "decision-adr"
    DECISION_PDR = "decision-pdr"
    TEST = "test"
    SPEC = "spec"
    CODE = "code"
    PRODUCT_TREE_OTHER = "product-tree-other"
    OTHER = "other"


@dataclass(frozen=True)
class Finding:
    """One parsed finding entry, with the pull-request context build() fills in.

    A label or a location the comment does not carry is None.
    """

    severity: str | None
    concern: str | None
    location_raw: str | None
    file: str | None
    line: str | None
    path_kind: PathKind | None
    fields: dict[str, str]
    raw: str
    pr: int | None = None
    comment_id: int | None = None
    url: str | None = None
    created_at: str | None = None


@dataclass(frozen=True)
class ReviewRun:
    """One posted Review run, with the findings its comment lists.

    The host leaves the findings out of a comment they would overflow, so the
    run can count more findings than its comment lists.
    """

    run_token: str
    terminal_status: str
    finding_count: int
    findings: list[Finding]
    is_clean: bool

    @property
    def unlisted_findings(self) -> int:
        """How many findings the run counts beyond the ones its comment lists."""
        return max(self.finding_count - len(self.findings), 0)


@dataclass(frozen=True)
class Comment:
    """One pull-request issue comment — the input the extractor parses."""

    id: int
    created_at: str
    url: str
    login: str
    body: str


def classify_path(path: str) -> PathKind:
    """Bucket a cited path by artifact kind, heuristically, from product-tree path
    conventions: `ADR_SUFFIX`/`PDR_SUFFIX` decisions, `TREE_ROOT` specs and tree
    paths, `TEST_MARKERS` tests alongside a language's test-infrastructure home
    (`TEST_HOME_RE`), and a `CODE_ROOTS` code root. Code laid out under any other
    root falls to OTHER.
    """
    p = path.strip("`")
    if p.endswith(ADR_SUFFIX):
        return PathKind.DECISION_ADR
    if p.endswith(PDR_SUFFIX):
        return PathKind.DECISION_PDR
    if any(marker in p for marker in TEST_MARKERS) or TEST_HOME_RE.match(p):
        return PathKind.TEST
    if p.endswith(SPEC_SUFFIX) and p.startswith(TREE_ROOT):
        return PathKind.SPEC
    if p.startswith(CODE_ROOTS):
        return PathKind.CODE
    if p.startswith(TREE_ROOT):
        return PathKind.PRODUCT_TREE_OTHER
    return PathKind.OTHER


def parse_location(raw: str) -> tuple[str | None, str | None]:
    """Split a location string into (file, line); line may be a range or None."""
    loc = raw.strip().lstrip("`").strip()
    if not loc:
        return None, None
    m = LOC_LINE_RE.match(loc)
    if m:
        return m.group("file").rstrip("`,;."), m.group("line")
    m = LOC_FILE_RE.match(loc)
    assert m is not None  # loc is non-empty and opens with neither space nor backtick
    return m.group("file").rstrip("`,;."), None


def parse_fields(block_lines: list[str]) -> dict[str, str]:
    """Collect labelled fields from a finding block, preserving multi-line values."""
    fields: dict[str, list[str]] = {}
    current: str | None = None
    for line in block_lines:
        m = FIELD_RE.match(line)
        if m:
            current = m.group(1).lower().replace(" ", "_")
            fields[current] = [m.group(2)]
        elif current is not None:
            fields[current].append(line)
    return {k: "\n".join(v).strip() for k, v in fields.items()}


def build_finding(
    severity: str, concern: str, loc_raw: str, block_lines: list[str], raw: str
) -> Finding:
    """Assemble one finding record from its header parts, body lines, and raw text."""
    file_, line_ = parse_location(loc_raw)
    return Finding(
        severity=severity.strip().lower(),
        concern=concern.strip().lower(),
        location_raw=loc_raw.strip(),
        file=file_,
        line=line_,
        path_kind=classify_path(file_) if file_ else None,
        fields=parse_fields(block_lines),
        raw=raw,
    )


def parse_comment(body: str) -> tuple[list[Finding], bool]:
    """Parse one comment body into (findings, is_clean_review).

    A comment with no finding headers is a clean review only when it opens with
    "No findings"; otherwise it carries no review findings at all.
    """
    lines = body.replace("\r\n", "\n").split("\n")
    header_idx = [i for i, ln in enumerate(lines) if HEADER_RE.match(ln)]
    if not header_idx:
        return [], bool(NO_FINDINGS_RE.match(body))

    findings: list[Finding] = []
    for n, start in enumerate(header_idx):
        end = header_idx[n + 1] if n + 1 < len(header_idx) else len(lines)
        m = HEADER_RE.match(lines[start])
        assert m is not None  # start came from HEADER_RE above
        findings.append(
            build_finding(
                m.group(1),
                m.group(2),
                m.group(3),
                lines[start + 1 : end],
                raw="\n".join(lines[start:end]).strip(),
            )
        )
    return findings, False


def carried_text(value: Any) -> str | None:
    """Return a JSON value that is a non-blank string, and None for any other."""
    return value if isinstance(value, str) and value.strip() else None


def build_run_finding(payload: dict[str, Any]) -> Finding:
    """Assemble one finding record from one finding payload of a Review run.

    The payload's own fields supply the severity, the path, and the line. A
    finding header opening the body supplies the concern, and the location of a
    finding whose payload names no path.
    """
    metadata = payload.get("finding")
    if not isinstance(metadata, dict):
        metadata = {}
    body = carried_text(payload.get("body")) or ""
    body_lines = body.replace("\r\n", "\n").split("\n")
    header = BODY_HEADER_RE.match(body_lines[0])
    severity = carried_text(metadata.get("disposition"))

    location_raw: str | None = None
    file_: str | None = None
    line_: str | None = None
    path = carried_text(payload.get("path"))
    if path is not None:
        line = payload.get("line")
        file_ = path
        line_ = None if line is None else str(line)
        location_raw = path if line_ is None else f"{path}:{line_}"
    elif header is not None:
        location_raw = carried_text(header.group("location"))
        file_, line_ = parse_location(header.group("location"))

    fields = parse_fields(body_lines)
    summary = carried_text(metadata.get("summary"))
    if summary is not None:
        fields["summary"] = summary
    if body:
        fields["body"] = body

    return Finding(
        severity=None if severity is None else severity.strip().lower(),
        concern=None if header is None else header.group("concern"),
        location_raw=location_raw,
        file=file_,
        line=line_,
        path_kind=classify_path(file_) if file_ else None,
        fields=fields,
        raw=json.dumps(payload, ensure_ascii=False),
    )


def parse_review_run(body: str) -> ReviewRun | None:
    """Parse the comment of a posted Review run; None for any other comment.

    The run lists its findings in one group per disposition. Every group is read,
    whatever its name. An approved run is clean only when its comment shows that
    it found nothing, so a comment without its findings is not.
    """
    m = REVIEW_RUN_RE.match(body.replace("\r\n", "\n"))
    if m is None:
        return None
    try:
        run = json.loads(m.group("run"))
    except json.JSONDecodeError:
        return None
    token, status = m.group("token"), m.group("status")
    finding_count = run.get("findingCount")
    if (run.get("runToken"), run.get("terminalStatus")) != (token, status):
        return None
    if not isinstance(finding_count, int):
        return None

    groups = run.get("findings")
    findings = [
        build_run_finding(entry["payload"])
        for group in (groups.values() if isinstance(groups, dict) else ())
        if isinstance(group, list)
        for entry in group
        if isinstance(entry, dict) and isinstance(entry.get("payload"), dict)
    ]
    return ReviewRun(
        run_token=token,
        terminal_status=status,
        finding_count=finding_count,
        findings=findings,
        is_clean=status == APPROVED_STATUS
        and isinstance(groups, dict)
        and finding_count == 0
        and not findings,
    )


def classify(
    findings: list[Finding], clean_review_passes: int, unlisted_findings: int = 0
) -> dict:
    """Summarise findings by severity, concern, cited-path kind, and pull request.

    `unlisted_findings` counts the findings posted Review runs report without
    listing. They carry no label to summarise and stay out of the total.
    """
    by_sev = Counter(f.severity or ABSENT_LABEL for f in findings)
    by_concern = Counter(f.concern or ABSENT_LABEL for f in findings)
    by_kind = Counter((f.path_kind or "unknown") for f in findings)

    by_sev_concern: dict[str, Counter] = defaultdict(Counter)
    by_pr: dict[int, Counter] = defaultdict(Counter)
    for f in findings:
        severity = f.severity or ABSENT_LABEL
        by_sev_concern[severity][f.concern or ABSENT_LABEL] += 1
        if f.pr is not None:
            by_pr[f.pr][severity] += 1

    return {
        "total_findings": len(findings),
        "unlisted_findings": unlisted_findings,
        "clean_review_passes": clean_review_passes,
        "by_severity": dict(by_sev.most_common()),
        "by_concern": dict(by_concern.most_common()),
        "by_severity_and_concern": {
            k: dict(v.most_common()) for k, v in by_sev_concern.items()
        },
        "by_path_kind": {str(k): n for k, n in by_kind.most_common()},
        "by_pr": {str(k): dict(v.most_common()) for k, v in by_pr.items()},
    }


# Injectable fetcher signature so build() runs against fixtures in tests.
Fetcher = Callable[[str, int], list[Comment]]


def comment_from_api(raw: dict) -> Comment:
    """Map one REST issue-comment object onto a `Comment`.

    `login` comes from `user.login`, which REST reports with the `[bot]` suffix for
    a GitHub App author — see `DEFAULT_REVIEWER`.
    """
    return Comment(
        id=raw["id"],
        created_at=raw["created_at"],
        url=raw["html_url"],
        login=raw["user"]["login"],
        body=raw["body"] or "",
    )


def fetch_pr_comments(repo: str, pr: int) -> list[Comment]:
    """Fetch a pull request's issue comments through the gh CLI.

    The gh invocation is spelled out here rather than shared with `run_gh` in
    `gh_actions/push_secrets.py`: that module is a self-contained `uv run` script
    (PEP 723), which resolves no sibling package module when invoked by path, so
    importing across the two would break its documented standalone usage.
    """
    result = subprocess.run(
        [
            "gh",
            "api",
            f"repos/{repo}/issues/{pr}/comments",
            "--paginate",
            "--jq",
            ".[]",
        ],
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    return [
        comment_from_api(json.loads(line))
        for line in result.stdout.splitlines()
        if line.strip()
    ]


def build(
    repo: str,
    prs: list[int],
    reviewer: str | None = None,
    fetch: Fetcher = fetch_pr_comments,
) -> dict:
    """Extract and classify every finding the reviewer posted across `prs` in `repo`.

    A `reviewer` names the one login whose comments count, in either format.
    Without one, each format counts only under the login that posts it.
    """
    entry_reviewer = DEFAULT_REVIEWER if reviewer is None else reviewer
    run_reviewer = DEFAULT_REVIEW_RUN_REVIEWER if reviewer is None else reviewer
    findings: list[Finding] = []
    clean_reviews: list[dict] = []
    review_runs: list[dict] = []
    for pr in prs:
        for comment in fetch(repo, pr):
            context = {
                "pr": pr,
                "comment_id": comment.id,
                "url": comment.url,
                "created_at": comment.created_at,
            }
            run = (
                parse_review_run(comment.body)
                if comment.login == run_reviewer
                else None
            )
            if run is not None:
                parsed, is_clean = run.findings, run.is_clean
                review_runs.append(
                    {
                        **context,
                        "run_token": run.run_token,
                        "terminal_status": run.terminal_status,
                        "finding_count": run.finding_count,
                        "unlisted_findings": run.unlisted_findings,
                    }
                )
            elif comment.login == entry_reviewer:
                parsed, is_clean = parse_comment(comment.body)
            else:
                continue
            if is_clean and not parsed:
                clean_reviews.append(dict(context))
            findings.extend(replace(f, **context) for f in parsed)
    return {
        "meta": {
            "repo": repo,
            "reviewer": entry_reviewer,
            "review_run_reviewer": run_reviewer,
            "prs": prs,
        },
        "findings": [asdict(f) for f in findings],
        "clean_reviews": clean_reviews,
        "review_runs": review_runs,
        "classification": classify(
            findings,
            len(clean_reviews),
            sum(run["unlisted_findings"] for run in review_runs),
        ),
    }


def main(argv: list[str] | None = None, fetch: Fetcher = fetch_pr_comments) -> int:
    """Extract findings from the given pull requests and emit a JSON report."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prs", nargs="+", type=int, help="pull-request numbers")
    parser.add_argument("--repo", required=True, help="owner/name of the repository")
    parser.add_argument(
        "--reviewer",
        help="read only this login's comments, in either format (default: the "
        f"Review runs of {DEFAULT_REVIEW_RUN_REVIEWER} and the retired-format "
        f"comments of {DEFAULT_REVIEWER})",
    )
    parser.add_argument("--out", type=Path, help="write JSON here instead of stdout")
    args = parser.parse_args(argv)

    report = build(args.repo, args.prs, args.reviewer, fetch=fetch)
    text = json.dumps(report, indent=2)
    if args.out is not None:
        args.out.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
