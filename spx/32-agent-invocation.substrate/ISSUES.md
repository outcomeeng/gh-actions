# ISSUES — agent-invocation

## 1. Duplicated inline shell steps lack extracted-shell agreement tests

The inline shell steps `Apply additional env` and `Compose claude_args` are duplicated across `.github/workflows/outcomeeng.yml`, `.github/workflows/claude.yml`, and `.github/workflows/claude-code-review.yml`, but currently carry no extracted-shell compliance assertions or pytest agreement tests as required by [`spx/21-self-test-harness.substrate/15-evidence-model.adr.md`](spx/21-self-test-harness.substrate/15-evidence-model.adr.md) (`duplicated-shell-agreement`).

**Settled when** a follow-up Change adds extracted-shell compliance assertions and agreement tests under `spx/32-agent-invocation.substrate/tests/` covering `Apply additional env` and `Compose claude_args` across every workflow file that carries them.
