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

- [caller-template-manifest-sync](tests/test_caller-workflows.compliance.l1.py): ALWAYS: in the workspace it is given, the caller-workflow check reports each `.yml` or `.yaml` file under `examples/caller-workflows/`, the manifest aside, that the manifest does not declare; each caller template the manifest declares that does not exist; each `.yml` file in `.github/workflows/` that holds an indented line `workflow_call:` and that the manifest does not declare; each reusable workflow the manifest declares that exists without such a line; and each one that does not exist while its caller template does. It reports nothing in a workspace that has none of these faults and none that `caller-uses-comment-exact-match` or `caller-timeout-default-parity` names. Writing a commit SHA into a workspace whose only fault is an older SHA puts the new one into the caller templates, `README.md`, and the manifest's `default_expected_sha`, after which the check against the new SHA reports nothing.
- [caller-sha-and-ref-validation](tests/test_caller-workflows.compliance.l1.py): ALWAYS: caller-workflow validation enforces full 40-hex commit SHA values from `resolve_git_sha`, rejects conflicting `--expected-sha` and `--expected-ref` flags or an empty `--expected-sha` value, and rejects invalid manifest YAML syntax.
- [caller-uses-comment-exact-match](tests/test_caller-workflows.compliance.l1.py): ALWAYS: for each reusable workflow the manifest declares whose caller template exists, the caller-workflow check reads the executable `uses:` lines of that template and of `README.md` that call it at a SHA of 40 lowercase hexadecimal digits and end in exactly the comment `# <tracked_ref>`. It reports each such line whose SHA is not the expected one, and it reports the template or `README.md` when it holds no such line. A line whose comment only begins with the tracked ref is no such line, and neither is a commented-out one.
- [caller-timeout-default-parity](tests/test_caller-workflows.compliance.l1.py): ALWAYS: for each reusable workflow the manifest declares that exists together with its caller template, the caller-workflow check compares three values with the manifest's `timeout_default` and reports each one that differs or is missing: the caller template's fallback for the manifest's `timeout_var`, the reusable workflow's declared `timeout_minutes` default, and the reusable workflow's own fallback in `fromJSON(inputs.timeout_minutes || '<value>')`.

### Test.Property: caller manifest and SHA validation

- [caller-manifest-and-sha-error-paths](tests/test_caller-manifest-and-sha-error-paths.property.l2.py): For any manifest YAML document whose root is not a mapping, whose `schema_version` is not integer `1` (including booleans), or whose `default_expected_sha` is not a 40-character hexadecimal string, `load_manifest` raises `ValueError`; and for any non-empty `--expected-sha` string that is not a 40-character hexadecimal string, the CLI exits with a non-zero `SystemExit` without mutating the manifest.

### Audit: caller workflow check

- caller-check-in-just-check: ALWAYS: `just check` runs `python -m gh_actions.check_caller_workflows --check` on the files of this repository and fails when the program reports a drift.

### Audit: evidence model

- evidence-model-conformance: ALWAYS: caller-workflow and secret-provisioning verification follows [`spx/21-self-test-harness.substrate/15-evidence-model.adr.md`](spx/21-self-test-harness.substrate/15-evidence-model.adr.md), placing deterministic Python tests in `tests/` and test infrastructure in `gh_actions_testing/` while auditing platform-keystore and `gh` CLI boundaries.

### Audit: consumer lanes

- readme-template-parity: ALWAYS: README snippets teach the same beta and release consumer lanes that `examples/caller-workflows/` implements, so copy-paste documentation and caller templates present one adoption contract.
- beta-and-release-lanes: ALWAYS: the distribution surface documents two consumer lanes: a beta lane that deliberately uses `@main` with an explicit `# BETA TESTER:` marker, and a release lane that uses a full-length SHA with trailing `# main` for Renovate-managed production consumers. `README.md` says that in the beta lane the verification host takes `spx`, and the skill where it comes from `outcomeeng/plugins`, from their `main` branches and sets aside the versions a caller passes, that a merge into either `main` branch reaches each new such run at once, and that running only the failed jobs of a run again keeps its commits. It says that a repository that wants other versions calls the host at a full-length commit SHA, where the `ref` and `spx_commit` it passes count, and that it tries a branch of the skill from there with `allow_branch_preview`, the `# BETA TESTER:` marker, and a pull request from the same repository. The caller template of the verification host says that a caller at `@main` does not choose these versions.
- shareable-renovate-preset: ALWAYS: production consumers receive a shareable Renovate preset for `outcomeeng/gh-actions` reusable pins so copied caller workflows get grouped, SHA-pinned update PRs without each consumer inventing dependency-update policy.
- no-unmarked-mutable-caller-pin: NEVER: a shipped caller template pins a mutable ref (`@main` / `@v1`) except under the documented beta-tester exception carrying an explicit `# BETA TESTER:` marker comment.
- caller-model-documentation-current: ALWAYS: `README.md` and `examples/caller-workflows/` document current Claude model examples (zero `claude-opus-4-7` references), document the explicit verification model default alongside the `OUTCOMEENG_VERIFICATION_MODEL` repository-variable override, and keep `examples/caller-workflows/outcomeeng-verification.yml`'s Renovate-tracked CLI version fallbacks (`OUTCOMEENG_VERIFICATION_CLAUDE_CODE_VERSION`, `OUTCOMEENG_VERIFICATION_CODEX_VERSION`) in parity with `.github/workflows/outcomeeng-verification.yml`'s defaults (`>= 2.1.346` and `>= 0.177.4`).
- trusted-bots-adoption: ALWAYS: no caller template and no self-test caller names a bot of its own. The caller template of the verification host shows the line that passes `trusted_bots` from the variable `OUTCOMEENG_VERIFICATION_TRUSTED_BOTS`, commented out while its pinned commit does not declare the input. The self-test caller passes `trusted_bots` from the variable `OUTCOMEENG_VERIFICATION_SELF_TEST_TRUSTED_BOTS` alone, which no caller template reads, so that a list an organization sets for its consumers does not reach it. `README.md` documents the input's form and empty default, the reason for the separate variable, and three limits: a pull request from a fork is never admitted through the input, a pull request that changes the caller workflow file gets no review outside the preview exception, and a pull request by Dependabot gets no agent credential from the repository's Actions secrets.
- verification-caller-ready-and-check: ALWAYS: `examples/caller-workflows/outcomeeng-verification.yml` and `.github/workflows/outcomeeng-verification-repo.yml` start on `opened`, `synchronize`, `reopened`, and `ready_for_review`, and grant `checks: read`. The template shows the line that passes `required_check` from the variable `OUTCOMEENG_VERIFICATION_REQUIRED_CHECK`, empty by default, commented out while its pinned commit does not declare the input. The self-test caller passes it from the variable `OUTCOMEENG_VERIFICATION_SELF_TEST_REQUIRED_CHECK` alone, which no caller template reads, so that a check an organization names for its consumers does not reach it. `README.md` documents the trigger, the permission, both variables, the reason for the separate one, and these limits: a caller without `checks: read` cannot start the review; one without `ready_for_review` starts none when a draft turns ready; a check that turns green after the review has failed starts none, until somebody pushes or re-runs the failed jobs; and `required_check` names a check run, never a commit status, and none of the review's own checks.

### Audit: secret provisioning

- github-remote-parsing: ALWAYS: secret provisioning resolves `owner/name` from SSH (`git@github.com:owner/name[.git]`) and HTTPS (`https://github.com/owner/name[.git]`) origin remotes and rejects non-GitHub hosts or malformed paths.
- claude-workflow-presence-guard: ALWAYS: secret provisioning checks `.github/workflows/*.{yml,yaml}` for an installed Claude workflow marker (`CLAUDE_CODE_OAUTH_TOKEN`, `anthropics/claude-code-action`, or `outcomeeng/gh-actions/.github/workflows/claude`) and exits non-zero when absent or outside a GitHub repository.
- secret-provisioning-cli-modes: ALWAYS: `gh_actions/push_secrets.py` exposes `check` (reporting whether `CLAUDE_CODE_OAUTH_TOKEN` is set via `gh secret list`) and `push` (including `--dry-run` preview without mutating secrets), exiting non-zero on missing repository/workflow guards, empty token input, or `gh secret set` failure.
- keystore-secret-retrieval: ALWAYS: `push` resolves `CLAUDE_CODE_OAUTH_TOKEN` from macOS Keychain JSON (`Claude Code-credentials` -> `claudeAiOauth.accessToken`) first, falls back to hidden TTY prompt (`getpass`) or non-TTY stdin when unavailable, rejects empty values, and pushes via `gh secret set --body` without printing or committing the secret value.

### Audit: naming

- outcomeeng-names: ALWAYS: no reusable workflow, self-test caller or caller template of `gh-actions` carries `product-tree` in its file name — the mention and verification surfaces ship as `outcomeeng.yml` and `outcomeeng-verification.yml` with no alias under the old names — and every repository variable a caller template or self-test caller reads is named `OUTCOMEENG_*`.
