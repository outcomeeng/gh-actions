---
id: 01a26d50-4e7e-7020-8321-c2936b6a8a07
malleability: implementation
---

# Distribution

EXPOSES copy-paste caller templates, per-environment repository-variable overrides, adoption documentation, and secret provisioning tooling
TO consuming repositories and their maintainers
SO THAT a downstream repository
CAN adopt a reusable workflow by copying a SHA-pinned caller stub, setting one secret, and tuning behavior through repository variables without editing workflow logic

## Assertions

### Test.Compliance: caller workflow templates

- [caller-template-manifest-sync](tests/test_caller-workflows.compliance.l1.py): ALWAYS: each `workflow_call` reusable workflow has a manifest entry and matching drop-in caller template under `examples/caller-workflows/` with zero missing or extra example templates or unmanaged reusables, and `write_workspace` regenerates templates and manifest SHA consistently.
- [caller-sha-and-ref-validation](tests/test_caller-workflows.compliance.l1.py): ALWAYS: caller-workflow validation enforces full 40-hex commit SHA values from `resolve_git_sha`, rejects conflicting `--expected-sha` and `--expected-ref` flags or an empty `--expected-sha` value, and rejects invalid manifest YAML syntax.
- [caller-uses-comment-exact-match](tests/test_caller-workflows.compliance.l1.py): ALWAYS: drift detection checks every executable `uses:` line against the expected full SHA and exact trailing `# <tracked_ref>` comment (rejecting prefix matches) while ignoring commented-out `uses:` lines, across both caller templates and README release-lane snippets.
- [caller-timeout-default-parity](tests/test_caller-workflows.compliance.l1.py): ALWAYS: each caller template's `timeout_minutes` fallback matches its reusable workflow's declared `timeout_minutes` default, failing when either default or fallback drifts or is missing.
- [pinned-commit-accepts-caller](tests/test_pinned-commit-accepts-caller.compliance.l2.py): ALWAYS: drift detection reports every caller template and README release-lane snippet whose pinned commit does not hold the reusable workflow it names, or holds one that does not declare an input or secret the caller passes, and reports a pinned commit that the repository's history does not contain.

### Test.Property: caller manifest and SHA validation

- [caller-manifest-and-sha-error-paths](tests/test_caller-manifest-and-sha-error-paths.property.l2.py): For any manifest YAML document whose root is not a mapping, whose `schema_version` is not integer `1` (including booleans), or whose `default_expected_sha` is not a 40-character hexadecimal string, `load_manifest` raises `ValueError`; and for any non-empty `--expected-sha` string that is not a 40-character hexadecimal string, the CLI exits with a non-zero `SystemExit` without mutating the manifest.

### Audit: evidence model

- evidence-model-conformance: ALWAYS: caller-workflow and secret-provisioning verification follows [`spx/21-self-test-harness.substrate/15-evidence-model.adr.md`](spx/21-self-test-harness.substrate/15-evidence-model.adr.md), placing deterministic Python tests in `tests/` and test infrastructure in `gh_actions_testing/` while auditing platform-keystore and `gh` CLI boundaries.

### Audit: consumer lanes

- readme-template-parity: ALWAYS: README snippets teach the same beta and release consumer lanes that `examples/caller-workflows/` implements, so copy-paste documentation and caller templates present one adoption contract.
- beta-and-release-lanes: ALWAYS: the distribution surface documents two consumer lanes: a beta lane that deliberately uses `@main` with an explicit `# BETA TESTER:` marker, and a release lane that uses a full-length SHA with trailing `# main` for Renovate-managed production consumers.
- shareable-renovate-preset: ALWAYS: production consumers receive a shareable Renovate preset for `outcomeeng/gh-actions` reusable pins so copied caller workflows get grouped, SHA-pinned update PRs without each consumer inventing dependency-update policy.
- no-unmarked-mutable-caller-pin: NEVER: a shipped caller template pins a mutable ref (`@main` / `@v1`) except under the documented beta-tester exception carrying an explicit `# BETA TESTER:` marker comment.
- caller-model-documentation-current: ALWAYS: `README.md` and `examples/caller-workflows/` document current Claude model examples (zero `claude-opus-4-7` references), document the explicit verification model default alongside the `OUTCOMEENG_VERIFICATION_MODEL` repository-variable override, and keep `examples/caller-workflows/outcomeeng-verification.yml`'s Renovate-tracked CLI version fallbacks (`OUTCOMEENG_VERIFICATION_CLAUDE_CODE_VERSION`, `OUTCOMEENG_VERIFICATION_CODEX_VERSION`) in parity with `.github/workflows/outcomeeng-verification.yml`'s defaults (`>= 2.1.346` and `>= 0.177.4`).
- trusted-bots-adoption: ALWAYS: no caller template and no self-test caller names a bot of its own. The caller template of the verification host shows the line that passes `trusted_bots` from the variable `OUTCOMEENG_VERIFICATION_TRUSTED_BOTS`, commented out while its pinned commit does not declare the input. The self-test caller passes `trusted_bots` from the variable `OUTCOMEENG_VERIFICATION_SELF_TEST_TRUSTED_BOTS` alone, which no caller template reads, so that a list an organization sets for its consumers does not reach it. `README.md` documents the input's form and empty default, the reason for the separate variable, and three limits: a pull request from a fork is never admitted through the input, a pull request that changes the caller workflow file gets no review outside the preview exception, and a pull request by Dependabot gets no agent credential from the repository's Actions secrets.
- verification-caller-ready-and-check: ALWAYS: `examples/caller-workflows/outcomeeng-verification.yml` and `.github/workflows/outcomeeng-verification-repo.yml` start on `opened`, `synchronize`, `reopened`, and `ready_for_review`, and grant `checks: read`. The template passes `required_check` from the variable `OUTCOMEENG_VERIFICATION_REQUIRED_CHECK`, empty by default. The self-test caller passes it from the variable `OUTCOMEENG_VERIFICATION_SELF_TEST_REQUIRED_CHECK` alone, which no caller template reads, so that a check an organization names for its consumers does not reach it. `README.md` documents the trigger, the permission, both variables, the reason for the separate one, and that a caller without `checks: read` cannot start the review.

### Audit: secret provisioning

- github-remote-parsing: ALWAYS: secret provisioning resolves `owner/name` from SSH (`git@github.com:owner/name[.git]`) and HTTPS (`https://github.com/owner/name[.git]`) origin remotes and rejects non-GitHub hosts or malformed paths.
- claude-workflow-presence-guard: ALWAYS: secret provisioning checks `.github/workflows/*.{yml,yaml}` for an installed Claude workflow marker (`CLAUDE_CODE_OAUTH_TOKEN`, `anthropics/claude-code-action`, or `outcomeeng/gh-actions/.github/workflows/claude`) and exits non-zero when absent or outside a GitHub repository.
- secret-provisioning-cli-modes: ALWAYS: `gh_actions/push_secrets.py` exposes `check` (reporting whether `CLAUDE_CODE_OAUTH_TOKEN` is set via `gh secret list`) and `push` (including `--dry-run` preview without mutating secrets), exiting non-zero on missing repository/workflow guards, empty token input, or `gh secret set` failure.
- keystore-secret-retrieval: ALWAYS: `push` resolves `CLAUDE_CODE_OAUTH_TOKEN` from macOS Keychain JSON (`Claude Code-credentials` -> `claudeAiOauth.accessToken`) first, falls back to hidden TTY prompt (`getpass`) or non-TTY stdin when unavailable, rejects empty values, and pushes via `gh secret set --body` without printing or committing the secret value.

### Audit: naming

- outcomeeng-names: ALWAYS: no reusable workflow, self-test caller or caller template of `gh-actions` carries `product-tree` in its file name — the mention and verification surfaces ship as `outcomeeng.yml` and `outcomeeng-verification.yml` with no alias under the old names — and every repository variable a caller template or self-test caller reads is named `OUTCOMEENG_*`.
