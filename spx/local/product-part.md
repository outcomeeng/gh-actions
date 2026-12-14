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

### Integration and status

- Changes land on `main` through a pull request (rebased onto `main`, never a squash) once every check run on its head passes, `Lint workflows and shell scripts` among them.
- No Node in `gh-actions` is recorded as Passing in `spx.status.json` yet.
