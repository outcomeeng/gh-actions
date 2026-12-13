---
id: 01a26d1d-12aa-7c3c-b12b-6d17ecd384e0
malleability: spec
---

# Agent Invocation

SUPPLIES a common agent-run setup — coding-agent selection (Claude Code, Codex, Gemini), provider and runtime routing (Anthropic API, Bedrock, Vertex, OpenAI / cloud review, and further providers), agent authentication including subscription-backed Codex authentication, agent plugin and marketplace installation, and tool-boundary composition, verified per [`spx/21-self-test-harness.substrate/15-evidence-model.adr.md`](spx/21-self-test-harness.substrate/15-evidence-model.adr.md)
TO all `gh-actions` agent surfaces
SO THAT every agent-surface Node
CAN invoke an AI coding agent through one configurable shape regardless of agent and provider, with the required plugins installed and the matching tools allowed

## Assertions

### Audit: invocation shape

- provider-runtime-axis: ALWAYS: provider and runtime selection is a configuration axis (inputs such as `use_bedrock`, `use_vertex`, `model`) over a single invocation shape, never a separate workflow per provider.
- agent-selection-axis: ALWAYS: the coding agent (Claude Code, Codex, Gemini) is a configuration axis over the same single invocation shape, defaulting to the Claude Code agent.
- plugin-and-tool-composition: ALWAYS: plugin and marketplace installation composes from caller inputs and, when opted in, the consumer's agent-native project configuration, and the tool boundary is composed to match the installed tools.
- no-surface-provider-bypass: NEVER: a surface embeds provider-specific invocation logic that bypasses this shared setup.
- no-surface-agent-bypass: NEVER: a surface embeds agent-specific invocation logic that bypasses this shared setup.

### Audit: codex adapter

- codex-subscription-entitlement: ALWAYS: selecting the Codex agent runs the selected marketplace skill through Codex using ChatGPT-workspace subscription entitlement supplied by a Codex access token.
- codex-state-isolation: ALWAYS: the Codex adapter invokes the selected skill without exposing or logging the raw Codex access token, stores authenticated state outside the checkout, never caches or uploads that state, and deletes it after success or failure before the job ends so none survives in the repository, workflow artifacts, or a shared self-hosted runner.
- no-codex-platform-api-key: NEVER: the subscription-backed Codex adapter accepts or requires an OpenAI Platform API key or routes through the API-key proxy in `openai/codex-action`.

### Audit: outcome resolution

- outcome-completion-only: NEVER: the outcome check of an agent-invoking job reads the agent's findings or verdict — it resolves completion alone, so a completed run passes or fails the job the same whether it reports no findings or many and whether its sealed Review run is approved or rejected.

### Test.Compliance: outcome resolution

- [completed-run-only](tests/test_outcome_resolution.compliance.l1.py): ALWAYS: an agent-invoking job fails unless the agent run's execution record shows a completed run — an absent, truncated, non-array, result-less, or error-reporting record is rejected with an actionable message.
- [outcome-step-agrees](tests/test_outcome_resolution.compliance.l1.py): ALWAYS: the outcome-resolution step's inline shell agrees across every workflow file that carries it.

### Test.Compliance: plugin derivation

- [plugin-step-agrees](tests/test_plugin_derivation.compliance.l1.py): ALWAYS: the plugin-derivation step's inline shell agrees across every workflow file that carries it.
- [retired-plugin-ids](tests/test_plugin_derivation.compliance.l1.py): NEVER: the plugin list a reusable workflow derives carries a retired plugin id, `spec-tree@outcomeeng` or `product-tree@outcomeeng` — an enabled `enabledPlugins` entry or an `extra_plugins` entry naming one installs `product-graph@outcomeeng` and `change-graph@outcomeeng` once each in its place, a disabled entry installs nothing in its place, and a plugin of the same name from another marketplace and every other enabled plugin stay in the list.
