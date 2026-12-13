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

- [parse-finding-entries](tests/test_review-findings.scenario.l1.py):
  - Given a reviewer comment whose body carries finding entries
  - When the extractor parses it
  - Then each entry becomes a record holding its severity, concern, cited location, file, line, path kind, and labelled body fields.
- [backticked-location-parsing](tests/test_review-findings.scenario.l1.py):
  - Given a finding entry citing a backtick-wrapped file location with no line number
  - When the extractor parses it
  - Then surrounding backticks are stripped to yield the file path, `None` line, and matching path kind.
- [clean-review-pass](tests/test_review-findings.scenario.l1.py):
  - Given a reviewer comment that opens with "No findings"
  - When the extractor parses it
  - Then the comment is recorded as a clean review pass carrying no findings.
- [aggregate-by-configured-reviewer](tests/test_review-findings.scenario.l1.py):
  - Given comments across a set of pull requests using either the default REST login `claude[bot]` or an explicit `--reviewer` override
  - When the extractor builds its result
  - Then it counts only comments authored by that reviewer and reports counts by severity, concern, cited-path kind, and pull request.
- [cli-json-report](tests/test_review-findings.scenario.l1.py):
  - Given pull-request numbers and a repository at the command-line entrypoint
  - When invoked with `--out <path>` or without `--out`
  - Then it writes the formatted JSON report to `--out <path>` when given and prints the same JSON report to stdout otherwise.

### Test.Mapping: [path-kind-mapping](tests/test_review-findings.mapping.l1.py)

A finding's cited path maps by Product Tree path convention to one `PathKind` artifact-kind bucket in precedence order.

| Case | Cited path convention | Artifact-kind bucket |
| --- | --- | --- |
| adr-path | Ends with `.adr.md` | `decision-adr` |
| pdr-path | Ends with `.pdr.md` | `decision-pdr` |
| test-path | Contains `.test.` or `/tests/`, or starts with `testing/` or `<package>_testing/` | `test` |
| spec-path | Starts with `spx/` and ends with `.md` (excluding ADR, PDR, and test paths) | `spec` |
| code-path | Starts with `src/` or `gh_actions/` (excluding ADR, PDR, and test paths) | `code` |
| tree-other-path | Starts with `spx/` (excluding ADR, PDR, test, and `.md` spec paths) | `product-tree-other` |
| unrecognized-path | Any other unrecognized path | `other` |

### Test.Compliance: label vocabulary

- [preserve-reviewer-labels](tests/test_review-findings.compliance.l1.py): ALWAYS: the extractor records whatever severity and concern labels a finding comment carries, without validating them against a fixed set — the label vocabulary it reads is the reviewer's output, not a contract this Node owns.

### Audit: external boundary and cross-reference

- gh-cli-fetch-boundary: ALWAYS: the extractor reads a pull request's comments through `gh api repos/{repo}/issues/{pr}/comments --paginate` with `check=True` so `gh` CLI failures propagate rather than silently yielding empty findings, while deterministic parsing and classification run through an injected fetcher under the pytest lane of [`spx/21-self-test-harness.substrate/15-evidence-model.adr.md`](spx/21-self-test-harness.substrate/15-evidence-model.adr.md).
- review-taxonomy-cross-reference: NEVER: this Node restates or judges findings against the review the review gate runs — that review is governed in `outcomeeng/plugins-src` by `spx/61-verification.domain/41-review.capability` and cross-referenced, never copied.
