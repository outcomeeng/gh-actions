"""Compliance evidence: caller templates and validator exclude SKILL.md and references/*.md from markdown skips."""

from __future__ import annotations

from pathlib import Path

from gh_actions.caller_workflows import (
    check_skill_markdown_not_skipped,
    find_repo_root,
    list_caller_examples,
)


def test_shipped_caller_templates_do_not_skip_skill_markdown() -> None:
    repo_root = find_repo_root(Path(__file__))
    for rel_path in list_caller_examples(repo_root):
        text = (repo_root / rel_path).read_text(encoding="utf-8")
        assert check_skill_markdown_not_skipped(text, rel_path) == []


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
