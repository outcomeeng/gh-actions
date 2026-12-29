# Verification Host

CONSTRAINS how the verification host constructs the isolated agent runtime, credentials, GitHub-context boundaries, verdict persistence, and 4.0 plugin tool and query handoff
TO a process-level sanitized coding-agent CLI subprocess with a credential-free checkout, a condition step ahead of that checkout and of every agent credential, a separate host-owned persistence job, preparatory Codex subscription auth, `spx` CLI deterministic execution, and `Edit`-enabled scratch-context handoff
SO THAT verdict skills execute with identical environment and credential posture across local and CI runs, prevent token leaks, and support isolated 4.0 Verifier dispatch

## Verification

### Audit: process isolation and credential boundary

- sanitized-cli-subprocess: ALWAYS: the verification host launches the agent CLI in a child process with a cleared environment (`env -i`, never via `anthropics/claude-code-action`) admitting only `PATH`, `HOME`, `TMPDIR`/`TMP`, `SPX_VERIFY_BASE_REF`, `SPX_VERIFY_HEAD_REF`, and either `ANTHROPIC_API_KEY` or `CLAUDE_CODE_OAUTH_TOKEN` for Claude or job-scoped `CODEX_HOME` for Codex, keeping `GITHUB_*`, `RUNNER_*`, `SPX_VERDICT_*`, and `CODEX_ACCESS_TOKEN` absent.
- credential-free-checkout: ALWAYS: the verification host checks out the skill workspace with `persist-credentials: false` so no GitHub token is persisted to `.git/config` within reach of the agent subprocess.
- condition-step-before-credentials: ALWAYS: the conditions of `ready-and-green-before-agent` of [`spx/54-verification-gates.surface/15-verification-host.pdr.md`](spx/54-verification-gates.surface/15-verification-host.pdr.md) are judged in `Check draft and required check`, the first step of the job that runs the agent, before its checkout and before any step that holds an agent credential, under a time limit of 125 minutes for the step, at which it fails; that job holds `checks: read` and `pull-requests: read` beside `contents: read`, reads the pull request and the check runs through the GitHub API with the job's own token, and passes that token to no agent subprocess.
- separate-verdict-persistence-job: ALWAYS: the `spx` CLI handles diff computation, validation, and the rendering of the sealed run, and verdict persistence runs in a separate host-owned job after the agent job completes; that job alone holds `pull-requests: write` and the `SPX_VERDICT_*` sink contract (`SPX_VERDICT_SINK`, `SPX_VERDICT_REPO`, `SPX_VERDICT_PR`, `SPX_VERDICT_TOKEN`), forms the comment from the verdict it is handed, and posts that comment via `gh pr comment`.
- no-skill-github-env-or-sink: NEVER: a verdict skill reads GitHub-specific environment variables, receives `SPX_VERDICT_*` routing or write credentials, or invokes pull-request persistence directly.
- preparatory-codex-subscription-auth: ALWAYS: when Codex is selected, `CODEX_ACCESS_TOKEN` is consumed only during preparatory `codex login` into job-scoped `CODEX_HOME` outside the checkout and is deleted by an `always()` cleanup step after success or failure before the job ends, with no cache or artifact carrying that state.
- no-codex-token-exposure-or-api-key: NEVER: the Codex adapter logs `CODEX_ACCESS_TOKEN`, retains authenticated state on a runner after job exit, or routes through an OpenAI Platform API key or `openai/codex-action`.

### Audit: shared axis and plugin handoff

- shared-agent-invocation-axis: ALWAYS: the agent is a configuration axis over the single invocation contract of [`spx/32-agent-invocation.substrate/agent-invocation.spec.md`](spx/32-agent-invocation.substrate/agent-invocation.spec.md) with the `spx` CLI as deterministic backend, each agent resolving its own marketplace-tuned variant of the selected skill.
- no-duplicate-agent-setup: NEVER: a verification surface embeds a second copy of the agent-invocation setup bypassing [`spx/32-agent-invocation.substrate/agent-invocation.spec.md`](spx/32-agent-invocation.substrate/agent-invocation.spec.md).
- claude-edit-tool-boundary: ALWAYS: the Claude Code verification invocation admits `Edit` in `--tools` alongside `Read,Grep,Glob,Write,Bash,Agent,Skill` matching `Edit(/$RUNNER_TEMP/**)` in `--allowedTools`, confining file edits to `$RUNNER_TEMP`.
- query-output-file-handoff: ALWAYS: when invoking `/product-graph review run`, the verification host stages neutral pull-request Review query context to a scratch file under `$RUNNER_TEMP` passed via `--query-output-file` so isolated Verifier dispatch succeeds without a Change Graph script.
