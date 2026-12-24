# Check Selection

CONSTRAINS which checks `just check` runs for a change
TO one selection in the `gh_actions` package, used by a local run and by CI, that leaves out the pytest suite when the change holds only Markdown that no test reads
SO THAT a Markdown change runs only the checks it can break, and a local run and CI judge it alike

## Verification

### Test.Compliance: selection

- only-unread-markdown-skips-pytest: ALWAYS: the selection returns that pytest does not run when the change holds at least one file and every file in it is Markdown that no test reads, and returns that pytest runs for every other change, for a change that holds no file, and for a change whose files cannot be determined.
- whole-change-decides: ALWAYS: the selection decides on every file that differs between the merge base with `origin/main` and the working tree.

### Audit: use of the selection

- other-checks-on-every-change: ALWAYS: every check of `just check` other than pytest runs on every change.
- one-selection-for-local-and-ci: ALWAYS: the selection alone decides whether pytest runs, in a local `just check` and in CI, and CI checks out the history the selection compares.
- test-markdown-home: ALWAYS: every Markdown file of this repository that a pytest test reads stands under `gh_actions_testing/`.
