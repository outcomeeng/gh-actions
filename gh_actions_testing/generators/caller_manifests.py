"""Property generators for caller-workflow manifest and SHA error paths.

Defines the specification-owned manifest structure and 40-character hexadecimal
SHA domain rules independently of ``gh_actions.caller_workflows``, producing
deterministic edge and pseudo-random cases across every invalid input class.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Final

import yaml  # type: ignore[import-untyped]

DEFAULT_SEED: Final = 20261213
HEX_LOWER_CHARS: Final = "0123456789abcdef"
HEX_ALL_CHARS: Final = "0123456789abcdefABCDEF"
NON_HEX_CHARS: Final = "ghijklmnopqrstuvwxyzGHIJKLMNOPQRSTUVWXYZ-_./: "
DEFAULT_VALID_SHA: Final = "0123456789abcdef0123456789abcdef01234567"
ALTERNATE_VALID_SHA: Final = "fedcba9876543210fedcba9876543210fedcba98"


@dataclass(frozen=True)
class ManifestPropertyCase:
    """One generated manifest YAML document paired with a deterministic label."""

    label: str
    yaml_text: str


@dataclass(frozen=True)
class CliShaPropertyCase:
    """One generated non-empty CLI ``--expected-sha`` argument paired with a label."""

    label: str
    expected_sha: str


def _is_hex_sha40(value: object) -> bool:
    return (
        isinstance(value, str)
        and len(value) == 40
        and all(ch in HEX_ALL_CHARS for ch in value)
    )


def _random_hex_sha(rng: random.Random, *, length: int = 40) -> str:
    return "".join(rng.choice(HEX_LOWER_CHARS) for _ in range(length))


def valid_manifest_mapping(
    *,
    schema_version: object = 1,
    default_expected_sha: object = DEFAULT_VALID_SHA,
    include_schema_version: bool = True,
    include_default_expected_sha: bool = True,
) -> dict[str, object]:
    """Build a valid manifest mapping with optional overrides for tested fields."""
    mapping: dict[str, object] = {}
    if include_schema_version:
        mapping["schema_version"] = schema_version
    mapping["repository"] = "outcomeeng/gh-actions"
    mapping["tracked_ref"] = "main"
    if include_default_expected_sha:
        mapping["default_expected_sha"] = default_expected_sha
    mapping["workflows"] = [
        {
            "id": "example",
            "example": "examples/caller-workflows/example.yml",
            "reusable": ".github/workflows/example.yml",
            "timeout_var": "OUTCOMEENG_EXAMPLE_TIMEOUT_MINUTES",
            "timeout_default": "30",
        }
    ]
    return mapping


def valid_manifest_yaml(
    *,
    default_expected_sha: str = DEFAULT_VALID_SHA,
) -> str:
    """Render a valid manifest YAML document with an independent 40-hex SHA."""
    if not _is_hex_sha40(default_expected_sha):
        msg = f"expected valid 40-char hex SHA, got {default_expected_sha!r}"
        raise ValueError(msg)
    return str(
        yaml.safe_dump(
            valid_manifest_mapping(default_expected_sha=default_expected_sha),
            sort_keys=False,
        )
    )


def non_mapping_yaml_documents(
    *,
    seed: int = DEFAULT_SEED,
    random_count: int = 24,
) -> tuple[ManifestPropertyCase, ...]:
    """Generate YAML documents whose parsed root is not a mapping."""
    rng = random.Random(seed)
    cases: list[ManifestPropertyCase] = [
        ManifestPropertyCase("empty-document", ""),
        ManifestPropertyCase("comment-only", "# comment only\n"),
        ManifestPropertyCase("explicit-null", "null\n"),
        ManifestPropertyCase("tilde-null", "~\n"),
        ManifestPropertyCase("bool-true", "true\n"),
        ManifestPropertyCase("bool-false", "false\n"),
        ManifestPropertyCase("int-zero", "0\n"),
        ManifestPropertyCase("int-one", "1\n"),
        ManifestPropertyCase("float-one", "1.0\n"),
        ManifestPropertyCase("empty-string", '""\n'),
        ManifestPropertyCase("scalar-string", '"not-a-mapping"\n'),
        ManifestPropertyCase("empty-list", "[]\n"),
        ManifestPropertyCase(
            "list-of-mappings",
            yaml.safe_dump([valid_manifest_mapping()], sort_keys=False),
        ),
    ]

    for index in range(random_count):
        kind = index % 5
        if kind == 0:
            value: object = rng.randint(-10_000, 10_000)
        elif kind == 1:
            value = round(rng.uniform(-1_000.0, 1_000.0), 4)
        elif kind == 2:
            length = rng.randint(1, 24)
            alphabet = HEX_LOWER_CHARS + NON_HEX_CHARS.strip()
            value = "".join(rng.choice(alphabet) for _ in range(length))
        elif kind == 3:
            list_len = rng.randint(1, 5)
            value = [rng.randint(0, 99) for _ in range(list_len)]
        else:
            value = [
                {
                    "schema_version": rng.choice([1, "1", True, None]),
                    "item": index,
                }
            ]
        dumped = yaml.safe_dump(value, sort_keys=False)
        cases.append(ManifestPropertyCase(f"generated-{index:02d}", dumped))

    for case in cases:
        parsed: object = yaml.safe_load(case.yaml_text)
        if isinstance(parsed, dict):
            msg = f"non-mapping generator produced mapping for {case.label!r}"
            raise TypeError(msg)
    return tuple(cases)


def invalid_schema_version_manifests(
    *,
    seed: int = DEFAULT_SEED,
    random_count: int = 24,
) -> tuple[ManifestPropertyCase, ...]:
    """Generate mapping manifests whose ``schema_version`` is not integer ``1``."""
    rng = random.Random(seed + 1)
    edge_values: list[tuple[str, object | None, bool]] = [
        ("missing-key", None, False),
        ("bool-true", True, True),
        ("bool-false", False, True),
        ("float-one-point-zero", 1.0, True),
        ("float-zero", 0.0, True),
        ("float-one-point-five", 1.5, True),
        ("int-zero", 0, True),
        ("int-negative-one", -1, True),
        ("int-two", 2, True),
        ("str-one", "1", True),
        ("str-true", "true", True),
        ("str-empty", "", True),
        ("null", None, True),
        ("list-one", [1], True),
        ("empty-list", [], True),
        ("dict-version", {"version": 1}, True),
    ]

    cases: list[ManifestPropertyCase] = []
    for label, sv, include in edge_values:
        mapping = valid_manifest_mapping(
            schema_version=sv,
            include_schema_version=include,
        )
        cases.append(
            ManifestPropertyCase(label, yaml.safe_dump(mapping, sort_keys=False))
        )

    for index in range(random_count):
        kind = index % 4
        candidate: object
        if kind == 0:
            int_val = rng.choice([-100, -2, 0, 2, 3, 99, 1000])
            while int_val == 1:
                int_val = rng.randint(2, 500)
            candidate = int_val
        elif kind == 1:
            candidate = rng.choice([True, False, 1.0, -1.0, 2.0])
        elif kind == 2:
            candidate = "".join(
                rng.choice("0123456789v.- ") for _ in range(rng.randint(1, 6))
            )
        else:
            candidate = [rng.randint(0, 3)]
        mapping = valid_manifest_mapping(schema_version=candidate)
        cases.append(
            ManifestPropertyCase(
                f"generated-{index:02d}",
                yaml.safe_dump(mapping, sort_keys=False),
            )
        )

    for case in cases:
        parsed: object = yaml.safe_load(case.yaml_text)
        if not isinstance(parsed, dict):
            msg = (
                f"invalid schema_version generator produced non-dict for {case.label!r}"
            )
            raise TypeError(msg)
        sv_parsed = parsed.get("schema_version")
        if type(sv_parsed) is int and sv_parsed == 1:
            msg = f"invalid schema_version generator produced int 1 for {case.label!r}"
            raise ValueError(msg)
    return tuple(cases)


def _curated_non_40_hex_strings(rng: random.Random) -> list[tuple[str, str]]:
    base = _random_hex_sha(rng)
    return [
        ("empty-string", ""),
        ("len-01", "a"),
        ("len-07", base[:7]),
        ("len-39", base[:39]),
        ("len-41", base + "0"),
        ("len-64", base + base[:24]),
        ("non-hex-start", "g" + base[1:]),
        ("non-hex-middle", base[:20] + "z" + base[21:]),
        ("non-hex-end", base[:39] + "-"),
        ("non-hex-underscore", base[:19] + "_" + base[20:]),
        ("non-hex-spaces", " " * 40),
        ("trailing-newline", base + "\n"),
        ("leading-space", " " + base),
        ("trailing-space", base + " "),
        ("leading-tab", "\t" + base),
        ("ref-head", "HEAD"),
        ("ref-main", "main"),
        ("ref-full", "refs/heads/main"),
        ("leading-hyphen-40", "-" + base[1:]),
        ("leading-double-hyphen", "--help"),
    ]


def _random_non_40_hex_string(
    rng: random.Random,
    *,
    allow_empty: bool,
    index: int,
) -> str:
    mode = index % 4
    if mode == 0:
        min_len = 0 if allow_empty else 1
        length = rng.choice([*range(min_len, 40), *range(41, 65)])
        return _random_hex_sha(rng, length=length)
    if mode == 1:
        chars = list(_random_hex_sha(rng))
        pos = rng.randrange(40)
        chars[pos] = rng.choice(NON_HEX_CHARS)
        return "".join(chars)
    if mode == 2:
        ws = rng.choice([" ", "\t", "\n", "\r"])
        sha = _random_hex_sha(rng)
        return f"{sha}{ws}" if index % 2 == 0 else f"{ws}{sha}"
    length = rng.randint(1, 30)
    alphabet = HEX_LOWER_CHARS + NON_HEX_CHARS
    candidate = "".join(rng.choice(alphabet) for _ in range(length))
    return candidate if candidate else "invalid"


def invalid_default_expected_sha_manifests(
    *,
    seed: int = DEFAULT_SEED,
    random_count: int = 24,
) -> tuple[ManifestPropertyCase, ...]:
    """Generate mapping manifests whose ``default_expected_sha`` is not 40 hex chars."""
    rng = random.Random(seed + 2)
    cases: list[ManifestPropertyCase] = []

    raw_non_string_values: list[tuple[str, object, bool]] = [
        ("missing-key", None, False),
        ("null", None, True),
        ("bool-true", True, True),
        ("bool-false", False, True),
        ("int-zero", 0, True),
        ("int-40-digits", 1234567890123456789012345678901234567890, True),
        ("float-value", 1.25, True),
        ("list-value", [DEFAULT_VALID_SHA], True),
        ("dict-value", {"sha": DEFAULT_VALID_SHA}, True),
    ]
    for label, value, include in raw_non_string_values:
        mapping = valid_manifest_mapping(
            default_expected_sha=value,
            include_default_expected_sha=include,
        )
        cases.append(
            ManifestPropertyCase(label, yaml.safe_dump(mapping, sort_keys=False))
        )

    for label, bad_sha in _curated_non_40_hex_strings(rng):
        mapping = valid_manifest_mapping(default_expected_sha=bad_sha)
        cases.append(
            ManifestPropertyCase(
                f"str-{label}", yaml.safe_dump(mapping, sort_keys=False)
            )
        )

    for index in range(random_count):
        bad_sha = _random_non_40_hex_string(rng, allow_empty=True, index=index)
        mapping = valid_manifest_mapping(default_expected_sha=bad_sha)
        cases.append(
            ManifestPropertyCase(
                f"generated-{index:02d}",
                yaml.safe_dump(mapping, sort_keys=False),
            )
        )

    for case in cases:
        parsed: object = yaml.safe_load(case.yaml_text)
        if not isinstance(parsed, dict):
            msg = f"invalid default_expected_sha generator produced non-dict for {case.label!r}"
            raise TypeError(msg)
        if _is_hex_sha40(parsed.get("default_expected_sha")):
            msg = f"invalid default_expected_sha generator produced valid SHA for {case.label!r}"
            raise ValueError(msg)
    return tuple(cases)


def invalid_non_empty_expected_sha_strings(
    *,
    seed: int = DEFAULT_SEED,
    random_count: int = 24,
) -> tuple[CliShaPropertyCase, ...]:
    """Generate non-empty CLI ``--expected-sha`` values that are not 40-hex strings."""
    rng = random.Random(seed + 3)
    cases: list[CliShaPropertyCase] = [
        CliShaPropertyCase(label, value)
        for label, value in _curated_non_40_hex_strings(rng)
        if value != ""
    ]

    for index in range(random_count):
        candidate = _random_non_40_hex_string(rng, allow_empty=False, index=index)
        cases.append(CliShaPropertyCase(f"generated-{index:02d}", candidate))

    for case in cases:
        if not case.expected_sha or _is_hex_sha40(case.expected_sha):
            msg = f"CLI SHA generator produced empty or valid SHA for {case.label!r}: {case.expected_sha!r}"
            raise ValueError(msg)
    return tuple(cases)
