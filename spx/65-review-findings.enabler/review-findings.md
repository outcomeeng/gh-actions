# Review Findings

PROVIDES structured extraction and classification of the review gate's findings from a pull request — parsing the reviewer's posted finding comments into records and aggregating them by severity, concern, cited-path kind, and pull request
SO THAT this product's maintainers
CAN preserve and assess what the review gate catches across pull requests

## Assertions

### Scenarios

- Given a reviewer comment whose body carries finding entries, when the extractor parses it, then each entry becomes a record holding its severity, concern, cited location, file, and line ([test](tests/test_review_findings.scenario.l1.py))
- Given a reviewer comment that opens with "No findings", when the extractor parses it, then the comment is recorded as a clean review pass carrying no findings ([test](tests/test_review_findings.scenario.l1.py))
- Given comments across a set of pull requests, when the extractor builds its result, then it aggregates the findings and reports counts by severity, concern, cited-path kind, and pull request, counting only comments authored by the configured reviewer ([test](tests/test_review_findings.scenario.l1.py))
- Given pull-request numbers and a repository, when the extractor runs at its command-line entrypoint, then it writes a JSON report of the findings and their classification ([test](tests/test_review_findings.scenario.l1.py))

### Mappings

- A finding's cited path maps by Product Tree path convention to an artifact-kind bucket — an ADR or PDR decision, a spec, a test, code under a `src/` or `gh_actions/` root, another Product Tree path, or other for anything unrecognized ([test](tests/test_review_findings.mapping.l1.py))

### Compliance

- ALWAYS: the extractor records whatever severity and concern labels a finding comment carries, without validating them against a fixed set — the label vocabulary it reads is the reviewer's output, not a contract this node owns ([test](tests/test_review_findings.compliance.l1.py))
- ALWAYS: the extractor reads a pull request's comments through the `gh` CLI — its one external-interaction boundary — so that shell-out is evidenced by audit rather than the pytest lane, mirroring the secret-provisioning boundary of `spx/76-distribution.enabler/distribution.md`; the deterministic parsing and classification it feeds run through an injected fetcher and carry the pytest lane ([audit])

### Audit: review cross-reference

- review-taxonomy-cross-reference: NEVER: this node restates or judges findings against the review the review gate runs — that review is governed in `outcomeeng/plugins-src` by `spx/61-verification.domain/41-review.capability` and cross-referenced, never copied.
