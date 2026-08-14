# Reviewer Parity

PROVIDES hosted comparison evidence for every supported review-agent adapter against one governed review contract
SO THAT maintainers of the review gate
CAN inspect whether Claude Code and subscription-backed Codex identify the same designated defects before adapter-sensitive changes merge

## Assertions

- ALWAYS: an adapter-sensitive changeset runs the same immutable canary scope through Claude Code and subscription-backed Codex with identical base ref, head ref, review skill, and skill source ref.
- ALWAYS: the canary suite contains one isolated ephemeral changeset for each governed review concern — consistency, security, performance, evidence, and architecture — and represents both blocking and debt severities across the suite.
- NEVER: a canary commit or authenticated agent state is pushed, merged, cached, or published as a workflow artifact.
- ALWAYS: the parity check accepts an agent-and-canary result only when it names a sealed, renderable review journal whose recorded scope matches that canary's immutable base and head refs; absent, unsealed, unrenderable, or wrong-scope output fails the check.
- ALWAYS: a canary pair matches when both journals cite the designated changed file and governing rule with the expected concern and severity; natural-language differences and additional valid findings remain visible without changing that match.
- ALWAYS: the parity report identifies each canary, agent, immutable scope, journal token, expected finding fields, observed finding fields, and comparison result so a maintainer can inspect the proof from the hosted run.
- ALWAYS: adapter-sensitive paths include verification-host invocation, authentication, permission, caller-selection, journal-validation, and adapter-cleanup surfaces; changes outside those paths start no parity reviewers.
