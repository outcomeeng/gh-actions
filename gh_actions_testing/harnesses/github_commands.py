"""Parse GitHub Actions file-command records emitted to GITHUB_OUTPUT and GITHUB_ENV."""

from __future__ import annotations


def parse_github_file_commands(text: str) -> dict[str, str]:
    """Read both `name=value` lines and `name<<delimiter` heredoc blocks."""
    values: dict[str, str] = {}
    lines = text.splitlines()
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


def parse_heredoc_records(text: str) -> dict[str, str]:
    """Read strictly `name<<delimiter` heredoc blocks, rejecting single-line `name=value`."""
    values: dict[str, str] = {}
    lines = text.splitlines()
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


def has_workflow_command(text: str, command: str) -> bool:
    """Return True when `text` emits `::<command>::` at the start of a line (after optional whitespace)."""
    prefix = f"::{command}::"
    return any(line.lstrip().startswith(prefix) for line in text.split("\n"))
