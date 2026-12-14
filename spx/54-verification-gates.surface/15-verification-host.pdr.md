# Verification Host

GOVERNS caller inputs, pre-agent authorization and scope filtering, marketplace skill selection, and sealed verdict delivery for the pull-request verification host
SO THAT consuming repositories and maintainers
CAN RELY ON an agent-agnostic pull-request verification surface that executes caller-selected marketplace judgment only for authorized actors on in-scope changes and publishes the sealed Review run without host-imposed decisions

## Verification

### Audit: caller contract and skill selection

- caller-inputs: ALWAYS: the verification host exposes `skill`, `skill_command`, `ref`, `skill_path`, `agent`, and `model` as caller inputs, with `agent` defaulting to the Claude Code agent.
- marketplace-skill-judgment: ALWAYS: the verification host installs the verdict skill from a marketplace at the caller-supplied `ref` and invokes it with zero host-authored prompt, taxonomy, finding shape, or arbiter logic of its own.
- full-sha-skill-ref-pinning: ALWAYS: production callers pin the skill source `ref` by full-length commit SHA under the supply-chain discipline of [`spx/32-security.substrate/security.spec.md`](spx/32-security.substrate/security.spec.md), admitting a floating branch or tag ref only for a same-repo preview caller opting in with `allow_branch_preview` and carrying the `# BETA TESTER:` marker.
- sealed-review-output-preserved: NEVER: the verification host imposes a decision of its own on a skill's output or alters the skill's output contract — the review gate's output is the Review run the review command seals, approved or rejected, which the host persists to the pull request and renders verbatim as governed in `outcomeeng/plugins-src` (`spx/61-verification.domain/41-review.capability` and `spx/61-verification.domain/15-verification-runs.adr.md`).
- no-restated-plugin-governance: NEVER: a verification surface restates the review taxonomy, sealed-verdict contract, or merge gates governed in `outcomeeng/plugins-src` (`spx/61-verification.domain/41-review.capability`, `spx/61-verification.domain/15-verification-runs.adr.md`, and `spx/71-application.domain/15-merging.pdr.md`).

### Audit: authorization and scope gating

- caller-workflow-byte-match: ALWAYS: the verification host honors caller-supplied `skill` and `ref` inputs only after the `validate-workflow` gate of [`spx/32-security.substrate/security.spec.md`](spx/32-security.substrate/security.spec.md) verifies that the caller workflow at the pull-request head byte-matches the default branch, skipping with a notice when they differ outside the explicit preview exception.
- collaborator-permission-gate: ALWAYS: the verification host launches the agent only after the pull-request author's repository collaborator permission resolves to `admin`, `maintain`, or `write`.
- no-untrusted-actor-spend: NEVER: a fork or read-only pull-request author consumes agent credentials or token quota through the verification host — unauthorized actors skip the agent run.
- pre-agent-changed-file-filter: ALWAYS: a changed-file filter evaluates scope before the agent starts, skips the run on empty or out-of-scope pull requests, and never skips pull requests that touch `SKILL.md` or `references/*.md` as markdown-only changes.
- repo-root-scripts-rejected: NEVER: the verification host accepts a pull request that adds, modifies, or retains any file under repository-root `scripts/` — pre-agent validation fails closed naming the offending paths.
- ci-signed-trial-manifest-contract: ALWAYS: when executing `plugin-build` probe verification in CI, the verification host emits a CI-signed `spx` `trial-manifest.json` (`driveMode: spx`, zero caller-forged Probes) binding the full composite run tuple and reports cumulative `(repo, pr, head_sha)` attempt counts so local workstation pass-at-k runs never qualify as merge proof.
- unforgeable-filter-file-source: NEVER: a security-gating changed-file filter decides from a push event's changed-file list alone — it resolves changed files through a checkout- or pull-request-API source that the pull-request head cannot forge.
