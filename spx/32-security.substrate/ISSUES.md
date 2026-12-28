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

## 2. Two failed look-ups of the caller workflow file count as equal files

**Evidence:** Step `Compare caller workflow file to default branch` of
`.github/workflows/claude-code-review.yml` looks up the caller's workflow file
at the pull request head and on the default branch, and compares the two hashes.
When a look-up fails, `gh api` prints the body of the error answer, and the step
takes that body for the hash. The checks for an empty value then do not apply,
and two look-ups that fail with the same answer compare as equal. On 2026-12-28,
the look-up as the step writes it, run twice for a file that does not exist,
gave two equal values. The step then writes `matches=true`. The same step in
`.github/workflows/outcomeeng-verification.yml` treats a failed look-up as
failed.

What limits it today:

- The review job also requires a pull request author with write permission or
  more. The look-up for that fails the job when it gets no answer.
- Both look-ups have to fail with the same answer, while the look-up of the
  default branch before them succeeds.

**Impact:** The review can run with the agent credential under a caller workflow
file that nobody compared with the default branch.

**Settlement condition:** The step writes `matches=true` only when both look-ups
succeeded and gave the same hash. A look-up that fails leaves no value to
compare, and `caller-workflow-validation-agreement` holds a case in which both
fail with the same answer.
