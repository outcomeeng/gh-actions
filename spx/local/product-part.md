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

- Start a Review only when every rule the Changeset adds or changes in a spec or Decision Record has an Audit that is approved with zero findings on the words in the commit to be reviewed.
- `spx` judges nothing. It seals a run with an unaccepted fault as `rejected`, and that is right. Never seek an `approved` seal for such a run by renaming the finding, narrowing the scope, or repeating the run on the same text.
- Repair the fault, or have somebody entitled to it accept it. Accepting is a judgment, recorded as an Override beside the rejected run. No Override sets aside a test.

### Integration and status

- Changes land on `main` through a pull request (rebased onto `main`, never a squash) once every check run on its head passes, `Lint workflows and shell scripts` among them.
- No Node in `gh-actions` is recorded as Passing in `spx.status.json` yet.
