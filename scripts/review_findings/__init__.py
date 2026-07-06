"""Extract and classify spec-tree review findings posted on GitHub pull requests.

The spec-tree review workflow posts each review as a bot PR comment whose body holds
zero or more `### SEVERITY [concern]: location` findings. This package fetches those
comments, parses each finding, and classifies the set against the governed review
taxonomy (see `taxonomy`), flagging any finding that uses an out-of-taxonomy concern
(`standards`) or severity (`FOLLOW-UP`) rather than dropping it.
"""

from __future__ import annotations

from .build import DEFAULT_REVIEWER, build
from .classify import classify
from .parse import parse_comment
from .taxonomy import GOVERNED_CONCERNS, GOVERNED_SEVERITIES, taxonomy_divergence

__all__ = [
    "DEFAULT_REVIEWER",
    "GOVERNED_CONCERNS",
    "GOVERNED_SEVERITIES",
    "build",
    "classify",
    "parse_comment",
    "taxonomy_divergence",
]
