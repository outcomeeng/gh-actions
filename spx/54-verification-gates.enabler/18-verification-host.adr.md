# Verification Host Architecture

CONSTRAINS how the verification host workflow installs and invokes verdict skills, isolates credentials, and persists verdicts
TO direct CLI execution of a marketplace verdict skill in a process-level sanitized environment over the shared invocation shape of `spx/32-agent-invocation.enabler`, backed by the `spx` CLI and a separate host-owned persistence job
SO THAT a verdict skill receives identical environment and credential isolation in CI and local runs, no raw token or GitHub credential leaks into the skill process or runner state, and verdict judgment stays decoupled from CI plumbing

## Verification

### Audit: verdict boundary

- marketplace-skill-host-only: ALWAYS: a verification surface installs its verdict skill from a marketplace at the caller-supplied ref and executes diff computation, validation, and aggregation solely through the `spx` CLI, carrying no baked-in prompt, taxonomy, finding shape, or arbiter of its own.
- cross-referenced-review-governance: NEVER: the verification host restates the review specification (`spx/61-verification.domain/41-review.capability`), sealed-verdict contract (`spx/61-verification.domain/15-verification-runs.adr.md`), or merge gates (`spx/71-application.domain/15-merging.pdr.md`) governed in `outcomeeng/plugins-src`.
- separate-persistence-job-sink: ALWAYS: pull-request verdict persistence runs in a separate host job after the agent job, holding `pull-requests: write` and the entire `SPX_VERDICT_*` sink contract (`SPX_VERDICT_SINK`, `SPX_VERDICT_REPO`, `SPX_VERDICT_PR`, `SPX_VERDICT_TOKEN`) exclusively in its own persistence step so the agent job holds neither sink routing variables nor pull-request write credentials and posts the CLI-rendered verdict via `gh pr comment`.
- shared-invocation-axis: ALWAYS: each verification-host agent adapter translates the shared invocation shape of `spx/32-agent-invocation.enabler` to resolve its own marketplace-tuned skill variant rather than embedding a second invocation contract.

### Audit: launch isolation

- process-level-sanitized-env: ALWAYS: the host starts the agent CLI in a child process with a cleared environment (`env -i`) admitting only `PATH`, `HOME`, `TMPDIR`/`TMP`, `SPX_VERIFY_BASE_REF`, `SPX_VERIFY_HEAD_REF`, and—for Claude Code only—`ANTHROPIC_API_KEY` or `CLAUDE_CODE_OAUTH_TOKEN`, keeping `GITHUB_*`, `RUNNER_*`, `SPX_VERDICT_*`, and raw `CODEX_ACCESS_TOKEN` absent so verdict skills stay CI-agnostic.
- no-git-config-token: ALWAYS: the skill workspace checkout uses `persist-credentials: false` so no GitHub token reaches the skill subprocess through `.git/config`.
- codex-subscription-isolation: ALWAYS: the Codex adapter authenticates via ChatGPT-workspace subscription entitlement in a preparatory step writing job-scoped state outside the checkout without routing through an OpenAI Platform API key or `openai/codex-action` proxy, keeps `CODEX_ACCESS_TOKEN` absent from the agent environment and host logs, excludes that state from caches and artifacts, and deletes it in an `always()` cleanup step before job end.
