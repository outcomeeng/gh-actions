# Verification Host

CONSTRAINS how the verification host constructs the isolated agent runtime, credentials, GitHub-context boundaries, verdict persistence, and 4.0 plugin tool and query handoff
TO a process-level sanitized coding-agent CLI subprocess with a credential-free checkout, a separate host-owned persistence job, preparatory Codex subscription auth, `spx` CLI deterministic execution, and `Edit`-enabled scratch-context handoff
SO THAT verdict skills execute with identical environment and credential posture across local and CI runs, prevent token leaks, and support isolated 4.0 Verifier dispatch

## Verification

### Audit: process isolation and credential boundary

- sanitized-cli-subprocess: ALWAYS: the verification host launches the agent CLI in a child process with a cleared environment (`env -i`, never via `anthropics/claude-code-action`) admitting only `PATH`, `HOME`, `TMPDIR`/`TMP`, `SPX_VERIFY_BASE_REF`, `SPX_VERIFY_HEAD_REF`, and either `ANTHROPIC_API_KEY` or `CLAUDE_CODE_OAUTH_TOKEN` for Claude or job-scoped `CODEX_HOME` for Codex, keeping `GITHUB_*`, `RUNNER_*`, `SPX_VERDICT_*`, and `CODEX_ACCESS_TOKEN` absent.
- credential-free-checkout: ALWAYS: the verification host checks out the skill workspace with `persist-credentials: false` so no GitHub token is persisted to `.git/config` within reach of the agent subprocess.
- separate-verdict-persistence-job: ALWAYS: the `spx` CLI handles diff computation, validation, and verdict rendering, and verdict persistence runs in a separate host-owned job after the agent job completes; that job alone holds `pull-requests: write` and the `SPX_VERDICT_*` sink contract (`SPX_VERDICT_SINK`, `SPX_VERDICT_REPO`, `SPX_VERDICT_PR`, `SPX_VERDICT_TOKEN`) and posts the rendered verdict via `gh pr comment`.
- no-skill-github-env-or-sink: NEVER: a verdict skill reads GitHub-specific environment variables, receives `SPX_VERDICT_*` routing or write credentials, or invokes pull-request persistence directly.
- preparatory-codex-subscription-auth: ALWAYS: when Codex is selected, `CODEX_ACCESS_TOKEN` is consumed only during preparatory `codex login` into job-scoped `CODEX_HOME` outside the checkout and is deleted by an `always()` cleanup step after success or failure before the job ends, with no cache or artifact carrying that state.
- no-codex-token-exposure-or-api-key: NEVER: the Codex adapter logs `CODEX_ACCESS_TOKEN`, retains authenticated state on a runner after job exit, or routes through an OpenAI Platform API key or `openai/codex-action`.

### Audit: shared axis and plugin handoff

- shared-agent-invocation-axis: ALWAYS: the agent is a configuration axis over the single invocation contract of [`spx/32-agent-invocation.substrate/agent-invocation.spec.md`](spx/32-agent-invocation.substrate/agent-invocation.spec.md) with the `spx` CLI as deterministic backend, each agent resolving its own marketplace-tuned variant of the selected skill.
- no-duplicate-agent-setup: NEVER: a verification surface embeds a second copy of the agent-invocation setup bypassing [`spx/32-agent-invocation.substrate/agent-invocation.spec.md`](spx/32-agent-invocation.substrate/agent-invocation.spec.md).
- claude-edit-tool-boundary: ALWAYS: the Claude Code verification invocation admits `Edit` in `--tools` alongside `Read,Grep,Glob,Write,Bash,Agent,Skill` matching `Edit(/$RUNNER_TEMP/**)` in `--allowedTools`, confining file edits to `$RUNNER_TEMP`.
- query-output-file-handoff: ALWAYS: when invoking `/product-graph review run`, the verification host stages neutral pull-request Review query context to a scratch file under `$RUNNER_TEMP` passed via `--query-output-file` so isolated Verifier dispatch succeeds without a Change Graph script.
- hardened-container-fallback-execution: ALWAYS: on non-KVM CI runners executing `plugin-build` probes, the verification host runs the `plugin-build` hardened `--network none --read-only --cap-drop=ALL` container fallback driver over a host-owned UDS proxy socket with pinned `@sha256` guest images and zero host-home mounts, never executing untrusted container exports on the host.
- ci-signed-trial-manifest-emission: ALWAYS: the host-owned post-run job signs `trial-manifest.json` via `spx` (`driveMode: spx`) binding commit SHA, skill tree SHA, sandbox image digest, harness binary digests, proxy policy digest, grader commit SHA, canary digest, and full batch trial ledger, and persists cumulative `(repo, pr, head_sha)` attempt counts without granting signing credentials to the agent subprocess.
- is-error-and-headroom-fail-closed: ALWAYS: the verification host rejects any `is_error: true` execution record and allocates job-level `timeout-minutes` headroom above the step wall-clock budget so post-start timeouts, OOM kills (exit `137`), or cap aborts always conclude failed rather than dropping from the trial ledger.
