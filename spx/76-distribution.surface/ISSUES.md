# ISSUES — distribution

## 1. Caller-workflow compliance test owns its fixtures and setup inline

`spx/76-distribution.surface/tests/test_caller_workflows.compliance.l1.py`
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

`spx/76-distribution.surface/tests/test_caller_workflows.compliance.l1.py`
writes temporary workspace files to `tmp_path` across 22 tests and spawns real
`git` subprocesses via `_init_git_repo` across 5 tests, crossing the L1
pure-unit boundary into filesystem and subprocess I/O (pre-existing at
`e4703d43`).

Raised as a standing `level-boundary` finding by the test-evidence audit of
this Node.

**Settled when** the filesystem and `git`-subprocess tests live in an L2
compliance test file (`test_caller_workflows.compliance.l2.py`) while the L1
file covers only pure in-memory parsing and validation logic.
