"""Parse GitHub Actions file-command records emitted to GITHUB_OUTPUT and GITHUB_ENV.

Only a line feed ends a line, so a carriage return or a Unicode line separator
inside a value stays part of it.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path


def read_file_commands(path: Path) -> str:
    """Read what a step wrote, without turning a carriage return into a line feed."""
    return path.read_bytes().decode("utf-8")


def parse_github_file_commands(text: str) -> dict[str, str]:
    """Read both `name=value` lines and `name<<delimiter` heredoc blocks."""
    values: dict[str, str] = {}
    lines = text.split("\n")
    index = 0
    while index < len(lines):
        line = lines[index]
        if "<<" in line:
            name, _, delimiter = line.partition("<<")
            index += 1
            block: list[str] = []
            while index < len(lines) and lines[index] != delimiter:
                block.append(lines[index])
                index += 1
            if index >= len(lines):
                raise ValueError(
                    f"unterminated heredoc record for {name!r} (missing {delimiter!r})"
                )
            index += 1
            values[name] = "\n".join(block)
        elif "=" in line:
            name, _, value = line.partition("=")
            index += 1
            values[name] = value
        elif line == "":
            index += 1
        else:
            raise ValueError(f"unrecognized GitHub file-command line: {line!r}")
    return values


def record_delimiters(text: str) -> dict[str, str]:
    """Name the delimiter each `name<<delimiter` block of the text is closed by."""
    delimiters: dict[str, str] = {}
    closing: str | None = None
    for line in text.split("\n"):
        if closing is not None:
            if line == closing:
                closing = None
        elif "<<" in line:
            name, _, closing = line.partition("<<")
            delimiters[name] = closing
    return delimiters


def delimiters_of_runs(
    tmp_path: Path, file_name: str, run: Callable[[Path], object], count: int = 5
) -> list[dict[str, str]]:
    """Run a step in `count` fresh folders and name the delimiters each run wrote."""
    written = []
    for index in range(count):
        run_dir = tmp_path / f"run-{index}"
        run_dir.mkdir()
        run(run_dir)
        written.append(record_delimiters(read_file_commands(run_dir / file_name)))
    return written


def delimiters_of_two_runs(
    tmp_path: Path, file_name: str, run: Callable[[Path], object]
) -> tuple[dict[str, str], dict[str, str]]:
    """Run a step in two new folders and name the delimiters each run wrote."""
    first, second = delimiters_of_runs(tmp_path, file_name, run, count=2)
    return first, second


def parse_heredoc_records(text: str) -> dict[str, str]:
    """Read strictly `name<<delimiter` heredoc blocks, rejecting single-line `name=value`."""
    values: dict[str, str] = {}
    lines = text.split("\n")
    index = 0
    while index < len(lines):
        line = lines[index]
        if line == "":
            index += 1
            continue
        if "<<" not in line:
            raise ValueError(f"expected heredoc-delimited record, got: {line!r}")
        name, _, delimiter = line.partition("<<")
        if not name or not delimiter:
            raise ValueError(f"malformed heredoc header: {line!r}")
        index += 1
        block: list[str] = []
        while index < len(lines) and lines[index] != delimiter:
            block.append(lines[index])
            index += 1
        if index >= len(lines):
            raise ValueError(
                f"unterminated heredoc record for {name!r} (missing {delimiter!r})"
            )
        index += 1
        values[name] = "\n".join(block)
    return values
