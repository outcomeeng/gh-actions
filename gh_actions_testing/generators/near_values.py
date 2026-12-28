"""Values that nearly equal the one a step compares with.

A comparison that looks at a part of a value, ignores its letter case or drops
what stands at its ends takes at least one of these for the value itself.
"""

from __future__ import annotations


def near_values(value: str, *, without: tuple[str, ...] = ()) -> dict[str, str]:
    """Name each variant of `value` that differs from it, but for those left out.

    A case leaves out a variant that its input cannot carry, such as a blank in
    a list that blanks separate.
    """
    variants = {
        "first-half": value[: len(value) // 2],
        "end-missing": value[:-1],
        "beginning-missing": value[1:],
        "longer-at-the-end": f"{value}x",
        "longer-at-the-beginning": f"x{value}",
        "other-end": f"{value[:-1]}x",
        "other-beginning": f"x{value[1:]}",
        "capitals": value.upper(),
        "small-letters": value.lower(),
        "blank-before": f" {value}",
        "blank-after": f"{value} ",
        "line-feed-after": f"{value}\n",
    }
    unknown = set(without) - set(variants)
    if unknown:
        raise ValueError(f"no such variant: {sorted(unknown)}")
    return {
        name: variant
        for name, variant in variants.items()
        if name not in without and variant != value
    }
