# Review Gate

PROVIDES a skill-driven pull-request review surface that reports structured findings without deciding whether a change is accepted
SO THAT a repository's pull-request flow
CAN obtain governed review findings from a selected coding agent while preserving the author's decision authority

## Assertions

### Compliance

- ALWAYS: the review gate posts findings only and never a verdict — the reviewer reviews, the author decides — per `plugins/spx/21-spec-tree.enabler/68-reviewing.enabler/reviewing.md` (findings-only) and `plugins/spx/15-merging.pdr.md` (the reviewer reviews, the author decides) ([audit])
- NEVER: this product restates the review prompt (governed by `plugins/spx/21-spec-tree.enabler/68-reviewing.enabler/21-reviewing-changes.enabler/reviewing-changes.md`), the review taxonomy (governed by `plugins/spx/21-spec-tree.enabler/68-reviewing.enabler/reviewing.md`), or the reviewer-only decision (governed by `plugins/spx/15-merging.pdr.md`) — it cross-references them ([audit])
