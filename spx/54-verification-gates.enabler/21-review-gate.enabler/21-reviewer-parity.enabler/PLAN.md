# PLAN — reviewer parity evidence and implementation

## Governing scope

The node establishes hosted proof that the review gate's Claude Code and subscription-backed Codex adapters execute the same governed review contract. The implementation remains absent until `/verify` selects evidence for every assertion.

## Implementation sequence

1. Establish deterministic evidence for fail-closed journal-token parsing, journal scope validation, expected-finding comparison, missing artifacts, and mismatch reporting.
2. Establish hosted workflow evidence for five isolated ephemeral canary changesets, one per governed review concern, with both severities represented across the suite.
3. Add an adapter-sensitive path filter that starts the parity workflow only for verification-host invocation, authentication, permission, caller-selection, journal-validation, and cleanup changes.
4. Generate immutable canary refs without pushing them and make each exact canary scope available to both agent lanes.
5. Run the five-canary matrix through Claude Code and subscription-backed Codex, preserving credential isolation and always-running Codex cleanup from `spx/18-verification-host.adr.md`.
6. Require each lane to return a sealed, renderable review journal for the expected base and head refs.
7. Compare structured finding identity by changed file, governing rule, concern, and severity while retaining prose differences and additional findings for inspection.
8. Publish a parity report carrying canary ids, agents, refs, run tokens, expected and observed fields, and match results.
9. Capture a successful hosted run whose five Claude–Codex pairs match, then route the completed changeset through the repository's apply and merge gates.

## Decisions carried from the requirements interview

- Parity is required for adapter-sensitive changes rather than every pull request.
- The suite uses ephemeral canaries that never reach repository history or workflow artifacts.
- Five canaries cover the complete concern taxonomy; blocking and debt are both represented.
- Structured finding identity determines parity; prose equality is excluded.
- Missing or invalid journal evidence fails closed.

## Evidence routing

- **Evaluate:** run the real Claude Code and subscription-backed Codex producers over identical immutable canary scopes, then score whether each pair identifies the designated changed file and governing rule with the expected concern and severity. This route requires the Spec Tree eval-authoring capability; no such specialist is available in the current runtime, so the implementation slice must supply or restore that capability before eval artifacts are authored.
- **Test:** exercise the production-owned canary registry, journal-evidence validator, parity-report schema, and adapter-sensitive path classifier. These contracts must exist in product code before `/test` can author source-coupled evidence; tests must not invent their registries, schemas, expected fields, or path sets locally.
- **Audit:** judge the semantic security boundary that ephemeral canary commits and authenticated agent state never reach a push, merge, cache, or workflow artifact.

## Executable slice candidate

The smallest observable slice covers `spx/54-verification-gates.enabler/21-review-gate.enabler/21-reviewer-parity.enabler` and the shared substrate it consumes from `spx/32-agent-invocation.enabler`. A pull-request change to an adapter-sensitive surface invokes the hosted parity workflow, runs all five canaries through both review agents using the same review skill and immutable scopes, fails closed on missing or mismatched evidence, and publishes an inspectable parity report. The slice is complete when one hosted run shows all five designated findings matched across both agents.
