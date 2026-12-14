"""Compliance evidence: caller templates exclude SKILL.md/references/*.md from markdown skips and keep runner headroom aligned."""

from __future__ import annotations

from pathlib import Path

from gh_actions.caller_workflows import (
    CallerManifest,
    CallerWorkflow,
    check_example,
    check_skill_markdown_not_skipped,
    find_repo_root,
    list_caller_examples,
    load_manifest,
    read_reusable_job_timeout,
)


def test_shipped_caller_templates_do_not_skip_skill_markdown_and_align_headroom() -> None:
    repo_root = find_repo_root(Path(__file__))
    manifest = load_manifest(repo_root)
    for rel_path in list_caller_examples(repo_root):
        text = (repo_root / rel_path).read_text(encoding="utf-8")
        assert check_skill_markdown_not_skipped(text, rel_path) == []
    for workflow in manifest.workflows:
        job_timeout = read_reusable_job_timeout(repo_root, workflow)
        assert job_timeout is not None
        assert int(workflow.timeout_default) < job_timeout
        assert check_example(repo_root, manifest, workflow, manifest.default_expected_sha) == []


def test_rejects_broad_markdown_paths_ignore_without_skill_negations() -> None:
    bad_yaml = """
name: Review
on:
  pull_request:
    paths-ignore:
      - "**/*.md"
"""
    drifts = check_skill_markdown_not_skipped(bad_yaml, Path("example.yml"))
    assert len(drifts) == 1
    assert "SKILL.md" in drifts[0].message


def test_accepts_markdown_paths_ignore_with_skill_and_references_negations() -> None:
    good_yaml = """
name: Review
on:
  pull_request:
    paths-ignore:
      - "**/*.md"
      - "!**/SKILL.md"
      - "!**/references/*.md"
"""
    assert check_skill_markdown_not_skipped(good_yaml, Path("example.yml")) == []


def test_check_example_rejects_missing_positive_job_headroom(tmp_path: Path) -> None:
    sha = "a" * 40
    reusable_rel = Path(".github/workflows/demo.yml")
    example_rel = Path("examples/caller-workflows/demo.yml")
    (tmp_path / reusable_rel).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / example_rel).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / reusable_rel).write_text(
        """
on:
  workflow_call:
    inputs:
      timeout_minutes:
        type: string
        default: "30"
jobs:
  run:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - name: Run
        timeout-minutes: ${{ fromJSON(inputs.timeout_minutes || '30') }}
        run: echo ok
""",
        encoding="utf-8",
    )
    (tmp_path / example_rel).write_text(
        f"""
on:
  pull_request:
jobs:
  call:
    uses: outcomeeng/gh-actions/.github/workflows/demo.yml@{sha} # main
    with:
      timeout_minutes: ${{{{ vars.DEMO_TIMEOUT || '30' }}}}
""",
        encoding="utf-8",
    )
    wf = CallerWorkflow(
        id="demo",
        example=example_rel,
        reusable=str(reusable_rel),
        timeout_var="DEMO_TIMEOUT",
        timeout_default="30",
    )
    manifest = CallerManifest(
        repository="outcomeeng/gh-actions",
        tracked_ref="main",
        default_expected_sha=sha,
        workflows=(wf,),
    )
    drifts = check_example(tmp_path, manifest, wf, sha)
    assert any("headroom" in d.message for d in drifts)
