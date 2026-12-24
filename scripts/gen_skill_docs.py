#!/usr/bin/env python3
"""Generate skill docs, shared files, and hooks from Jinja2 templates.

Renders all .j2 templates under templates/ and writes the corresponding
output files (skills/, hooks/, mcp/). Templates (.j2) are the source of truth;
output files are build artifacts checked into git. The build owns each
target's output directory, so it also removes from it whatever no template or
source produces any more, and `--check` compares the directory's whole file
set, not only the files it renders.

Supports multiple build targets (claude, codex, mistral) defined in
targets/*.toml. Each target can override template variables, filter skills,
and write output to a different directory.

This is the CLI-free plugin generation: there is no install/upgrade/env-check
machinery, so the renderer carries none of the `env_check` / `can_run_methods`
/ `session_start_hook` switches or the `bin/` self-install assets that the
`mthds-plugins` predecessor had.

Usage:
    python scripts/gen_skill_docs.py                    # build claude target
    python scripts/gen_skill_docs.py --target claude    # build claude target
    python scripts/gen_skill_docs.py --target codex     # build codex target
    python scripts/gen_skill_docs.py --target all       # build all targets
    python scripts/gen_skill_docs.py --target claude --check  # verify freshness
"""

from __future__ import annotations

import copy
import dataclasses
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tomllib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import TypeAlias, cast

from jinja2 import Environment, FileSystemLoader, StrictUndefined, TemplateNotFound, TemplateSyntaxError, UndefinedError

from scripts.reference_split import ReferenceSplit, SplitError, parse_split, rewrite_reference_links, split_reference
from scripts.single_skill import README_FILE, README_TEMPLATE, SingleSkill, SingleSkillError, lay_out, parse_single_skill
from scripts.skill_links import linked_paths


class Platform(StrEnum):
    """The harness a target renders for.

    `agent-skills` is a harness that loads Agent Skills directories and nothing else a plugin
    carries: no manifest, no hooks, no MCP declaration. It is for outside targets only
    (`scripts/outside_render.py`), and an in-repo target on it is refused. What a platform emits
    is asked of its properties, each an exhaustive `match`, so a new value is a type error where
    it matters rather than a silent fallback to Claude's files.
    """

    CLAUDE = "claude"
    CODEX = "codex"
    MISTRAL_VIBE = "mistral-vibe"
    AGENT_SKILLS = "agent-skills"
    HOSTED_MCP = "hosted-mcp"

    @property
    def has_plugin_manifest(self) -> bool:
        """Whether the build writes a plugin manifest for this platform."""
        return self.manifest_path is not None

    @property
    def manifest_base_dirname(self) -> str | None:
        """The repository directory holding the platform's `plugin-base.json`, or None when it has no manifest."""
        match self:
            case Platform.CLAUDE:
                return ".claude-plugin"
            case Platform.CODEX:
                return ".codex-plugin"
            case Platform.MISTRAL_VIBE:
                return ".vibe-plugin"
            case Platform.AGENT_SKILLS:
                return None
            case Platform.HOSTED_MCP:
                return ".claude-plugin"

    @property
    def manifest_path(self) -> str | None:
        """Where the platform's `plugin.json` sits in a target's output, or None when it has no manifest.

        Claude Code and Codex read theirs from a directory of their own; Mistral Vibe reads an Agent
        Plugins 1.0 manifest at the plugin's root (docs/build-targets.md, "The Vibe plugin").
        """
        match self:
            case Platform.CLAUDE:
                return ".claude-plugin/plugin.json"
            case Platform.CODEX:
                return ".codex-plugin/plugin.json"
            case Platform.MISTRAL_VIBE:
                return "plugin.json"
            case Platform.AGENT_SKILLS:
                return None
            case Platform.HOSTED_MCP:
                return ".claude-plugin/plugin.json"

    @property
    def is_outside_only(self) -> bool:
        """Whether only an outside target may render for this platform."""
        match self:
            case Platform.CLAUDE | Platform.CODEX | Platform.MISTRAL_VIBE | Platform.HOSTED_MCP:
                return False
            case Platform.AGENT_SKILLS:
                return True

    @property
    def renders_agent_package(self) -> bool:
        """Whether a target on this platform also renders an Agent Plugins 1.0 package from the same skills.

        The Pipelex target renders the `pipelex` plugin, the Pipelex plugin, twice from one rendering of its skills: a Claude
        plugin, for claude.ai and Claude Code, at its `source`, and an Agent Plugins 1.0 package, for
        ChatGPT and Mistral Vibe Code, at its `agent_source` (docs/build-targets.md, "The Pipelex plugin").
        """
        match self:
            case Platform.CLAUDE | Platform.CODEX | Platform.MISTRAL_VIBE | Platform.AGENT_SKILLS:
                return False
            case Platform.HOSTED_MCP:
                return True

    @property
    def is_listed_in_claude_marketplace(self) -> bool:
        """Whether a target on this platform is listed in the public Claude marketplace, `.claude-plugin/marketplace.json`.

        The Pipelex Code plugin's Claude target is, and so is the Pipelex plugin, by its Claude package at
        its `source` (docs/decisions.md, "The Pipelex plugin enters the public marketplace with the production
        promotion"). Codex has a marketplace of its own, and Mistral Vibe and an outside target none.
        """
        match self:
            case Platform.CLAUDE | Platform.HOSTED_MCP:
                return True
            case Platform.CODEX | Platform.MISTRAL_VIBE | Platform.AGENT_SKILLS:
                return False

    @property
    def mcp_server_name(self) -> str:
        """The key of the MCP server a plugin on this platform declares: the Pipelex MCP's, or the local server's."""
        match self:
            case Platform.CLAUDE | Platform.CODEX | Platform.MISTRAL_VIBE | Platform.AGENT_SKILLS:
                return LOCAL_MCP_SERVER_NAME
            case Platform.HOSTED_MCP:
                return PIPELEX_MCP_SERVER_NAME

    @property
    def ships_linked_only(self) -> bool:
        """Whether a target on this platform ships only the references and shared files its skills link to.

        An in-repo plugin copies every static reference and renders every shared file, and the link check
        fails one nothing names. The Pipelex target carries a subset of the skills in their workspace forms,
        which leave the disk-only references unlinked (the workshop's connection, a `methods/` directory, a
        catalog id's pull, the inputs' upload), so it reads its skills' static references in as rendered
        files and ships what its skills link to, followed through the linked files' own links, as an
        outside render does. Its static references are rendered files there, so a link into the split
        reference is repointed in them too.
        """
        match self:
            case Platform.CLAUDE | Platform.CODEX | Platform.MISTRAL_VIBE | Platform.AGENT_SKILLS:
                return False
            case Platform.HOSTED_MCP:
                return True


# A template variable is a scalar (coerced to str), a bool switch, a list, or a
# nested TOML table (e.g. [vars.mcp_server] carrying the launcher command).
TemplateVarValue: TypeAlias = "str | bool | list[str] | dict[str, object]"


TARGETS_DIR_NAME = "targets"
DEFAULTS_FILE = "defaults.toml"
TEMPLATES_DIR_NAME = "templates"
# A repository's own directory, or a worktree's file naming it: never an output, wherever it sits.
GIT_DIR_NAME = ".git"

# The repository's own directories, relative to its root: the build's sources, the files it writes
# outside any target (`.agents/`), and everything else that is nobody's output. The build prunes
# each target's output directory down to what it produces, so a target whose `source` held one of
# these, or sat inside one, would have its files deleted as output nothing produces:
# `check_output_dir` refuses such a target instead.
REPOSITORY_OWN_PATHS = (
    ".agent-plugin",
    ".agents",
    ".claude",
    ".claude-plugin",
    ".codex-plugin",
    ".vibe-plugin",
    GIT_DIR_NAME,
    ".github",
    ".venv",
    "docs",
    "packaging",
    "scripts",
    "skills",
    TARGETS_DIR_NAME,
    TEMPLATES_DIR_NAME,
    "tests",
    "wip",
)

# Codex discovers plugin marketplaces at `.agents/plugins/marketplace.json`
# (preferred) or `.claude-plugin/marketplace.json` (fallback). We ship a
# Codex-discoverable copy of `packaging/codex-marketplace.json` at the repo
# root so `codex plugin marketplace add Pipelex/pipelex-plugins` works without
# an install script. The canonical file remains the single source of truth;
# this is a verbatim copy.
CODEX_DISCOVERY_MARKETPLACE_SRC = Path("packaging/codex-marketplace.json")
CODEX_DISCOVERY_MARKETPLACE_DST = Path(".agents/plugins/marketplace.json")

# The per-skill static asset directories under the repo-root `skills/<skill>/`, copied
# verbatim into every target beside the rendered SKILL.md: `references/` holds what a
# branch reads on demand, `scripts/` the programs a skill runs by path.
STATIC_ASSET_DIRS = ("references", "scripts")

# A reference that differs by target is a template instead, `templates/skills/<skill>/references/<name>.j2`,
# rendered to `skills/<skill>/references/<name>` beside the copied ones, so that it can name its tools
# through `[vars.tools]` and take a form by `files` (docs/build-targets.md, "Rendered references"). The
# same path may not also hold a static file under `skills/`: one source per shipped file.
RENDERED_REFERENCES_DIR = "references"

# Where a method's files live, the `files` variable: a bundle directory on disk, or the files of one
# method held by the platform and reached only through the host's tools (docs/build-targets.md,
# "Where a method's files live"). A template branches on `files == "workspace"`, so a value outside
# this tuple would silently render the disk form; the renderer refuses it instead.
FILES_FORMS = ("disk", "workspace")
# Skills a target builds only when its `[skills] include` names them; a target with no include list,
# the coding plugins and an outside target alike, builds every other skill. The Pipelex target's entry
# skill speaks of the Pipelex MCP's drafts alone, so no other target carries it, and hosting a method on Mistral
# is the one-skill package's alone, which names it in `[single_skill].include`.
INCLUDE_ONLY_SKILLS = ("pipelex-build", "pipelex-mistral-deploy")
# How a host without a disk names the method a tool works on, `workspace.selector`: the build
# assistant's tools work on the one method open in its workspace, which an `mthds_*` tool reaches as
# `method_dir: "."`; the Pipelex plugin's tools reach any method of the organization, each call naming it by
# its catalog id as `method_id`. A template branches on it inside its workspace form, so a value
# outside this tuple would silently render the build assistant's wording; the renderer refuses it.
WORKSPACE_SELECTORS = ("method_dir", "method_id")
# Variable tables a target may only re-value: a key the defaults do not define is a misspelling,
# which would otherwise merge in unread and leave every default in place.
CLOSED_VAR_TABLES = ("tools", "workspace", "hosted")

# Shared reference files, rendered standalone per target: the MTHDS language
# reference (`writing-mthds.md`, the one every skill that reads or writes a bundle
# points at) and the native content types that ground the skills, and the files a
# skill reads when one of its stops fires or one of its branches is taken, such as
# `credentials.md`, `catalog-id.md`, `fit.md`, `framing.md`, `team-files.md` and `file-roles.md`.
# Paths are relative to the templates/ directory.
#
# The include-only partials under `skills/shared/` — `frontmatter.md.j2` and the
# shared blocks — are deliberately NOT listed here: they are {% include %}-d by
# skill templates, so they must exist as files but should not be rendered
# standalone (that would only ship a fragment).
SHARED_TEMPLATES = [
    "skills/shared/writing-mthds.md.j2",
    "skills/shared/native-content-types.md.j2",
    "skills/shared/credentials.md.j2",
    "skills/shared/catalog-id.md.j2",
    "skills/shared/fit.md.j2",
    "skills/shared/framing.md.j2",
    "skills/shared/team-files.md.j2",
    "skills/shared/file-roles.md.j2",
    "skills/shared/methods-dir.md.j2",
    "skills/shared/branded-documents.md.j2",
]

# Hook templates rendered for the Claude target: the PostToolUse wiring plus the
# bundled `.mthds`-on-edit validation wrapper, and the workshop launcher. Both
# scripts are Node modules that Claude Code spawns as `node <script>` with no
# shell, so they run alike on macOS, Linux and Windows (docs/decisions.md, "The
# MCP launcher and the Claude Code hook run on Node"). The predecessor's
# session-start doctor hook is left behind (CLI-lifecycle territory).
HOOK_TEMPLATES = [
    "hooks/hooks.json.j2",
    "hooks/check-mthds.mjs.j2",
    "hooks/launch-pipelex-code-mcp.mjs.j2",
]

# Hook templates by platform:
# - Claude: hooks/hooks.json, whose exec-form entries spawn the check-mthds.mjs
#   wrapper with `node`, and the launch-pipelex-code-mcp.mjs launcher the manifest's
#   MCP entry spawns the same way.
# - Codex: hooks/codex-hooks.json (the plugin-bundled PostToolUse config,
#   referenced from the Codex manifest's `hooks` field; ${PLUGIN_ROOT} is
#   substituted by Codex's hook engine) + the check-mthds-codex.sh wrapper.
# - Mistral Vibe: ai.mistral.vibe/hooks.toml, the plugin's own hooks file,
#   which Vibe 3.0.4 and later run from the session's copy of the plugin when
#   the manifest declares the ai.mistral.vibe extension (its template mirrors
#   that output path, as every template does), + the check-mthds-vibe.sh
#   wrapper it runs through `bash "${PLUGIN_ROOT}"/...`.
# Each wrapper is a thin fail-open guard around the shared check.mjs bundle,
# invoked with the matching --platform flag.
# - Agent Skills: nothing, since the platform has no hooks.
# Every platform has an entry, looked up by index, so an unmapped one fails
# rather than rendering Claude's hooks.
HOOK_TEMPLATES_BY_PLATFORM: dict[Platform, list[str]] = {
    Platform.CLAUDE: HOOK_TEMPLATES,
    Platform.CODEX: ["hooks/codex-hooks.json.j2", "hooks/check-mthds-codex.sh.j2"],
    Platform.MISTRAL_VIBE: ["ai.mistral.vibe/hooks.toml.j2", "hooks/check-mthds-vibe.sh.j2"],
    Platform.AGENT_SKILLS: [],
    Platform.HOSTED_MCP: [],
}

# MCP templates by platform: the workshop launcher's declaration where the
# plugin cannot carry it. Mistral Vibe starts a plugin's MCP server in the
# plugin's own directory, outside the project the workshop must work in, so
# its target renders mcp/vibe-mcp.toml instead, the one [[mcp_servers]] entry
# the user appends to their Vibe configuration (docs/decisions.md, "The
# Mistral Vibe build is a native plugin, with two entries the user appends").
# The Claude and Codex manifests declare the server themselves
# (make_plugin_json), and an Agent Skills harness is given its tools by
# whoever runs it.
MCP_TEMPLATES_BY_PLATFORM: dict[Platform, list[str]] = {
    Platform.CLAUDE: [],
    Platform.CODEX: [],
    Platform.MISTRAL_VIBE: ["mcp/vibe-mcp.toml.j2"],
    Platform.AGENT_SKILLS: [],
    Platform.HOSTED_MCP: [],
}

# Static hook assets by platform: prebuilt files copied VERBATIM (no Jinja
# rendering) from templates/hooks/assets/ to the target's hooks/ directory.
# Today that is the vendored `check.mjs` bundle — the .mthds validation hook
# built in pipelex-sdk's js/ (`npm run build:hook`, see docs/hooks.md for the
# re-vendor procedure) — and THIRD-PARTY-NOTICES.md, the MIT notice the bundle
# owes wherever it is copied, since the rest of the plugin is ELv2. The bundle
# carries a provenance header and inlines a WASM engine, so it must never pass
# through the template engine. One bundle serves every hook platform behind
# its --platform flag.
HOOK_BUNDLE_ASSETS = ["hooks/assets/check.mjs", "hooks/assets/THIRD-PARTY-NOTICES.md"]
STATIC_HOOK_ASSETS_BY_PLATFORM: dict[Platform, list[str]] = {
    Platform.CLAUDE: HOOK_BUNDLE_ASSETS,
    Platform.CODEX: HOOK_BUNDLE_ASSETS,
    Platform.MISTRAL_VIBE: HOOK_BUNDLE_ASSETS,
    Platform.AGENT_SKILLS: [],
    Platform.HOSTED_MCP: [],
}

# Package templates by platform: files a package carries at its root, beside its manifest, each
# rendered with the target's variables to the output path it maps to. The Pipelex target's two packages
# carry the plugin's README, which says how to install it and what to allow, rendered with the Pipelex MCP's
# address the target names (docs/build-targets.md, "The Pipelex plugin").
PACKAGE_TEMPLATES_BY_PLATFORM: dict[Platform, dict[str, str]] = {
    Platform.CLAUDE: {},
    Platform.CODEX: {},
    Platform.MISTRAL_VIBE: {},
    Platform.AGENT_SKILLS: {},
    Platform.HOSTED_MCP: {"pipelex-plugin/README.md.j2": "README.md"},
}

# Files that should be made executable after rendering (hook scripts). A chmod
# only touches files that were produced. The Claude target's Node scripts are not
# among them: they are run as `node <script>`, never by their own path.
EXECUTABLE_OUTPUTS = {"check-mthds-codex.sh", "check-mthds-vibe.sh"}

# The MCP server keys the plugins declare. The Pipelex Code plugin's local
# server is `pipelex-code`, in the Claude and Codex manifests and in the Vibe
# entry the user appends; the Pipelex plugin's hosted server, the Pipelex MCP,
# is `pipelex`, in both its packages' MCP files. Codex and Vibe key a server
# globally (`mcp_servers.<key>`, `vibe mcp add <key>`), so a coder holding both
# plugins there gets two servers under two keys, and `pipelex` as a key always
# means the Pipelex MCP (docs/decisions.md, "Two plugins, two server keys").
LOCAL_MCP_SERVER_NAME = "pipelex-code"
PIPELEX_MCP_SERVER_NAME = "pipelex"

# How Claude Code names a plugin server's tools: `mcp__plugin_<plugin>_<server>__<tool>`,
# the plugin and the server key each with every character outside `[A-Za-z0-9_-]`
# replaced by `_`, so a hyphen survives. The Pipelex Code plugin's tools are
# `mcp__plugin_pipelex-code_pipelex-code__mthds_validate` and so on, read from a
# real Claude Code session's tool list (docs/decisions.md, "Two plugins, two server
# keys"). A skill's `allowed-tools` writes `{{ claude_tool_prefix }}{{ tools.x }}`,
# and the tests read the prefix from `claude_tool_prefix()`, never as a literal.
CLAUDE_MCP_NAME_UNSAFE = re.compile(r"[^A-Za-z0-9_-]")


def claude_tool_prefix(plugin_name: str, server_name: str) -> str:
    """The prefix Claude Code gives the tools of `plugin_name`'s MCP server `server_name`."""
    server = CLAUDE_MCP_NAME_UNSAFE.sub("_", f"plugin:{plugin_name}:{server_name}")
    return f"mcp__{server}__"


# What the Claude manifest's MCP entry spawns when the target declares plugin
# user configuration: `node` running the launcher that promotes the user's
# options to their PIPELEX_* names (make_plugin_json, and scripts/check.py's
# credential check). `node` is a real executable on every OS, where a script
# named as the command is not one on Windows.
CLAUDE_MCP_LAUNCHER_COMMAND = "node"
CLAUDE_MCP_LAUNCHER_ARGS = ["${CLAUDE_PLUGIN_ROOT}/hooks/launch-pipelex-code-mcp.mjs"]

# The Pipelex target's packages (pipelex_package_files): the Claude plugin's MCP file and the Agent Plugins
# 1.0 package's, the identity the Agent Plugins manifest inherits, and the schema its MCP file names.
PIPELEX_CLAUDE_MCP_PATH = ".mcp.json"
PIPELEX_AGENT_MCP_PATH = "mcp.json"
AGENT_PLUGIN_BASE_PATH = Path(".agent-plugin/plugin-base.json")
AGENT_PLUGINS_MCP_SCHEMA = "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json"
AGENT_PACKAGE_PREFIX = "agent:"
# A variant's name, which a zip's file name carries (scripts/package_zips.py).
VARIANT_NAME_PATTERN = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


@dataclass
class TargetConfig:
    """Parsed build target configuration."""

    name: str
    plugin_name: str
    plugin_version: str
    plugin_description: str
    source: str
    template_vars: dict[str, TemplateVarValue]
    include_skills: list[str] | None = None
    # The Pipelex target's second package, the Agent Plugins 1.0 one, rendered from the same skills
    # (`[plugin].agent_source`); None on every other platform.
    agent_source: str | None = None
    # The reference the target splits by topic (`[split]`), or None to ship it whole.
    split: ReferenceSplit | None = None
    # Named renderings the build never writes, each laying its own `vars` over the target's
    # (`[variants.<name>.vars]`): the Pipelex target's dev server, rendered into dist/ by
    # scripts/package_zips.py and never committed.
    variants: dict[str, dict[str, object]] = field(default_factory=lambda: cast("dict[str, dict[str, object]]", {}))
    # The Pipelex target's one-skill package (`[single_skill]`), the same skills laid out as one skill for a host
    # that imports a folder as a skill; None to render none (docs/build-targets.md, "The one-skill package").
    single_skill: SingleSkill | None = None

    @property
    def is_root(self) -> bool:
        """Whether this target writes output to the repo root."""
        return self.source == "./"

    @property
    def platform(self) -> Platform:
        """Target platform: claude, codex, mistral-vibe, or agent-skills for an outside target."""
        return Platform(str(self.template_vars.get("platform", Platform.CLAUDE)))

    @property
    def has_plugin_manifest(self) -> bool:
        """Whether this platform emits a Claude/Codex plugin manifest."""
        return self.platform.has_plugin_manifest

    @property
    def package_sources(self) -> list[str]:
        """The output directories its rendered skills are written into whole: its `source`, and the Pipelex target's `agent_source`."""
        return [self.source] if self.agent_source is None else [self.source, self.agent_source]

    @property
    def sources(self) -> list[str]:
        """Every output directory the target owns: its packages, and the Pipelex target's one-skill package beside them."""
        return self.package_sources if self.single_skill is None else [*self.package_sources, self.single_skill.source]


@dataclass
class BuildResult:
    """Result of rendering templates for a target.

    `files` holds what the build writes, rendered or copied from a static hook asset, with its
    content; `copied` names the per-skill `references/` and `scripts/` files `setup_static_assets`
    copies whole; `pruned` names what a build (never a dry run) removed from the output directory
    because nothing produces it any more.
    """

    files: dict[Path, str] = field(default_factory=lambda: {})
    plugin_json: dict[str, object] | None = None
    copied: set[Path] = field(default_factory=lambda: set[Path]())
    pruned: list[Path] = field(default_factory=lambda: list[Path]())

    @property
    def produced(self) -> set[Path]:
        """Every file the build puts in the target's output directory."""
        return set(self.files) | self.copied


def _coerce_var(value: object) -> TemplateVarValue:
    """Coerce a TOML value to a template variable: bools, lists, and nested
    tables pass through; scalars become strings."""
    if isinstance(value, bool):
        return value
    if isinstance(value, list):
        return [str(item) for item in cast("list[object]", value)]
    if isinstance(value, dict):
        return {str(key): item for key, item in cast("dict[object, object]", value).items()}
    return str(value)


def load_defaults(targets_dir: Path) -> dict[str, TemplateVarValue]:
    """Load default template variables from defaults.toml."""
    defaults_path = targets_dir / DEFAULTS_FILE
    if not defaults_path.is_file():
        msg = f"Defaults file not found: {defaults_path}"
        raise SystemExit(msg)
    raw = tomllib.loads(defaults_path.read_text(encoding="utf-8"))
    defaults: dict[str, TemplateVarValue] = {}
    if "vars" in raw:
        for key, value in raw["vars"].items():
            defaults[key] = _coerce_var(value)
    return defaults


def merge_template_vars(defaults: Mapping[str, TemplateVarValue], overrides: Mapping[str, object]) -> dict[str, TemplateVarValue]:
    """Lay a target's `[vars]` over the defaults: a table merges key by key, recursively; any other value replaces.

    So a target that sets only `[vars.mcp_server] command` and `args`, the dev override, keeps the
    defaults' `env_vars` and `user_config`, and with them the credential wiring the manifests and the
    hook wrappers are rendered from. Replacing the table whole dropped them with every check green.
    A target can give a key the defaults define another value, but cannot remove it. The defaults are
    copied, never shared: no target's variables alias another's.
    """
    merged: dict[str, TemplateVarValue] = copy.deepcopy(dict(defaults))
    for key, value in overrides.items():
        override = _coerce_var(value)
        base = merged.get(key)
        if key in CLOSED_VAR_TABLES and isinstance(base, dict) and isinstance(override, dict):
            unknown = sorted(override.keys() - base.keys())
            if unknown:
                known = ", ".join(sorted(base))
                msg = f"[vars.{key}] {', '.join(unknown)}: no such role in targets/defaults.toml (the roles are {known})"
                raise SystemExit(msg)
        if isinstance(base, dict) and isinstance(override, dict):
            merged[key] = _merge_tables(base, override)
        else:
            merged[key] = override
    return merged


def _merge_tables(base: dict[str, object], override: dict[str, object]) -> dict[str, object]:
    """One level of `merge_template_vars`: `override`'s keys laid over `base`'s, tables merged in turn."""
    merged = dict(base)
    for key, value in override.items():
        existing = merged.get(key)
        if isinstance(existing, dict) and isinstance(value, dict):
            merged[key] = _merge_tables(cast("dict[str, object]", existing), cast("dict[str, object]", value))
        else:
            merged[key] = copy.deepcopy(value)
    return merged


def load_target_config(targets_dir: Path, target_name: str, defaults: dict[str, TemplateVarValue] | None = None) -> TargetConfig:
    """Load a target config, merging defaults with target-specific overrides.

    Args:
        targets_dir: Path to the targets/ directory.
        target_name: Name of the target (stem of the .toml file).
        defaults: Pre-loaded defaults to avoid re-reading defaults.toml.
            If None, defaults are loaded from disk.
    """
    target_path = targets_dir / f"{target_name}.toml"
    if not target_path.is_file():
        msg = f"Target config not found: {target_path}"
        raise SystemExit(msg)

    if defaults is None:
        defaults = load_defaults(targets_dir)
    raw = tomllib.loads(target_path.read_text(encoding="utf-8"))

    plugin = raw.get("plugin", {})
    if not plugin.get("name"):
        msg = f"{target_path.name}: [plugin].name is required"
        raise SystemExit(msg)

    # Merge template vars: defaults → target overrides (tables merged key by key) → derived values
    template_vars = merge_template_vars(defaults, raw.get("vars", {}))
    template_vars["plugin_name"] = plugin["name"]
    platform = Platform(str(template_vars.get("platform", Platform.CLAUDE)))
    template_vars["claude_tool_prefix"] = claude_tool_prefix(plugin["name"], platform.mcp_server_name)
    if platform.is_outside_only:
        msg = (
            f"{target_path.name}: platform {platform.value!r} is for outside targets only, rendered by scripts/outside_render.py "
            '(docs/build-targets.md, "Outside targets"); an in-repo target renders for claude, codex, mistral-vibe or hosted-mcp'
        )
        raise SystemExit(msg)

    include_skills: list[str] | None = None
    skills_section = raw.get("skills", {})
    if "include" in skills_section:
        include_skills = list(skills_section["include"])

    agent_source = plugin.get("agent_source")
    if platform.renders_agent_package != (agent_source is not None):
        msg = (
            f"{target_path.name}: [plugin].agent_source names the Agent Plugins 1.0 package a hosted-MCP target renders beside its Claude plugin; "
            "a hosted-MCP target sets it, and no other target may"
        )
        raise SystemExit(msg)
    if agent_source is not None and (not isinstance(agent_source, str) or agent_source in {"./", plugin.get("source", "./")}):
        msg = f"{target_path.name}: [plugin].agent_source must be a directory of its own, apart from [plugin].source"
        raise SystemExit(msg)
    if platform.renders_agent_package and plugin.get("source", "./") == "./":
        # The root-output branch writes no manifest, so a hosted-MCP target there would write its README and
        # skills over the repository's own and render no package at all.
        msg = f"{target_path.name}: a hosted-MCP target's [plugin].source must be a directory of its own, never the repository root"
        raise SystemExit(msg)

    variants: dict[str, dict[str, object]] = {}
    raw_variants = cast("dict[str, object]", raw.get("variants", {}))
    for variant_name, variant in raw_variants.items():
        if not VARIANT_NAME_PATTERN.fullmatch(variant_name):
            msg = f"{target_path.name}: variant {variant_name!r} must be a lower-case hyphenated name, which the zips' names carry"
            raise SystemExit(msg)
        variant_table = cast("dict[str, object]", variant) if isinstance(variant, dict) else {}
        variant_vars = variant_table.get("vars")
        if set(variant_table) != {"vars"} or not isinstance(variant_vars, dict):
            msg = f"{target_path.name}: [variants.{variant_name}] holds a `vars` table and nothing else"
            raise SystemExit(msg)
        variants[variant_name] = dict(cast("dict[str, object]", variant_vars))

    split: ReferenceSplit | None = None
    if "split" in raw:
        try:
            split = parse_split(raw["split"], target_path.name)
        except SplitError as exc:
            raise SystemExit(str(exc)) from exc

    single_skill: SingleSkill | None = None
    if "single_skill" in raw:
        if not platform.ships_linked_only:
            msg = f"{target_path.name}: [single_skill] lays out a hosted-MCP target's skills; a target on {platform.value!r} renders none"
            raise SystemExit(msg)
        try:
            single_skill = parse_single_skill(raw["single_skill"], target_path.name, include_skills)
        except SingleSkillError as exc:
            raise SystemExit(str(exc)) from exc
        if single_skill.source in {plugin.get("source", "./"), agent_source}:
            msg = f"{target_path.name}: [single_skill].source must be a directory of its own, apart from the target's packages"
            raise SystemExit(msg)

    return TargetConfig(
        name=target_name,
        plugin_name=plugin["name"],
        plugin_version=plugin.get("version", "0.0.0"),
        plugin_description=plugin.get("description", ""),
        source=plugin.get("source", "./"),
        template_vars=template_vars,
        include_skills=include_skills,
        agent_source=agent_source,
        split=split,
        variants=variants,
        single_skill=single_skill,
    )


def with_variant(
    config: TargetConfig, variant_name: str, *, source: str, agent_source: str | None, single_skill_source: str | None = None
) -> TargetConfig:
    """The target rendered as its variant `variant_name`, into the output directories given.

    The variant's `vars` are laid over the target's by the same merge the target's own go through, so a
    variant that sets `[variants.dev.vars.console] url` keeps every other variable the target renders with,
    and its one-skill package lays its own `vars` over the variant's. A target with a one-skill package is
    given that package's directory too, so that no path of the variant's names a committed package.
    """
    if variant_name not in config.variants:
        known = ", ".join(sorted(config.variants)) or "none"
        msg = f"{config.name}: no variant {variant_name!r} (variants: {known})"
        raise SystemExit(msg)
    single_skill = config.single_skill
    if single_skill is not None:
        if single_skill_source is None:
            msg = f"{config.name}: the variant {variant_name!r} needs a directory for the one-skill package too"
            raise SystemExit(msg)
        single_skill = dataclasses.replace(single_skill, source=single_skill_source)
    template_vars = merge_template_vars(config.template_vars, config.variants[variant_name])
    return dataclasses.replace(config, source=source, agent_source=agent_source, template_vars=template_vars, single_skill=single_skill)


def list_targets(targets_dir: Path) -> list[str]:
    """List all target names (excluding defaults.toml)."""
    if not targets_dir.is_dir():
        msg = f"Targets directory not found: {targets_dir}"
        raise SystemExit(msg)
    return sorted(path.stem for path in targets_dir.glob("*.toml") if path.name != DEFAULTS_FILE)


def resolve_output_dir(base_dir: Path, source: str) -> Path:
    """Resolve the output directory for a target."""
    if source == "./":
        return base_dir
    return base_dir / source.rstrip("/")


def _render_or_die(env: Environment, template_name: str, template_vars: Mapping[str, TemplateVarValue]) -> str:
    """Render one template by name, turning Jinja errors into a clean SystemExit."""
    try:
        return env.get_template(template_name).render(**template_vars)
    except TemplateNotFound as exc:
        msg = f"{template_name}: include file not found: {exc.name}"
        raise SystemExit(msg) from exc
    except TemplateSyntaxError as exc:
        msg = f"{template_name}: syntax error at line {exc.lineno}: {exc.message}"
        raise SystemExit(msg) from exc
    except UndefinedError as exc:
        # A `{% from … import %}` of a name its template lacks raises this too, and no variable can supply that name.
        if "does not export the requested name" in str(exc.message):
            msg = f"{template_name}: missing macro: {exc.message} — define it in the template the import names"
        else:
            msg = f"{template_name}: undefined variable: {exc.message} — add it to targets/defaults.toml or the target config"
        raise SystemExit(msg) from exc


def template_environment(template_dirs: Sequence[Path]) -> Environment:
    """The Jinja environment every template renders in: the directories searched in order, strict about every name."""
    return Environment(
        loader=FileSystemLoader([str(template_dir) for template_dir in template_dirs]),
        keep_trailing_newline=True,
        undefined=StrictUndefined,
    )


def find_template(template_dirs: Sequence[Path], name: str) -> Path | None:
    """The file a template name resolves to: the first of `template_dirs` that holds it, as the loader searches them."""
    for template_dir in template_dirs:
        path = template_dir / name
        if path.is_file():
            return path
    return None


def skill_template_names(template_dirs: Sequence[Path]) -> list[str]:
    """Every skill with a `SKILL.md.j2` in any of `template_dirs`, by its directory name, sorted."""
    return sorted({path.parent.name for template_dir in template_dirs for path in template_dir.glob("skills/*/SKILL.md.j2")})


def render_templates(
    templates_dir: Path,
    base_dir: Path,
    template_vars: Mapping[str, TemplateVarValue],
    include_skills: list[str] | None = None,
    target_name: str | None = None,
    *,
    outside_templates_dir: Path | None = None,
) -> dict[Path, str]:
    """Render all .j2 templates and return {output_path: rendered_content}.

    Templates live in templates/ and output goes to the repo root (skills/, hooks/).
    The output path is derived by stripping the templates/ prefix and removing the
    .j2 suffix.

    Args:
        templates_dir: Path to the templates/ directory (Jinja2 FileSystemLoader root).
        base_dir: Repository root — output paths are relative to this.
        template_vars: Variables to inject into all templates.
        include_skills: If set, only render skill templates in these directories.
        target_name: Build target name. When set, a per-skill overlay
            `SKILL.<target_name>.md.j2` (next to a skill's `SKILL.md.j2`) is
            appended to that skill's output — so a target can add content without
            touching the shared template. Targets with no overlay are unaffected.
        outside_templates_dir: An outside target's own `templates/`, searched before
            `templates_dir` for every name: its skills are rendered beside the
            upstream ones, its overlays are found, a file of its at an upstream path
            replaces that file, and it can include any upstream partial by name.
            Which replacements it may make is `scripts/outside_render.py`'s to check
            before this is called.

    Raises:
        SystemExit: On missing include files or template syntax errors.
    """
    if not templates_dir.is_dir():
        msg = f"Templates directory not found: {templates_dir}"
        raise SystemExit(msg)
    template_dirs = [templates_dir] if outside_templates_dir is None else [outside_templates_dir, templates_dir]

    # `StrictUndefined`, because the default `Undefined` renders a misspelled key as
    # the empty string without raising: `{{ floors.pipelex_sdk_jss }}` would ship a
    # sentence with a hole where the version floor belongs, past every other gate.
    # Strict mode turns that into a build failure naming the template and the
    # attribute, at the use site — which is the only check that sees EVERY use, and
    # so the only one a second, correctly spelled occurrence cannot hide.
    #
    # It reaches every template, not only the floors, and that is the point: the
    # hazard is the mechanism, not one variable. The consequence for an author is
    # that a variable which may legitimately be absent must SAY so — `{% if x is
    # defined %}`, or `{{ x | default(...) }}` — rather than leaning on an
    # undefined name being falsy or empty. Every template rendered byte-identically
    # when this was turned on, so nothing was migrated; the rule is for what comes
    # next.
    env = template_environment(template_dirs)

    def declared(names: Sequence[str], kind: str) -> list[str]:
        """The names, each of which must resolve to a file — fail loudly if one is missing."""
        for name in names:
            if find_template(template_dirs, name) is None:
                msg = f"Declared {kind} not found: {name}"
                raise SystemExit(msg)
        return list(names)

    # Shared templates, then the platform's hook and MCP templates (indexed, never
    # defaulted: a platform with no entry is a bug, not Claude).
    platform = Platform(str(template_vars.get("platform", Platform.CLAUDE)))
    files_form = template_vars.get("files")
    if files_form is not None and files_form not in FILES_FORMS:
        allowed = ", ".join(repr(form) for form in FILES_FORMS)
        msg = f"files = {files_form!r}: where a method's files live is one of {allowed} (docs/build-targets.md, \"Where a method's files live\")"
        raise SystemExit(msg)
    workspace = template_vars.get("workspace")
    if isinstance(workspace, dict) and workspace.get("selector") not in WORKSPACE_SELECTORS:
        allowed = ", ".join(repr(selector) for selector in WORKSPACE_SELECTORS)
        msg = (
            f"workspace.selector = {workspace.get('selector')!r}: how a tool names the method is one of {allowed} "
            '(docs/build-targets.md, "Where a method\'s files live")'
        )
        raise SystemExit(msg)
    shared_names = declared(SHARED_TEMPLATES, "shared template")
    hook_names = declared(HOOK_TEMPLATES_BY_PLATFORM[platform], "hook template")
    mcp_names = declared(MCP_TEMPLATES_BY_PLATFORM[platform], "MCP template")
    package_names = declared(sorted(PACKAGE_TEMPLATES_BY_PLATFORM[platform]), "package template")

    # Skill templates (templates/skills/*/SKILL.md.j2), from every template directory
    skill_names = skill_template_names(template_dirs)
    if include_skills is not None:
        skill_names = [name for name in skill_names if name in include_skills]
    else:
        skill_names = [name for name in skill_names if name not in INCLUDE_ONLY_SKILLS]
    skill_template_set = {f"skills/{name}/SKILL.md.j2" for name in skill_names}
    reference_names = sorted(
        {
            path.relative_to(template_dir).as_posix()
            for template_dir in template_dirs
            for name in skill_names
            for path in (template_dir / "skills" / name / RENDERED_REFERENCES_DIR).glob("*.j2")
            if path.is_file()
        }
    )

    all_names = sorted(skill_template_set) + reference_names + shared_names + hook_names + mcp_names + package_names

    # No templates at all (no skills found and no shared/hook templates)
    if not all_names:
        return {}

    # Static hook assets (copied verbatim, no rendering — must all exist)
    static_asset_paths: list[Path] = []
    for name in STATIC_HOOK_ASSETS_BY_PLATFORM[platform]:
        path = find_template(template_dirs, name)
        if path is None:
            msg = f"Declared static hook asset not found: {name} — re-vendor it (see docs/hooks.md)"
            raise SystemExit(msg)
        static_asset_paths.append(path)

    blank_skippable = set(reference_names) | set(shared_names)
    results: dict[Path, str] = {}
    for template_name in all_names:
        rendered = _render_or_die(env, template_name, template_vars)

        # A rendered reference or shared file whose rendering is blank is no file of the target: one
        # only some forms carry wraps its whole body in their condition, such as the shared
        # branded-documents.md in the workspace forms, whose hosts serve the branding tool, so a
        # target outside that condition ships nothing a skill of its never links (docs/build-targets.md,
        # "Rendered references" and "Shared template files").
        if template_name in blank_skippable and not rendered.strip():
            continue

        # Per-target skill overlay: a `SKILL.<target_name>.md.j2` next to a skill
        # is appended to that skill's output ONLY when building <target_name>. The
        # shared `SKILL.md.j2` is never modified, so every other target stays
        # byte-identical — target-specific content lives in a target-only file.
        if target_name is not None and template_name in skill_template_set:
            overlay_name = f"{template_name.removesuffix('/SKILL.md.j2')}/SKILL.{target_name}.md.j2"
            if find_template(template_dirs, overlay_name) is not None:
                rendered += _render_or_die(env, overlay_name, template_vars)

        # Map template path to output path:
        # templates/skills/X/SKILL.md.j2 -> skills/X/SKILL.md
        # templates/skills/X/references/Y.md.j2 -> skills/X/references/Y.md
        # templates/hooks/X.sh.j2 -> hooks/X.sh
        # templates/ai.mistral.vibe/hooks.toml.j2 -> ai.mistral.vibe/hooks.toml
        # templates/pipelex-plugin/README.md.j2 -> README.md, at the package's root (PACKAGE_TEMPLATES_BY_PLATFORM)
        package_path = PACKAGE_TEMPLATES_BY_PLATFORM[platform].get(template_name)
        output_path = base_dir / (package_path or template_name.removesuffix(".j2"))
        results[output_path] = rendered

    # Static hook assets: templates/hooks/assets/X -> hooks/X (verbatim copy,
    # the assets/ segment is dropped — the asset ships beside the hook scripts).
    for asset_path in static_asset_paths:
        output_path = base_dir / "hooks" / asset_path.name
        results[output_path] = asset_path.read_text(encoding="utf-8")

    return results


def make_plugin_json(base_dir: Path, config: TargetConfig) -> dict[str, object]:
    """Create a plugin.json dict by overlaying target-specific fields on the base template.

    Uses platform-specific plugin-base.json for shared fields:
    - Claude: .claude-plugin/plugin-base.json
    - Codex: .codex-plugin/plugin-base.json
    - Mistral Vibe: .vibe-plugin/plugin-base.json, an Agent Plugins 1.0 manifest's
      `$schema` and identity, every key of which Vibe must accept, since it
      refuses a manifest holding any key it does not know
    """
    base_dirname = config.platform.manifest_base_dirname
    if base_dirname is None:
        msg = f"{config.name}: platform {config.platform} does not use plugin.json"
        raise SystemExit(msg)
    base_plugin_path = base_dir / base_dirname / "plugin-base.json"
    base: dict[str, object] = json.loads(base_plugin_path.read_text(encoding="utf-8"))
    base["name"] = config.plugin_name
    base["description"] = config.plugin_description
    base["version"] = config.plugin_version

    # Claude and Codex manifests declare the pipelex-code-mcp server inline
    # (mcpServers) so the harness connects it at session start. The declared
    # server is the LOCAL WORKSHOP LAUNCHER (stdio, from the [vars.mcp_server]
    # block) — the hosted console is never baked: a plugin is a shared literal
    # artifact with no channel for a hardcoded per-user key. Credential
    # delivery differs per platform:
    # - Claude: the [vars.mcp_server.user_config] tables become the manifest's
    #   `userConfig` (prompted at enable time; sensitive values go to the OS
    #   keychain) and the entry spawns `node` on the launch-pipelex-code-mcp.mjs launcher with
    #   each option injected as PIPELEX_PLUGIN_<KEY> via `${user_config.*}`
    #   substitution. The wrapper promotes non-empty values to their real
    #   PIPELEX_* names, keeping the session env as fallback — GUI launches
    #   (Claude Desktop) carry no shell env, so userConfig is the only
    #   credential channel there. Without a user_config block the entry
    #   still spawns the launcher, with no env block and nothing to promote,
    #   since Windows cannot spawn `npx`, a batch file, without a shell.
    #   The non-empty guard is load-bearing, not indirection: injecting
    #   ${user_config.*} straight into PIPELEX_* means an unfilled option
    #   substitutes to "" and SHADOWS a working shell credential. The
    #   workshop does treat "" as absent, but an absent key still sends an
    #   unauthenticated request, so the MCP tools surface a config-class
    #   "Unauthorized" and every MCP-backed skill hard-stops. Fail-open is a
    #   property of the hook, never of the tools. Removing this wrapper in
    #   0.3.1 on the opposite assumption regressed the bug 0.3.0 fixed.
    # - Codex: spawns with a minimal whitelist env, so its entry carries
    #   `env_vars` — variable NAMES forwarded from each user's own env,
    #   never values.
    # Dev override: `make claude-local-mcp` renders this target with
    # command/args pointed at another workshop into the ignored .local-mcp/
    # (scripts/local_mcp.py), through merge_template_vars, so env_vars and
    # user_config stay; `make codex-local-mcp` replaces the entry with `-c`
    # overrides, which outrank the plugin tier on Codex and so must repeat
    # env_vars. Neither edits a tracked file.
    # Vibe's manifest declares no server, and its target ships no mcp.json:
    # Vibe starts a plugin's stdio server in the plugin's own directory and
    # advertises no MCP roots, so a workshop declared there would refuse every
    # file of the project, its working directory being its trust boundary. Its
    # target renders the same launcher as the mcp/vibe-mcp.toml entry the user
    # appends to their configuration instead (see MCP_TEMPLATES_BY_PLATFORM).
    # Skipped when the target defines no mcp_server block.
    mcp_server = config.template_vars.get("mcp_server")
    if isinstance(mcp_server, dict):
        raw_command = mcp_server.get("command", "")
        command = str(raw_command)
        raw_args = mcp_server.get("args", [])
        launcher_args = [str(item) for item in cast("list[object]", raw_args)] if isinstance(raw_args, list) else []
        raw_env_vars = mcp_server.get("env_vars", [])
        env_var_names = [str(item) for item in cast("list[object]", raw_env_vars)] if isinstance(raw_env_vars, list) else []
        raw_user_config = mcp_server.get("user_config")
        match config.platform:
            case Platform.CLAUDE:
                # The server always starts through the Node launcher, never the workshop command itself:
                # `npx` is a batch file on Windows, which Claude Code cannot spawn without a shell. With no
                # user_config the launcher promotes nothing and the entry carries no env block.
                claude_entry: dict[str, object] = {
                    "type": "stdio",
                    "command": CLAUDE_MCP_LAUNCHER_COMMAND,
                    "args": list(CLAUDE_MCP_LAUNCHER_ARGS),
                }
                if isinstance(raw_user_config, dict):
                    user_config = cast("dict[str, object]", raw_user_config)
                    base["userConfig"] = user_config
                    option_env: dict[str, str] = {}
                    for option_key in user_config:
                        option_env[f"PIPELEX_PLUGIN_{option_key.upper()}"] = f"${{user_config.{option_key}}}"
                    claude_entry["env"] = option_env
                base["mcpServers"] = {LOCAL_MCP_SERVER_NAME: claude_entry}
            case Platform.CODEX:
                codex_entry: dict[str, object] = {
                    "command": command,
                    "args": launcher_args,
                }
                if env_var_names:
                    codex_entry["env_vars"] = env_var_names
                base["mcpServers"] = {LOCAL_MCP_SERVER_NAME: codex_entry}
            case Platform.MISTRAL_VIBE | Platform.AGENT_SKILLS | Platform.HOSTED_MCP:
                # The Pipelex target names the Pipelex MCP in a file of its own beside each manifest
                # (pipelex_package_files), never the workshop.
                pass
    return base


def console_settings(config: TargetConfig) -> tuple[str, str]:
    """The Pipelex target's `[vars.console]`: the Pipelex MCP's address and its authorization server, both https URLs."""
    console = config.template_vars.get("console")
    url = console.get("url") if isinstance(console, dict) else None
    server = console.get("authorization_server") if isinstance(console, dict) else None
    if not isinstance(url, str) or not url.startswith("https://") or not isinstance(server, str) or not server.startswith("https://"):
        msg = (
            f"{config.name}: a hosted-MCP target names the Pipelex MCP in [vars.console]: `url`, its address, and `authorization_server`, "
            "the AuthKit domain that signs its users in, both https URLs"
        )
        raise SystemExit(msg)
    return url, server.rstrip("/")


def pipelex_package_files(base_dir: Path, config: TargetConfig) -> dict[str, dict[str, object]]:
    """The JSON files a hosted-MCP target's two packages carry beside their skills, by path in each package.

    The Claude plugin, at `source`, has its manifest in `.claude-plugin/plugin.json` and the Pipelex MCP in
    `.mcp.json` at its root, a remote server over HTTP, which claude.ai lists under the plugin's
    Connectors for each person to connect and sign in to; a Claude plugin declares no OAuth. The Agent
    Plugins 1.0 package, at `agent_source`, has `plugin.json` at its root and the Pipelex MCP in `mcp.json`,
    over `streamable-http`, with the OAuth ChatGPT signs in through under the server's
    `extensions["com.openai"].auth`: AuthKit's authorize, token and registration endpoints, the client
    registered dynamically. Neither names a local server. Keys are the paths relative to the package
    root, prefixed `agent:` for the second package.
    """
    url, server = console_settings(config)
    claude_manifest = make_plugin_json(base_dir, config)
    agent_base_path = base_dir / AGENT_PLUGIN_BASE_PATH
    agent_manifest: dict[str, object] = json.loads(agent_base_path.read_text(encoding="utf-8"))
    agent_manifest["name"] = config.plugin_name
    agent_manifest["version"] = config.plugin_version
    agent_manifest["description"] = config.plugin_description
    claude_mcp: dict[str, object] = {"mcpServers": {PIPELEX_MCP_SERVER_NAME: {"type": "http", "url": url}}}
    agent_mcp: dict[str, object] = {
        "$schema": AGENT_PLUGINS_MCP_SCHEMA,
        "mcpServers": {
            PIPELEX_MCP_SERVER_NAME: {
                "type": "streamable-http",
                "url": url,
                "extensions": {
                    "com.openai": {
                        "auth": {
                            "type": "oauth",
                            "authorizationUrl": f"{server}/oauth2/authorize",
                            "tokenUrl": f"{server}/oauth2/token",
                            "registrationUrl": f"{server}/oauth2/register",
                            "client": {"mode": "dcr"},
                        }
                    }
                },
            }
        },
    }
    return {
        ".claude-plugin/plugin.json": claude_manifest,
        PIPELEX_CLAUDE_MCP_PATH: claude_mcp,
        f"{AGENT_PACKAGE_PREFIX}plugin.json": agent_manifest,
        f"{AGENT_PACKAGE_PREFIX}{PIPELEX_AGENT_MCP_PATH}": agent_mcp,
    }


def remove_path(path: Path) -> None:
    """Delete whatever is at `path`, without following a symlink to its target."""
    # is_symlink() must be checked before is_dir(): a symlink-to-dir is both, and
    # rmtree would chase the link and delete its target.
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def _refresh_copy(src: Path, dst: Path) -> None:
    """Replace whatever exists at dst with a fresh copy of src's contents.

    Handles the legacy symlink layout: an existing symlink at dst is unlinked
    before copytree runs. Plain files/dirs are removed too so the build is
    idempotent.
    """
    remove_path(dst)
    shutil.copytree(src, dst)


def setup_static_assets(
    base_dir: Path,
    output_dir: Path,
    templates_dir: Path,
    include_skills: list[str] | None,
) -> None:
    """Copy static skill assets (per-skill `references/` and `scripts/`) into the output directory.

    The output dir must be self-contained: marketplace installs that copy a
    single plugin subdir (Codex's local marketplace, Claude's local plugin
    install) cannot follow symlinks pointing to siblings of the plugin root, so
    the assets are copied, not symlinked. `shutil.copytree` copies with
    `copy2`, which keeps a script's executable bit — a skill runs its scripts
    by path, so a copy that lost the bit would fail on every target.
    """
    output_skills_dir = output_dir / "skills"
    output_skills_dir.mkdir(parents=True, exist_ok=True)

    skills_dir = base_dir / "skills"
    for skill_name in _built_skill_names(templates_dir, include_skills):
        skill_output = output_skills_dir / skill_name
        skill_output.mkdir(parents=True, exist_ok=True)
        for asset_dir in STATIC_ASSET_DIRS:
            asset_src = skills_dir / skill_name / asset_dir
            asset_dst = skill_output / asset_dir
            if asset_src.is_dir():
                _refresh_copy(asset_src, asset_dst)
            elif asset_dst.is_dir() or asset_dst.is_symlink():
                # A retired source directory must take its copies with it. Without this the
                # build leaves stale assets shipping in every target and `--check`
                # reports an ORPHAN no rebuild can clear.
                remove_path(asset_dst)


def _built_skill_names(templates_dir: Path, include_skills: list[str] | None) -> list[str]:
    """The skills a target builds: its `[skills] include` list, or every skill with a template."""
    if include_skills is not None:
        return include_skills
    return sorted(path.parent.name for path in templates_dir.glob("skills/*/SKILL.md.j2") if path.parent.name not in INCLUDE_ONLY_SKILLS)


def static_asset_outputs(
    base_dir: Path,
    output_dir: Path,
    templates_dir: Path,
    include_skills: list[str] | None,
) -> set[Path]:
    """Every file `setup_static_assets` copies into a target, at its place in the output directory."""
    outputs: set[Path] = set()
    for skill_name in _built_skill_names(templates_dir, include_skills):
        for asset_dir in STATIC_ASSET_DIRS:
            asset_src = base_dir / "skills" / skill_name / asset_dir
            if not asset_src.is_dir():
                continue
            asset_dst = output_dir / "skills" / skill_name / asset_dir
            outputs.update(asset_dst / path.relative_to(asset_src) for path in asset_src.rglob("*") if path.is_file())
    return outputs


def check_output_dir(base_dir: Path, config: TargetConfig) -> None:
    """Refuse a target whose output directory the build could not prune without deleting what it does not own.

    The build removes every file of a target's output directory that it does not produce, so that
    directory must hold nothing else: it must sit inside the repository, and neither hold nor sit
    inside one of the repository's own directories (`REPOSITORY_OWN_PATHS`) or another target's
    output directory. A target written to the repository root is the one exception, and the build
    prunes nothing there; its output is instead every top-level directory its templates render
    into, one per directory directly under `templates/` (`skills/`, `hooks/`, `mcp/`), so another
    target may neither hold nor sit inside one of those, or its pruning would delete the root
    target's files.
    """
    if config.is_root:
        return
    root = base_dir.resolve()
    own_dirs = {source: resolve_output_dir(base_dir, source).resolve() for source in config.sources}
    for source, output_dir in own_dirs.items():
        if not output_dir.is_relative_to(root) or output_dir == root:
            msg = f"{config.name}: [plugin].source {source!r} is not a directory inside the repository, so the build cannot own it"
            raise SystemExit(msg)
    own = list(own_dirs.items())
    for index, (source, output_dir) in enumerate(own):
        for other_source, other_dir in own[index + 1 :]:
            if output_dir.is_relative_to(other_dir) or other_dir.is_relative_to(output_dir):
                msg = f"{config.name}: the output directories {source!r} and {other_source!r} overlap; each package needs a directory of its own"
                raise SystemExit(msg)
    others: dict[str, Path] = {f"the repository's {name}/": root / name for name in REPOSITORY_OWN_PATHS}
    templates_dir = base_dir / TEMPLATES_DIR_NAME
    root_output_names = sorted(path.name for path in templates_dir.iterdir() if path.is_dir()) if templates_dir.is_dir() else []
    targets_dir = base_dir / TARGETS_DIR_NAME
    if targets_dir.is_dir():
        for other_name in list_targets(targets_dir):
            if other_name == config.name:
                continue
            other_raw = tomllib.loads((targets_dir / f"{other_name}.toml").read_text(encoding="utf-8"))
            other_plugin = other_raw.get("plugin", {})
            other_source = other_plugin.get("source", "./")
            other_agent_source = other_plugin.get("agent_source")
            if isinstance(other_agent_source, str) and other_agent_source != "./":
                others[f"the Agent Plugins package of target {other_name!r}"] = resolve_output_dir(root, other_agent_source).resolve()
            other_single_skill: object = other_raw.get("single_skill")
            other_single_source = cast("dict[str, object]", other_single_skill).get("source") if isinstance(other_single_skill, dict) else None
            if isinstance(other_single_source, str) and other_single_source != "./":
                others[f"the one-skill package of target {other_name!r}"] = resolve_output_dir(root, other_single_source).resolve()
            if other_source != "./":
                others[f"the output of target {other_name!r}"] = resolve_output_dir(root, str(other_source)).resolve()
                continue
            # A root target writes each of these at the repository root and prunes none of them.
            for name in root_output_names:
                others[f"the output of target {other_name!r}, which writes {name}/ at the repository root"] = root / name
    for source, output_dir in own_dirs.items():
        for label, other in others.items():
            if output_dir.is_relative_to(other) or other.is_relative_to(output_dir):
                msg = (
                    f"{config.name}: [plugin].source {source!r} overlaps {label}; the build prunes a target's output "
                    "directory down to what it produces, so the two must not share a directory"
                )
                raise SystemExit(msg)


def orphaned_outputs(base_dir: Path, output_dir: Path, produced: set[Path], *, skip_ignored: bool = True) -> list[Path]:
    """Every file under a target's output directory that the build does not produce, sorted.

    A symlink counts as a file and is never followed, unless the build writes through it. A file git
    ignores is left out: it never ships, so it is neither the build's to delete nor the check's to
    report — a `.DS_Store` that Finder leaves behind is the usual one. A caller that decides about
    ignored files itself, as the outside render does, passes `skip_ignored=False`. A `.git` is never
    entered or listed, ignored or not: a repository's history is never the build's to delete.
    """
    if not output_dir.is_dir():
        return []
    produced_dirs = {parent for path in produced for parent in path.parents}
    candidates: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(output_dir):
        current = Path(dirpath)
        dirnames[:] = [name for name in dirnames if name != GIT_DIR_NAME]
        candidates.extend(current / name for name in filenames if name != GIT_DIR_NAME and current / name not in produced)
        # os.walk lists a symlink to a directory among the directories and never descends it.
        candidates.extend(current / name for name in dirnames if (current / name).is_symlink() and current / name not in produced_dirs)
    ignored = git_ignored(base_dir, candidates) if skip_ignored else set[Path]()
    return sorted(path for path in candidates if path not in ignored)


def git_ignored(base_dir: Path, paths: list[Path]) -> set[Path]:
    """The paths among `paths` that git ignores in the work tree holding `base_dir`.

    None outside a work tree or without git, where every file is the build's like any other. Asked
    only about files the build would otherwise report or remove, so a clean target costs no call.
    """
    git = shutil.which("git")
    by_rel: dict[str, Path] = {}
    for path in paths:
        if path.is_relative_to(base_dir):
            by_rel[path.relative_to(base_dir).as_posix()] = path
    if git is None or not by_rel:
        return set()
    completed = subprocess.run(
        [git, "-C", str(base_dir), "check-ignore", "-z", "--stdin"],
        input="".join(f"{rel}\0" for rel in by_rel),
        capture_output=True,
        text=True,
        check=False,
    )
    # 0: some paths are ignored; 1: none is; anything else, 128 outside a work tree among them, says nothing.
    if completed.returncode not in {0, 1}:
        return set()
    return {by_rel[item] for item in completed.stdout.split("\0") if item in by_rel}


def prune_orphans(base_dir: Path, output_dir: Path, produced: set[Path]) -> list[Path]:
    """Remove every orphaned output of a target (see `orphaned_outputs`) and return what went.

    The caller has checked the directory is one the build owns (`check_output_dir`).
    """
    return remove_orphans(output_dir, orphaned_outputs(base_dir, output_dir, produced))


def remove_orphans(output_dir: Path, orphans: list[Path]) -> list[Path]:
    """Remove the orphans a build found under its output directory, and return what went.

    A `.j2` file is left where it is: a template is a source, never an output, and one that
    leaked into a target may be somebody's work written in the wrong place, so `--check` names
    it for its author to move. A directory goes only when removing an orphan left it empty; a
    symlink is unlinked, never followed.
    """
    removed = [path for path in orphans if not _is_template(path)]
    for path in removed:
        path.unlink()
    for path in removed:
        parent = path.parent
        while parent != output_dir and parent.is_relative_to(output_dir) and parent.is_dir() and not any(parent.iterdir()):
            parent.rmdir()
            parent = parent.parent
    return removed


def _is_template(path: Path) -> bool:
    """Whether a file is a Jinja template, which belongs under templates/ and never in a target."""
    return path.suffix == ".j2"


def static_asset_mismatches(
    base_dir: Path,
    output_dir: Path,
    templates_dir: Path,
    include_skills: list[str] | None,
) -> list[str]:
    """Compare the copied per-skill `references/` and `scripts/` against their source.

    `setup_static_assets` copies rather than renders, so these files never enter
    a BuildResult and freshness checking used to skip them entirely — a source
    reference edited without `make build` shipped stale while `--check` reported
    everything fresh. The assets are executable know-how, so a stale copy is
    a plugin whose recipes differ from the ones the test suite ran. A script is
    compared by its executable bit as well as its bytes: the skill runs it by
    path, so a copy that lost the bit is as broken as one that lost a line.

    A copy with no source is not this function's to report: it is an orphan like
    any other file of the output directory, and `orphaned_outputs` names it.
    """
    if output_dir == base_dir:
        return []  # root target: source and destination are the same tree

    def label(path: Path) -> str:
        """Repo-relative when it can be, absolute otherwise — a caller may point
        the comparison at a directory outside the repo."""
        try:
            return str(path.relative_to(base_dir))
        except ValueError:
            return str(path)

    problems: list[str] = []
    for skill_name in _built_skill_names(templates_dir, include_skills):
        for asset_dir in STATIC_ASSET_DIRS:
            problems.extend(_asset_dir_mismatches(base_dir, output_dir, skill_name, asset_dir, label))
    return problems


def _asset_dir_mismatches(
    base_dir: Path,
    output_dir: Path,
    skill_name: str,
    asset_dir: str,
    label: Callable[[Path], str],
) -> list[str]:
    """The freshness findings for one skill's copy of one static asset directory: missing, stale or mode-changed copies."""
    asset_src = base_dir / "skills" / skill_name / asset_dir
    asset_dst = output_dir / "skills" / skill_name / asset_dir
    problems: list[str] = []
    if not asset_src.is_dir():
        return problems

    expected: set[Path] = {path.relative_to(asset_src) for path in asset_src.rglob("*") if path.is_file()}
    actual: set[Path] = set()
    if asset_dst.is_dir():
        actual = {path.relative_to(asset_dst) for path in asset_dst.rglob("*") if path.is_file()}

    for rel in sorted(expected - actual):
        problems.append(f"  MISSING: {label(asset_dst / rel)}")
    for rel in sorted(expected & actual):
        # An unreadable file is a finding, not a traceback: check_freshness runs
        # under `make check`, where an OSError escaping here kills the whole gate.
        try:
            differs = (asset_src / rel).read_bytes() != (asset_dst / rel).read_bytes()
            mode_differs = _is_executable(asset_src / rel) != _is_executable(asset_dst / rel)
        except OSError as exc:
            problems.append(f"  UNREADABLE: {label(asset_dst / rel)} ({exc.strerror})")
            continue
        if differs:
            problems.append(f"  STALE: {label(asset_dst / rel)}")
        elif mode_differs:
            problems.append(f"  MODE: {label(asset_dst / rel)} (executable bit differs from its source)")
    return problems


def _is_executable(path: Path) -> bool:
    """Whether the owner may execute the file — the bit a skill's script is run by."""
    return bool(path.stat().st_mode & stat.S_IXUSR)


def build_target(base_dir: Path, config: TargetConfig, *, dry_run: bool = False) -> BuildResult:
    """Build a single target: render templates, set up output directory.

    The build owns a target's output directory: after it, the directory holds what
    the build produces and nothing else, so a file no template or source produces
    any more — a retired template's output, a manifest left by a platform change, a
    stray file — is removed (`prune_orphans`), except a template that leaked there
    and a file git ignores. A target written to the repository root is never pruned.

    Args:
        base_dir: Repository root.
        config: Target configuration.
        dry_run: If True, compute expected files without creating directories
            or writing anything to disk.
    """
    templates_dir = base_dir / TEMPLATES_DIR_NAME
    output_dir = resolve_output_dir(base_dir, config.source)
    is_root = config.is_root
    check_output_dir(base_dir, config)

    result = BuildResult()

    # Render templates — output paths are relative to base_dir
    rendered = render_templates(templates_dir, base_dir, config.template_vars, config.include_skills, target_name=config.name)
    if not rendered:
        return result
    if config.platform.ships_linked_only:
        rendered = with_static_references(base_dir, rendered, templates_dir, config.include_skills)
    if config.split is not None:
        rendered = apply_reference_split(base_dir, rendered, config.split)
    if config.platform.ships_linked_only:
        rendered = linked_only(base_dir, rendered)

    if is_root:
        # Root target: write in place (output paths already point to base_dir/...)
        result.files = rendered
    else:
        # Non-root target: write to output directory. A reference rendered from a template and a
        # static file copied to the same path would ship whichever was written last: refuse the
        # second source rather than pick one, before anything in the output directory changes.
        # (A root target has no copy step: its static files are its output, so there is no second
        # source to tell apart from a previous render.)
        # The Pipelex target writes the same skills into both of its packages.
        output_dirs = [resolve_output_dir(base_dir, source) for source in config.package_sources]
        for each_output_dir in output_dirs:
            copied: set[Path] = set()
            if not config.platform.ships_linked_only:
                copied = static_asset_outputs(base_dir, each_output_dir, templates_dir, config.include_skills)
            destinations = {src_path: each_output_dir / src_path.relative_to(base_dir) for src_path in rendered}
            doubled = sorted(copied & set(destinations.values()))
            if doubled:
                names = ", ".join(str(path.relative_to(each_output_dir)) for path in doubled)
                msg = f"{names}: produced both by a template under templates/skills/ and by a static file under skills/; delete one of the two"
                raise SystemExit(msg)
            result.copied |= copied
            for src_path, content in rendered.items():
                # Map base_dir-relative output to target output dir
                # e.g. base_dir/skills/X/SKILL.md -> output_dir/skills/X/SKILL.md
                result.files[destinations[src_path]] = content
        if not dry_run:
            for each_output_dir in output_dirs:
                each_output_dir.mkdir(parents=True, exist_ok=True)
                if not config.platform.ships_linked_only:
                    setup_static_assets(base_dir, each_output_dir, templates_dir, config.include_skills)
            for dst_path in result.files:
                dst_path.parent.mkdir(parents=True, exist_ok=True)

        # Generate plugin.json for platforms that have a plugin manifest: in its
        # own directory on Claude Code and Codex, at the plugin's root on Vibe;
        # and the Pipelex target's two manifests and MCP files.
        manifest_path = config.platform.manifest_path
        if config.platform.renders_agent_package:
            agent_dir = output_dirs[1]
            for package_path, document in pipelex_package_files(base_dir, config).items():
                if package_path.startswith(AGENT_PACKAGE_PREFIX):
                    file_path = agent_dir / package_path.removeprefix(AGENT_PACKAGE_PREFIX)
                else:
                    file_path = output_dir / package_path
                if package_path == manifest_path:
                    result.plugin_json = document
                if not dry_run:
                    file_path.parent.mkdir(parents=True, exist_ok=True)
                result.files[file_path] = json.dumps(document, indent=2) + "\n"
        elif manifest_path is not None:
            plugin_json = make_plugin_json(base_dir, config)
            result.plugin_json = plugin_json
            plugin_json_path = output_dir / manifest_path
            if not dry_run:
                plugin_json_path.parent.mkdir(parents=True, exist_ok=True)
            result.files[plugin_json_path] = json.dumps(plugin_json, indent=2) + "\n"

        # The Pipelex target's one-skill package: the same skills rendered again and laid out as one skill.
        if config.single_skill is not None:
            result.files.update(render_single_skill(base_dir, config, config.single_skill))

        # Everything else in the output directory goes, the other platform's
        # manifest after a platform change included, so that `--check` never
        # reports an ORPHAN a rebuild cannot clear.
        if not dry_run:
            for source in config.sources:
                result.pruned.extend(prune_orphans(base_dir, resolve_output_dir(base_dir, source), result.produced))

    return result


def single_skill_vars(config: TargetConfig, spec: SingleSkill) -> dict[str, TemplateVarValue]:
    """The variables the one-skill package renders with: its `vars` laid over the target's, and `[vars.hosted]`'s derived keys.

    The other skills call the entry skill by the package's `name`, and the entry skill speaks of the others as its
    sub-skills, so `hosted.entry_skill` and `hosted.single_skill` come from the table, never from its `vars`.
    """
    template_vars = merge_template_vars(config.template_vars, spec.vars)
    hosted = template_vars.get("hosted")
    if not isinstance(hosted, dict):
        msg = f"{config.name}: the one-skill package reads [vars.hosted], which targets/defaults.toml defines"
        raise SystemExit(msg)
    template_vars["hosted"] = {**hosted, "entry_skill": spec.name, "single_skill": True}
    return template_vars


def render_single_skill(base_dir: Path, config: TargetConfig, spec: SingleSkill) -> dict[Path, str]:
    """The one-skill package's files, by their place in its output directory (docs/build-targets.md, "The one-skill package").

    The target's skills, and those the table's `include` adds for this package alone, are rendered with the package's
    variables, through the same steps as its packages,
    static references read in, the reference split and only the linked files kept, then laid out as one skill under
    `<source>/<name>/` by `scripts/single_skill.py`; the package's README, which a person reads before importing the
    folder and which is no part of it, is rendered beside the folder from its own template.
    """
    templates_dir = base_dir / TEMPLATES_DIR_NAME
    template_vars = single_skill_vars(config, spec)
    include_skills = [*(config.include_skills or []), *spec.include]
    missing = sorted(set(spec.include) - set(skill_template_names([templates_dir])))
    if missing:
        msg = f"{config.name}: [single_skill].include names {', '.join(missing)}, which has no template under templates/skills/"
        raise SystemExit(msg)
    rendered = render_templates(templates_dir, base_dir, template_vars, include_skills, target_name=config.name)
    rendered = with_static_references(base_dir, rendered, templates_dir, include_skills)
    if config.split is not None:
        rendered = apply_reference_split(base_dir, rendered, config.split)
    rendered = linked_only(base_dir, rendered)
    skills_dir = base_dir / "skills"
    skill_files = {path.relative_to(skills_dir).as_posix(): content for path, content in rendered.items() if path.is_relative_to(skills_dir)}
    try:
        laid = lay_out(skill_files, spec)
    except SingleSkillError as exc:
        raise SystemExit(f"{config.name}: {exc}") from exc
    output_dir = resolve_output_dir(base_dir, spec.source)
    files = {output_dir / spec.name / rel: content for rel, content in laid.items()}
    files[output_dir / README_FILE] = _render_or_die(template_environment([templates_dir]), README_TEMPLATE, template_vars)
    return files


def apply_reference_split(base_dir: Path, rendered: Mapping[Path, str], split: ReferenceSplit) -> dict[Path, str]:
    """Replace the reference a target splits with its index and parts, and point every rendered link into a part.

    The split is the target's rendering of the reference (scripts/reference_split.py): its index keeps the
    reference's path, so a link to the reference alone reaches it, and its parts sit beside it. Only rendered
    files are repointed; a static reference copied verbatim keeps its bytes, and the link check holds it to
    the split like any file.
    """
    reference_path = base_dir / split.reference
    if reference_path not in rendered:
        msg = f"[split] reference {split.reference} is not a file this target renders"
        raise SystemExit(msg)
    try:
        files, anchors = split_reference(rendered[reference_path], split)
    except SplitError as exc:
        raise SystemExit(str(exc)) from exc
    result: dict[Path, str] = {}
    for path, content in rendered.items():
        if path == reference_path:
            continue
        if path.suffix == ".md":
            content = rewrite_reference_links(content, path.relative_to(base_dir).as_posix(), split, anchors)
        result[path] = content
    for name in files:
        if reference_path.parent / name in result:
            msg = f"[split] part {name} would replace another file this target renders beside {split.reference}: name it otherwise"
            raise SystemExit(msg)
    for name, content in files.items():
        result[reference_path.parent / name] = rewrite_reference_links(
            content, (reference_path.parent / name).relative_to(base_dir).as_posix(), split, anchors
        )
    return result


def with_static_references(base_dir: Path, rendered: Mapping[Path, str], templates_dir: Path, include_skills: list[str] | None) -> dict[Path, str]:
    """The rendering with each built skill's static references read in beside it, for a target that ships only what is linked.

    Such a target ships no script, since most of its hosts give the model no shell to run one, so a static asset that is not a Markdown
    reference is refused rather than dropped in silence.
    """
    result = dict(rendered)
    for skill_name in _built_skill_names(templates_dir, include_skills):
        for asset_dir in STATIC_ASSET_DIRS:
            asset_src = base_dir / "skills" / skill_name / asset_dir
            if not asset_src.is_dir():
                continue
            sources = sorted(path for path in asset_src.rglob("*") if path.is_file())
            # A file git ignores, such as a Finder `.DS_Store`, is not the skill's, as the pruning holds too.
            ignored = git_ignored(base_dir, sources)
            for source in sources:
                if source in ignored:
                    continue
                if source.suffix != ".md":
                    msg = (
                        f"{source.relative_to(base_dir)}: a target that ships only linked references carries no script; "
                        "drop the skill from its [skills] include"
                    )
                    raise SystemExit(msg)
                destination = base_dir / "skills" / skill_name / asset_dir / source.relative_to(asset_src)
                if destination in result:
                    msg = (
                        f"{destination.relative_to(base_dir)}: produced both by a template under templates/skills/ "
                        "and by a static file under skills/; delete one of the two"
                    )
                    raise SystemExit(msg)
                result[destination] = source.read_text(encoding="utf-8")
    return result


def linked_only(base_dir: Path, rendered: Mapping[Path, str]) -> dict[Path, str]:
    """The rendering without the references and shared files that nothing links to.

    Every `SKILL.md`, and every file outside `skills/` (the package's README), is kept; any other file is kept
    only when one of those links to it, followed through the linked files' own links, so `writing-mthds.md`
    brings the parts it lists.
    """
    skills_dir = base_dir / "skills"
    pending: list[Path] = [path for path in rendered if path.name == "SKILL.md" or not path.is_relative_to(skills_dir)]
    reached: set[Path] = set(pending)
    while pending:
        path = pending.pop()
        if path.suffix != ".md":
            continue
        for linked in linked_paths(rendered[path], path.relative_to(base_dir).as_posix()):
            linked_path = base_dir / linked
            if linked_path in rendered and linked_path not in reached:
                reached.add(linked_path)
                pending.append(linked_path)
    return {path: content for path, content in rendered.items() if path in reached}


def render_codex_discovery_marketplace(base_dir: Path) -> str | None:
    """Return the Codex-discoverable marketplace.json text from the canonical source.

    Codex's marketplace loader scans `.agents/plugins/marketplace.json` and
    `.claude-plugin/marketplace.json` for plugin listings. We ship a copy of
    `packaging/codex-marketplace.json` at `.agents/plugins/marketplace.json`
    so `codex plugin marketplace add Pipelex/pipelex-plugins` resolves without
    an install script. The contents are byte-identical — no transformation.

    Returns None when the canonical source is absent — repos without a Codex
    target (e.g. unit-test fixtures) don't need the discovery copy either.
    """
    source_path = base_dir / CODEX_DISCOVERY_MARKETPLACE_SRC
    if not source_path.is_file():
        return None
    return source_path.read_text(encoding="utf-8")


def write_files(files: Mapping[Path, str]) -> None:
    """Write what a build rendered (`BuildResult.files`) to disk, making the hook scripts executable."""
    for output_path, content in files.items():
        output_path.parent.mkdir(parents=True, exist_ok=True)
        # `newline="\n"`: text mode on Windows would write every line ending as CRLF, and the
        # generated trees are checked in, and compared byte for byte, with LF endings.
        output_path.write_text(content, encoding="utf-8", newline="\n")
        if output_path.name in EXECUTABLE_OUTPUTS:
            output_path.chmod(0o755)


def generate(base_dir: Path, target_name: str = "claude") -> int:
    """Render templates and write output files for one or all targets."""
    targets_dir = base_dir / TARGETS_DIR_NAME

    if target_name == "all":
        target_names = list_targets(targets_dir)
    else:
        target_names = [target_name]

    defaults = load_defaults(targets_dir)

    total_files = 0
    for name in target_names:
        config = load_target_config(targets_dir, name, defaults)
        result = build_target(base_dir, config)

        if not result.files:
            print(f"  [{name}] No templates found.")
            continue

        write_files(result.files)
        for output_path in result.files:
            rel = output_path.relative_to(base_dir)
            print(f"  [{name}] Generated {rel}")
        for pruned_path in result.pruned:
            print(f"  [{name}] Removed {pruned_path.relative_to(base_dir)} (no template or source produces it any more)")

        file_count = len(result.files)
        total_files += file_count
        print(f"  [{name}] Generated {file_count} files.")

    # Sync the Codex-discoverable marketplace copy whenever any target builds
    # — both files live at the repo root and stay in lockstep. Skip silently
    # in repos without a Codex packaging file (test fixtures, Claude-only forks).
    discovery_content = render_codex_discovery_marketplace(base_dir)
    if discovery_content is not None:
        discovery_dst = base_dir / CODEX_DISCOVERY_MARKETPLACE_DST
        discovery_dst.parent.mkdir(parents=True, exist_ok=True)
        discovery_dst.write_text(discovery_content, encoding="utf-8", newline="\n")
        rel = discovery_dst.relative_to(base_dir)
        print(f"  [codex-discovery] Synced {rel}")

    if total_files == 0:
        print("No templates found.")
        return 1

    return 0


def check_freshness(base_dir: Path, target_name: str = "claude") -> int:
    """Verify that all generated files match their template output."""
    targets_dir = base_dir / TARGETS_DIR_NAME

    if target_name == "all":
        target_names = list_targets(targets_dir)
    else:
        target_names = [target_name]

    defaults = load_defaults(targets_dir)
    all_stale: list[str] = []

    for name in target_names:
        config = load_target_config(targets_dir, name, defaults)
        result = build_target(base_dir, config, dry_run=True)

        if not result.files:
            all_stale.append(f"  [{name}] No templates found.")
            continue

        for output_path, rendered in result.files.items():
            rel = output_path.relative_to(base_dir)
            if not output_path.is_file():
                all_stale.append(f"  MISSING: {rel}")
            elif output_path.read_text(encoding="utf-8") != rendered:
                all_stale.append(f"  STALE: {rel}")
            elif output_path.name in EXECUTABLE_OUTPUTS and not os.access(output_path, os.X_OK):
                all_stale.append(f"  NOT EXECUTABLE: {rel}")

        # The whole file set: whatever the output directory holds that the build does not produce.
        # Each line names the cure that clears it, since `make build` removes an orphan but never
        # a template, and prunes nothing at the repository root.
        if config.is_root:
            all_stale.extend(_root_target_leftovers(base_dir, result))
        for source in config.sources:
            output_dir = resolve_output_dir(base_dir, source)
            if not config.is_root:
                for orphan in orphaned_outputs(base_dir, output_dir, result.produced):
                    rel = orphan.relative_to(base_dir)
                    if _is_template(orphan):
                        all_stale.append(f"  LEAKED TEMPLATE: {rel} (a template belongs under templates/: move it there, or delete it)")
                    else:
                        all_stale.append(f"  ORPHAN: {rel} (no template or source file produces it: `make build` removes it)")

            # Copied static assets (per-skill references/ and scripts/) are not rendered, so their bytes
            # and executable bits need their own comparison — see static_asset_mismatches.
            if not config.platform.ships_linked_only:
                all_stale.extend(static_asset_mismatches(base_dir, output_dir, base_dir / TEMPLATES_DIR_NAME, config.include_skills))

    # Cross-target check: when a Codex packaging source exists, its
    # `.agents/plugins/marketplace.json` discovery copy must match byte-for-byte.
    expected_discovery = render_codex_discovery_marketplace(base_dir)
    if expected_discovery is not None:
        discovery_dst = base_dir / CODEX_DISCOVERY_MARKETPLACE_DST
        if not discovery_dst.is_file():
            all_stale.append(f"  MISSING: {CODEX_DISCOVERY_MARKETPLACE_DST}")
        elif discovery_dst.read_text(encoding="utf-8") != expected_discovery:
            all_stale.append(f"  STALE: {CODEX_DISCOVERY_MARKETPLACE_DST} (does not match {CODEX_DISCOVERY_MARKETPLACE_SRC})")

    if all_stale:
        for msg in all_stale:
            print(msg)
        print("FAIL: Generated files are out of date. Run `make build` to regenerate them, and apply any other cure a line above names.")
        return 1

    target_label = target_name if target_name != "all" else ", ".join(target_names)
    print(f"  All generated files are fresh (targets: {target_label}).")
    return 0


def _root_target_leftovers(base_dir: Path, result: BuildResult) -> list[str]:
    """What a target written to the repository root no longer produces, with the cure that works there.

    The root holds every source of the repository beside the build's output, so the build prunes
    nothing there and cannot compare the whole file set: only a skill whose template is gone, and
    a template outside `templates/`, are recognisable as leftovers, and each is the author's to delete.
    """
    findings: list[str] = []
    rendered_skill_parents = {path.parent for path in result.files if path.name == "SKILL.md"}
    for skill_md in sorted((base_dir / "skills").glob("*/SKILL.md")):
        if skill_md.parent not in rendered_skill_parents:
            rel = skill_md.relative_to(base_dir)
            findings.append(f"  ORPHAN: {rel} (no template produces it: delete it, since the build prunes nothing at the repository root)")
    for dirname in ("skills", "hooks", "mcp"):
        for j2_file in sorted((base_dir / dirname).rglob("*.j2")):
            rel = j2_file.relative_to(base_dir)
            findings.append(f"  LEAKED TEMPLATE: {rel} (a template belongs under templates/: move it there, or delete it)")
    return findings


def main() -> int:
    base_dir = Path(__file__).resolve().parent.parent

    # Parse arguments
    args = sys.argv[1:]
    target_name = "claude"
    check_mode = False

    idx = 0
    while idx < len(args):
        if args[idx] == "--target" and idx + 1 < len(args):
            target_name = args[idx + 1]
            idx += 2
        elif args[idx] == "--check":
            check_mode = True
            idx += 1
        else:
            msg = f"Unknown argument: {args[idx]}"
            raise SystemExit(msg)

    if check_mode:
        return check_freshness(base_dir, target_name)
    return generate(base_dir, target_name)


if __name__ == "__main__":
    sys.exit(main())
