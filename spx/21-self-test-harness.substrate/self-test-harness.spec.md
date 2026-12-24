---
id: 01a26d1d-12a5-7526-9870-0ca621023d76
malleability: spec
---

# Self-Test Harness

SUPPLIES in-repo caller workflows that invoke this repository's reusable workflows locally against its own issues, comments, and pull requests, and the selection of the checks that `just check` runs for a change
SO THAT maintainers
CAN observe each reusable workflow's end-to-end runtime behavior on real GitHub events before it reaches an external consumer, and get the same verdict on a change from a local run and from CI

## Assertions

### Audit: harness coverage

- in-repo-caller-per-reusable: ALWAYS: each reusable workflow has a corresponding in-repo caller (`*-repo.yml`) that invokes it via `uses: ./.github/workflows/<name>.yml` so a branch push exercises the reusable against this repository.
- real-event-trigger-shapes: ALWAYS: the self-test callers fire on the same event shapes a consumer uses (mention events, `pull_request`) so the harness exercises the real trigger path.
- no-unexercised-reusable: NEVER: a reusable workflow ships without an in-repo caller exercising it end-to-end.

### Test.Compliance: check selection

- markdown-change-skips-pytest: ALWAYS: under [`19-check-selection.adr.md`](19-check-selection.adr.md), the check selection in `gh_actions` returns that pytest does not run for a list of changed files that holds at least one file and only files whose name ends in `.md` and that stand outside `gh_actions_testing/`, and returns that pytest runs for every other list, for an empty list, and when the list cannot be read from Git.
- changed-files-read-from-git: ALWAYS: under [`19-check-selection.adr.md`](19-check-selection.adr.md), the list the check selection reads from Git holds every file that differs between the merge base of `HEAD` with `origin/main` and the working tree: committed, staged, unstaged, untracked and not ignored, and deleted files, and both paths of a moved file.

### Audit: local check and CI

- ci-verifies-through-just-check: ALWAYS: `.github/workflows/ci.yml` verifies a commit in one step that runs `just check`, and its other steps only check out the repository and install the tools the recipes call.
- lint-and-drift-on-every-change: ALWAYS: under [`19-check-selection.adr.md`](19-check-selection.adr.md), `just check` runs `actionlint`, `shellcheck`, and the caller-workflow drift check over the caller templates and `README.md` on every change.
- just-check-asks-the-selection: ALWAYS: under [`19-check-selection.adr.md`](19-check-selection.adr.md), the `Justfile` recipe that runs pytest runs it only as the check selection returns, `.github/workflows/ci.yml` holds no condition of its own on changed files, and its checkout fetches the history back to the merge base.
- pytest-reads-markdown-in-its-home: NEVER: a pytest test reads a Markdown file of this repository outside `gh_actions_testing/`.
