---
visibility: public
---

## This repository

Run repository-local product commands through `just` (for Python tests outside `just`, use `uv` rather than `pip`).

### Commands

- Gate: `spx validation all`
- **Author:** `just fmt`
- **Verify:** `just check-verify`
- **Apply and Merge Readiness:** `just check-apply-merge`
- **Workflow Check:** `just check-workflows`
- **Diff Check:** `just check-diff`
- **Full CI Check:** `just check`

### Verification of a Changeset

- Start a Review only when the Audit of the Change's text has passed on the words in the commit to be reviewed, for each Assertion and each rule of a Decision Record that the Changeset adds or changes. It has passed when it is approved with zero findings, or when each of its findings is accepted. A Review that a push to an open pull request starts counts too. The text of a guide has no Audit.
- `spx` judges nothing. It seals a run with an unaccepted fault as `rejected`, and that is right. Never seek an `approved` seal for such a run by renaming the finding, narrowing the scope, or repeating the run on the same text.
- Repair the fault, or ask for its acceptance. The Operator alone accepts a fault, through a question on their page. The acceptance is a judgment, an Override of the rejected run. While `spx` has no command to record an Override, the Handoff of the Change is its record: it links the answered question beside the token of the rejected run. No Override sets aside a test.
- An accepted finding of an Audit stands in for the zero findings this guide asks for elsewhere. A rejected Review still stops the merge.

### Integration and status

- Changes land on `main` through a pull request (rebased onto `main`, never a squash) once every check run on its head passes, `Lint workflows and shell scripts` among them.
- No Node in `gh-actions` is recorded as Passing in `spx.status.json` yet.
