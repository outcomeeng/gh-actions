---
id: 01a2701f-5e3c-7498-8f8c-9f64c9ee9267
malleability: implementation
---

# Security

SUPPLIES the product's trust boundary — full-SHA dependency pinning with Renovate-managed updates, least-privilege permissions with explicit per-job grants, collaborator-permission authorization with caller-named bots on the verification host, caller-workflow byte-match validation for caller-driven pull-request surfaces, no-interpolation secret handling, and sanitized agent-subprocess containment
SO THAT every reusable workflow and the surfaces built on it
CAN run only for authorized actors, against dependencies that cannot be redirected, with the narrowest permissions, and without leaking secrets

## Assertions

### Test.Compliance: security workflow steps

- [runner-dependencies-agreement](tests/test_runner-dependencies-agreement.compliance.l1.py): ALWAYS: extracted-shell execution of `Validate runner dependencies` across `.github/workflows/{claude,outcomeeng,claude-code-review,outcomeeng-verification}.yml` proves all four copies exit `0` when `gh` and `jq` are present on `PATH`, and exit non-zero naming every missing dependency on stderr when `gh`, `jq`, or both are absent.
- [collaborator-permission-agreement](tests/test_collaborator-permission-agreement.compliance.l1.py): ALWAYS: extracted-shell execution of `Check actor permission` (`.github/workflows/{claude,outcomeeng}.yml`) and `Check PR author permission` (`.github/workflows/{claude-code-review,outcomeeng-verification}.yml`) proves all four workflows agree on authorization outputs and fail-closed behavior: `admin`, `maintain`, and `write` emit `authorized=true` to `GITHUB_OUTPUT` with exit `0`; `read`, `triage`, `none`, empty permission, empty `ACTOR` or `PR_AUTHOR`, and `Not Found` (404) API errors emit a `::notice::` and `authorized=false` to `GITHUB_OUTPUT` with exit `0`; and any non-404 `gh api` failure exits non-zero without emitting `authorized=true`.
- [caller-workflow-validation-agreement](tests/test_caller-workflow-validation-agreement.compliance.l1.py): ALWAYS: extracted-shell execution of `Compare caller workflow file to default branch` across `.github/workflows/{claude-code-review,outcomeeng-verification}.yml` proves both workflows extract the caller workflow path from `WORKFLOW_REF`, emit `matches=true` to `GITHUB_OUTPUT` with exit `0` when non-empty PR-head and default-branch caller blobs match (in `outcomeeng-verification.yml` with `preview=false`, and with a full 40-hex `SKILL_REF` or, under the preview conditions below, a non-SHA one), and emit `matches=false` (in `outcomeeng-verification.yml` with `preview=false`) with a `::notice::` and exit `0` when missing on the default branch, missing at PR head, or mismatched outside the preview exception; while `outcomeeng-verification.yml` additionally admits a caller file that differs from the default branch or is missing there, with `matches=true` and `preview=true` (and a non-SHA `SKILL_REF`), solely when `ALLOW_BRANCH_PREVIEW=true`, `HEAD_REPO == BASE_REPO` (rejecting forks), and decoded head workflow content carries `# BETA TESTER:`, rejecting non-40-hex `SKILL_REF` values outside that preview condition with `::error::` and exit `1` and propagating non-404 API errors.

### Test.Compliance: trusted bot admission

- [trusted-bot-admission](tests/test_trusted-bot-admission.compliance.l1.py): ALWAYS: extracted-shell execution of `Admit trusted bot` in `.github/workflows/outcomeeng-verification.yml` emits exactly one `authorized` line to `GITHUB_OUTPUT` with exit `0`: `true` when the preceding permission check emitted `true`, or when the head repository equals the base repository, the author's account type is `Bot`, and the author's login equals an entry of the whitespace- or comma-separated `trusted_bots` input; and `false` in every other case, including an empty list, a bot the list does not name, an entry that matches the login only as a glob, a prefix, or a substring, a named login whose account type is not `Bot`, a head repository that is a fork or is missing, and an empty login.

### Audit: copied steps

- copied-steps-agree: ALWAYS: the copies of `Validate runner dependencies` in `.github/workflows/{claude,outcomeeng,claude-code-review,outcomeeng-verification}.yml` hold the same shell, and so do the copies of `Check actor permission` in `.github/workflows/{claude,outcomeeng}.yml` and those of `Check PR author permission` in `.github/workflows/{claude-code-review,outcomeeng-verification}.yml`, which differ in the wording of their messages alone.

### Audit: authorization, permissions, and containment

- collaborator-permission-gate: ALWAYS: the `authorize` job resolves the actor's permission via `repos/{owner}/{repo}/collaborators/{actor}/permission` and the agent job runs only on `admin`, `maintain`, or `write`, or, in `outcomeeng-verification.yml` alone, for a bot that `trusted-bot-admission` admits, where the step `Admit trusted bot` runs after every permission check that ends without an error and its output alone is the job's `authorized` output; other actors yield a skipped (not failed) job.
- caller-workflow-validate-gate: ALWAYS: a pull-request surface whose behavior is driven by caller-supplied inputs — including judgment-code `skill` and `ref` inputs — runs a `validate-workflow` job that compares the caller workflow at the pull-request head to the default branch and skips with a notice when they differ outside an explicit same-repo preview exception, so a same-repo pull request cannot redirect those inputs.
- least-privilege-permissions: ALWAYS: every workflow declares top-level `permissions: {}` with explicit per-job grants limited to the narrowest permissions each job requires — least privilege bounds the blast radius of a compromised step.
- no-run-interpolation: NEVER: a secret or user-controlled input reaches a `run:` body via `${{ }}` interpolation — values flow through `with:` inputs or step- or job-level `env:` bindings, keeping step-scoped credentials confined to their owning steps.
- sanitized-subprocess-containment: ALWAYS: when a workflow invokes an isolated agent CLI directly in a child process rather than via a wrapper action, it launches that subprocess with a process-level cleared environment admitting only OS minimums, explicit non-secret input parameters, and the selected agent credential or job-scoped agent home — keeping ambient CI/runner variables (`GITHUB_*`, `RUNNER_*`), host-side output-routing or write-credential variables, and raw preparatory tokens absent — and checks out the workspace without persisted repository credentials (`persist-credentials: false`), with host-side write persistence running in a separate job.

### Audit: supply-chain pinning and evidence

- full-sha-uses-pinning: ALWAYS: every `uses:` reference is pinned by full-length commit SHA with a trailing `# tag` or `# branch` comment that Renovate advances.
- claude-action-renovate-cadence: ALWAYS: `anthropics/claude-code-action` is tracked by a dedicated Renovate rule with a weekday update cadence while remaining full-SHA pinned to concrete release tags, so trusted beta consumers on `outcomeeng/gh-actions@main` receive reviewed upstream fixes from this repository and production consumers receive them through pinned reusable-workflow update pull requests.
- skill-ref-sha-pinning: ALWAYS: a caller-supplied `skill` source `ref` input that selects judgment code running with agent credentials follows the same full-SHA pinning discipline: a production caller pins a full-length commit SHA, and a floating ref is admitted only for a trusted-boundary same-repo preview caller carrying the documented `# BETA TESTER:` exception marker.
- security-evidence-model: ALWAYS: security verification follows [`spx/21-self-test-harness.substrate/15-evidence-model.adr.md`](spx/21-self-test-harness.substrate/15-evidence-model.adr.md), proving the compliance of security workflow steps through extracted-shell pytest tests while combining `actionlint` and `shellcheck` workflow validation, the in-repo self-test harness, and audit assertions, the agreement of copied steps among them, without YAML-string tests.
