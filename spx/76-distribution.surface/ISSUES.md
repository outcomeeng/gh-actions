# ISSUES — distribution

## 1. Caller-workflow compliance test owns its fixtures and setup inline

`spx/76-distribution.surface/tests/test_caller-workflows.compliance.l1.py`
builds its violating payloads, manifest text, reusable-workflow text, README
text, and shared values (`EXPECTED_SHA`, `OTHER_SHA`, the `'15'` timeout) in
test-file helpers (`_example_text`, `_manifest_text`, `_write_reusable`,
`_write_workflow_call`, `_write_readme`, `_init_git_repo`). About fifteen tests
repeat the same temporary caller-workspace scaffolding and git-repo setup.

[`spx/21-self-test-harness.substrate/15-evidence-model.adr.md`](spx/21-self-test-harness.substrate/15-evidence-model.adr.md) places the `gh_actions` package's test
infrastructure — harnesses, generators, and inert fixtures — at
`gh_actions_testing/{harnesses,generators,fixtures}/`, outside any `tests/`
directory. The test file imports nothing from that home, so its fixtures and
scaffolding sit in the test file the ADR reserves for typed assertion evidence.

Raised as two filed findings (test-owned data; architectural duplication) by
the test-evidence audit of this node.

**Settled when** the caller-workspace scaffolding and git-repo setup live in a
harness under `gh_actions_testing/harnesses/`, the violating payloads and
shared values come from `gh_actions_testing/` generators or fixtures, and the
test file holds only assertions over them.

## 2. Release-lane caller templates await post-merge SHA re-pin after rename

`examples/caller-workflows/manifest.yaml` keeps `default_expected_sha` at
`f1fb76a6599b6c3baae97c9bf0a38431108cfa78` until the rename to
`outcomeeng.yml` and `outcomeeng-verification.yml` merges to `main`, because
the merge commit SHA does not exist before merge.

**Settled when** a post-merge follow-up updates `default_expected_sha` in
`examples/caller-workflows/manifest.yaml` to the merged `main` commit and
re-renders the caller templates and README release-lane snippets.

## 3. L1 compliance test performs `tmp_path` filesystem I/O and `git` subprocesses

`spx/76-distribution.surface/tests/test_caller-workflows.compliance.l1.py`
writes temporary workspace files to `tmp_path` across 22 tests and spawns real
`git` subprocesses via `_init_git_repo` across 5 tests, crossing the L1
pure-unit boundary into filesystem and subprocess I/O (pre-existing at
`e4703d43`).

Raised as a standing `level-boundary` finding by the test-evidence audit of
this Node.

**Settled when** the filesystem and `git`-subprocess tests live in an L2
compliance test file (`test_caller-workflows.compliance.l2.py`) while the L1
file covers only pure in-memory parsing and validation logic.

## 4. Caller-workflow test coupling, private seam, and edge-case gaps

`spx/76-distribution.surface/tests/test_caller-workflows.compliance.l1.py`
carries pre-existing test-evidence defects at `e4703d43`:
- `test_write_workspace_updates_examples_and_manifest` calls `write_workspace`
  directly rather than invoking `main(["--write", ...])` (`partial-coupling`).
- `test_manifest_parser_rejects_invalid_yaml` calls private `_parse_manifest`,
  and 14 drift tests assert exact unexported English `Drift.message` strings
  (`predicate-seam-and-oracle-coupling`).
- Validation paths for `schema_version != 1`, non-mapping manifest YAML,
  non-empty non-SHA `--expected-sha`, and non-40-hex `default_expected_sha`
  have no unit tests yet.

Raised by the test-evidence audit of this Node.

**Settled when** a follow-up Change routes `--write` and manifest-parsing
checks through the public CLI/API, asserts structured drift fields rather than
raw English prose, and adds unit tests for the remaining SHA and manifest
validation error paths.

## 5. Pure helpers in `gh_actions/push_secrets.py` lack pytest unit tests

`parse_github_remote` and `has_claude_workflow` in `gh_actions/push_secrets.py`
are deterministic Python guards currently evidenced only by audit (pre-existing
at `e4703d43`).

**Settled when** a follow-up Change adds pytest unit tests for
`parse_github_remote` and `has_claude_workflow` under
`spx/76-distribution.surface/tests/`.
