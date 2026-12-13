---
id: 01a26d50-4e7d-72a2-927d-715450e0c580
malleability: implementation
---

# Review Findings

PROVIDES structured extraction and classification of the review gate's findings from a pull request — parsing the reviewer's posted finding comments into records and aggregating them by severity, concern, cited-path kind, and pull request
SO THAT this product's maintainers
CAN preserve and assess what the review gate catches across pull requests

## Assertions

### Test.Scenario: comment extraction and aggregation

- [parse-finding-entries](tests/test_review_findings.scenario.l1.py): Given a reviewer comment whose body carries finding entries, when the extractor parses it, then each entry becomes a record holding its severity, concern, cited location, file, line, path kind, and labelled body fields.
- [backticked-location-parsing](tests/test_review_findings.scenario.l1.py): Given a finding entry citing a backtick-wrapped file location with no line number, when the extractor parses it, then backticks and trailing punctuation are stripped to yield the file path, `None` line, and matching path kind.
- [clean-review-pass](tests/test_review_findings.scenario.l1.py): Given a reviewer comment that opens with "No findings", when the extractor parses it, then the comment is recorded as a clean review pass carrying no findings.
- crlf-and-non-review-comments: Given a comment with CRLF line endings or a comment carrying neither finding headers nor a leading "No findings" marker, when the extractor parses it, then CRLF lines normalize cleanly and non-review comments return an empty finding list with `is_clean` false.
- empty-and-column-location-edges: Given a finding header with an empty location or a lint-style `path:line:col` location, when location parsing runs, then an empty location yields `(None, None)` with `path_kind` `None` and a `path:line:col` token is not split as a line number.
- [aggregate-by-configured-reviewer](tests/test_review_findings.scenario.l1.py): Given comments across a set of pull requests, when the extractor builds its result using either the default REST login `claude[bot]` or an explicit `--reviewer` override, then it counts only comments authored by that reviewer and reports counts by severity, concern, cited-path kind, and pull request.
- [cli-json-report](tests/test_review_findings.scenario.l1.py): Given pull-request numbers and a repository at the command-line entrypoint, when invoked with `--out <path>` it writes the formatted JSON report to that file and when invoked without `--out` it prints the same JSON report to stdout.

### Test.Mapping: [path-kind-mapping](tests/test_review_findings.mapping.l1.py)

| Cited path convention | Artifact-kind bucket |
| --- | --- |
| Ends with `.adr.md` | `decision-adr` |
| Ends with `.pdr.md` | `decision-pdr` |
| Contains `.test.` or `/tests/`, or starts with `testing/` or `<package>_testing/` | `test` |
| Starts with `spx/` and ends with `.md` (excluding ADR, PDR, and test paths) | `spec` |
| Starts with `src/` or `gh_actions/` (excluding ADR, PDR, and test paths) | `code` |
| Starts with `spx/` (excluding ADR, PDR, test, and `.md` spec paths) | `product-tree-other` |
| Any other unrecognized path | `other` |

### Test.Compliance: label vocabulary

- [preserve-reviewer-labels](tests/test_review_findings.compliance.l1.py): ALWAYS: the extractor records whatever severity and concern labels a finding comment carries, without validating them against a fixed set — the label vocabulary it reads is the reviewer's output, not a contract this Node owns.

### Audit: external boundary and cross-reference

- gh-cli-fetch-boundary: ALWAYS: the extractor reads a pull request's comments through `gh api repos/{repo}/issues/{pr}/comments --paginate` with `check=True` so `gh` CLI failures propagate rather than silently yielding empty findings, while the deterministic parsing and classification it feeds run through an injected fetcher and carry the pytest lane.
- review-taxonomy-cross-reference: NEVER: this Node restates or judges findings against the review the review gate runs — that review is governed in `outcomeeng/plugins-src` by `spx/61-verification.domain/41-review.capability` and cross-referenced, never copied.
