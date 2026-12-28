"""Journals of review runs, and the commits and tokens they name."""

from __future__ import annotations

import json

BASE_SHA = "1111111111111111111111111111111111111111"
HEAD_SHA = "89abcdef0123456789abcdef0123456789abcdef"
STALE_SHA = "3333333333333333333333333333333333333333"
RUN_TOKEN = "2026-01-02" + "_" + "03-04-05-678-deadbeef"
OTHER_TOKEN = "2026-01-02" + "_" + "03-04-05-111-0badcafe"

APPROVED: dict[str, object] = {"sealed": True, "terminalStatus": "approved"}
# What `spx` 0.11.0 renders for a run that was started and never finished: no
# terminal status, the seal false, and the head already in the run context.
UNSEALED: dict[str, object] = {
    "runToken": RUN_TOKEN,
    "findingCount": 0,
    "sealed": False,
    "driveMode": "caller",
    "nextActions": ["scope add", "finding add", "finish"],
    "events": [{"type": "sh.spx.verify.run-context", "data": {"headCommit": HEAD_SHA}}],
}


def _formatted_size(journal: dict[str, object]) -> int:
    """Count the bytes `jq .` prints for the journal, its last line feed included."""
    return len((json.dumps(journal, indent=2, ensure_ascii=False) + "\n").encode())


def journal_of_size(size: int, sign: str = "x") -> dict[str, object]:
    """Build an approved journal of exactly this many bytes as formatted JSON.

    One finding, a row of `sign`, fills it up.
    """
    empty = {"runToken": RUN_TOKEN, "findings": [""]} | APPROVED
    signs, rest = divmod(size - _formatted_size(empty), len(sign.encode()))
    journal = empty | {"findings": [sign * signs + "x" * rest]}
    if _formatted_size(journal) != size:
        raise ValueError(f"no journal of {size} bytes")
    return journal
