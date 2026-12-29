# Verification Host

GOVERNS caller inputs, pre-agent authorization and scope filtering, marketplace skill selection, the versions of the skill and of `spx`, and sealed verdict delivery for the pull-request verification host
SO THAT consuming repositories and maintainers
CAN RELY ON an agent-agnostic pull-request verification surface that executes caller-selected marketplace judgment only for authorized actors on in-scope changes and publishes the sealed Review run without host-imposed decisions

## Verification

### Audit: caller contract and skill selection

- caller-inputs: ALWAYS: the verification host exposes `skill`, `skill_command`, `skill_repository`, `ref`, `skill_path`, `agent`, `model`, `trusted_bots`, `allow_branch_preview`, and `spx_commit` as caller inputs, with `agent` defaulting to the Claude Code agent, `trusted_bots` naming no bot by default, `skill_repository` defaulting to `outcomeeng/plugins`, and `spx_commit` defaulting to a full-length commit SHA of `outcomeeng/spx`.
- marketplace-skill-judgment: ALWAYS: the verification host installs the verdict skill from a marketplace, at the commit `tools-from-main-at-main` chooses where that rule takes the skill from `main` and at the caller-supplied `ref` otherwise, and invokes it with zero host-authored prompt, taxonomy, finding shape, or arbiter logic of its own.
- sealed-review-output-preserved: NEVER: the verification host alters a skill's sealed verdict or invents findings of its own — the review gate's verdict is the Review run the review command seals (`approved` or `rejected`), which the host persists to the pull request and renders verbatim as governed in `outcomeeng/plugins-src` (`spx/61-verification.domain/41-review.capability` and `spx/61-verification.domain/15-verification-runs.adr.md`).
- review-verdict-gates-check: ALWAYS: the verification host reflects the sealed review verdict directly in its pull-request check status, failing the check whenever `terminalStatus` is `rejected` (or non-`approved`) or the sealed run's reviewed head differs from the pull-request head, after posting the rendered verdict comment.
- no-restated-plugin-governance: NEVER: a verification surface restates the review taxonomy, sealed-verdict contract, or merge gates governed in `outcomeeng/plugins-src` (`spx/61-verification.domain/41-review.capability`, `spx/61-verification.domain/15-verification-runs.adr.md`, and `spx/71-application.domain/15-merging.pdr.md`).

### Audit: versions of the skill and of `spx`

- tools-from-main-at-main: ALWAYS: a call of the verification host at the `main` branch of `outcomeeng/gh-actions` uses `spx` from the `main` branch of `outcomeeng/spx`, whatever `spx_commit` holds, and, where `skill_repository` is `outcomeeng/plugins`, the skill from the `main` branch of that repository, whatever `ref`, `allow_branch_preview`, and the `# BETA TESTER:` marker hold, and it takes a repository name in any letter case.
- tools-from-caller-elsewhere: ALWAYS: a call of the verification host at any other ref uses the caller's `ref` and `spx_commit`, and a call at `main` with another `skill_repository` uses the caller's `ref`.
- one-commit-for-each-call: ALWAYS: before the agent's job starts, each call of the verification host looks up once which commit each branch it takes a tool from under `tools-from-main-at-main` stands at, and every job of that call uses that commit, also when only failed jobs that come after the look-up run again.
- tool-commits-shown: ALWAYS: the summary of a run whose agent job starts names the commit of the skill and the commit of `spx` it uses, as far as the job fetched them, and each non-empty value of `ref` and of `spx_commit` other than `main` that `tools-from-main-at-main` set aside and that differs from the commit used in its place.
- full-sha-skill-ref-pinning: ALWAYS: a caller whose skill `tools-from-main-at-main` does not take from `main` pins the skill source `ref` by full-length commit SHA under the supply-chain discipline of [`spx/32-security.substrate/security.spec.md`](spx/32-security.substrate/security.spec.md), admitting a floating branch or tag ref only for a same-repo preview caller opting in with `allow_branch_preview` and carrying the `# BETA TESTER:` marker.
- unusable-version-fails-first: ALWAYS: a `ref` that is missing, or not pinned although no exception admits it, where `tools-from-main-at-main` does not take the skill from `main`, and a look-up of `one-commit-for-each-call` that fails end the run with an error that names the input or the look-up, before the caller workflow files are compared and whether or not they differ.

### Audit: authorization and scope gating

- caller-workflow-byte-match: ALWAYS: the verification host honors caller-supplied `skill`, `skill_repository`, `ref`, `spx_commit`, and `trusted_bots` inputs only after the `validate-workflow` gate of [`spx/32-security.substrate/security.spec.md`](spx/32-security.substrate/security.spec.md) verifies that the caller workflow at the pull-request head byte-matches the default branch, save for what `unusable-version-fails-first` judges ahead of it, skipping with a notice when they differ outside the explicit preview exception.
- collaborator-permission-gate: ALWAYS: the verification host launches the agent only after the pull-request author's repository collaborator permission resolves to `admin`, `maintain`, or `write`, or after `trusted-bot-admission` admits the pull request.
- trusted-bot-admission: ALWAYS: the verification host admits a pull request whose author lacks that permission only when its head branch stands in the base repository, GitHub reports the author's account as a bot, and the author's login equals an entry of the caller's `trusted_bots`; a pull request from a fork and a bot the caller does not name start no agent on this ground.
- no-untrusted-actor-spend: NEVER: a fork or read-only pull-request author, other than a bot that `trusted-bot-admission` admits, consumes agent credentials or token quota through the verification host — unauthorized actors skip the agent run.
- pre-agent-changed-file-filter: ALWAYS: a changed-file filter evaluates scope before the agent starts and skips the run on empty or out-of-scope pull requests.
- unforgeable-filter-file-source: NEVER: a security-gating changed-file filter decides from a push event's changed-file list alone — it resolves changed files through a checkout- or pull-request-API source that the pull-request head cannot forge.
