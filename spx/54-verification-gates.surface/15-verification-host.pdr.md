# Verification Host

GOVERNS caller inputs, pre-agent authorization and scope filtering, the draft and required-check conditions for a review, marketplace skill selection, and sealed verdict delivery for the pull-request verification host
SO THAT consuming repositories and maintainers
CAN RELY ON an agent-agnostic pull-request verification surface that executes caller-selected marketplace judgment only for authorized actors on in-scope changes that are no draft and have passed the check their caller names, shows red checks when such a review ends without a verdict, and publishes the sealed Review run without host-imposed decisions

## Verification

### Audit: caller contract and skill selection

- caller-inputs: ALWAYS: the verification host exposes `skill`, `skill_command`, `ref`, `skill_path`, `agent`, `model`, `required_check`, and `required_check_timeout_minutes` as caller inputs, with `agent` defaulting to the Claude Code agent, `required_check` to none, and `required_check_timeout_minutes` to 30.
- marketplace-skill-judgment: ALWAYS: the verification host installs the verdict skill from a marketplace at the caller-supplied `ref` and invokes it with zero host-authored prompt, taxonomy, finding shape, or arbiter logic of its own.
- full-sha-skill-ref-pinning: ALWAYS: production callers pin the skill source `ref` by full-length commit SHA under the supply-chain discipline of [`spx/32-security.substrate/security.spec.md`](spx/32-security.substrate/security.spec.md), admitting a floating branch or tag ref only for a same-repo preview caller opting in with `allow_branch_preview` and carrying the `# BETA TESTER:` marker.
- sealed-review-output-preserved: NEVER: the verification host alters a skill's sealed verdict or invents findings of its own — the review gate's verdict is the Review run the review command seals (`approved` or `rejected`), which the host persists to the pull request and renders verbatim as governed in `outcomeeng/plugins-src` (`spx/61-verification.domain/41-review.capability` and `spx/61-verification.domain/15-verification-runs.adr.md`).
- review-verdict-gates-check: ALWAYS: the verification host reflects the sealed review verdict directly in its pull-request check status, failing the check whenever `terminalStatus` is `rejected` (or non-`approved`) or the sealed run's reviewed head differs from the pull-request head, after posting the rendered verdict comment.
- no-restated-plugin-governance: NEVER: a verification surface restates the review taxonomy, sealed-verdict contract, or merge gates governed in `outcomeeng/plugins-src` (`spx/61-verification.domain/41-review.capability`, `spx/61-verification.domain/15-verification-runs.adr.md`, and `spx/71-application.domain/15-merging.pdr.md`).

### Audit: authorization and scope gating

- caller-workflow-byte-match: ALWAYS: the verification host honors caller-supplied `skill` and `ref` inputs only after the `validate-workflow` gate of [`spx/32-security.substrate/security.spec.md`](spx/32-security.substrate/security.spec.md) verifies that the caller workflow at the pull-request head byte-matches the default branch, skipping with a notice when they differ outside the explicit preview exception.
- collaborator-permission-gate: ALWAYS: the verification host launches the agent only after the pull-request author's repository collaborator permission resolves to `admin`, `maintain`, or `write`.
- no-untrusted-actor-spend: NEVER: a fork or read-only pull-request author consumes agent credentials or token quota through the verification host — unauthorized actors skip the agent run.
- ready-and-green-before-agent: ALWAYS: for a pull request that has passed the caller-workflow comparison, the author's permission check, and the changed-file filter, the verification host starts the agent only when the pull request is no draft and, where the caller names a `required_check`, that check has concluded `success` on the pull-request head; it waits up to `required_check_timeout_minutes` for a check that has not started or not concluded.
- missing-verdict-is-red: ALWAYS: for a pull request that has passed the caller-workflow comparison, the author's permission check, and the changed-file filter, the `run-verification` check fails when the pull request is a draft or its `required_check` is red, missing, or unfinished at the time limit, with an error that names the condition and says that no verdict exists; and the `post-verdict` check fails, never skips, whenever `run-verification` fails, for any cause. A pull request that one of those three gates turns away keeps both checks skipped. In a run that is canceled, such as by a newer push, `run-verification` ends as canceled and `post-verdict` posts and fails nothing.
- pre-agent-changed-file-filter: ALWAYS: a changed-file filter evaluates scope before the agent starts and skips the run on empty or out-of-scope pull requests.
- unforgeable-filter-file-source: NEVER: a security-gating changed-file filter decides from a push event's changed-file list alone — it resolves changed files through a checkout- or pull-request-API source that the pull-request head cannot forge.
