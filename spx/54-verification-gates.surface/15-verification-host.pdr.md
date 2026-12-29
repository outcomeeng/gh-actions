# Verification Host

GOVERNS caller inputs, pre-agent authorization and scope filtering, marketplace skill selection, and sealed verdict delivery for the pull-request verification host
SO THAT consuming repositories and maintainers
CAN RELY ON an agent-agnostic pull-request verification surface that executes caller-selected marketplace judgment only for authorized actors on in-scope changes and publishes the sealed Review run without a judgment of the host's own on the reviewed change

## Verification

### Audit: caller contract and skill selection

- caller-inputs: ALWAYS: the verification host exposes `skill`, `skill_command`, `ref`, `skill_path`, `agent`, `model`, and `trusted_bots` as caller inputs, with `agent` defaulting to the Claude Code agent and `trusted_bots` naming no bot by default.
- marketplace-skill-judgment: ALWAYS: the verification host installs the verdict skill from a marketplace at the caller-supplied `ref` and invokes it with zero host-authored prompt, taxonomy, finding shape, or arbiter logic of its own.
- full-sha-skill-ref-pinning: ALWAYS: production callers pin the skill source `ref` by full-length commit SHA under the supply-chain discipline of [`spx/32-security.substrate/security.spec.md`](spx/32-security.substrate/security.spec.md), admitting a floating branch or tag ref only for a same-repo preview caller opting in with `allow_branch_preview` and carrying the `# BETA TESTER:` marker.
- no-restated-plugin-governance: NEVER: a verification surface restates the review taxonomy, sealed-verdict contract, or merge gates governed in `outcomeeng/plugins-src` (`spx/61-verification.domain/41-review.capability`, `spx/61-verification.domain/15-verification-runs.adr.md`, and `spx/71-application.domain/15-merging.pdr.md`).

### Audit: verdict delivery

- sealed-review-output-preserved: NEVER: the verification host alters a skill's sealed verdict or invents findings of its own — the review gate's verdict is the Review run the review command seals (`approved` or `rejected`) as governed in `outcomeeng/plugins-src` (`spx/61-verification.domain/41-review.capability` and `spx/61-verification.domain/15-verification-runs.adr.md`), which the host persists to the pull request without its event log and otherwise verbatim, cut only as `long-verdict-cut-openly` says and withheld only as `verdict-withheld` and `canceled-run-posts-nothing` say, and missing there only when the verdict did not reach the job that posts it or GitHub did not take the comment, which `review-verdict-gates-check` turns into a failed check.
- long-verdict-cut-openly: ALWAYS: when one pull-request comment cannot hold the rendered verdict, the comment leaves out whole findings, no more than it has to and those that do not block first, says before the findings how many it shows and how many the verdict holds, and, when the verdict does not fit even without findings, gives its status, its run token and these counts in its place.
- whole-verdict-linked: ALWAYS: the comment links to the attempt of the workflow run that keeps the whole verdict, in its summary or, where a summary cannot hold it or the agent's job was canceled before it wrote one, in a file of that run, for as long as GitHub keeps that summary or file.
- verdict-withheld: NEVER: the verification host posts a verdict that itself, or whose review journal, event log included, holds unaltered a credential of the agent that `verdict-without-credential` of [`spx/32-agent-invocation.substrate/agent-invocation.spec.md`](spx/32-agent-invocation.substrate/agent-invocation.spec.md) compares, a verdict it could not check for one, a verdict whose reviewed head holds a NUL character, or a verdict whose status, run token or findings do not have the form that `verdict-comment-by-size` there asks of them.
- canceled-run-posts-nothing: NEVER: the verification host posts a verdict once the workflow run is canceled.
- review-verdict-gates-check: ALWAYS: unless the workflow run is canceled, or the agent's job is canceled before its verdict has reached the job that posts it, a Review through the verification host fails the pull-request check when the agent seals no Review run, when the sealed verdict is anything but `approved`, when the reviewed head of the sealed Review run is missing or differs from the pull-request head, when the host withholds the verdict, when the verdict does not reach the job that posts it, and when that job cannot post the comment.
- verdict-judged-after-comment: ALWAYS: unless the workflow run is canceled, the job that posts the verdict judges each verdict that reaches it, and its reviewed head, after it has posted the comment, withheld the verdict or failed to post it, whether or not the comment leaves findings out.

### Audit: authorization and scope gating

- caller-workflow-byte-match: ALWAYS: the verification host honors caller-supplied `skill`, `ref`, and `trusted_bots` inputs only after the `validate-workflow` gate of [`spx/32-security.substrate/security.spec.md`](spx/32-security.substrate/security.spec.md) verifies that the caller workflow at the pull-request head, and at the commit the run takes it from, byte-matches the default branch, skipping with a notice when they differ outside the explicit preview exception.
- collaborator-permission-gate: ALWAYS: the verification host launches the agent only after the pull-request author's repository collaborator permission resolves to `admin`, `maintain`, or `write`, or after `trusted-bot-admission` admits the pull request.
- trusted-bot-admission: ALWAYS: the verification host admits a pull request whose author lacks that permission only when its head branch stands in the base repository, GitHub reports the author's account as a bot, and the author's login equals an entry of the caller's `trusted_bots`; a pull request from a fork and a bot the caller does not name start no agent on this ground.
- no-untrusted-actor-spend: NEVER: a fork or read-only pull-request author, other than a bot that `trusted-bot-admission` admits, consumes agent credentials or token quota through the verification host — unauthorized actors skip the agent run.
- pre-agent-changed-file-filter: ALWAYS: a changed-file filter evaluates scope before the agent starts and skips the run on empty or out-of-scope pull requests.
- unforgeable-filter-file-source: NEVER: a security-gating changed-file filter decides from a push event's changed-file list alone — it resolves changed files through a checkout- or pull-request-API source that the pull-request head cannot forge.
