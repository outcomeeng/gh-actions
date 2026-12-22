# ISSUES — distribution

## 1. Caller-workflow compliance test owns its fixtures and setup inline

`spx/76-distribution.surface/tests/test_caller-workflows.compliance.l1.py`
builds its violating payloads, manifest text, reusable-workflow text, README
text, and shared values (`EXPECTED_SHA`, `OTHER_SHA`, the `'15'` timeout) in
test-file helpers (`_example_text`, `_manifest_text`, `_write_reusable`,
`_write_workflow_call`, `_write_readme`, `_init_git_repo`). Nineteen tests repeat
the same temporary caller-workspace scaffolding, and five repeat the git-repo
setup.

[`spx/21-self-test-harness.substrate/15-evidence-model.adr.md`](spx/21-self-test-harness.substrate/15-evidence-model.adr.md) places the `gh_actions` package's test
infrastructure — harnesses, generators, and inert fixtures — at
`gh_actions_testing/{harnesses,generators,fixtures}/`, outside any `tests/`
directory. Only the `spx_commit` parity tests stage their workspace through that
home, with `gh_actions_testing/harnesses/caller_workspace.py`. The helpers and
shared values named above still sit in the test file the ADR reserves for typed
assertion evidence.

Raised as two filed findings (test-owned data; architectural duplication) by
the test-evidence audit of this node.

**Settled when** the caller-workspace scaffolding and git-repo setup live in a
harness under `gh_actions_testing/harnesses/`, the violating payloads and
shared values come from `gh_actions_testing/` generators or fixtures, and the
test file holds only assertions over them.

## 2. Release-lane caller templates await post-merge SHA re-pin after rename

`examples/caller-workflows/manifest.yaml` keeps `default_expected_sha` at
`f1fb76a6599b6c3baae97c9bf0a38431108cfa78`, a commit from before the rename to
`outcomeeng.yml` and `outcomeeng-verification.yml`. Neither file exists at that
commit, so a caller copied from either template cannot start. The rename merged
to `main` in #106 as `e4703d43`, and the pin has not moved since.

**Settled when** a follow-up updates `default_expected_sha` in
`examples/caller-workflows/manifest.yaml` to a `main` commit that holds the
renamed workflows, and re-renders the caller templates and README release-lane
snippets.

## 3. L1 compliance test performs `tmp_path` filesystem I/O and `git` subprocesses

`spx/76-distribution.surface/tests/test_caller-workflows.compliance.l1.py`
writes temporary workspace files to `tmp_path` across 25 tests and spawns real
`git` subprocesses via `_init_git_repo` across 5 tests, crossing the L1
pure-unit boundary into filesystem and subprocess I/O (22 of the 25
pre-existing at `e4703d43`, three added with the `spx_commit` parity check).

Raised as a standing `level-boundary` finding by the test-evidence audit of
this Node.

**Settled when** the filesystem and `git`-subprocess tests live in an L2
compliance test file (`test_caller-workflows.compliance.l2.py`) while the L1
file covers only pure in-memory parsing and validation logic.

## 4. Caller-workflow test coupling and private-seam gaps

`spx/76-distribution.surface/tests/test_caller-workflows.compliance.l1.py`
carries pre-existing test-evidence defects at `e4703d43`:

- `test_write_workspace_updates_examples_and_manifest` calls `write_workspace`
  directly rather than invoking `main(["--write", ...])` (`partial-coupling`).
- `test_manifest_parser_rejects_invalid_yaml` calls private `_parse_manifest`,
  and 18 drift tests assert exact unexported English `Drift.message` strings
  (two of them added with the `spx_commit` parity check)
  (`predicate-seam-and-oracle-coupling`).

Raised by the test-evidence audit of this Node.

**Settled when** a follow-up Change routes `--write` and manifest-parsing
checks through the public CLI/API and asserts structured drift fields rather
than raw English prose.

## 5. Pure helpers in `gh_actions/push_secrets.py` lack pytest unit tests

`parse_github_remote` and `has_claude_workflow` in `gh_actions/push_secrets.py`
are deterministic Python guards currently evidenced only by audit (pre-existing
at `e4703d43`).

**Settled when** a follow-up Change adds pytest unit tests for
`parse_github_remote` and `has_claude_workflow` under
`spx/76-distribution.surface/tests/`.

## 6. Caller-workflow compliance test mutation-falsifiability and oracle-independence gaps

`spx/76-distribution.surface/tests/test_caller-workflows.compliance.l1.py`
carries four pre-existing test-evidence defects inherited unchanged from
`e4703d43:spx/76-distribution.enabler/tests/test_caller_workflows.compliance.l1.py`:

- `mutation-falsifiability`: `test_drift_rejects_tracked_ref_comment_prefix_match`
  and `test_readme_drift_rejects_tracked_ref_comment_prefix_match` set
  `tracked_ref="release"` against `# main` (a disjoint branch name rather than
  a prefix extension such as `# release-next` or `# main-next`), so removing
  the end-of-line anchor in `_uses_pattern` leaves both tests passing.
- `mutation-falsifiability`: `test_drift_ignores_commented_uses_lines`
  places `EXPECTED_SHA` on the commented `# uses:` line and `OTHER_SHA` on the
  executable `uses:` line, so matching commented lines yields the same single
  `Drift`; `check_readme_snippets` has no commented-out `uses:` coverage.
- `mutation-falsifiability`: `test_main_rejects_conflicting_expected_sha_and_ref`
  and `test_main_rejects_empty_expected_sha` use bare `pytest.raises(SystemExit)`
  without asserting `exc_info.value.code not in (None, 0)`.
- `oracle-independence`: `test_resolve_git_sha_returns_full_sha`
  uses `caller_workflows.FULL_SHA_RE.fullmatch(sha)` (the production regex) as
  its own oracle.

Raised by the test-evidence audit of this Node.

**Settled when** a follow-up Change replaces the disjoint tracked-ref inputs
with prefix extensions, tests commented-out `uses:` lines carrying mismatched
SHAs across both caller examples and README snippets, asserts non-zero
`SystemExit.code`, and validates `resolve_git_sha` against the commit SHA
independently recorded when initializing the test repository.
