---
id: 01a2701f-5e3e-75fc-a282-c815bd24828c
malleability: implementation
---

# Agent Trigger

EXPOSES mention-triggered agent assistance — a reusable workflow that fires when a configured trigger phrase appears on an issue, pull request, or review comment
TO consuming repository collaborators
SO THAT a repository's collaborators
CAN ask an AI coding agent to act on a thread by mentioning the trigger phrase, with the run authorized and the agent invoked through the shared substrates

## Assertions

### Test.Compliance: trigger phrase validation

- [trigger-phrase-validation-agreement](tests/test_trigger-phrase-validation-agreement.compliance.l1.py): ALWAYS: extracted-shell execution of `Validate trigger phrase` across `.github/workflows/{claude,outcomeeng,claude-code-review}.yml` proves all three copies reject a `TRIGGER_PHRASE` that is empty or made only of spaces, tabs, line feeds, vertical tabs, form feeds and carriage returns with a `::error::` annotation and exit `1`, while they accept every phrase that holds a character which Unicode does not count as white space with exit `0` and no `::error::` annotation. For a phrase made only of white space that is not all among those six characters, either answer is right.

### Audit: copied steps

- copied-steps-agree: ALWAYS: the copies of `Validate trigger phrase` in `.github/workflows/{claude,outcomeeng,claude-code-review}.yml` hold the same shell but for their comments, the variable they suggest and the default they name.
- trigger-phrase-check-in-force: ALWAYS: in each of these three workflows, `Validate trigger phrase` gets `TRIGGER_PHRASE` from the input `trigger_phrase` and runs whenever its job runs, and its failure fails that job, without which no agent starts.

### Audit: mention trigger surface

- mention-event-shapes: ALWAYS: the surface fires on the mention event shapes (issue and pull-request review comments, issues, pull-request reviews) and matches the configured trigger phrase.
- substrate-gated-and-invoked: ALWAYS: a run is gated by the authorization mechanism in [`spx/32-security.substrate/security.spec.md`](spx/32-security.substrate/security.spec.md) and invoked through [`spx/32-agent-invocation.substrate/agent-invocation.spec.md`](spx/32-agent-invocation.substrate/agent-invocation.spec.md).
- no-unauthorized-mention-execution: NEVER: the surface acts for an actor the authorization gate rejects.
- outcomeeng-trigger: ALWAYS: the mention reusable `outcomeeng.yml` defaults `trigger_phrase` to `@outcomeeng`, and its example caller falls back to `@outcomeeng` when the repository variable is unset.
- trigger-evidence-model: ALWAYS: mention-trigger verification follows [`spx/21-self-test-harness.substrate/15-evidence-model.adr.md`](spx/21-self-test-harness.substrate/15-evidence-model.adr.md), proving the behavior of trigger validation through extracted-shell pytest tests while combining `actionlint` and `shellcheck` workflow validation, the in-repo self-test harness, and audit assertions, the agreement of copied steps among them, without YAML-string tests.
