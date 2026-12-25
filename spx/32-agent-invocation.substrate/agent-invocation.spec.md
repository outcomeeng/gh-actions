---
id: 01a2701f-5e3d-7e3b-9117-9ecc4b87e55a
malleability: implementation
---

# Agent Invocation

SUPPLIES a common agent-run setup — coding-agent selection across Claude Code, Codex, and Gemini, provider and runtime routing across Anthropic API, Bedrock, Vertex, OpenAI / cloud review, and further providers, agent authentication including subscription-backed Codex authentication, agent plugin and marketplace installation, and tool-boundary composition
SO THAT this product's agent-surface nodes
CAN invoke an AI coding agent through one configurable shape regardless of agent and provider, with the required plugins installed and the matching tools allowed

## Assertions

### Test.Compliance: execution outcome, plugin derivation, and invocation inputs

- [execution-record-outcome-resolution](tests/test_outcome-resolution.compliance.l1.py): ALWAYS: an agent-invoking job fails unless the agent run's execution record shows a completed run — an absent, truncated, non-array, result-less, or error-reporting record is rejected with an actionable message.
- [outcome-resolution-shell-parity](tests/test_outcome-resolution.compliance.l1.py): ALWAYS: the outcome-resolution step's inline shell agrees across every workflow file that carries it.
- [plugin-derivation-shell-parity](tests/test_plugin-derivation.compliance.l1.py): ALWAYS: the plugin-derivation step's inline shell agrees across every workflow file that carries it.
- [retired-plugin-ids](tests/test_plugin-derivation.compliance.l1.py): NEVER: the plugin list a reusable workflow derives carries a retired plugin id, `spec-tree@outcomeeng` or `product-tree@outcomeeng` — an enabled `enabledPlugins` entry or an `extra_plugins` entry naming one installs `product-graph@outcomeeng` and `change-graph@outcomeeng` once each in its place, a disabled entry installs nothing in its place, and a plugin of the same name from another marketplace and every other enabled plugin stay in the list.
- [additional-env-agreement](tests/test_additional-env-agreement.compliance.l1.py): ALWAYS: extracted-shell execution of `Apply additional env` across `.github/workflows/{claude,outcomeeng,claude-code-review}.yml` proves all three copies are byte-identical, accept empty `ADDITIONAL_ENV` or `"{}"` (and valid empty JSON objects) with exit `0` and no `GITHUB_ENV` writes, reject malformed or non-object JSON (`[]`, scalar, `null`) with non-zero exit and no `GITHUB_ENV` writes, reject any key failing `^[A-Za-z_][A-Za-z0-9_]*$` with `::error::` and exit `1`, and export each valid key with its stringified value (preserving multiline values) via heredoc-delimited `GITHUB_ENV` records.
- [claude-args-composition-agreement](tests/test_claude-args-composition-agreement.compliance.l1.py): ALWAYS: extracted-shell execution of `Compose claude_args` across `.github/workflows/{claude,outcomeeng,claude-code-review}.yml` proves `.github/workflows/{claude,outcomeeng}.yml` are byte-identical — trimming leading/trailing whitespace on `MODEL` and `EXTRA_ARGS`, omitting `--model` when `MODEL` is blank, joining `--model <MODEL>` and `EXTRA_ARGS` with a single space when both are non-empty, emitting empty `args` when both are blank, and writing a heredoc-delimited `args` record to `GITHUB_OUTPUT` — and proves `.github/workflows/claude-code-review.yml` agrees on whitespace-trimmed `MODEL`/`EXTRA_ARGS` composition and `GITHUB_OUTPUT` formatting while prepending `--allowed-tools "<allowlist>"` (choosing trimmed `OVERRIDE_ALLOW_LIST` with a `::warning::` if `APPEND_ALLOW_LIST` is also set, else `BASELINE_ALLOW_LIST,APPEND_ALLOW_LIST` when `APPEND_ALLOW_LIST` is non-empty, else `BASELINE_ALLOW_LIST`) and warning when `EXTRA_ARGS` passes `--allowed-tools` or `--allowedTools`.
- [verification-model-default-resolution](tests/test_verification-model-default-resolution.compliance.l1.py): ALWAYS: extracted-shell execution of model resolution in `.github/workflows/outcomeeng-verification.yml` proves empty or whitespace-only `MODEL` resolves to `sonnet` when `AGENT` is `claude-code` and to `gpt-6.2-sol` when `AGENT` is `codex`, while any non-empty `MODEL` is trimmed and passed through verbatim as the caller override.
- [review-verdict-check-gating](tests/test_review-verdict-check-gating.compliance.l1.py): ALWAYS: extracted-shell execution of the verification host's review-verdict check-gating step in `.github/workflows/outcomeeng-verification.yml` exits `0` when the sealed review run reports `terminalStatus == "approved"` for a scope whose head matches `HEAD_REF`, and exits non-zero with an actionable `::error::` when `terminalStatus` is `rejected` (or any non-`approved` status) or when the sealed run's reviewed head differs from `HEAD_REF`, while still emitting the verdict output so the rendered review comment posts before the check fails.

### Test.Compliance: verification host base and result

- [head-contains-base-tip](tests/test_head-contains-base-tip.compliance.l2.py): ALWAYS: extracted-shell execution of the base-tip check in `.github/workflows/outcomeeng-verification.yml` exits `0` when the pull-request head contains the tip of the fetched base branch, and exits non-zero when it does not, with an `::error::` that names the head, the tip, the number and subjects of the commits the head lacks, and bringing the base branch into the pull request as the remedy, and in which a `%`, carriage return, or line feed from a commit subject or branch name appears only escaped.
- [sealed-review-discovery](tests/test_sealed-review-discovery.compliance.l1.py): ALWAYS: extracted-shell execution of the sealed-run resolution in `.github/workflows/outcomeeng-verification.yml` for `review run` selects the newest sealed review run saved for `<base>..<head>`, whether the agent's final text names that run's token, another token, or none, never selects an unsealed run or a run of another scope, and exits non-zero when that leaves no run.
- [sealed-result-for-every-command](tests/test_sealed-result-for-every-command.compliance.l1.py): ALWAYS: extracted-shell execution of the sealed-run resolution in `.github/workflows/outcomeeng-verification.yml` exits non-zero when the agent run saved no sealed verification run, for `review run`, for any other `skill_command`, and for an empty one, with an `::error::` that states only that no sealed run was found and carries the last 20 lines of the agent's output, or all of them when there are fewer, with every `%`, carriage return, and line feed escaped, and exits `0` for a command other than `review run` when the agent run saved a sealed run of any verification type.

### Audit: execution outcome boundary

- outcome-completion-only: NEVER: the outcome check of a non-host agent-invoking workflow (`.github/workflows/{claude,outcomeeng,claude-code-review}.yml`) reads the agent's findings or verdict — it resolves completion alone, leaving verdict-gated check failure exclusively to the verification host (`outcomeeng-verification.yml`) under [`spx/54-verification-gates.surface/15-verification-host.pdr.md`](spx/54-verification-gates.surface/15-verification-host.pdr.md).

### Audit: Codex subscription and provider axis

- codex-subscription-entitlement: ALWAYS: selecting the Codex agent runs the selected marketplace skill through Codex using ChatGPT-workspace subscription entitlement supplied by a Codex access token.
- codex-credential-hygiene: ALWAYS: the Codex adapter invokes the selected skill without exposing or logging the raw Codex access token, stores authenticated state outside the checkout, never caches or uploads that state, and deletes it after success or failure before the job ends so none survives in the repository, workflow artifacts, or a shared self-hosted runner.
- no-openai-platform-api-key: NEVER: the subscription-backed Codex adapter accepts or requires an OpenAI Platform API key or routes through the API-key proxy in `openai/codex-action` — API-billed execution is a different authentication contract.
- provider-configuration-axis: ALWAYS: provider and runtime selection is a configuration axis (inputs such as `use_bedrock`, `use_vertex`, `model`) over a single invocation shape, never a separate workflow per provider.
- agent-configuration-axis: ALWAYS: the coding agent (Claude Code, Codex, Gemini) is a configuration axis over the same single invocation shape, defaulting to the Claude Code agent.
- no-stale-model-examples: NEVER: a reusable workflow input description in `.github/workflows/{claude,outcomeeng,claude-code-review}.yml` cites the retired `claude-opus-4-7` model identifier — model input descriptions cite a current Claude model alias or identifier (such as `sonnet` or `claude-sonnet-5-5`).

### Audit: plugin composition, boundaries, and evidence

- plugin-and-tool-composition: ALWAYS: plugin and marketplace installation composes from caller inputs and, when opted in, the consumer's agent-native project configuration, and the tool boundary is composed to match the installed tools.
- no-surface-provider-bypass: NEVER: a surface embeds provider-specific invocation logic that bypasses this shared setup — provider variation lives in this substrate.
- no-surface-agent-bypass: NEVER: a surface embeds agent-specific invocation logic that bypasses this shared setup — agent variation lives in this substrate.
- invocation-evidence-model: ALWAYS: agent-invocation verification follows [`spx/21-self-test-harness.substrate/15-evidence-model.adr.md`](spx/21-self-test-harness.substrate/15-evidence-model.adr.md), proving duplicated workflow shell parity and outcome, plugin, additional-env, and claude-args compliance through extracted-shell pytest tests while auditing credential and provider-axis governance without YAML-string assertions.
