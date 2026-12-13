# Agent Invocation

PROVIDES a common agent-run setup — coding-agent selection (Claude Code, Codex, Gemini), provider and runtime routing (Anthropic API, Bedrock, Vertex, OpenAI / cloud review, and further providers), agent authentication including subscription-backed Codex authentication, agent plugin and marketplace installation, and tool-boundary composition
SO THAT this product's agent-surface nodes
CAN invoke an AI coding agent through one configurable shape regardless of agent and provider, with the required plugins installed and the matching tools allowed

## Assertions

### Compliance

- ALWAYS: selecting the Codex agent runs the selected marketplace skill through Codex using ChatGPT-workspace subscription entitlement supplied by a Codex access token ([audit])
- ALWAYS: the Codex adapter invokes the selected skill without exposing or logging the raw Codex access token, stores authenticated state outside the checkout, never caches or uploads that state, and deletes it after success or failure before the job ends so none survives in the repository, workflow artifacts, or a shared self-hosted runner ([audit])
- NEVER: the subscription-backed Codex adapter accepts or requires an OpenAI Platform API key or routes through the API-key proxy in `openai/codex-action` — API-billed execution is a different authentication contract ([audit])
- ALWAYS: provider and runtime selection is a configuration axis (inputs such as `use_bedrock`, `use_vertex`, `model`) over a single invocation shape, never a separate workflow per provider ([audit])
- ALWAYS: the coding agent (Claude Code, Codex, Gemini) is a configuration axis over the same single invocation shape, defaulting to the Claude Code agent ([audit])
- ALWAYS: plugin and marketplace installation composes from caller inputs and, when opted in, the consumer's agent-native project configuration, and the tool boundary is composed to match the installed tools ([audit])
- NEVER: a surface embeds provider-specific invocation logic that bypasses this shared setup — provider variation lives here ([audit])
- NEVER: a surface embeds agent-specific invocation logic that bypasses this shared setup — agent variation lives here ([audit])
- ALWAYS: an agent-invoking job fails unless the agent run's execution record shows a completed run — an absent, truncated, non-array, result-less, or error-reporting record is rejected with an actionable message ([test](tests/test_outcome_resolution.compliance.l1.py))
- ALWAYS: the outcome-resolution step's inline shell agrees across every workflow file that carries it ([test](tests/test_outcome_resolution.compliance.l1.py))
- ALWAYS: the plugin-derivation step's inline shell agrees across every workflow file that carries it ([test](tests/test_plugin_derivation.compliance.l1.py))

### Test.Compliance: plugin derivation

- [retired-plugin-ids](tests/test_plugin_derivation.compliance.l1.py): NEVER: the plugin list a reusable workflow derives carries a retired plugin id, `spec-tree@outcomeeng` or `product-tree@outcomeeng` — an enabled `enabledPlugins` entry or an `extra_plugins` entry naming one installs `product-graph@outcomeeng` and `change-graph@outcomeeng` once each in its place, a disabled entry installs nothing in its place, and a plugin of the same name from another marketplace and every other enabled plugin stay in the list.

### Audit: outcome resolution

- outcome-completion-only: NEVER: the outcome check of an agent-invoking job reads the agent's findings or verdict — it resolves completion alone, so a completed run passes or fails the job the same whether it reports no findings or many and whether its sealed Review run is approved or rejected.
