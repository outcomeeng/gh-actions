# ISSUES — gh-actions product tree

## 1. OpenAI / cloud-review provider routing remains incomplete

[`spx/32-agent-invocation.substrate/agent-invocation.spec.md`](spx/32-agent-invocation.substrate/agent-invocation.spec.md)
SUPPLIES "provider and runtime routing across Anthropic API, Bedrock, Vertex,
OpenAI / cloud review, and further providers" and "agent authentication
including subscription-backed Codex authentication" — declaring that Node's
provider and agent boundary within [`spx/gh-actions.spec.md`](spx/gh-actions.spec.md).
The verification host implements its Claude Code and subscription-backed Codex adapters, while the other reusable workflows
(`outcomeeng.yml`, `claude.yml`, `claude-code-review.yml`) carry
`use_bedrock`, `use_vertex`, and `model` inputs but no structured OpenAI
routing input. The remaining
code-in-violation gap closes when the other applicable OpenAI invocation paths
land.

## 2. Managed instruction blocks blur eval-evidence routing against this product's evidence model

The root managed instruction blocks are rendered from the product-tree template
(`v0.42.0`) and include eval-evidence auditor routing. The
product's [`spx/21-self-test-harness.substrate/15-evidence-model.adr.md`](spx/21-self-test-harness.substrate/15-evidence-model.adr.md) rules eval assertions out for this product
(`no-eval-assertions`: `NEVER: an assertion in a containing or citing Node takes eval evidence, because this product ships no LLM-graded output of its own and cross-references agent review governance in outcomeeng/plugins-src (spx/61-verification.domain/41-review.capability)`). The ADR governs spec assertions; it does not prohibit the
product-tree template from listing the generic eval-evidence auditor role.

The product is already protected: the ADR's NEVER rule governs by the truth
hierarchy, and `/author` loads it through the blocking `/contextualize`
step before any assertion is written, so no `[eval]` spec can slip past. The
residual gap is guide-level ambiguity — the generated guide carries no
product-specific pointer that this product has no valid `[eval]` assertions for
that auditor role to inspect.

Resolution owner: `/update-instruction-block` renders the root managed blocks
from the template scoped only by detected test languages and harness spans, and
forbids product-specific hand-edits inside the block. A block-level improvement
belongs in the upstream product-tree template as a capability-scoping mechanism
(`outcomeeng/plugins`) that distinguishes generic eval-evidence audit routing
from products that do not author `[eval]` assertions. Flagged on PR #32 by the
CI reviewer.

## 3. Gemini coding-agent adapter is not yet implemented

**Evidence:** [`spx/32-agent-invocation.substrate/agent-invocation.spec.md`](spx/32-agent-invocation.substrate/agent-invocation.spec.md)
(`SUPPLIES` Opening and `agent-configuration-axis`) declares coding-agent
selection across Claude Code, Codex, and Gemini as a configuration axis over
one invocation shape. In `.github/workflows/outcomeeng-verification.yml`,
`inputs.agent` and its adapter branches (`Resolve skill plugin path`, `Install
coding agent CLI`, and `Validate verification inputs`) accept only `claude-code`
and `codex`, exiting with an error for any other value;
`.github/workflows/outcomeeng.yml`, `.github/workflows/claude.yml`, and
`.github/workflows/claude-code-review.yml` declare no `agent` input and carry
no Gemini routing.

**Impact:** Consuming repositories cannot select Gemini on the `agent`
configuration axis; passing any value other than `claude-code` or `codex` to
`.github/workflows/outcomeeng-verification.yml` fails the run, and the
remaining agent workflows invoke only Claude Code.

**Settlement condition:** Selecting Gemini on the `agent` configuration axis
declared in
[`spx/32-agent-invocation.substrate/agent-invocation.spec.md`](spx/32-agent-invocation.substrate/agent-invocation.spec.md)
(`agent-configuration-axis`) routes through a working Gemini adapter in the
applicable reusable workflows alongside Claude Code and Codex.

## 4. Renovate squash-merges its pull requests into `main`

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

**Impact:** Every non-major dependency update reaches `main` by the merge
method the integration rule forbids, with no person involved.

**Settlement condition:** Renovate's pull requests land by rebase, for example
because `renovate.json` sets `automergeStrategy` to `rebase`, and the next
Renovate merges on `main` show their pull request heads' commits.
