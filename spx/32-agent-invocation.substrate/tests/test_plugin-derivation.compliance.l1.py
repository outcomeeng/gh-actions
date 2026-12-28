"""Compliance evidence: no plugin list a reusable derives carries a retired plugin id.

Two ids are retired: `spec-tree@outcomeeng`, and `product-tree@outcomeeng` that
replaced it. Each one an enabled settings entry or a caller input names installs
`product-graph@outcomeeng` and `change-graph@outcomeeng` once each in its place.

The rule is a boundary, so the violating cases are the payloads and inputs that
name a retired id: a settings file enabling `spec-tree` (the settings file this
repository carried before the first rename, a real consumer payload), one
enabling `product-tree` (the settings file it carried before the second), one
enabling both, one enabling both beside their successors, and a caller input
listing either or both. The conforming cases keep the rule from being met by a
step that rewrites or drops everything: a settings file that already enables
the successors, one whose retired entries are disabled, and one that enables
plugins of the same names from another marketplace.

The expected plugins besides the successors come from the fixture a case
supplies, so the evidence does not restate which plugins a consumer enabled.
The shell under test is read from the workflow file it ships in. The workflows
that install plugins are named in the harness, so one that loses the step fails
the evidence.
"""

from __future__ import annotations

import json

import pytest

from gh_actions_testing.generators.near_values import near_values
from gh_actions_testing.harnesses.github_commands import (
    read_file_commands,
    record_delimiters,
)
from gh_actions_testing.harnesses.plugin_derivation import (
    PLUGIN_DERIVATION_STEP,
    WORKFLOWS,
    derive_plugins,
    enabled_plugins,
)
from gh_actions_testing.harnesses.workflow_steps import (
    drifted_copies,
    fixture_path,
)

SPEC_TREE = "spec-tree@outcomeeng"
PRODUCT_TREE = "product-tree@outcomeeng"
RETIRED = (SPEC_TREE, PRODUCT_TREE)
SUCCESSORS = ("product-graph@outcomeeng", "change-graph@outcomeeng")

# Settings files whose enabled entries name a retired id.
RETIRED_SETTINGS = (
    "consumer_settings_spec_tree_plugin.json",
    "consumer_settings_product_tree_plugin.json",
    "consumer_settings_retired_plugins.json",
    "consumer_settings_retired_and_successor_plugins.json",
)

# Caller `extra_plugins` inputs naming a retired id, space-separated as the
# input is documented.
RETIRED_EXTRA_PLUGINS = (
    SPEC_TREE,
    PRODUCT_TREE,
    f"{SPEC_TREE} {PRODUCT_TREE}",
)


@pytest.mark.parametrize("fixture", RETIRED_SETTINGS)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_enabled_retired_id_installs_each_successor_once(
    workflow: str, fixture: str, tmp_path
) -> None:
    derived = derive_plugins(workflow, tmp_path, fixture_path(fixture))

    assert derived.returncode == 0, f"{workflow}: the step failed\n{derived.stderr}"
    assert not set(RETIRED) & set(derived.plugins), derived.plugins
    assert [derived.plugins.count(name) for name in SUCCESSORS] == [1, 1]
    kept = [name for name in enabled_plugins(fixture) if name not in RETIRED]
    missing = [name for name in kept if name not in derived.plugins]
    assert not missing, (
        f"{workflow}: the derived list {derived.plugins} dropped {missing}"
    )


@pytest.mark.parametrize("extra_plugins", RETIRED_EXTRA_PLUGINS)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_extra_plugins_retired_id_installs_each_successor_once(
    workflow: str, extra_plugins: str, tmp_path
) -> None:
    derived = derive_plugins(workflow, tmp_path, None, extra_plugins=extra_plugins)

    assert derived.returncode == 0, f"{workflow}: the step failed\n{derived.stderr}"
    assert not set(RETIRED) & set(derived.plugins), derived.plugins
    assert [derived.plugins.count(name) for name in SUCCESSORS] == [1, 1]


@pytest.mark.parametrize(
    ("extra_plugins", "expected"),
    [
        ("prose@outcomeeng", ["prose@outcomeeng"]),
        (
            f"prose@outcomeeng {SPEC_TREE} lint@acme",
            ["prose@outcomeeng", *SUCCESSORS, "lint@acme"],
        ),
        (
            f"{PRODUCT_TREE} spec-tree@acme product-tree@acme",
            [*SUCCESSORS, "spec-tree@acme", "product-tree@acme"],
        ),
        (
            f"my-{SPEC_TREE} {PRODUCT_TREE}-next",
            [f"my-{SPEC_TREE}", f"{PRODUCT_TREE}-next"],
        ),
        ("prose@outcomeeng  prose@outcomeeng", ["prose@outcomeeng"]),
        (f"lint@acme\n{SPEC_TREE}", ["lint@acme", *SUCCESSORS]),
        (
            f"{PRODUCT_TREE} a@acme\nb@acme\nlint@acme",
            [*SUCCESSORS, "a@acme", "b@acme", "lint@acme"],
        ),
        ("lint@acme\n", ["lint@acme"]),
        ("lint@acme\n\nprose@acme", ["lint@acme", "prose@acme"]),
        ("\n", []),
        ("", []),
    ],
    ids=[
        "one-other",
        "others-around-a-retired-id",
        "same-names-of-another-marketplace",
        "names-that-hold-a-retired-id",
        "named-twice",
        "retired-id-on-the-second-line",
        "another-plugin-on-the-last-line",
        "line-feed-at-the-end",
        "empty-line-between",
        "line-feed-alone",
        "empty",
    ],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_other_extra_plugins_stay_in_the_list(
    workflow: str, extra_plugins: str, expected: list[str], tmp_path
) -> None:
    """Only a retired id is replaced; every other entry of the caller is kept."""
    derived = derive_plugins(workflow, tmp_path, None, extra_plugins=extra_plugins)

    assert derived.returncode == 0, f"{workflow}: the step failed\n{derived.stderr}"
    assert sorted(derived.plugins) == sorted(expected)


@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_extra_plugins_join_the_enabled_ones(workflow: str, tmp_path) -> None:
    """The caller's entries come on top of the plugins the settings enable."""
    fixture = "consumer_settings_successor_plugins.json"

    derived = derive_plugins(
        workflow, tmp_path, fixture_path(fixture), extra_plugins="lint@acme"
    )

    assert derived.returncode == 0, f"{workflow}: the step failed\n{derived.stderr}"
    assert sorted(derived.plugins) == sorted([*enabled_plugins(fixture), "lint@acme"])


@pytest.mark.parametrize(
    "value",
    [False, None, 0, 1, "", "true", "yes", "false", [], [True], {}, {"enabled": True}],
    ids=repr,
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_entry_is_enabled_by_true_alone(workflow: str, value: object, tmp_path) -> None:
    """No other value enables a plugin, be it a retired one or not."""
    settings = tmp_path / "settings.json"
    entries = {SPEC_TREE: value, "lint@acme": value, "prose@acme": True}
    settings.write_text(json.dumps({"enabledPlugins": entries}), encoding="utf-8")

    derived = derive_plugins(workflow, tmp_path, settings)

    assert derived.returncode == 0, f"{workflow}: the step failed\n{derived.stderr}"
    assert derived.plugins == ("prose@acme",)


@pytest.mark.parametrize(
    "entries",
    [[SPEC_TREE], SPEC_TREE, 1, True],
    ids=["array", "text", "number", "true"],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_entries_that_are_no_object_enable_nothing_and_are_named(
    workflow: str, entries: object, tmp_path
) -> None:
    """The step says that it ignores such entries, and keeps the caller's own."""
    settings = tmp_path / "settings.json"
    settings.write_text(json.dumps({"enabledPlugins": entries}), encoding="utf-8")

    derived = derive_plugins(workflow, tmp_path, settings, extra_plugins="lint@acme")

    assert derived.returncode == 0, f"{workflow}: the step failed\n{derived.stderr}"
    assert derived.plugins == ("lint@acme",)
    assert "::warning::" in derived.stderr


@pytest.mark.parametrize("retired", RETIRED)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_id_that_only_resembles_a_retired_one_stays(
    workflow: str, retired: str, tmp_path
) -> None:
    """A retired id is replaced only as a whole and in its own letter case."""
    # Blanks separate the entries, so none can stand at the end of one.
    near = near_values(
        retired, without=("blank-before", "blank-after", "line-feed-after")
    ).values()

    derived = derive_plugins(workflow, tmp_path, None, extra_plugins=" ".join(near))

    assert derived.returncode == 0, f"{workflow}: the step failed\n{derived.stderr}"
    assert sorted(derived.plugins) == sorted(near)


@pytest.mark.parametrize(
    "switch", ["false", "", "1", "yes", *near_values("true").values()], ids=repr
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_settings_count_only_when_the_caller_opts_in(
    workflow: str, switch: str, tmp_path
) -> None:
    """Without the word `true`, the caller's own entries are the whole list."""
    derived = derive_plugins(
        workflow,
        tmp_path,
        fixture_path("consumer_settings_retired_plugins.json"),
        extra_plugins=f"lint@acme {SPEC_TREE}",
        use_project_plugins=switch,
    )

    assert derived.returncode == 0, f"{workflow}: the step failed\n{derived.stderr}"
    assert sorted(derived.plugins) == sorted(["lint@acme", *SUCCESSORS])


@pytest.mark.parametrize(
    ("fixture", "extra_plugins"),
    [
        ("consumer_settings_spec_tree_plugin.json", SPEC_TREE),
        ("consumer_settings_spec_tree_plugin.json", PRODUCT_TREE),
        ("consumer_settings_product_tree_plugin.json", SPEC_TREE),
        ("consumer_settings_successor_plugins.json", PRODUCT_TREE),
    ],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_retired_id_in_settings_and_extra_plugins_installs_each_successor_once(
    workflow: str, fixture: str, extra_plugins: str, tmp_path
) -> None:
    derived = derive_plugins(
        workflow, tmp_path, fixture_path(fixture), extra_plugins=extra_plugins
    )

    assert derived.returncode == 0, f"{workflow}: the step failed\n{derived.stderr}"
    assert not set(RETIRED) & set(derived.plugins), derived.plugins
    assert [derived.plugins.count(name) for name in SUCCESSORS] == [1, 1]
    kept = [name for name in enabled_plugins(fixture) if name not in RETIRED]
    missing = [name for name in kept if name not in derived.plugins]
    assert not missing, (
        f"{workflow}: the derived list {derived.plugins} dropped {missing}"
    )


@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_enabled_successors_alone_stay_as_listed(workflow: str, tmp_path) -> None:
    fixture = "consumer_settings_successor_plugins.json"

    derived = derive_plugins(workflow, tmp_path, fixture_path(fixture))

    assert derived.returncode == 0, f"{workflow}: the step failed\n{derived.stderr}"
    assert not set(RETIRED) & set(derived.plugins), derived.plugins
    assert [derived.plugins.count(name) for name in SUCCESSORS] == [1, 1]
    assert sorted(derived.plugins) == sorted(enabled_plugins(fixture)), (
        f"{workflow}: the derived list {derived.plugins} differs from the "
        f"enabled plugins {enabled_plugins(fixture)}"
    )


@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_disabled_retired_ids_install_nothing_in_their_place(
    workflow: str, tmp_path
) -> None:
    fixture = "consumer_settings_retired_plugins_disabled.json"

    derived = derive_plugins(workflow, tmp_path, fixture_path(fixture))

    assert derived.returncode == 0, f"{workflow}: the step failed\n{derived.stderr}"
    installed = [name for name in (*RETIRED, *SUCCESSORS) if name in derived.plugins]
    assert not installed, (
        f"{workflow}: the derived list {derived.plugins} installs {installed} "
        "for disabled entries"
    )
    assert sorted(derived.plugins) == sorted(enabled_plugins(fixture)), (
        f"{workflow}: the derived list {derived.plugins} differs from the "
        f"enabled plugins {enabled_plugins(fixture)}"
    )


@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_same_name_plugins_of_another_marketplace_stay_as_listed(
    workflow: str, tmp_path
) -> None:
    fixture = "consumer_settings_retired_plugins_other_marketplace.json"

    derived = derive_plugins(workflow, tmp_path, fixture_path(fixture))

    assert derived.returncode == 0, f"{workflow}: the step failed\n{derived.stderr}"
    assert sorted(derived.plugins) == sorted(enabled_plugins(fixture)), (
        f"{workflow}: the derived list {derived.plugins} differs from the "
        f"enabled plugins {enabled_plugins(fixture)}"
    )


def test_every_copy_of_the_step_is_identical() -> None:
    """The step's shell agrees across every workflow that carries it.

    The step is duplicated so a consumer pins one self-contained file. Nothing
    else establishes that a fix applied to one copy reached the others.
    """
    drifted = drifted_copies(PLUGIN_DERIVATION_STEP, WORKFLOWS)

    assert not drifted, (
        f"the step's shell differs in {drifted} from {WORKFLOWS[0]}, so a change "
        "reached some workflows and not others"
    )


@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_two_runs_close_the_records_with_different_delimiters(
    workflow: str, tmp_path
) -> None:
    """A value cannot hold the closing line, because no run uses it twice."""
    delimiters = []
    for name in ("first", "second"):
        run_dir = tmp_path / name
        run_dir.mkdir()
        derive_plugins(workflow, run_dir, None, extra_plugins="lint@acme")
        written = read_file_commands(run_dir / "github_output")
        delimiters.append(record_delimiters(written))

    first, second = delimiters
    assert first.keys() == second.keys() == {"plugins", "marketplaces"}
    assert not set(first.values()) & set(second.values())


@pytest.mark.parametrize(
    ("enabled", "extra_plugins", "expected"),
    [
        ({SPEC_TREE: True, PRODUCT_TREE: False}, "", SUCCESSORS),
        ({SPEC_TREE: False, PRODUCT_TREE: True}, "", SUCCESSORS),
        ({SPEC_TREE: False}, SPEC_TREE, SUCCESSORS),
        ({SPEC_TREE: False}, "lint@acme", ("lint@acme",)),
        (
            {SPEC_TREE: True, SUCCESSORS[0]: False, SUCCESSORS[1]: False},
            "",
            SUCCESSORS,
        ),
        ({SUCCESSORS[0]: True, PRODUCT_TREE: True}, "", SUCCESSORS),
        ({SUCCESSORS[1]: True}, SPEC_TREE, SUCCESSORS),
        ({"lint@acme": True}, f"lint@acme {PRODUCT_TREE}", ("lint@acme", *SUCCESSORS)),
        ({"lint@acme": False}, "lint@acme", ("lint@acme",)),
    ],
    ids=[
        "one-retired-id-of-two",
        "the-other-one-of-two",
        "disabled-but-named-by-the-caller",
        "disabled-beside-another-plugin",
        "successors-disabled",
        "one-successor-enabled",
        "the-other-successor-enabled",
        "named-on-both-sides",
        "other-plugin-disabled-but-named",
    ],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_settings_and_caller_together_give_each_plugin_once(
    workflow: str,
    enabled: dict[str, bool],
    extra_plugins: str,
    expected: tuple[str, ...],
    tmp_path,
) -> None:
    """Each source counts for itself, and what both name is listed once."""
    settings = tmp_path / "settings.json"
    settings.write_text(json.dumps({"enabledPlugins": enabled}), encoding="utf-8")

    derived = derive_plugins(workflow, tmp_path, settings, extra_plugins=extra_plugins)

    assert derived.returncode == 0, f"{workflow}: the step failed\n{derived.stderr}"
    assert sorted(derived.plugins) == sorted(expected)


@pytest.mark.parametrize("separator", [" ", "\n", "\n\n", " \n "], ids=repr)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_marketplaces_of_every_line_are_listed(
    workflow: str, separator: str, tmp_path
) -> None:
    """The plugins of a later line need the marketplace named beside them."""
    derived = derive_plugins(
        workflow,
        tmp_path,
        None,
        plugin_marketplaces=f"acme/plugins{separator}widgets/tools@v1\n",
    )

    assert derived.returncode == 0, f"{workflow}: the step failed\n{derived.stderr}"
    assert derived.marketplaces == (
        "https://github.com/acme/plugins.git",
        "https://github.com/widgets/tools.git",
    )
