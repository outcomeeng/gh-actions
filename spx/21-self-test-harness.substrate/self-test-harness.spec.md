---
id: 01a26d1d-12a5-7526-9870-0ca621023d76
malleability: spec
---

# Self-Test Harness

SUPPLIES in-repo caller workflows (`*-repo.yml`) that invoke this repository's reusable workflows via `uses: ./.github/workflows/<name>.yml` against its own issues, comments, and pull requests
TO all higher-index `gh-actions` Nodes and maintainers
SO THAT maintainers
CAN observe each reusable workflow's end-to-end runtime behavior on real GitHub events before it reaches an external consumer

## Assertions

### Audit: harness coverage

- in-repo-caller-per-reusable: ALWAYS: each reusable workflow has a corresponding in-repo caller (`*-repo.yml`) that invokes it via `uses: ./.github/workflows/<name>.yml` so a branch push exercises the reusable against this repository.
- real-event-trigger-shapes: ALWAYS: the self-test callers fire on the same event shapes a consumer uses (mention events, `pull_request`) so the harness exercises the real trigger path.
- no-unexercised-reusable: NEVER: a reusable workflow ships without an in-repo caller exercising it end-to-end.
