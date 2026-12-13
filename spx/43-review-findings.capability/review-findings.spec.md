---
id: 01a26d50-4e7d-72a2-927d-715450e0c580
malleability: implementation
---

# Review Findings

PROVIDES structured extraction and classification of the review gate's findings from a pull request — parsing the reviewer's posted finding comments into records and aggregating them by severity, concern, cited-path kind, and pull request, verified per [`spx/21-self-test-harness.substrate/15-evidence-model.adr.md`](spx/21-self-test-harness.substrate/15-evidence-model.adr.md)
SO THAT this product's maintainers
CAN preserve and assess what the review gate catches across pull requests

## Assertions

### Test.Scenario: comment extraction and aggregation

- [parse-finding-entries](tests/test_review_findings.scenario.l1.py): Given a reviewer comment whose body carries finding entries, when the extractor parses it, then each entry becomes a record holding its severity, concern, cited location, file, and line.
- [clean-review-pass](tests/test_review_findings.scenario.l1.py): Given a reviewer comment that opens with "No findings", when the extractor parses it, then the comment is recorded as a clean review pass carrying no findings.
- [aggregate-by-configured-reviewer](tests/test_review_findings.scenario.l1.py): Given comments across a set of pull requests, when the extractor builds its result, then it aggregates the findings and reports counts by severity, concern, cited-path kind, and pull request, counting only comments authored by the configured reviewer.
- [cli-json-report](tests/test_review_findings.scenario.l1.py): Given pull-request numbers and a repository, when the extractor runs at its command-line entrypoint, then it writes a JSON report of the findings and their classification.

### Test.Mapping: [path-kind-mapping](tests/test_review_findings.mapping.l1.py)

| Cited path convention | Artifact-kind bucket |
| --- | --- |
| Ends with `.adr.md` | `decision-adr` |
| Ends with `.pdr.md` | `decision-pdr` |
| Contains `.test.` or `/tests/`, or starts with `testing/` or `<package>_testing/` | `test` |
| Starts with `spx/` and ends with `.md` (excluding ADR, PDR, and test paths) | `spec` |
| Starts with `src/` or `gh_actions/` | `code` |
| Starts with `spx/` (other non-Markdown tree paths) | `product-tree-other` |
| Any other unrecognized path | `other` |

### Test.Compliance: label vocabulary

- [preserve-reviewer-labels](tests/test_review_findings.compliance.l1.py): ALWAYS: the extractor records whatever severity and concern labels a finding comment carries, without validating them against a fixed set — the label vocabulary it reads is the reviewer's output, not a contract this Node owns.

### Audit: external boundary and cross-reference

- gh-cli-fetch-boundary: ALWAYS: the extractor reads a pull request's comments through the `gh` CLI — its one external-interaction boundary — so that shell-out is evidenced by audit rather than the pytest lane, while the deterministic parsing and classification it feeds run through an injected fetcher and carry the pytest lane.
- review-taxonomy-cross-reference: NEVER: this Node restates or judges findings against the review the review gate runs — that review is governed in `outcomeeng/plugins-src` by `spx/61-verification.domain/41-review.capability` and cross-referenced, never copied.
