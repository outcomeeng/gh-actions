# Check Selection

CONSTRAINS which checks `just check` runs for a change
TO one selection in the `gh_actions` package, used by a local run and by CI, that leaves out the pytest suite when the change holds only Markdown that no test reads
SO THAT a Markdown change runs only the checks it can break, and a local run and CI judge it alike

## Verification

### Test.Compliance: selection by changed files

- markdown-only-runs-no-pytest: ALWAYS: `just check` runs no pytest test when the change holds at least one file and every file in it is a `.md` file outside `gh_actions_testing/` and outside every `tests/` directory, and runs the whole pytest suite for every other change, for a change that holds no file, and when the changed files cannot be determined.
- change-extent: ALWAYS: the change holds every file that differs between the merge base of `HEAD` with `origin/main` and the working tree, with untracked files that Git does not ignore, deleted files, and both paths of a moved file.

### Audit: checks that stay and the Markdown tests read

- other-checks-stay: ALWAYS: `just check` runs `actionlint`, `shellcheck`, and the caller-workflow drift check, which reads `README.md`, on every change.
- one-selection-for-local-and-ci: ALWAYS: the selection in the `gh_actions` package alone decides whether pytest runs, in a local `just check` and in CI, and CI checks out the history the selection compares.
- tests-read-no-other-markdown: NEVER: a pytest test reads a `.md` file of this repository outside `gh_actions_testing/` and outside every `tests/` directory.
