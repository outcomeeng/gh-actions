# ISSUES — security

## 1. Renovate squash-merges its pull requests into `main`

**Evidence:** The root guide's integration rule says changes land on `main`
through a pull request rebased onto `main`, never a squash. Renovate's
non-major update pull requests #125, #126, #127 and #128 landed on 2026-12-21
and 2026-12-22 as `7ef3157`, `380d203`, `be3c5e2` and `cc75638`. Each is a
single-parent commit with `GitHub` as committer, the pull request title with
`(#N)` as subject, and a `Co-authored-by: renovate[bot]` trailer, and each
differs from its pull request head (#125's head was `7127c13`). That is the
squash shape.

**Cause:** `renovate.json` sets `automerge`, `automergeType: "pr"` and
`platformAutomerge`, but no `automergeStrategy`. Renovate then defaults to
`auto` and follows the platform's merge settings. This repository allows
squash, merge-commit and rebase merges, and Renovate takes squash.

**Impact:** Every non-major dependency update reaches `main` by the method the
integration rule forbids, with no person involved.

**Settlement condition:** Renovate's pull requests land on `main` by merge
commit from a branch rebased onto `main`, as the repository's own merge path
lands its pull requests. For example, `renovate.json` sets `automergeStrategy`
to `merge-commit`, or the repository allows merge commits only. The next
Renovate merges on `main` then carry their pull request heads' commits under a
two-parent merge commit.
