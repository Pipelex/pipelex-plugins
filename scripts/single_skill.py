"""The one-skill package: the Pipelex plugin's skills laid out as one skill, for a host that takes a folder as a skill.

Mistral Vibe on the web and on the desktop takes no plugin, but it imports one folder as one skill: `SKILL.md` at
the folder's root, every other file kept beside it as an ordinary file, up to a limit. The Pipelex plugin's skills
link to each other and to `shared/`, so importing each one alone would break those links. A hosted-MCP target's
`[single_skill]` table therefore renders the same skills once more, with its own `vars` laid over the target's, and
this module lays the rendering out as one skill (docs/build-targets.md, "The one-skill package"):

- the entry skill, `entry`, becomes the root `SKILL.md`, its frontmatter written from the table's `name` and
  `description` as quoted scalars, which strict YAML reads as the strings they are, and any file of its own moves up
  beside it;
- every other skill stays a folder of its own beside it, a sub-skill, and `shared/` stays where it was; the skills
  the table's `include` names are sub-skills of this package alone, which the target's other packages never carry;
- every path the move changes is corrected, in a Markdown link and in inline code alike, since a routing table names
  its sub-skills as code (`../pipelex-design/SKILL.md` in the entry becomes `pipelex-design/SKILL.md`, and
  `../pipelex-build/SKILL.md` in a sub-skill becomes `../SKILL.md`);
- a skill of the rendering named with a slash, `/pipelex-organize`, as the static references spell it, loses the
  slash, since no such skill exists where the skills are one; a path that merely starts like one, such as
  `~/pipelex-plugins` or `/pipelex-run/notes.md`, keeps it.

It also holds the rule `make check` holds the committed folder to (`folder_errors`). It imports nothing outside the
standard library and `scripts.skill_links`, so the build and the checks both import it.
"""

from __future__ import annotations

import json
import posixpath
import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast

from scripts.skill_links import FENCED_BLOCK_PATTERN, heading_slugs, link_targets, without_fenced_blocks

# The file a skill folder opens with, at its root and in every sub-skill.
SKILL_FILE = "SKILL.md"
# The limits of the folder a person imports, as Vibe's import page holds them: a description of at most this many
# characters, the open Agent Skills format's limit; at most this many files beside the root SKILL.md; no file over
# this many bytes, which the skill editor refuses. Only Markdown ships, and nothing in a dot-folder, which Vibe drops.
DESCRIPTION_MAX_CHARS = 1024
MAX_FILES_BESIDE = 200
FILE_MAX_BYTES = 262_144
# The README a person reads before importing the folder, beside it and never part of it, rendered from this
# template with the package's variables (scripts/gen_skill_docs.py, `render_single_skill`).
README_TEMPLATE = "pipelex-vibe/README.md.j2"
README_FILE = "README.md"
# The keys of `[vars.hosted]` the package derives from the table rather than taking from its `vars`: the name the
# other skills give the entry skill is the package's `name`, and the skills are laid out as one.
DERIVED_HOSTED_KEYS = ("entry_skill", "single_skill")
TABLE_KEYS = frozenset({"source", "name", "entry", "description", "include", "vars"})
REQUIRED_KEYS = TABLE_KEYS - {"include", "vars"}
NAME_PATTERN = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
# What a description may not hold, though the frontmatter quotes it: the square brackets Vibe's slash completion reads
# as markup, and a line break, since a description is one line.
DESCRIPTION_REFUSED = ("[", "]", "\n")

# An inline code span holding a relative path to a Markdown file, with at least one folder in it, which the layout
# corrects and the check resolves: `../pipelex-design/SKILL.md`, `shared/writing-mthds.md#anchor`. A bare file name,
# such as `writing-mthds.md`, names a file in a sentence and is no path.
INLINE_PATH_PATTERN = re.compile(r"(?:\.{1,2}/)*(?:[\w.-]+/)+[\w.-]+\.md(?:#[\w-]*)?")
# An inline code span, or a Markdown link's target, whichever comes first, so that a link written inside code is
# left to the code.
CODE_OR_LINK_PATTERN = re.compile(r"(?P<ticks>`+)(?P<code>[^`\n]*?)(?P=ticks)|\]\((?P<target>[^)\s]+)\)")
# A skill named as a person types it on another host, `/pipelex-organize`, filled in with the rendering's skill names:
# not a path's segment, `~/pipelex-plugins`, and not followed by a folder's slash or a file's extension, though a
# sentence's full stop may follow it.
SLASH_SKILL_NAME_TEMPLATE = r"(?<![\w./~-])/({names})(?![\w/-]|\.\w)"
URL_PATTERN = re.compile(r"^[a-z][a-z0-9+.\-]*:")


class SingleSkillError(Exception):
    """A `[single_skill]` table, or a rendering, the one-skill package cannot be made from."""


@dataclass(frozen=True)
class SingleSkill:
    """A hosted-MCP target's `[single_skill]` table: where the package goes, the skill's name and description, its entry,
    and the skills it carries beside the target's own (`include`)."""

    source: str
    name: str
    entry: str
    description: str
    include: tuple[str, ...] = ()
    vars: dict[str, object] = field(default_factory=lambda: cast("dict[str, object]", {}))


def parse_single_skill(raw: object, target_file: str, include_skills: list[str] | None) -> SingleSkill:
    """Read a target's `[single_skill]` table, refusing one the build could not lay out or a host would refuse.

    `source` is a directory of its own, `name` a lower-case hyphenated name, `entry` one of the skills the target
    includes, `description` a single line within the format's limit with no square bracket, `include` a list of
    skills the target's own list does not name, and `vars` a table, which may not set what the package derives from the
    table itself.
    """
    if not isinstance(raw, dict):
        msg = f"{target_file}: [single_skill] must be a table"
        raise SingleSkillError(msg)
    table = cast("dict[str, object]", raw)
    unknown = sorted(set(table) - TABLE_KEYS)
    if unknown:
        msg = f"{target_file}: [single_skill] has no key {', '.join(unknown)} (its keys are {', '.join(sorted(TABLE_KEYS))})"
        raise SingleSkillError(msg)
    missing = sorted(REQUIRED_KEYS - set(table))
    if missing:
        msg = f"{target_file}: [single_skill] needs {', '.join(missing)}"
        raise SingleSkillError(msg)
    source, name, entry, description = (table["source"], table["name"], table["entry"], table["description"])
    if not isinstance(source, str) or not source.endswith("/") or source in {"./", "/"} or source.startswith(("/", "..")):
        msg = f"{target_file}: [single_skill].source must be a directory of its own inside the repository, written with a trailing slash"
        raise SingleSkillError(msg)
    if not isinstance(name, str) or not NAME_PATTERN.fullmatch(name):
        msg = f"{target_file}: [single_skill].name must be a lower-case hyphenated name, the skill's and its folder's"
        raise SingleSkillError(msg)
    if not isinstance(entry, str) or include_skills is None or entry not in include_skills:
        msg = f"{target_file}: [single_skill].entry must be one of the skills the target's [skills].include names"
        raise SingleSkillError(msg)
    if not isinstance(description, str) or not description.strip():
        msg = f"{target_file}: [single_skill].description must be a non-empty string"
        raise SingleSkillError(msg)
    if len(description) > DESCRIPTION_MAX_CHARS:
        msg = f"{target_file}: [single_skill].description is {len(description)} characters, over the {DESCRIPTION_MAX_CHARS} a description may hold"
        raise SingleSkillError(msg)
    refused = [text for text in DESCRIPTION_REFUSED if text in description]
    if refused:
        shown = ", ".join(repr(text) for text in refused)
        msg = f"{target_file}: [single_skill].description holds {shown}: it is one line, and Vibe's slash completion reads a bracket as markup"
        raise SingleSkillError(msg)
    raw_include = table.get("include", [])
    if not isinstance(raw_include, list) or not all(isinstance(skill, str) for skill in cast("list[object]", raw_include)):
        msg = f"{target_file}: [single_skill].include must be a list of skill names"
        raise SingleSkillError(msg)
    include = tuple(cast("list[str]", raw_include))
    doubled = sorted({skill for skill in include if skill in include_skills or include.count(skill) > 1})
    if doubled:
        msg = f"{target_file}: [single_skill].include names {', '.join(doubled)}, which the package already carries"
        raise SingleSkillError(msg)
    raw_vars = table.get("vars", {})
    if not isinstance(raw_vars, dict):
        msg = f"{target_file}: [single_skill].vars must be a table, laid over the target's [vars]"
        raise SingleSkillError(msg)
    template_vars = cast("dict[str, object]", raw_vars)
    hosted = template_vars.get("hosted")
    derived = sorted(set(cast("dict[str, object]", hosted)) & set(DERIVED_HOSTED_KEYS)) if isinstance(hosted, dict) else []
    if derived:
        msg = f"{target_file}: [single_skill.vars.hosted] may not set {', '.join(derived)}, which the package derives from [single_skill]"
        raise SingleSkillError(msg)
    return SingleSkill(source=source, name=name, entry=entry, description=description, include=include, vars=dict(template_vars))


def lay_out(files: Mapping[str, str], spec: SingleSkill) -> dict[str, str]:
    """The skills' rendering, by path under `skills/`, laid out as one skill, by path under the skill's folder.

    The entry skill's files move up to the folder's root, every other path stays, and each Markdown file's links
    and inline-code paths are corrected for the move; the root `SKILL.md` takes the package's frontmatter.
    """
    entry_prefix = f"{spec.entry}/"
    if f"{entry_prefix}{SKILL_FILE}" not in files:
        msg = f"[single_skill].entry {spec.entry!r} renders no {SKILL_FILE}"
        raise SingleSkillError(msg)
    skill_names = sorted({rel.split("/", 1)[0] for rel in files if rel.count("/") == 1 and rel.endswith(f"/{SKILL_FILE}")})
    moved: dict[str, str] = {}
    for rel in files:
        new = rel.removeprefix(entry_prefix) if rel.startswith(entry_prefix) else rel
        if new in moved.values():
            msg = f"{rel}: laid out at {new}, which another file of the skill already takes"
            raise SingleSkillError(msg)
        moved[rel] = new
    laid: dict[str, str] = {}
    for rel, text in files.items():
        new = moved[rel]
        if rel.endswith(".md"):
            text = relocate_paths(text, rel, new, moved)
            text = drop_skill_slashes(text, skill_names)
        if new == SKILL_FILE:
            text = with_frontmatter(text, spec.name, spec.description)
        laid[new] = text
    return laid


def with_frontmatter(text: str, name: str, description: str) -> str:
    """The skill file with its frontmatter replaced by one naming `name` and `description`.

    Each value is written as a double-quoted scalar, JSON's string syntax, which YAML reads as the same string: a bare
    scalar would turn `yes` or `on` into a boolean and refuse a value opening with a quote or `*` or holding `: `.
    """
    closing = "\n---\n"
    end = text.find(closing, 4)
    if not text.startswith("---\n") or end == -1:
        msg = f"the entry skill opens with no `---` frontmatter block, so {name!r} has none to replace"
        raise SingleSkillError(msg)
    quoted_name, quoted_description = (json.dumps(value, ensure_ascii=False) for value in (name, description))
    return f"---\nname: {quoted_name}\ndescription: {quoted_description}{closing}{text[end + len(closing) :]}"


def _outside_fences(text: str, transform: Callable[[str], str]) -> str:
    """The text with `transform` applied to every stretch outside a fenced block, the fences kept as they are."""
    pieces: list[str] = []
    position = 0
    for match in FENCED_BLOCK_PATTERN.finditer(text):
        pieces.append(transform(text[position : match.start()]))
        pieces.append(match.group(0))
        position = match.end()
    pieces.append(transform(text[position:]))
    return "".join(pieces)


def relocate_paths(text: str, old_rel: str, new_rel: str, moved: Mapping[str, str]) -> str:
    """The file's links and inline-code paths, written at `old_rel`, rewritten for the file at `new_rel`.

    A path resolving to a file of the rendering is pointed at that file's new place from the file's new place; one
    resolving to nothing the rendering holds is left as it is, for the check to report.
    """

    def moved_target(target: str) -> str:
        if URL_PATTERN.match(target) or target.startswith("/"):
            return target
        path, hash_sign, anchor = target.partition("#")
        if not path:
            return target
        old_target = posixpath.normpath(posixpath.join(posixpath.dirname(old_rel), path))
        new_target = moved.get(old_target)
        if new_target is None or (new_target == old_target and new_rel == old_rel):
            return target
        return posixpath.relpath(new_target, posixpath.dirname(new_rel) or ".") + hash_sign + anchor

    def rewrite(match: re.Match[str]) -> str:
        target = match.group("target")
        if target is not None:
            return f"]({moved_target(target)})"
        code = match.group("code")
        if INLINE_PATH_PATTERN.fullmatch(code):
            return f"{match.group('ticks')}{moved_target(code)}{match.group('ticks')}"
        return match.group(0)

    return _outside_fences(text, lambda stretch: CODE_OR_LINK_PATTERN.sub(rewrite, stretch))


def drop_skill_slashes(text: str, skill_names: Iterable[str]) -> str:
    """The text with every skill of `skill_names` named with a slash, `/pipelex-organize`, named without it, outside fenced blocks."""
    names = sorted(skill_names, key=len, reverse=True)
    if not names:
        return text
    pattern = re.compile(SLASH_SKILL_NAME_TEMPLATE.format(names="|".join(re.escape(name) for name in names)))
    return _outside_fences(text, lambda stretch: pattern.sub(r"\1", stretch))


def inline_paths(text: str) -> list[str]:
    """Every inline-code path to a Markdown file in the text, outside fenced blocks (see `INLINE_PATH_PATTERN`)."""
    return [
        match.group("code")
        for match in CODE_OR_LINK_PATTERN.finditer(without_fenced_blocks(text))
        if match.group("code") is not None and INLINE_PATH_PATTERN.fullmatch(match.group("code"))
    ]


def folder_errors(folder: Path, files: list[Path], label_root: Path) -> list[str]:
    """What keeps the folder from importing as one skill whose every path resolves, each finding labelled from `label_root`.

    `files` are the folder's files that ship, the caller having left out what git ignores. The folder holds
    `SKILL.md` at its root and Markdown alone, nothing in a dot-folder, no file over Vibe's size limit and no more
    files beside the root than it keeps. Every link, anchor and inline-code path to a Markdown file resolves to one
    of `files`, the root's own included, never merely to a file on disk, which may be one the package does not ship;
    and every file but the root is named by another.
    """

    def label(path: Path) -> str:
        return path.relative_to(label_root).as_posix()

    errors: list[str] = []
    root_skill = folder / SKILL_FILE
    if root_skill not in files:
        errors.append(f"{label(folder)}: no {SKILL_FILE} at the folder's root, so the folder imports as no skill")
    beside = [path for path in files if path != root_skill]
    if len(beside) > MAX_FILES_BESIDE:
        errors.append(f"{label(folder)}: {len(beside)} files beside {SKILL_FILE}, over the {MAX_FILES_BESIDE} an imported skill keeps")
    root = folder.resolve()
    shipped = {path.resolve() for path in files}
    named: set[Path] = set()
    for path in files:
        rel = path.relative_to(folder)
        if any(part.startswith(".") for part in rel.parts):
            errors.append(f"{label(path)}: in a dot-folder or a dot file, which an import drops")
            continue
        if path.suffix != ".md":
            errors.append(f"{label(path)}: not a Markdown file; the skill ships Markdown alone")
            continue
        size = path.stat().st_size
        if size > FILE_MAX_BYTES:
            errors.append(f"{label(path)}: {size} bytes, over the {FILE_MAX_BYTES} a skill's file may hold")
        text = path.read_text(encoding="utf-8")
        for kind, targets in (("link to", link_targets(text)), ("inline-code path", inline_paths(text))):
            for target in targets:
                path_part, _, anchor = target.partition("#")
                resolved = (path.parent / path_part).resolve() if path_part else path.resolve()
                if path_part:
                    if not resolved.is_relative_to(root):
                        errors.append(f"{label(path)}: {kind} `{target}` leaves the skill's folder, which an import does not carry")
                        continue
                    if resolved not in shipped:
                        errors.append(f"{label(path)}: {kind} `{target}` names no file of the skill")
                        continue
                    if resolved != path.resolve():
                        named.add(resolved)
                if anchor and resolved.suffix == ".md" and anchor not in heading_slugs(resolved.read_text(encoding="utf-8")):
                    errors.append(f"{label(path)}: {kind} `{target}`: no heading of {resolved.name} has the anchor `#{anchor}`")
    errors.extend(
        f"{label(path)}: shipped but named by no other file of the skill"
        for path in beside
        if path.suffix == ".md" and not any(part.startswith(".") for part in path.relative_to(folder).parts) and path.resolve() not in named
    )
    return errors
