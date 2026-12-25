# Verification Host

GOVERNS caller inputs, pre-agent authorization and scope filtering, the base-branch condition for every skill command, marketplace skill selection, and sealed verdict delivery for the pull-request verification host
SO THAT consuming repositories and maintainers
CAN RELY ON an agent-agnostic pull-request verification surface that executes caller-selected marketplace judgment only for authorized actors on in-scope changes whose head contains the tip of their base branch and publishes the sealed Review run without host-imposed decisions

## Verification

### Audit: caller contract and skill selection

- caller-inputs: ALWAYS: the verification host exposes `skill`, `skill_command`, `ref`, `skill_path`, `agent`, `model`, and `trusted_bots` as caller inputs, with `agent` defaulting to the Claude Code agent and `trusted_bots` naming no bot by default.
- marketplace-skill-judgment: ALWAYS: the verification host installs the verdict skill from a marketplace at the caller-supplied `ref` and invokes it with zero host-authored prompt, taxonomy, finding shape, or arbiter logic of its own.
- full-sha-skill-ref-pinning: ALWAYS: production callers pin the skill source `ref` by full-length commit SHA under the supply-chain discipline of [`spx/32-security.substrate/security.spec.md`](spx/32-security.substrate/security.spec.md), admitting a floating branch or tag ref only for a same-repo preview caller opting in with `allow_branch_preview` and carrying the `# BETA TESTER:` marker.
- sealed-review-output-preserved: NEVER: the verification host alters a skill's sealed verdict or invents findings of its own — the review gate's verdict is the Review run the review command seals (`approved` or `rejected`), which the host persists to the pull request and renders verbatim as governed in `outcomeeng/plugins-src` (`spx/61-verification.domain/41-review.capability` and `spx/61-verification.domain/15-verification-runs.adr.md`).
- review-verdict-gates-check: ALWAYS: the verification host reflects the sealed review verdict directly in its pull-request check status, failing the check whenever `terminalStatus` is `rejected` (or non-`approved`) or the sealed run's reviewed head differs from the pull-request head, after posting the rendered verdict comment.
- sealed-result-required: ALWAYS: every skill command, an empty one included, passes the check only when the agent run saved a sealed verification run; the verification host finds that run among the saved runs, never through the agent's words, and when there is none it fails the check with an error that shows the agent's final lines.
- no-restated-plugin-governance: NEVER: a verification surface restates the review taxonomy, sealed-verdict contract, or merge gates governed in `outcomeeng/plugins-src` (`spx/61-verification.domain/41-review.capability`, `spx/61-verification.domain/15-verification-runs.adr.md`, and `spx/71-application.domain/15-merging.pdr.md`).

### Audit: authorization and scope gating

- caller-workflow-byte-match: ALWAYS: the verification host honors caller-supplied `skill`, `ref`, and `trusted_bots` inputs only after the `validate-workflow` gate of [`spx/32-security.substrate/security.spec.md`](spx/32-security.substrate/security.spec.md) verifies that the caller workflow at the pull-request head byte-matches the default branch, skipping with a notice when they differ outside the explicit preview exception.
- collaborator-permission-gate: ALWAYS: the verification host launches the agent only after the pull-request author's repository collaborator permission resolves to `admin`, `maintain`, or `write`, or after `trusted-bot-admission` admits the pull request.
- trusted-bot-admission: ALWAYS: the verification host admits a pull request whose author lacks that permission only when its head branch stands in the base repository, GitHub reports the author's account as a bot, and the author's login equals an entry of the caller's `trusted_bots`; a pull request from a fork and a bot the caller does not name start no agent on this ground.
- no-untrusted-actor-spend: NEVER: a fork or read-only pull-request author, other than a bot that `trusted-bot-admission` admits, consumes agent credentials or token quota through the verification host — unauthorized actors skip the agent run.
- pre-agent-changed-file-filter: ALWAYS: a changed-file filter evaluates scope before the agent starts and skips the run on empty or out-of-scope pull requests.
- current-base-before-agent: ALWAYS: for a pull request that has passed the caller-workflow comparison, the author's admission under `collaborator-permission-gate` or `trusted-bot-admission`, and the changed-file filter, the verification host starts the agent only when the pull-request head contains the tip of its base branch, and otherwise fails its `run-verification` check with an error that names the head, the tip, the commits the head lacks, and bringing the base branch into the pull request as the remedy.
- unforgeable-filter-file-source: NEVER: a security-gating changed-file filter decides from a push event's changed-file list alone — it resolves changed files through a checkout- or pull-request-API source that the pull-request head cannot forge.
