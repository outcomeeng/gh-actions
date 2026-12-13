# Verification Host Contract

GOVERNS the caller-facing contract of the verification host reusable workflow
SO THAT a consuming repository calling a verification gate
CAN RELY ON explicit skill and agent selection, trusted-actor and workflow-match gating, pre-agent change filtering, and host-neutral sealed Review run verdicts

## Verification

### Audit: caller contract

- caller-skill-and-agent-inputs: ALWAYS: a verification surface accepts `skill`, skill source `ref`, `agent`, and `model` as caller inputs, defaulting `agent` to `claude-code`.
- caller-workflow-byte-match-gate: ALWAYS: the host honors caller-supplied `skill` and `ref` only after verifying the pull-request head's caller workflow byte-matches the default branch, except when a same-repo trusted preview caller explicitly enables `allow_branch_preview: true` under the `# BETA TESTER:` preview lane.
- trusted-collaborator-gate: ALWAYS: the host launches an agent only when the pull-request author holds `admin`, `maintain`, or `write` repository permission, skipping read-only and fork pull requests without consuming agent credentials or quota.
- skill-ref-sha-pinning: ALWAYS: a production caller pins the verification skill source `ref` by full-length commit SHA; a floating branch or tag ref is admitted only for a trusted-boundary preview caller carrying an explicit `# BETA TESTER:` exception marker.
- pre-agent-changed-file-filter: ALWAYS: a pre-agent changed-file filter resolves the changed set from a source a fork pull request cannot forge and skips the agent run when the change is empty or out of scope.
- host-neutral-verdict-contract: NEVER: the verification host imposes an approval decision of its own or alters the verdict skill's output contract; the review gate's output is the Review run the verdict skill seals (`approved` or `rejected`), persisted and rendered unchanged by the host.
