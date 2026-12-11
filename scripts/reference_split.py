"""Split a rendered reference by topic, for a target whose host reads it better in parts.

The language reference, `skills/shared/writing-mthds.md`, renders to well over 100 KB, and a chat
host reads a plugin's files in its own code environment, where a whole read of a file that size
overflows and a scan for Skills over MCP refuses it. A target that sets `[split]` gets the reference
as an index under its own name, holding the reference's opening and a list of the parts, and one
file per topic beside it, each starting at a heading the target names. Every link a rendered file
makes to one of the reference's headings is pointed at the part that holds it, so a skill that
pointed into the whole file points into its part; a link to the file alone reaches the index. Other
targets keep the one file (docs/build-targets.md, "The split language reference").

It imports nothing beyond the standard library and `skill_links`, like the rest of the renderer.
"""

from __future__ import annotations

import posixpath
import re
from collections.abc import Mapping
from typing import NamedTuple, cast

from scripts.skill_links import FENCED_BLOCK_PATTERN, MARKDOWN_LINK_PATTERN, heading_anchors, without_fenced_blocks

# A part is read whole by a host's model: "well under" the 100 KB a scan for Skills over MCP
# refuses (the workspace's research/cloud-agents/skills-over-mcp.md), with room for the part to grow.
SPLIT_PART_MAX_CHARS = 50_000
# A part's file name: the reference's stem, a hyphen and the topic, beside the index.
SPLIT_PART_FILE_PATTERN = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\.md")
SPLIT_KEYS = frozenset({"reference", "parts"})
SPLIT_PART_KEYS = frozenset({"file", "topic", "starts"})


class SplitPart(NamedTuple):
    """One part of a split reference: its file name, the topic the index gives it, and the heading line it starts at."""

    file: str
    topic: str
    starts: str


class ReferenceSplit(NamedTuple):
    """A target's `[split]`: the rendered reference, by its path in the output, and its parts in order."""

    reference: str
    parts: tuple[SplitPart, ...]


class SplitError(ValueError):
    """A `[split]` table that cannot split the reference it names."""


def parse_split(raw: object, label: str) -> ReferenceSplit:
    """Read a target's `[split]` table, refusing a key the format does not have or a part it cannot place."""
    if not isinstance(raw, dict):
        msg = f"{label}: [split] must be a table"
        raise SplitError(msg)
    table = cast("dict[str, object]", raw)
    unknown = sorted(table.keys() - SPLIT_KEYS)
    if unknown:
        msg = f"{label}: [split] has no key {', '.join(unknown)} (the keys are {', '.join(sorted(SPLIT_KEYS))})"
        raise SplitError(msg)
    reference = table.get("reference")
    raw_parts = table.get("parts")
    if not isinstance(reference, str) or not reference.endswith(".md"):
        msg = f"{label}: [split] reference must name a rendered Markdown file, such as skills/shared/writing-mthds.md"
        raise SplitError(msg)
    if not isinstance(raw_parts, list) or not raw_parts:
        msg = f"{label}: [split] needs at least one [[split.parts]]"
        raise SplitError(msg)
    parts: list[SplitPart] = []
    for index_part, raw_part in enumerate(cast("list[object]", raw_parts)):
        if not isinstance(raw_part, dict):
            msg = f"{label}: [[split.parts]] number {index_part + 1} is not a table"
            raise SplitError(msg)
        part = cast("dict[str, object]", raw_part)
        part_unknown = sorted(part.keys() - SPLIT_PART_KEYS)
        values = [part.get(key) for key in ("file", "topic", "starts")]
        if part_unknown or not all(isinstance(value, str) and value for value in values):
            msg = f"{label}: [[split.parts]] number {index_part + 1} takes exactly `file`, `topic` and `starts`, each a non-empty string"
            raise SplitError(msg)
        file_name, topic, starts = (str(value) for value in values)
        if not SPLIT_PART_FILE_PATTERN.fullmatch(file_name) or file_name == posixpath.basename(reference):
            msg = f"{label}: part file {file_name!r} must be a lower-case hyphenated `.md` name other than the reference's own"
            raise SplitError(msg)
        parts.append(SplitPart(file=file_name, topic=topic, starts=starts))
    files = [part.file for part in parts]
    if len(set(files)) != len(files):
        msg = f"{label}: two [[split.parts]] share a file name"
        raise SplitError(msg)
    return ReferenceSplit(reference=reference, parts=tuple(parts))


def split_reference(text: str, split: ReferenceSplit) -> tuple[dict[str, str], dict[str, tuple[str, str]]]:
    """Split the rendered reference into its index and its parts.

    Returns the files by name, the index under the reference's own name, and a map from each anchor of
    the whole reference to the part file and the anchor its heading has there: a repeated heading is
    numbered per file on GitHub, so a heading's anchor may change when its part starts. Raises
    `SplitError` for a `starts` heading that is not a heading line of the reference, a part that starts
    before the one listed above it, or a part over `SPLIT_PART_MAX_CHARS`.
    """
    lines = text.splitlines(keepends=True)
    blanked = without_fenced_blocks(text).splitlines()
    starts: list[int] = []
    for part in split.parts:
        found = [index_line for index_line, line in enumerate(blanked) if line.rstrip() == part.starts]
        if len(found) != 1:
            where = "no line" if not found else f"{len(found)} lines"
            msg = (
                f"{split.reference}: part {part.file} starts at {part.starts!r}, which is {where} of the rendered reference; name one heading exactly"
            )
            raise SplitError(msg)
        if starts and found[0] <= starts[-1]:
            msg = f"{split.reference}: part {part.file} starts before the part listed above it; list the parts in the reference's order"
            raise SplitError(msg)
        starts.append(found[0])

    reference_name = posixpath.basename(split.reference)
    intro = "".join(lines[: starts[0]]).rstrip("\n")
    title_match = re.match(r"# (.+)", intro)
    title = title_match.group(1).strip() if title_match else reference_name
    files: dict[str, str] = {}
    anchors: dict[str, tuple[str, str]] = {}
    whole_anchors = heading_anchors(text)
    index_entries: list[str] = []
    for index_part, part in enumerate(split.parts):
        end = starts[index_part + 1] if index_part + 1 < len(starts) else len(lines)
        header = f"# {title}: {part.topic}\n\nOne part of the [{title}]({reference_name}), whose index lists every part.\n\n"
        body = "".join(lines[starts[index_part] : end]).rstrip("\n") + "\n"
        content = header + body
        if len(content) > SPLIT_PART_MAX_CHARS:
            msg = (
                f"{split.reference}: part {part.file} is {len(content)} characters, over the {SPLIT_PART_MAX_CHARS} a part may hold; "
                "start a new part at one of its headings"
            )
            raise SplitError(msg)
        files[part.file] = content
        # The whole file's headings in this part, by position, against the part's own headings in order.
        offset = header.count("\n")
        part_anchors = {index_line - offset: anchor for index_line, _, _, anchor in heading_anchors(content)}
        sections: list[str] = []
        for index_line, level, heading_text, anchor in whole_anchors:
            if starts[index_part] <= index_line < end:
                part_anchor = part_anchors[index_line - starts[index_part]]
                anchors[anchor] = (part.file, part_anchor)
                if level <= 3:
                    sections.append(f"[{heading_text}]({part.file}#{part_anchor})")
        index_entries.append(f"- **[{part.topic}]({part.file})**: {', '.join(sections)}.")

    files[reference_name] = (
        f"{intro}\n\n## The parts\n\n"
        "This reference is split by topic, one file per part. Read the part a question belongs to, and every part "
        "you are told to read before writing; each section below links into its part.\n\n" + "\n".join(index_entries) + "\n"
    )
    return files, anchors


def rewrite_reference_links(text: str, file_rel: str, split: ReferenceSplit, anchors: Mapping[str, tuple[str, str]]) -> str:
    """Point every link `file_rel` makes into one of the reference's headings at the part holding that heading.

    `file_rel` is the file's path in the output, beside `split.reference`. A link to the reference with no
    anchor reaches the index and is left as written, and so is an anchor the reference does not have, which
    the link check then reports. In the index and the parts, which are the reference's own text, a link to
    an anchor alone was a link within the whole reference, so it is pointed at the part holding the heading,
    and stays a link within the file when that part is this one: the link check reads no anchor-only link,
    so a break there would pass unseen. Fenced code is example text and is never rewritten.
    """
    reference_name = posixpath.basename(split.reference)
    file_name = posixpath.basename(file_rel)
    in_split = posixpath.dirname(file_rel) == posixpath.dirname(split.reference) and (
        file_name == reference_name or any(part.file == file_name for part in split.parts)
    )

    def repoint(match: re.Match[str]) -> str:
        target = match.group(1)
        path_part, _, anchor = target.partition("#")
        if not anchor or anchor not in anchors:
            return match.group(0)
        part_file, part_anchor = anchors[anchor]
        if not path_part:
            if not in_split:
                return match.group(0)
            return f"](#{part_anchor})" if part_file == file_name else f"]({part_file}#{part_anchor})"
        if posixpath.basename(path_part) != reference_name:
            return match.group(0)
        if posixpath.normpath(posixpath.join(posixpath.dirname(file_rel), path_part)) != split.reference:
            return match.group(0)
        prefix = path_part[: len(path_part) - len(reference_name)]
        return f"]({prefix}{part_file}#{part_anchor})"

    pieces: list[str] = []
    cursor = 0
    for fence in FENCED_BLOCK_PATTERN.finditer(text):
        pieces.append(MARKDOWN_LINK_PATTERN.sub(repoint, text[cursor : fence.start()]))
        pieces.append(fence.group(0))
        cursor = fence.end()
    pieces.append(MARKDOWN_LINK_PATTERN.sub(repoint, text[cursor:]))
    return "".join(pieces)
