---
id: 01a26d50-4e7e-7020-8321-c2936b6a8a07
malleability: implementation
---

# Distribution

EXPOSES copy-paste caller templates, per-environment repository-variable overrides, adoption documentation, and secret provisioning tooling (`gh_actions/push_secrets.py`), verified per [`spx/21-self-test-harness.substrate/15-evidence-model.adr.md`](spx/21-self-test-harness.substrate/15-evidence-model.adr.md)
TO consuming repositories and their maintainers
SO THAT a downstream repository
CAN adopt a reusable workflow by copying a SHA-pinned caller stub, setting one secret, and tuning behavior through repository variables without editing workflow logic

## Assertions

### Test.Compliance: caller workflow templates

- [caller-template-manifest-sync](tests/test_caller_workflows.compliance.l1.py): ALWAYS: each surface ships a drop-in caller template under `examples/caller-workflows/`; its reusable reference, tracked branch comment, README release-lane snippets, and caller-template timeout default are checked against `examples/caller-workflows/manifest.yaml` and the reusable workflow default so generated examples and copied snippets cannot drift from the manifest-governed release lane.

### Audit: consumer lanes and tooling

- readme-template-parity: ALWAYS: README snippets teach the same beta and release consumer lanes that `examples/caller-workflows/` implements, so copy-paste documentation and caller templates present one adoption contract.
- beta-and-release-lanes: ALWAYS: the distribution surface documents two consumer lanes: a beta lane that deliberately uses `@main` with an explicit `# BETA TESTER:` marker, and a release lane that uses a full-length SHA with trailing `# main` for Renovate-managed production consumers.
- shareable-renovate-preset: ALWAYS: production consumers receive a shareable Renovate preset for `outcomeeng/gh-actions` reusable pins so copied caller workflows get grouped, SHA-pinned update PRs without each consumer inventing dependency-update policy.
- keystore-secret-provisioning: ALWAYS: secret provisioning reads the credential from the platform keystore and pushes it via `gh secret set`, never printing or committing the value.
- no-unmarked-mutable-caller-pin: NEVER: a shipped caller template pins a mutable ref (`@main` / `@v1`) except under the documented beta-tester exception carrying an explicit `# BETA TESTER:` marker comment.

### Audit: naming

- outcomeeng-names: ALWAYS: no reusable workflow, self-test caller or caller template of `gh-actions` carries `product-tree` in its file name — the mention and verification surfaces ship as `outcomeeng.yml` and `outcomeeng-verification.yml` with no alias under the old names — and every repository variable a caller template or self-test caller reads is named `OUTCOMEENG_*`.
