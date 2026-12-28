"""Journals of review runs, and the commits and tokens they name."""

from __future__ import annotations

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
