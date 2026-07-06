"""Mapping evidence: finite input->output correspondences in the parser.

Header lines map to (severity, concern, file, line); cited paths map to a kind.
Each row is a known case, so this is parameterized mapping coverage.
"""

from __future__ import annotations

import pytest

from review_findings.parse import classify_path, parse_comment, parse_location

# (header line, severity, concern, file, line)
HEADER_CASES = [
    ("### BLOCKING [evidence]: spx/a.enabler/a.md:11", "blocking", "evidence", "spx/a.enabler/a.md", "11"),
    ("### DEBT [consistency]: src/domains/verify/verify.ts:351", "debt", "consistency", "src/domains/verify/verify.ts", "351"),
    ("### BLOCKING [security]: src/x.ts:109-117", "blocking", "security", "src/x.ts", "109-117"),
    ("### FOLLOW-UP [security]: `src/x.ts` — `fn`", "follow-up", "security", "src/x.ts", None),
    ("### DEBT [standards]: spx/41-test.enabler/95-planning.enabler", "debt", "standards", "spx/41-test.enabler/95-planning.enabler", None),
    ("### DEBT [evidence]: testing/generators/verify/verify.ts (arb)", "debt", "evidence", "testing/generators/verify/verify.ts", None),
]


@pytest.mark.parametrize("line,severity,concern,file_,lineno", HEADER_CASES)
def test_header_parses_to_fields(line, severity, concern, file_, lineno):
    findings, is_clean = parse_comment(line + "\nReference: r.\n")
    assert not is_clean
    assert len(findings) == 1
    f = findings[0]
    assert (f["severity"], f["concern"], f["file"], f["line"]) == (severity, concern, file_, lineno)


# (path, expected kind)
PATH_KIND_CASES = [
    ("spx/x/15-y.adr.md", "decision-adr"),
    ("spx/x/15-y.pdr.md", "decision-pdr"),
    ("spx/x/tests/z.compliance.l1.test.ts", "test"),
    ("testing/generators/verify/verify.ts", "test"),
    ("spx/x/y.md", "spec"),
    ("src/domains/verify/verify.ts", "code"),
    ("spx/x/spx.status.json", "spec-tree-other"),
    ("CLAUDE.md", "other"),
]


@pytest.mark.parametrize("path,kind", PATH_KIND_CASES)
def test_path_classifies_to_kind(path, kind):
    assert classify_path(path) == kind


# (raw location, file, line)
LOCATION_CASES = [
    ("src/x.ts:12", "src/x.ts", "12"),
    ("src/x.ts:12-15", "src/x.ts", "12-15"),
    ("`src/x.ts` — `fn`", "src/x.ts", None),
    ("src/x.ts, buildThing", "src/x.ts", None),
    ("spx/a.enabler/b.enabler", "spx/a.enabler/b.enabler", None),
]


@pytest.mark.parametrize("raw,file_,lineno", LOCATION_CASES)
def test_location_splits_file_and_line(raw, file_, lineno):
    assert parse_location(raw) == (file_, lineno)
