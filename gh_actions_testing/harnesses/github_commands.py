"""Parse the commands a step sends to GitHub Actions, through files and through its log."""

from __future__ import annotations

import re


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


def error_commands(output: str) -> list[str]:
    """Read the data of each `::error::` command in a step's output, still escaped."""
    prefix = "::error::"
    return [
        line.removeprefix(prefix)
        for line in re.split(r"\r\n|\r|\n", output)
        if line.startswith(prefix)
    ]


def unescape_command_data(data: str) -> str:
    """Decode command data as the runner does, rejecting a `%` that encodes nothing."""
    stray = re.search(r"%(?!25|0D|0A)", data)
    if stray is not None:
        raise ValueError(f"unescaped '%' at offset {stray.start()} in {data!r}")
    return data.replace("%0D", "\r").replace("%0A", "\n").replace("%25", "%")


def fenced_blocks(markdown: str) -> list[str]:
    """Read each fenced code block of a job summary as Markdown reads it.

    A block ends at the first line that holds nothing but at least as many
    backticks as opened it. A bare carriage return ends a line too.
    """
    blocks: list[str] = []
    fence = ""
    content: list[str] = []
    for line in re.split(r"\r\n|\r|\n", markdown):
        if not fence:
            opening = re.match(r" {0,3}(`{3,})[^`]*$", line)
            if opening is not None:
                fence, content = opening[1], []
            continue
        if re.fullmatch(rf" {{0,3}}{fence}`*[ \t]*", line):
            blocks.append("\n".join(content))
            fence = ""
            continue
        content.append(line)
    if fence:
        raise ValueError("a fenced block is not closed")
    return blocks
