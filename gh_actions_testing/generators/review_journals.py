"""Journals of review runs in the shape `spx` renders, and their commits and tokens."""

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


def make_finding(
    seq: int,
    *,
    disposition: str = "BLOCKING",
    summary: str = "summary",
    body: str = "detail",
    path: str = ".github/workflows/outcomeeng-verification.yml",
    line: int = 10,
) -> dict[str, object]:
    """Build one recorded finding entry matching `spx verification run render`."""
    return {
        "seq": seq,
        "payload": {
            "originalCommit": HEAD_SHA,
            "body": body,
            "finding": {
                "disposition": disposition,
                "summary": summary,
            },
            "path": path,
            "side": "RIGHT",
            "diffHunk": "@@ -1,1 +1,1 @@",
            "line": line,
        },
    }


def make_finding_group(
    prefix: str,
    disposition: str,
    count: int,
    seq_start: int,
    *,
    body_len: int = 5000,
) -> list[dict[str, object]]:
    """Build `count` findings of one disposition with predictable formatted sizes."""
    return [
        make_finding(
            seq_start + i,
            disposition=disposition,
            body=f"{prefix}-{i}-" + "k" * body_len,
        )
        for i in range(count)
    ]


def make_verdict(
    *,
    terminal_status: str = "rejected",
    run_token: str = RUN_TOKEN,
    blocking: list[dict[str, object]] | None = None,
    debt: list[dict[str, object]] | None = None,
    filed: list[dict[str, object]] | None = None,
    stale: list[dict[str, object]] | None = None,
    extra_groups: dict[str, list[dict[str, object]]] | None = None,
    extra_fields: dict[str, object] | None = None,
) -> dict[str, object]:
    """Build a sealed review verdict in the exact shape `spx` renders."""
    groups: dict[str, list[dict[str, object]]] = {
        "blocking": list(blocking or []),
        "debt": list(debt or []),
        "filed": list(filed or []),
        "stale": list(stale or []),
    }
    if extra_groups:
        groups.update(extra_groups)
    total = sum(len(items) for items in groups.values())
    verdict: dict[str, object] = {
        "runToken": run_token,
        "findingCount": total,
        "findingCounts": {
            "blocking": len(groups["blocking"]),
            "debt": len(groups["debt"]),
            "filed": len(groups["filed"]),
            "stale": len(groups["stale"]),
            "total": total,
        },
        "findings": groups,
        "sealed": True,
        "driveMode": "caller",
        "terminalStatus": terminal_status,
        "nextActions": [],
        "auditScopeUnits": [],
    }
    if extra_fields:
        verdict.update(extra_fields)
    return verdict


# Real verdict shape captured from outcomeeng/gh-actions pull request 152
# (with its run token replaced by the inert fixture token `RUN_TOKEN`).
PR_152_VERDICT: dict[str, object] = {
    "runToken": RUN_TOKEN,
    "findingCount": 2,
    "findingCounts": {
        "blocking": 0,
        "debt": 2,
        "filed": 0,
        "stale": 0,
        "total": 2,
    },
    "findings": {
        "blocking": [],
        "debt": [
            {
                "seq": 3,
                "payload": {
                    "originalCommit": "cf1e4a87a40cc072aebc296a01aec9074d3546ce",
                    "body": (
                        "`pnpm install` writes shims under `node_modules/.bin` that "
                        "export `NODE_PATH` with absolute paths below the build folder, "
                        "and `mv` carries them into the global package unchanged."
                    ),
                    "finding": {
                        "disposition": "DEBT",
                        "summary": "The moved spx package still names RUNNER_TEMP paths in its command shims",
                    },
                    "path": ".github/workflows/outcomeeng-verification.yml",
                    "side": "RIGHT",
                    "diffHunk": "@@ -480,10 +479,19 @@",
                    "line": 493,
                },
            },
            {
                "seq": 4,
                "payload": {
                    "originalCommit": "cf1e4a87a40cc072aebc296a01aec9074d3546ce",
                    "body": (
                        "This change sets an operational guarantee: the host runs `spx` "
                        "with the dependency versions of the lock file at `spx_commit`, "
                        "and takes no newer release inside a version range."
                    ),
                    "finding": {
                        "disposition": "DEBT",
                        "summary": "No Assertion states that the host runs spx with its lock file versions alone",
                    },
                    "path": ".github/workflows/outcomeeng-verification.yml",
                    "side": "RIGHT",
                    "diffHunk": "@@ -480,10 +479,19 @@",
                    "line": 484,
                },
            },
        ],
        "filed": [],
        "stale": [],
    },
    "sealed": True,
    "driveMode": "caller",
    "terminalStatus": "rejected",
    "nextActions": [],
    "auditScopeUnits": [],
}


def _formatted_size(journal: dict[str, object]) -> int:
    """Count the bytes `jq .` prints for the journal, its last line feed included."""
    return len((json.dumps(journal, indent=2, ensure_ascii=False) + "\n").encode())


def journal_of_size(size: int, sign: str = "x") -> dict[str, object]:
    """Build an approved journal of exactly this many bytes as formatted JSON.

    One blocking finding, whose body is filled with `sign`, reaches `size`.
    """
    empty = make_verdict(
        terminal_status="approved",
        blocking=[make_finding(1, body="")],
    )
    signs, rest = divmod(size - _formatted_size(empty), len(sign.encode()))
    journal = make_verdict(
        terminal_status="approved",
        blocking=[make_finding(1, body=sign * signs + "x" * rest)],
    )
    if _formatted_size(journal) != size:
        raise ValueError(f"no journal of {size} bytes")
    return journal
