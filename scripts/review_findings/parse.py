"""Pure parsing of spec-tree review comment bodies into structured findings.

No I/O lives here — every function is a deterministic transform of text, so the
parser is unit-testable against fixture comment bodies without touching the network.
"""

from __future__ import annotations

import re

from .taxonomy import normalize_concern, normalize_severity, taxonomy_divergence

# A finding header: "### SEVERITY [concern]: location" (2–4 leading hashes seen in the wild).
HEADER_RE = re.compile(r"^#{2,4}\s+([A-Z][A-Z-]+)\s+\[([a-z][a-z-]*)\]\s*:\s*(.*)$")

# Labelled body fields; FOLLOW-UP uses Issue/Track under, BLOCKING/DEBT use Evidence/Required.
FIELD_LABELS = ("Reference", "Evidence", "Required", "Issue", "Track under", "Track")
FIELD_RE = re.compile(r"^(%s)\s*:\s*(.*)$" % "|".join(re.escape(x) for x in FIELD_LABELS))

NO_FINDINGS_RE = re.compile(r"^\s*no findings\b", re.IGNORECASE)

# A trailing "path:line" or "path:line-range" on a location string.
LOC_LINE_RE = re.compile(r"^(?P<file>[^\s`]+?):(?P<line>\d+(?:-\d+)?)(?:\s|$)")
LOC_FILE_RE = re.compile(r"^(?P<file>[^\s`]+)")


def classify_path(path: str) -> str:
    """Bucket a cited path by artifact kind."""
    p = path.strip("`")
    if p.endswith(".adr.md"):
        return "decision-adr"
    if p.endswith(".pdr.md"):
        return "decision-pdr"
    if ".test." in p or "/tests/" in p or p.startswith("testing/"):
        return "test"
    if p.endswith(".md") and p.startswith("spx/"):
        return "spec"
    if p.startswith("src/"):
        return "code"
    if p.startswith("spx/"):
        return "spec-tree-other"
    return "other"


def parse_location(raw: str) -> tuple[str | None, str | None]:
    """Split a location string into (file, line); line may be a range or None."""
    loc = raw.strip().lstrip("`").strip()
    if not loc:
        return None, None
    m = LOC_LINE_RE.match(loc)
    if m:
        return m.group("file").rstrip("`,;."), m.group("line")
    m = LOC_FILE_RE.match(loc)
    if m:
        return m.group("file").rstrip("`,;."), None
    return loc, None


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


def build_finding(severity: str, concern: str, loc_raw: str, block_lines: list[str]) -> dict:
    """Assemble one finding record from its header parts and body lines."""
    sev = severity.strip().lower()
    con = normalize_concern(concern)
    file_, line_ = parse_location(loc_raw)
    fields = parse_fields(block_lines)
    divergence = taxonomy_divergence(sev, con)
    return {
        "severity": sev,
        "severity_normalized": normalize_severity(sev),
        "concern": con,
        "location_raw": loc_raw.strip(),
        "file": file_,
        "line": line_,
        "path_kind": classify_path(file_) if file_ else None,
        "in_governed_taxonomy": not divergence,
        "taxonomy_divergence": divergence,
        "reference": fields.get("reference"),
        "evidence": fields.get("evidence"),
        "required": fields.get("required"),
        "issue": fields.get("issue"),
        "track_under": fields.get("track_under") or fields.get("track"),
    }


def parse_comment(body: str) -> tuple[list[dict], bool]:
    """Parse one comment body into (findings, is_clean_review).

    A comment with no finding headers is a clean review only when it opens with
    "No findings"; otherwise it carries no review findings at all.
    """
    lines = body.replace("\r\n", "\n").split("\n")
    header_idx = [i for i, ln in enumerate(lines) if HEADER_RE.match(ln)]
    if not header_idx:
        return [], bool(NO_FINDINGS_RE.match(body))

    findings = []
    for n, start in enumerate(header_idx):
        end = header_idx[n + 1] if n + 1 < len(header_idx) else len(lines)
        m = HEADER_RE.match(lines[start])
        assert m is not None  # start came from HEADER_RE above
        finding = build_finding(m.group(1), m.group(2), m.group(3), lines[start + 1 : end])
        finding["raw"] = "\n".join(lines[start:end]).strip()
        findings.append(finding)
    return findings, False
