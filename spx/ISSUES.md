# ISSUES — gh-actions spec tree

## 1. `spx/EXCLUDE` is referenced but does not yet exist

`spx/PLAN.md` references `spx/EXCLUDE` as the registry for nodes with specs
and tests but no implementation. The file does not exist on this branch. Per
`spx/PLAN.md`, `spx/EXCLUDE` entries are created during `/testing` and
implementation per `spx/15-evidence-model.adr.md`, specifically for the three
declared-but-not-built verification gates (`validation`, `test`, `audit`) once
they carry specs and tests.

## 2. OpenAI / cloud-review provider routing remains incomplete

`spx/32-agent-invocation.enabler` PROVIDES "Anthropic API, Bedrock, Vertex,
OpenAI / cloud review, and further providers" and subscription-backed Codex
authentication — declaring the full provider and agent scope from the product
hypothesis. The verification host implements its Claude Code and
subscription-backed Codex adapters, while the other reusable workflows
(`spec-tree.yml`, `spec-tree-review.yml`, `claude.yml`,
`claude-code-review.yml`) carry `use_bedrock`, `use_vertex`, and
`model` inputs but no structured OpenAI routing input. The remaining
code-in-violation gap closes when the other applicable OpenAI invocation paths
land.
