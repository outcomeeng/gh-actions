---
id: 01a2701f-5e3e-75fc-a282-c815bd24828c
malleability: spec
---

# Agent Trigger

EXPOSES mention-triggered agent assistance — a reusable workflow that fires when a configured trigger phrase appears on an issue, pull request, or review comment
TO consuming repository collaborators
SO THAT a repository's collaborators
CAN ask an AI coding agent to act on a thread by mentioning the trigger phrase, with the run authorized and the agent invoked through the shared substrates

## Assertions

### Audit: mention trigger surface

- mention-event-shapes: ALWAYS: the surface fires on the mention event shapes (issue and pull-request review comments, issues, pull-request reviews) and matches the configured trigger phrase.
- substrate-gated-and-invoked: ALWAYS: a run is gated by the authorization mechanism in [`spx/32-security.substrate/security.spec.md`](spx/32-security.substrate/security.spec.md) and invoked through [`spx/32-agent-invocation.substrate/agent-invocation.spec.md`](spx/32-agent-invocation.substrate/agent-invocation.spec.md).
- no-unauthorized-mention-execution: NEVER: the surface acts for an actor the authorization gate rejects.
- outcomeeng-trigger: ALWAYS: the mention reusable `outcomeeng.yml` defaults `trigger_phrase` to `@outcomeeng`, and its example caller falls back to `@outcomeeng` when the repository variable is unset.
- trigger-evidence-model: ALWAYS: mention-trigger verification follows [`spx/21-self-test-harness.substrate/15-evidence-model.adr.md`](spx/21-self-test-harness.substrate/15-evidence-model.adr.md), combining `actionlint` and `shellcheck` workflow validation, the in-repo self-test harness, and audit assertions without YAML-string tests.
