"""Tests for scripts/gen_skill_docs.py template rendering."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tomllib
from pathlib import Path
from typing import ClassVar, cast

import pytest

from scripts.check import load_tool_vocabulary
from scripts.gen_skill_docs import (
    CODEX_DISCOVERY_MARKETPLACE_DST,
    CODEX_DISCOVERY_MARKETPLACE_SRC,
    HOOK_TEMPLATES_BY_PLATFORM,
    INCLUDE_ONLY_SKILLS,
    LOCAL_MCP_SERVER_NAME,
    MCP_TEMPLATES_BY_PLATFORM,
    SHARED_TEMPLATES,
    STATIC_HOOK_ASSETS_BY_PLATFORM,
    Platform,
    TargetConfig,
    TemplateVarValue,
    build_target,
    check_freshness,
    generate,
    load_defaults,
    load_target_config,
    make_plugin_json,
    orphaned_outputs,
    render_codex_discovery_marketplace,
    render_templates,
    resolve_output_dir,
    setup_static_assets,
    static_asset_mismatches,
    static_asset_outputs,
)
from tests.unit.claude_plugin import CLAUDE_TOOL_PREFIX

DEFAULT_VARS: dict[str, str | bool] = {"marketplace_name": "pipelex-plugins", "plugin_name": "pipelex", "platform": "claude"}

# Include-only partial: a file under templates/skills/shared/ that skill
# templates {% include %}, but which is NOT in SHARED_TEMPLATES (not rendered
# standalone).
FRONTMATTER_PARTIAL = "skills/shared/frontmatter.md.j2"

# The skills that stop when the workshop is absent. A skill that works without it
# — pipelex-explain, pipelex-synthetic-inputs, pipelex-scaffold, and pipelex-lab,
# whose loop alone needs it — stays out.
MCP_SKILLS = (
    "pipelex-design",
    "pipelex-meaning",
    "pipelex-organize",
    "pipelex-edit",
    "pipelex-inputs",
    "pipelex-integrate",
    "pipelex-run",
    "pipelex-catalog",
)
FRONTMATTER_BODY = '{%- if platform == "claude" -%}\nallowed-tools:\n  - Bash\n{% endif -%}\n'


# Minimal hook templates for every platform. render_templates declares hooks
# per platform (Claude: hooks.json + check-mthds.mjs + launch-pipelex-code-mcp.mjs; Codex: codex-hooks.json;
# Vibe: ai.mistral.vibe/hooks.toml + check-mthds-vibe.sh + the mcp/vibe-mcp.toml
# launcher fragment), so any test tree that reaches skill/hook rendering must
# provide them or render fails with "hook template not found".
HOOK_TEMPLATE_BODIES = {
    "hooks/hooks.json.j2": '{"hooks": {"PostToolUse": []}}\n',
    "hooks/check-mthds.mjs.j2": "process.exit(0);\n",
    "hooks/launch-pipelex-code-mcp.mjs.j2": "process.exit(0);\n",
    "hooks/codex-hooks.json.j2": '{"hooks": {"PostToolUse": []}}\n',
    "hooks/check-mthds-codex.sh.j2": "#!/usr/bin/env bash\nexit 0\n",
    "ai.mistral.vibe/hooks.toml.j2": (
        '[[hooks]]\nname = "check-mthds"\ntype = "post_tool"\nmatch = "re:^(edit|write_file)$"\n'
        "command = 'bash \"${PLUGIN_ROOT}\"/hooks/check-mthds-vibe.sh --plugin-hook'\n"
    ),
    "hooks/check-mthds-vibe.sh.j2": "#!/usr/bin/env bash\nexit 0\n",
    "mcp/vibe-mcp.toml.j2": '[[mcp_servers]]\nname = "pipelex"\ntransport = "stdio"\ncommand = ["npx"]\n',
}

# Static hook assets are copied verbatim — the fixture body stands in for the
# vendored check.mjs bundle (whose real content is a 4+ MB esbuild artifact).
STATIC_ASSET_BODIES = {
    "hooks/assets/check.mjs": "// vendored hook bundle {{ not_a_template }}\n",
    "hooks/assets/THIRD-PARTY-NOTICES.md": "# Notices for check.mjs {% not_a_template %}\n",
}


def _default_tool_names(text: str) -> str:
    """`text` with each `{{ tools.<role> }}` replaced by the name `[vars.tools]` in targets/defaults.toml gives it,
    and each `{{ claude_tool_prefix }}` by the Pipelex Code plugin's derived prefix.

    A template names its tools through the vocabulary (docs/build-targets.md, "The tool vocabulary"), so a
    test that reads a template's source for a sentence naming a tool reads it as every in-repo target renders it.
    """
    tools = load_tool_vocabulary(Path(__file__).parents[2])
    text = text.replace("{{ claude_tool_prefix }}", CLAUDE_TOOL_PREFIX)
    return re.sub(r"\{\{ tools\.([a-z_]+) \}\}", lambda match: tools[match.group(1)], text)


def _skill_source(skill_dir: Path) -> str:
    """A skill template's source with its own per-skill partials inlined, where the rendering includes them,
    and its tools named as the defaults name them (`_default_tool_names`).

    A sentence moved under `templates/skills/<skill>/parts/` for an outside target to replace is still the
    skill's, so a test reading the skill's source reads it there; each partial's comments, which only strip
    its whitespace, are left out.
    """
    source = (skill_dir / "SKILL.md.j2").read_text(encoding="utf-8")
    for part in sorted((skill_dir / "parts").glob("*.md.j2")):
        text = re.sub(r"\{#-.*?-#\}\n?", "", part.read_text(encoding="utf-8"), flags=re.DOTALL).rstrip("\n")
        source = source.replace(f'{{% include "skills/{skill_dir.name}/parts/{part.name}" %}}', text)
    return _default_tool_names(source)


def _create_hook_templates(templates_dir: Path) -> None:
    """Create minimal per-platform hook templates and static assets so
    render_templates resolves them."""
    for name, body in HOOK_TEMPLATE_BODIES.items():
        path = templates_dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            path.write_text(body)
    for name, body in STATIC_ASSET_BODIES.items():
        path = templates_dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            path.write_text(body)


def _create_shared_templates(templates_dir: Path) -> None:
    """Create all shared template files required by render_templates, plus the
    include-only frontmatter partial and the per-platform hook templates."""
    for name in SHARED_TEMPLATES:
        path = templates_dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            path.write_text("# placeholder\n")
    partial = templates_dir / FRONTMATTER_PARTIAL
    partial.parent.mkdir(parents=True, exist_ok=True)
    if not partial.exists():
        partial.write_text(FRONTMATTER_BODY)
    _create_hook_templates(templates_dir)


@pytest.fixture()
def template_tree(tmp_path: Path) -> Path:
    """Create a minimal repo with templates/, one skill, and a claude target."""
    templates_dir = tmp_path / "templates"
    shared = templates_dir / "skills" / "shared"
    shared.mkdir(parents=True)
    (shared / "writing-mthds.md.j2").write_text("# MTHDS Language Reference {{ marketplace_name }}\n")
    (shared / "native-content-types.md.j2").write_text("# Native Content Types\n")
    (shared / "credentials.md.j2").write_text("# Credentials\n")
    (shared / "catalog-id.md.j2").write_text("# Catalog id\n")
    (shared / "fit.md.j2").write_text("Fit.\n")
    (shared / "framing.md.j2").write_text("Framing.\n")
    (shared / "team-files.md.j2").write_text("Team files.\n")
    (shared / "file-roles.md.j2").write_text("File roles.\n")
    (shared / "methods-dir.md.j2").write_text("Methods dir.\n")
    (shared / "branded-documents.md.j2").write_text("Branded documents.\n")
    (shared / "frontmatter.md.j2").write_text(FRONTMATTER_BODY)
    _create_hook_templates(templates_dir)

    skill_dir = templates_dir / "skills" / "pipelex-test"
    skill_dir.mkdir()
    (skill_dir / "SKILL.md.j2").write_text("---\nname: test\n{% include 'skills/shared/frontmatter.md.j2' %}---\n\nRest of skill.\n")

    plugin_dir = tmp_path / ".claude-plugin"
    plugin_dir.mkdir()
    (plugin_dir / "plugin-base.json").write_text('{"author": {"name": "test"}, "license": "Elastic-2.0"}\n')

    targets_dir = tmp_path / "targets"
    targets_dir.mkdir()
    (targets_dir / "defaults.toml").write_text('[vars]\nmarketplace_name = "pipelex-plugins"\nplatform = "claude"\n')
    (targets_dir / "claude.toml").write_text('[plugin]\nname = "pipelex"\nversion = "1.0.0"\nsource = "pipelex/"\n')

    return tmp_path


def _create_codex_tree(tmp_path: Path) -> Path:
    """Create a minimal repo with Claude, Codex, and Mistral Vibe targets."""
    templates_dir = tmp_path / "templates"
    shared = templates_dir / "skills" / "shared"
    shared.mkdir(parents=True)
    (shared / "writing-mthds.md.j2").write_text("Ref.\n")
    (shared / "native-content-types.md.j2").write_text("Types.\n")
    (shared / "credentials.md.j2").write_text("Credentials.\n")
    (shared / "catalog-id.md.j2").write_text("Catalog id.\n")
    (shared / "fit.md.j2").write_text("Fit.\n")
    (shared / "framing.md.j2").write_text("Framing.\n")
    (shared / "team-files.md.j2").write_text("Team files.\n")
    (shared / "file-roles.md.j2").write_text("File roles.\n")
    (shared / "methods-dir.md.j2").write_text("Methods dir.\n")
    (shared / "branded-documents.md.j2").write_text("Branded documents.\n")
    (shared / "frontmatter.md.j2").write_text(FRONTMATTER_BODY)
    _create_hook_templates(templates_dir)

    skill_dir = templates_dir / "skills" / "pipelex-test"
    skill_dir.mkdir()
    (skill_dir / "SKILL.md.j2").write_text("---\nname: test\n{% include 'skills/shared/frontmatter.md.j2' %}---\n\nContent.\n")

    claude_plugin = tmp_path / ".claude-plugin"
    claude_plugin.mkdir()
    (claude_plugin / "plugin-base.json").write_text('{"author": {"name": "test"}, "license": "Elastic-2.0"}\n')

    codex_plugin = tmp_path / ".codex-plugin"
    codex_plugin.mkdir()
    (codex_plugin / "plugin-base.json").write_text(
        '{"author": {"name": "test"}, "license": "Elastic-2.0", "skills": "./skills/", "interface": {"displayName": "Test"}}\n'
    )

    vibe_plugin = tmp_path / ".vibe-plugin"
    vibe_plugin.mkdir()
    (vibe_plugin / "plugin-base.json").write_text(
        '{"$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json", "author": {"name": "test"}, "license": "Elastic-2.0"}\n'
    )

    targets_dir = tmp_path / "targets"
    targets_dir.mkdir()
    (targets_dir / "defaults.toml").write_text(
        '[vars]\nmarketplace_name = "pipelex-plugins"\nplatform = "claude"\n\n'
        '[vars.mcp_server]\ncommand = "npx"\nargs = ["-y", "@pipelex/code-mcp@latest"]\nenv_vars = ["PIPELEX_API_KEY", "PIPELEX_BASE_URL"]\n\n'
        '[vars.mcp_server.user_config.api_key]\ntype = "string"\ntitle = "Pipelex API key"\ndescription = "Key."\nsensitive = true\n\n'
        '[vars.mcp_server.user_config.base_url]\ntype = "string"\ntitle = "Pipelex API base URL"\ndescription = "URL."\n'
    )
    (targets_dir / "claude.toml").write_text('[plugin]\nname = "pipelex"\nversion = "1.0.0"\nsource = "pipelex/"\n')
    (targets_dir / "codex.toml").write_text(
        '[plugin]\nname = "pipelex"\nversion = "1.0.0"\nsource = "pipelex-codex/"\n\n[vars]\nplatform = "codex"\n'
    )
    (targets_dir / "mistral.toml").write_text(
        '[plugin]\nname = "pipelex-vibe"\nversion = "1.0.0"\nsource = "pipelex-vibe/"\n\n[vars]\nplatform = "mistral-vibe"\n'
    )

    return tmp_path


class TestRenderTemplates:
    def test_renders_include(self, template_tree: Path) -> None:
        results = render_templates(template_tree / "templates", template_tree, DEFAULT_VARS)
        skill_output = template_tree / "skills" / "pipelex-test" / "SKILL.md"
        assert skill_output in results
        rendered = results[skill_output]
        assert "allowed-tools" in rendered
        assert "Rest of skill." in rendered
        assert "{% include" not in rendered

    def test_renders_shared_templates(self, template_tree: Path) -> None:
        results = render_templates(template_tree / "templates", template_tree, DEFAULT_VARS)
        ref_output = template_tree / "skills" / "shared" / "writing-mthds.md"
        assert ref_output in results
        assert "MTHDS Language Reference pipelex-plugins" in results[ref_output]

    def test_frontmatter_not_rendered_standalone(self, template_tree: Path) -> None:
        """frontmatter.md.j2 is an include-only partial — it must never be
        emitted as a standalone skills/shared/frontmatter.md output."""
        results = render_templates(template_tree / "templates", template_tree, DEFAULT_VARS)
        frontmatter_output = template_tree / "skills" / "shared" / "frontmatter.md"
        assert frontmatter_output not in results

    def test_a_rendered_reference_that_renders_blank_is_no_output(self, template_tree: Path) -> None:
        """A reference only some forms carry wraps its body in their condition, and a target outside it
        ships no file. The shared branded-documents.md, a shared file under the same rule, is the workspace forms' alone."""
        references = template_tree / "templates" / "skills" / "pipelex-test" / "references"
        references.mkdir(parents=True)
        (references / "only-workspace.md.j2").write_text('{% if files == "workspace" %}# Only here\n{% endif %}\n', encoding="utf-8")
        output = template_tree / "skills" / "pipelex-test" / "references" / "only-workspace.md"
        on_disk = render_templates(template_tree / "templates", template_tree, {**DEFAULT_VARS, "files": "disk"})
        assert output not in on_disk
        in_workspace = render_templates(template_tree / "templates", template_tree, {**DEFAULT_VARS, "files": "workspace"})
        assert in_workspace[output] == "# Only here\n\n"

    def test_a_shared_file_that_renders_blank_is_no_output(self, template_tree: Path) -> None:
        shared = template_tree / "templates" / "skills" / "shared" / "branded-documents.md.j2"
        shared.write_text('{% if files == "workspace" %}# Branded\n{% endif %}\n', encoding="utf-8")
        output = template_tree / "skills" / "shared" / "branded-documents.md"
        assert output not in render_templates(template_tree / "templates", template_tree, {**DEFAULT_VARS, "files": "disk"})
        in_workspace = render_templates(template_tree / "templates", template_tree, {**DEFAULT_VARS, "files": "workspace"})
        assert in_workspace[output] == "# Branded\n\n"

    def test_no_skill_templates(self, tmp_path: Path) -> None:
        """With shared templates but no skill templates, shared files still render."""
        templates_dir = tmp_path / "templates"
        templates_dir.mkdir()
        _create_shared_templates(templates_dir)
        results = render_templates(templates_dir, tmp_path, DEFAULT_VARS)
        output_names = {path.name for path in results}
        assert "writing-mthds.md" in output_names
        assert "native-content-types.md" in output_names

    def test_preserves_frontmatter(self, template_tree: Path) -> None:
        results = render_templates(template_tree / "templates", template_tree, DEFAULT_VARS)
        rendered = results[template_tree / "skills" / "pipelex-test" / "SKILL.md"]
        assert rendered.startswith("---\nname: test\n")

    def test_missing_include_raises(self, tmp_path: Path) -> None:
        templates_dir = tmp_path / "templates"
        skill_dir = templates_dir / "skills" / "pipelex-test"
        skill_dir.mkdir(parents=True)
        _create_shared_templates(templates_dir)
        (skill_dir / "SKILL.md.j2").write_text("{% include 'skills/shared/nonexistent.md.j2' %}\n")
        with pytest.raises(SystemExit, match="include file not found"):
            render_templates(templates_dir, tmp_path, DEFAULT_VARS)

    def test_syntax_error_raises(self, tmp_path: Path) -> None:
        templates_dir = tmp_path / "templates"
        skill_dir = templates_dir / "skills" / "pipelex-test"
        skill_dir.mkdir(parents=True)
        _create_shared_templates(templates_dir)
        (skill_dir / "SKILL.md.j2").write_text("{% if %}\n")
        with pytest.raises(SystemExit, match="syntax error"):
            render_templates(templates_dir, tmp_path, DEFAULT_VARS)

    def test_a_misspelled_variable_fails_the_build_instead_of_rendering_empty(self, tmp_path: Path) -> None:
        """The hazard this repo keeps meeting: under Jinja's default `Undefined`,
        `{{ floors.pipelex_sdk_jss }}` is not an error — it renders as the empty string,
        so the skill ships a sentence with a hole where a version floor belongs and every
        other gate stays green. The renderer builds under `StrictUndefined` for exactly
        that reason, and this is the test that says so.
        """
        templates_dir = tmp_path / "templates"
        skill_dir = templates_dir / "skills" / "pipelex-test"
        skill_dir.mkdir(parents=True)
        _create_shared_templates(templates_dir)
        (skill_dir / "SKILL.md.j2").write_text("Install at least `@pipelex/sdk` {{ floors.pipelex_sdk_jss }}.\n")
        with pytest.raises(SystemExit, match="undefined variable"):
            render_templates(templates_dir, tmp_path, {**DEFAULT_VARS, "floors": {"pipelex_sdk_js": "0.18.0"}})

    def test_an_undefined_top_level_variable_fails_the_build_too(self, tmp_path: Path) -> None:
        """Not only attributes of a table: a bare name nobody defined is the same hazard
        one level up, and it used to render as the empty string just as quietly."""
        templates_dir = tmp_path / "templates"
        skill_dir = templates_dir / "skills" / "pipelex-test"
        skill_dir.mkdir(parents=True)
        _create_shared_templates(templates_dir)
        (skill_dir / "SKILL.md.j2").write_text("The marketplace is {{ marketplace_nam }}.\n")
        with pytest.raises(SystemExit, match="undefined variable"):
            render_templates(templates_dir, tmp_path, DEFAULT_VARS)

    def test_missing_shared_template_raises(self, tmp_path: Path) -> None:
        """A declared shared template that is absent fails loudly."""
        templates_dir = tmp_path / "templates"
        (templates_dir / "skills" / "shared").mkdir(parents=True)
        with pytest.raises(SystemExit, match="shared template not found"):
            render_templates(templates_dir, tmp_path, DEFAULT_VARS)

    def test_missing_templates_dir_raises(self, tmp_path: Path) -> None:
        with pytest.raises(SystemExit, match="Templates directory not found"):
            render_templates(tmp_path / "templates", tmp_path, DEFAULT_VARS)

    def test_multiple_templates(self, template_tree: Path) -> None:
        templates_dir = template_tree / "templates"
        second = templates_dir / "skills" / "pipelex-second"
        second.mkdir()
        (second / "SKILL.md.j2").write_text("---\nname: second\n---\n\nSecond skill content.\n")

        results = render_templates(templates_dir, template_tree, DEFAULT_VARS)
        skill_names = {path.parent.name for path in results if path.parent.name not in ("shared", "hooks")}
        assert skill_names == {"pipelex-test", "pipelex-second"}

    def test_jinja2_escape_rendering(self, template_tree: Path) -> None:
        templates_dir = template_tree / "templates"
        skill_dir = templates_dir / "skills" / "pipelex-escape"
        skill_dir.mkdir()
        (skill_dir / "SKILL.md.j2").write_text("Raw Jinja2 `{{ '{{' }} {{ '}}' }}` syntax\n")

        results = render_templates(templates_dir, template_tree, DEFAULT_VARS)
        rendered = results[template_tree / "skills" / "pipelex-escape" / "SKILL.md"]
        assert "{{ }}" in rendered
        assert "{{ '{{' }}" not in rendered

    def test_include_skills_filter(self, template_tree: Path) -> None:
        templates_dir = template_tree / "templates"
        second = templates_dir / "skills" / "pipelex-second"
        second.mkdir()
        (second / "SKILL.md.j2").write_text("---\nname: second\n---\n\nContent.\n")

        results = render_templates(templates_dir, template_tree, DEFAULT_VARS, include_skills=["pipelex-test"])
        skill_names = {path.parent.name for path in results if path.parent.name not in ("shared", "hooks")}
        assert skill_names == {"pipelex-test"}

    def test_empty_skill_filter_still_renders_shared(self, template_tree: Path) -> None:
        results = render_templates(template_tree / "templates", template_tree, DEFAULT_VARS, include_skills=["nonexistent-skill"])
        output_names = {path.name for path in results}
        assert "writing-mthds.md" in output_names

    def test_template_vars_injected(self, template_tree: Path) -> None:
        templates_dir = template_tree / "templates"
        skill_dir = templates_dir / "skills" / "pipelex-var"
        skill_dir.mkdir()
        (skill_dir / "SKILL.md.j2").write_text("Marketplace: {{ marketplace_name }}\n")

        custom_vars = {**DEFAULT_VARS, "marketplace_name": "custom-name"}
        results = render_templates(templates_dir, template_tree, custom_vars)
        assert "Marketplace: custom-name" in results[template_tree / "skills" / "pipelex-var" / "SKILL.md"]


class TestSkillOverlay:
    """The per-target overlay: a SKILL.<target>.md.j2 next to a skill is
    appended to that skill's output only when building <target>."""

    def _write_overlay_skill(self, tmp_path: Path) -> Path:
        templates_dir = tmp_path / "templates"
        _create_shared_templates(templates_dir)
        skill_dir = templates_dir / "skills" / "pipelex-test"
        skill_dir.mkdir(parents=True)
        (skill_dir / "SKILL.md.j2").write_text("Base skill body.\n")
        (skill_dir / "SKILL.special.md.j2").write_text("OVERLAY for {{ marketplace_name }}.\n")
        return templates_dir

    def _skill_body(self, templates_dir: Path, base_dir: Path, target_name: str | None) -> str:
        rendered = render_templates(templates_dir, base_dir, DEFAULT_VARS, ["pipelex-test"], target_name=target_name)
        return next(content for path, content in rendered.items() if path.name == "SKILL.md")

    def test_overlay_appended_for_matching_target(self, tmp_path: Path) -> None:
        templates_dir = self._write_overlay_skill(tmp_path)
        assert "OVERLAY for pipelex-plugins." in self._skill_body(templates_dir, tmp_path, "special")

    def test_overlay_absent_for_other_target(self, tmp_path: Path) -> None:
        templates_dir = self._write_overlay_skill(tmp_path)
        assert "OVERLAY" not in self._skill_body(templates_dir, tmp_path, "claude")

    def test_no_target_name_skips_overlay(self, tmp_path: Path) -> None:
        templates_dir = self._write_overlay_skill(tmp_path)
        assert "OVERLAY" not in self._skill_body(templates_dir, tmp_path, None)


class TestGenerate:
    def test_writes_files(self, template_tree: Path) -> None:
        result = generate(template_tree, "claude")
        assert result == 0
        output = template_tree / "pipelex" / "skills" / "pipelex-test" / "SKILL.md"
        assert output.is_file()
        assert "allowed-tools" in output.read_text()

    @pytest.mark.parametrize(
        ("source", "refusal"),
        [
            ("templates/", "overlaps the repository's templates/"),
            ("skills/pipelex-test/", "overlaps the repository's skills/"),
            ("pipelex-codex/", "overlaps the output of target 'codex'"),
            ("../outside/", "is not a directory inside the repository"),
        ],
    )
    def test_a_target_whose_directory_the_build_cannot_own_is_refused(self, tmp_path: Path, source: str, refusal: str) -> None:
        """The build prunes a target's directory down to what it produces, so a `source` that held the
        repository's own files or another target's output would have them deleted; the build and the
        check refuse it instead, and touch nothing."""
        tree = _create_codex_tree(tmp_path / "repo")
        (tree / "targets" / "claude.toml").write_text(f'[plugin]\nname = "pipelex"\nversion = "1.0.0"\nsource = "{source}"\n')
        before = sorted(path for path in tree.rglob("*"))
        with pytest.raises(SystemExit, match=re.escape(refusal)):
            generate(tree, "claude")
        with pytest.raises(SystemExit, match=re.escape(refusal)):
            check_freshness(tree, "claude")
        assert sorted(path for path in tree.rglob("*")) == before

    @pytest.mark.parametrize(("source", "overlap"), [("hooks/", "hooks/"), ("mcp/", "mcp/"), ("hooks/extra/", "hooks/")])
    def test_a_target_beside_a_root_target_may_not_share_its_directories(self, tmp_path: Path, source: str, overlap: str) -> None:
        """A root target writes `skills/`, `hooks/` and `mcp/` at the repository root, and only `skills/` is one of
        the repository's own directories. A target whose source lay in `hooks/` used to pass the check, and its
        pruning then deleted the root target's hook files, leaving `--check` failing with no rebuild able to fix it.
        The root target's top-level directories count as its output, derived from `templates/`."""
        tree = _create_codex_tree(tmp_path / "repo")
        (tree / "targets" / "claude.toml").write_text('[plugin]\nname = "pipelex"\nversion = "1.0.0"\nsource = "./"\n')
        (tree / "targets" / "stray.toml").write_text(f'[plugin]\nname = "pipelex"\nversion = "1.0.0"\nsource = "{source}"\n')
        generate(tree, "claude")
        before = sorted(path for path in tree.rglob("*"))
        refusal = f"overlaps the output of target 'claude', which writes {overlap} at the repository root"
        with pytest.raises(SystemExit, match=re.escape(refusal)):
            generate(tree, "stray")
        with pytest.raises(SystemExit, match=re.escape(refusal)):
            check_freshness(tree, "stray")
        assert sorted(path for path in tree.rglob("*")) == before, "the refused build touched the root target's files"

    def test_no_templates_fails(self, tmp_path: Path) -> None:
        """Missing shared template files cause a clear SystemExit."""
        (tmp_path / "templates").mkdir()
        targets_dir = tmp_path / "targets"
        targets_dir.mkdir()
        (targets_dir / "defaults.toml").write_text('[vars]\nmarketplace_name = "pipelex-plugins"\n')
        (targets_dir / "claude.toml").write_text('[plugin]\nname = "pipelex"\nversion = "1.0.0"\nsource = "pipelex/"\n')
        with pytest.raises(SystemExit, match="shared template not found"):
            generate(tmp_path, "claude")


class TestCheckFreshness:
    def test_fresh_passes(self, template_tree: Path) -> None:
        generate(template_tree, "claude")
        assert check_freshness(template_tree, "claude") == 0

    def test_stale_fails(self, template_tree: Path) -> None:
        generate(template_tree, "claude")
        (template_tree / "pipelex" / "skills" / "pipelex-test" / "SKILL.md").write_text("outdated content\n")
        assert check_freshness(template_tree, "claude") == 1

    def test_missing_md_fails(self, template_tree: Path) -> None:
        assert check_freshness(template_tree, "claude") == 1

    def test_orphaned_md_fails(self, template_tree: Path) -> None:
        generate(template_tree, "claude")
        orphan_dir = template_tree / "pipelex" / "skills" / "pipelex-orphan"
        orphan_dir.mkdir()
        (orphan_dir / "SKILL.md").write_text("orphaned content\n")
        assert check_freshness(template_tree, "claude") == 1

    def test_dry_run_no_side_effects(self, template_tree: Path) -> None:
        # Second Claude target (reuses the existing .claude-plugin base).
        targets_dir = template_tree / "targets"
        (targets_dir / "alt.toml").write_text('[plugin]\nname = "pipelex"\nversion = "1.0.0"\nsource = "pipelex-alt/"\n')
        alt_dir = template_tree / "pipelex-alt"
        assert not alt_dir.exists()
        check_freshness(template_tree, "alt")
        assert not alt_dir.exists(), "check_freshness must not create output directories"

    @pytest.mark.parametrize(
        "stray",
        [
            "pipelex/hooks/stray.sh",
            "pipelex/skills/shared/stray.md",
            "pipelex-vibe/mcp/stale.toml",
            "pipelex-codex/.claude-plugin/plugin.json",
        ],
    )
    def test_a_file_no_source_produces_is_reported_and_the_build_removes_it(
        self, tmp_path: Path, stray: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """The whole file set of every target, not only its skills.

        The check used to look for an orphaned `SKILL.md` alone, so a file left under `hooks/`,
        `mcp/` or `skills/shared/` by a renamed template shipped with the check green, and the one
        orphan it did report came with `make build` as its cure, which removed nothing. The build
        now owns each target's directory: it removes what no source produces, the other platform's
        manifest after a platform change included, and the directory it leaves empty.
        """
        tree = _create_codex_tree(tmp_path)
        assert generate(tree, "all") == 0
        assert check_freshness(tree, "all") == 0
        (tree / stray).parent.mkdir(parents=True, exist_ok=True)
        (tree / stray).write_text("left behind\n", encoding="utf-8")

        capsys.readouterr()
        assert check_freshness(tree, "all") == 1
        assert f"ORPHAN: {stray} (no template or source file produces it: `make build` removes it)" in capsys.readouterr().out

        assert generate(tree, "all") == 0
        assert not (tree / stray).exists(), "the build left a file no source produces"
        if stray.startswith("pipelex-codex/.claude-plugin/"):
            assert not (tree / "pipelex-codex" / ".claude-plugin").exists(), "the emptied manifest directory stayed in the Codex target"
        assert check_freshness(tree, "all") == 0

    def test_a_retired_skill_leaves_with_its_directory(self, template_tree: Path) -> None:
        generate(template_tree, "claude")
        retired = template_tree / "pipelex" / "skills" / "pipelex-retired"
        (retired / "references").mkdir(parents=True)
        (retired / "SKILL.md").write_text("a skill whose template was removed\n", encoding="utf-8")
        (retired / "references" / "branch.md").write_text("its reference\n", encoding="utf-8")
        assert check_freshness(template_tree, "claude") == 1

        generate(template_tree, "claude")
        assert not retired.exists()
        assert (template_tree / "pipelex" / "skills" / "pipelex-test" / "SKILL.md").is_file()
        assert check_freshness(template_tree, "claude") == 0

    def test_a_target_at_the_repository_root_is_never_pruned(self, template_tree: Path, capsys: pytest.CaptureFixture[str]) -> None:
        """The root holds every source beside the output, so a leftover there is reported with the
        cure that works, deleting it, and the build removes nothing."""
        (template_tree / "targets" / "claude.toml").write_text('[plugin]\nname = "pipelex"\nversion = "1.0.0"\nsource = "./"\n')
        generate(template_tree, "claude")
        assert check_freshness(template_tree, "claude") == 0
        leftover = template_tree / "skills" / "pipelex-retired" / "SKILL.md"
        leftover.parent.mkdir(parents=True)
        leftover.write_text("a skill whose template was removed\n", encoding="utf-8")

        capsys.readouterr()
        assert check_freshness(template_tree, "claude") == 1
        assert "ORPHAN: skills/pipelex-retired/SKILL.md (no template produces it: delete it" in capsys.readouterr().out
        generate(template_tree, "claude")
        assert leftover.is_file(), "the build pruned the repository root"

    def test_a_template_leaked_into_mcp_is_reported_and_never_deleted(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        """A `.j2` in a target is a source written in the wrong place, maybe somebody's work, so the
        check names it wherever it is, `mcp/` included, and the build leaves it for its author to move."""
        tree = _create_codex_tree(tmp_path)
        generate(tree, "all")
        leaked = tree / "pipelex-vibe" / "mcp" / "vibe-mcp.toml.j2"
        leaked.write_text("[[mcp_servers]]\n", encoding="utf-8")

        capsys.readouterr()
        assert check_freshness(tree, "all") == 1
        assert "LEAKED TEMPLATE: pipelex-vibe/mcp/vibe-mcp.toml.j2 (a template belongs under templates/: move it there, or delete it)" in (
            capsys.readouterr().out
        )
        generate(tree, "all")
        assert leaked.is_file(), "the build deleted a template"
        assert check_freshness(tree, "all") == 1

    def test_a_file_git_ignores_is_neither_reported_nor_removed(self, template_tree: Path) -> None:
        """What git ignores never ships, so it is not the build's: Finder's `.DS_Store` is the usual one."""
        git = shutil.which("git")
        if git is None:
            pytest.skip("no git on the PATH")
        subprocess.run([git, "init", "-q", str(template_tree)], check=True)
        (template_tree / ".gitignore").write_text(".DS_Store\n", encoding="utf-8")
        generate(template_tree, "claude")
        junk = template_tree / "pipelex" / "skills" / ".DS_Store"
        junk.write_bytes(b"\x00\x00\x00\x01Bud1")
        stray = template_tree / "pipelex" / "skills" / "stray.md"
        stray.write_text("not ignored\n", encoding="utf-8")
        assert orphaned_outputs(
            template_tree,
            template_tree / "pipelex",
            build_target(template_tree, load_target_config(template_tree / "targets", "claude"), dry_run=True).produced,
        ) == [stray]

        generate(template_tree, "claude")
        assert junk.is_file(), "the build deleted a file git ignores"
        assert not stray.exists()
        assert check_freshness(template_tree, "claude") == 0

    def test_a_repository_inside_a_target_is_never_removed(self, template_tree: Path) -> None:
        """A `.git` in an output is a repository's history, which no build prunes, whatever git ignores."""
        git = shutil.which("git")
        if git is None:
            pytest.skip("no git on the PATH")
        generate(template_tree, "claude")
        repository = template_tree / "pipelex" / "skills"
        subprocess.run([git, "init", "-q", str(repository)], check=True)
        history = sorted(path for path in (repository / ".git").rglob("*") if path.is_file())
        generate(template_tree, "claude")
        assert history
        assert all(path.is_file() for path in history), "the build deleted a repository's history"


class TestCodexDiscoveryMarketplace:
    """Tests for the .agents/plugins/marketplace.json sync (the file Codex
    reads when resolving `codex plugin marketplace add Pipelex/pipelex-plugins`)."""

    def test_render_returns_none_when_source_absent(self, tmp_path: Path) -> None:
        assert render_codex_discovery_marketplace(tmp_path) is None

    def test_render_returns_content_when_source_present(self, tmp_path: Path) -> None:
        source_path = tmp_path / CODEX_DISCOVERY_MARKETPLACE_SRC
        source_path.parent.mkdir(parents=True)
        canonical = '{"name": "pipelex-plugins", "plugins": []}\n'
        source_path.write_text(canonical, encoding="utf-8")
        assert render_codex_discovery_marketplace(tmp_path) == canonical

    def test_generate_writes_discovery_when_source_present(self, tmp_path: Path) -> None:
        tree = _create_codex_tree(tmp_path)
        source_path = tree / CODEX_DISCOVERY_MARKETPLACE_SRC
        source_path.parent.mkdir(parents=True)
        canonical = '{"name": "pipelex-plugins", "plugins": [{"name": "pipelex"}]}\n'
        source_path.write_text(canonical, encoding="utf-8")

        assert generate(tree, "codex") == 0
        synced = tree / CODEX_DISCOVERY_MARKETPLACE_DST
        assert synced.is_file()
        assert synced.read_text(encoding="utf-8") == canonical

    def test_generate_skips_discovery_when_source_absent(self, template_tree: Path) -> None:
        generate(template_tree, "claude")
        assert not (template_tree / CODEX_DISCOVERY_MARKETPLACE_DST).exists()

    def test_check_freshness_detects_missing_discovery(self, tmp_path: Path) -> None:
        tree = _create_codex_tree(tmp_path)
        source_path = tree / CODEX_DISCOVERY_MARKETPLACE_SRC
        source_path.parent.mkdir(parents=True)
        source_path.write_text('{"name": "pipelex-plugins", "plugins": []}\n', encoding="utf-8")
        generate(tree, "codex")
        (tree / CODEX_DISCOVERY_MARKETPLACE_DST).unlink()
        assert check_freshness(tree, "codex") == 1

    def test_check_freshness_detects_stale_discovery(self, tmp_path: Path) -> None:
        tree = _create_codex_tree(tmp_path)
        source_path = tree / CODEX_DISCOVERY_MARKETPLACE_SRC
        source_path.parent.mkdir(parents=True)
        source_path.write_text('{"name": "pipelex-plugins", "plugins": []}\n', encoding="utf-8")
        generate(tree, "codex")
        (tree / CODEX_DISCOVERY_MARKETPLACE_DST).write_text('{"name": "stale", "plugins": []}\n', encoding="utf-8")
        assert check_freshness(tree, "codex") == 1


class TestTargetConfig:
    def test_platform_default_is_claude(self) -> None:
        config = TargetConfig(
            name="test",
            plugin_name="test",
            plugin_version="1.0.0",
            plugin_description="",
            source="test/",
            template_vars={},
        )
        assert config.platform == "claude"
        assert config.has_plugin_manifest

    def test_platform_codex(self) -> None:
        config = TargetConfig(
            name="test",
            plugin_name="test",
            plugin_version="1.0.0",
            plugin_description="",
            source="test/",
            template_vars={"platform": "codex"},
        )
        assert config.platform == "codex"
        assert config.has_plugin_manifest

    def test_platform_mistral_vibe_has_a_manifest(self) -> None:
        config = TargetConfig(
            name="test",
            plugin_name="test",
            plugin_version="1.0.0",
            plugin_description="",
            source="test/",
            template_vars={"platform": "mistral-vibe"},
        )
        assert config.platform == "mistral-vibe"
        assert config.has_plugin_manifest

    @pytest.mark.parametrize(
        ("platform", "base_dirname", "manifest_path", "outside_only"),
        [
            (Platform.CLAUDE, ".claude-plugin", ".claude-plugin/plugin.json", False),
            (Platform.CODEX, ".codex-plugin", ".codex-plugin/plugin.json", False),
            (Platform.MISTRAL_VIBE, ".vibe-plugin", "plugin.json", False),
            (Platform.AGENT_SKILLS, None, None, True),
        ],
    )
    def test_what_a_platform_emits_is_a_property_of_the_platform(
        self, platform: Platform, base_dirname: str | None, manifest_path: str | None, outside_only: bool
    ) -> None:
        assert platform.manifest_base_dirname == base_dirname
        assert platform.manifest_path == manifest_path
        assert platform.has_plugin_manifest is (manifest_path is not None)
        assert platform.is_outside_only is outside_only

    def test_load_codex_target_config(self, tmp_path: Path) -> None:
        tree = _create_codex_tree(tmp_path)
        config = load_target_config(tree / "targets", "codex")
        assert config.platform == "codex"
        assert config.plugin_name == "pipelex"
        assert config.source == "pipelex-codex/"

    def test_load_mistral_vibe_target_config(self, tmp_path: Path) -> None:
        tree = _create_codex_tree(tmp_path)
        config = load_target_config(tree / "targets", "mistral")
        assert config.platform == "mistral-vibe"
        assert config.plugin_name == "pipelex-vibe"
        assert config.include_skills is None

    REPO_ROOT = Path(__file__).parents[2]
    DEV_OVERRIDE = '\n[vars.mcp_server]\ncommand = "node"\nargs = ["../pipelex-code-mcp/dist/main.js"]\n'

    def test_the_dev_override_keeps_the_credential_wiring(self, tmp_path: Path) -> None:
        """The override `docs/build-targets.md` advertises sets `command` and `args` alone.

        The target's table used to replace the defaults' whole, dropping `env_vars` and
        `user_config`: the Claude manifest lost its `userConfig` and its launcher, and the hook and
        the launcher their credential promotion, with every check green. It merges now, and the real
        templates render the whole wiring around the local command.
        """
        targets = tmp_path / "targets"
        shutil.copytree(self.REPO_ROOT / "targets", targets)
        with (targets / "claude.toml").open("a", encoding="utf-8") as claude_toml:
            claude_toml.write(self.DEV_OVERRIDE)

        defaults_server = load_defaults(self.REPO_ROOT / "targets")["mcp_server"]
        assert isinstance(defaults_server, dict)
        config = load_target_config(targets, "claude")
        assert config.template_vars["mcp_server"] == {**defaults_server, "command": "node", "args": ["../pipelex-code-mcp/dist/main.js"]}

        manifest = make_plugin_json(self.REPO_ROOT, config)
        assert manifest["userConfig"] == defaults_server["user_config"]
        assert manifest["mcpServers"] == {
            LOCAL_MCP_SERVER_NAME: {
                "type": "stdio",
                "command": "node",
                "args": ["${CLAUDE_PLUGIN_ROOT}/hooks/launch-pipelex-code-mcp.mjs"],
                "env": {"PIPELEX_PLUGIN_API_KEY": "${user_config.api_key}"},
            }
        }
        rendered = render_templates(self.REPO_ROOT / "templates", self.REPO_ROOT, config.template_vars, include_skills=[], target_name="claude")
        launcher = rendered[self.REPO_ROOT / "hooks" / "launch-pipelex-code-mcp.mjs"]
        hook = rendered[self.REPO_ROOT / "hooks" / "check-mthds.mjs"]
        assert "env.PIPELEX_API_KEY = process.env.PIPELEX_PLUGIN_API_KEY;" in launcher
        assert "env.PIPELEX_API_KEY = process.env.CLAUDE_PLUGIN_OPTION_API_KEY;" in hook
        assert 'const COMMAND = "node";\nconst ARGS = ["../pipelex-code-mcp/dist/main.js"];' in launcher

    def test_the_plugin_asks_for_the_key_alone(self) -> None:
        """The base URL is not a plugin option: the hosted API is the default, and another plane is
        the developer's to set in the shell or in `~/.pipelex/.env` (`docs/decisions.md`, "The base
        URL is not a plugin option"). An option added back here would prompt every user at enable."""
        defaults_server = load_defaults(self.REPO_ROOT / "targets")["mcp_server"]
        assert isinstance(defaults_server, dict)
        user_config = defaults_server["user_config"]
        assert isinstance(user_config, dict)
        assert set(cast("dict[str, object]", user_config)) == {"api_key"}
        manifest = json.loads((self.REPO_ROOT / "pipelex-code-claude" / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        assert set(manifest["userConfig"]) == {"api_key"}
        assert "PIPELEX_PLUGIN_BASE_URL" not in json.dumps(manifest)

    def test_a_nested_table_merges_an_array_replaces_and_no_target_aliases_another(self, tmp_path: Path) -> None:
        tree = _create_codex_tree(tmp_path)
        (tree / "targets" / "claude.toml").write_text(
            '[plugin]\nname = "pipelex"\nversion = "1.0.0"\nsource = "pipelex/"\n\n'
            '[vars.mcp_server]\nenv_vars = ["PIPELEX_API_KEY"]\n\n[vars.mcp_server.user_config.api_key]\ntitle = "Key"\n'
        )
        defaults = load_defaults(tree / "targets")
        claude = load_target_config(tree / "targets", "claude", defaults)
        codex = load_target_config(tree / "targets", "codex", defaults)

        claude_server = claude.template_vars["mcp_server"]
        assert isinstance(claude_server, dict)
        assert claude_server["env_vars"] == ["PIPELEX_API_KEY"], "an array replaces the default's, never extends it"
        assert claude_server["user_config"] == {
            "api_key": {"type": "string", "title": "Key", "description": "Key.", "sensitive": True},
            "base_url": {"type": "string", "title": "Pipelex API base URL", "description": "URL."},
        }
        assert codex.template_vars["mcp_server"] == defaults["mcp_server"]
        assert defaults["mcp_server"] == load_defaults(tree / "targets")["mcp_server"], "a target's merge wrote into the shared defaults"


class TestPluginManifests:
    def test_codex_frontmatter_has_no_allowed_tools(self, tmp_path: Path) -> None:
        tree = _create_codex_tree(tmp_path)
        results = render_templates(tree / "templates", tree, {**DEFAULT_VARS, "platform": "codex"})
        rendered = results[tree / "skills" / "pipelex-test" / "SKILL.md"]
        assert "allowed-tools" not in rendered

    def test_claude_frontmatter_has_allowed_tools(self, tmp_path: Path) -> None:
        tree = _create_codex_tree(tmp_path)
        results = render_templates(tree / "templates", tree, {**DEFAULT_VARS, "platform": "claude"})
        assert "allowed-tools" in results[tree / "skills" / "pipelex-test" / "SKILL.md"]

    def test_codex_plugin_json_uses_codex_base(self, tmp_path: Path) -> None:
        tree = _create_codex_tree(tmp_path)
        config = load_target_config(tree / "targets", "codex")
        plugin_json = make_plugin_json(tree, config)
        assert plugin_json["name"] == "pipelex"
        assert plugin_json["version"] == "1.0.0"
        assert "skills" in plugin_json
        assert "interface" in plugin_json

    def test_claude_plugin_json_uses_claude_base(self, tmp_path: Path) -> None:
        tree = _create_codex_tree(tmp_path)
        config = load_target_config(tree / "targets", "claude")
        plugin_json = make_plugin_json(tree, config)
        assert plugin_json["name"] == "pipelex"
        assert "skills" not in plugin_json
        assert "interface" not in plugin_json

    def test_claude_plugin_json_declares_mcp_server_with_user_config(self, tmp_path: Path) -> None:
        """With a user_config block, the Claude manifest declares userConfig
        (prompted at enable time) and routes the MCP spawn through the
        launch-pipelex-code-mcp.mjs launcher run by `node`, injecting each option as
        PIPELEX_PLUGIN_<KEY> via `${user_config.*}` substitution — the only
        credential channel on GUI launches (Claude Desktop has no shell env).

        The indirection is deliberate: injecting straight into PIPELEX_* lets an
        unfilled option substitute to "" and shadow a working shell credential,
        which surfaces as a config-class "Unauthorized" that hard-stops every
        MCP-backed skill (regressed in 0.3.1, restored here)."""
        tree = _create_codex_tree(tmp_path)
        config = load_target_config(tree / "targets", "claude")
        plugin_json = make_plugin_json(tree, config)
        assert plugin_json["userConfig"] == {
            "api_key": {"type": "string", "title": "Pipelex API key", "description": "Key.", "sensitive": True},
            "base_url": {"type": "string", "title": "Pipelex API base URL", "description": "URL."},
        }
        assert plugin_json["mcpServers"] == {
            LOCAL_MCP_SERVER_NAME: {
                "type": "stdio",
                "command": "node",
                "args": ["${CLAUDE_PLUGIN_ROOT}/hooks/launch-pipelex-code-mcp.mjs"],
                "env": {
                    "PIPELEX_PLUGIN_API_KEY": "${user_config.api_key}",
                    "PIPELEX_PLUGIN_BASE_URL": "${user_config.base_url}",
                },
            }
        }

    def test_claude_plugin_json_without_user_config_still_starts_the_launcher(self, tmp_path: Path) -> None:
        """Without a user_config block, the Claude manifest still starts the Node
        launcher, never `npx` itself, which is a batch file Claude Code cannot
        spawn on Windows; with nothing to promote, the entry carries no env."""
        tree = _create_codex_tree(tmp_path)
        config = load_target_config(tree / "targets", "claude")
        mcp_server = config.template_vars["mcp_server"]
        assert isinstance(mcp_server, dict)
        mcp_server.pop("user_config")
        plugin_json = make_plugin_json(tree, config)
        assert "userConfig" not in plugin_json
        assert plugin_json["mcpServers"] == {
            LOCAL_MCP_SERVER_NAME: {
                "type": "stdio",
                "command": "node",
                "args": ["${CLAUDE_PLUGIN_ROOT}/hooks/launch-pipelex-code-mcp.mjs"],
            }
        }

    def test_codex_plugin_json_declares_mcp_server_command(self, tmp_path: Path) -> None:
        """The Codex manifest declares the launcher as a bare command (stdio is
        picked structurally, no `type` key) and forwards the named env vars —
        Codex spawns MCP servers with a whitelist env, so PIPELEX_API_KEY only
        reaches the workshop through `env_vars` (verified against Codex 0.144.5)."""
        tree = _create_codex_tree(tmp_path)
        config = load_target_config(tree / "targets", "codex")
        plugin_json = make_plugin_json(tree, config)
        assert plugin_json["mcpServers"] == {
            LOCAL_MCP_SERVER_NAME: {
                "command": "npx",
                "args": ["-y", "@pipelex/code-mcp@latest"],
                "env_vars": ["PIPELEX_API_KEY", "PIPELEX_BASE_URL"],
            }
        }

    def test_claude_plugin_json_without_mcp_server_skips_entry(self, template_tree: Path) -> None:
        """A tree that defines no mcp_server block gets no mcpServers key."""
        config = load_target_config(template_tree / "targets", "claude")
        plugin_json = make_plugin_json(template_tree, config)
        assert "mcpServers" not in plugin_json

    def test_build_codex_target_writes_codex_plugin_dir(self, tmp_path: Path) -> None:
        tree = _create_codex_tree(tmp_path)
        config = load_target_config(tree / "targets", "codex")
        result = build_target(tree, config)
        codex_manifest = tree / "pipelex-codex" / ".codex-plugin" / "plugin.json"
        claude_manifest = tree / "pipelex-codex" / ".claude-plugin" / "plugin.json"
        assert codex_manifest in result.files
        assert claude_manifest not in result.files
        plugin_data = json.loads(result.files[codex_manifest])
        assert plugin_data["name"] == "pipelex"
        assert "interface" in plugin_data

    def test_build_mistral_vibe_target_writes_its_manifest_at_the_plugin_root(self, tmp_path: Path) -> None:
        """Vibe reads an Agent Plugins 1.0 manifest at the plugin's root: identity from the target, the rest from
        `.vibe-plugin/plugin-base.json`, and no server, since the workshop is an entry in the user's configuration."""
        tree = _create_codex_tree(tmp_path)
        config = load_target_config(tree / "targets", "mistral")
        result = build_target(tree, config)
        manifest = tree / "pipelex-vibe" / "plugin.json"
        assert tree / "pipelex-vibe" / ".claude-plugin" / "plugin.json" not in result.files
        assert tree / "pipelex-vibe" / ".codex-plugin" / "plugin.json" not in result.files
        assert not any(path.name == "mcp.json" for path in result.files)
        assert json.loads(result.files[manifest]) == {
            "$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
            "author": {"name": "test"},
            "license": "Elastic-2.0",
            "name": "pipelex-vibe",
            "description": "",
            "version": "1.0.0",
        }
        assert tree / "pipelex-vibe" / "ai.mistral.vibe" / "hooks.toml" in result.files
        assert not any(path.name == "vibe-hooks.toml" for path in result.files)
        assert any(path.name == "writing-mthds.md" for path in result.files)

    def test_build_claude_target_writes_claude_plugin_dir(self, tmp_path: Path) -> None:
        tree = _create_codex_tree(tmp_path)
        config = load_target_config(tree / "targets", "claude")
        result = build_target(tree, config)
        claude_manifest = tree / "pipelex" / ".claude-plugin" / "plugin.json"
        codex_manifest = tree / "pipelex" / ".codex-plugin" / "plugin.json"
        assert claude_manifest in result.files
        assert codex_manifest not in result.files


class TestSkillFailureDiscipline:
    """The disk-mutating MCP-backed skills must instruct a recovery path when
    the post-write validation yields no verdict: the Step-1 in-memory content
    is the recovery source (no git/backup machinery — the bundle dir is not
    guaranteed to be a git repo). Pins the real templates, not fixtures."""

    REPO_TEMPLATES = Path(__file__).parents[2] / "templates" / "skills"

    def test_organize_restores_original_layout_on_failed_confirmation(self) -> None:
        body = _skill_source(self.REPO_TEMPLATES / "pipelex-organize")
        assert "restore the original layout" in body

    def test_edit_offers_restore_on_no_verdict(self) -> None:
        body = _skill_source(self.REPO_TEMPLATES / "pipelex-edit")
        assert "applied but **unproven**" in body

    @staticmethod
    def _render_mcp_skills(target_name: str) -> tuple[dict[str, str], str]:
        """The MCP-backed skills' rendered bodies for a target, and its rendered `shared/credentials.md`."""
        repo_root = Path(__file__).parents[2]
        config = load_target_config(repo_root / "targets", target_name)
        rendered = render_templates(
            repo_root / "templates",
            repo_root,
            config.template_vars,
            include_skills=list(MCP_SKILLS),
            target_name=config.name,
        )
        bodies = {skill: next(content for path, content in rendered.items() if path.match(f"skills/{skill}/SKILL.md")) for skill in MCP_SKILLS}
        credentials = next(content for path, content in rendered.items() if path.match("skills/shared/credentials.md"))
        return bodies, credentials

    @pytest.mark.parametrize(
        "target_name, manifest_spawns",
        [
            ("claude", True),
            ("codex", True),
            ("mistral", False),
        ],
    )
    def test_absent_tools_stop_message_matches_platform(self, target_name: str, manifest_spawns: bool) -> None:
        """The MCP-absent STOP stays in every MCP-backed skill and sends the model to
        `shared/credentials.md` for what to tell the user (box F of the size diet).
        That message must quote the real launcher command and, on Vibe (no plugin
        manifest, no auto-spawn), point at the shipped fragment instead of a manifest
        spawn. Renders the real templates with real target vars."""
        bodies, credentials = self._render_mcp_skills(target_name)
        for skill, body in bodies.items():
            assert "the Pipelex workshop isn't connected: STOP" in body, f"{target_name}/{skill}: the absent-tool stop left the skill"
            assert "(../shared/credentials.md#the-tool-is-absent)" in body, f"{target_name}/{skill}: the stop must point at the connection reference"
        assert "npx -y @pipelex/code-mcp@latest" in credentials, f"{target_name}: stale launcher command in the connection message"
        if manifest_spawns:
            assert "plugin manifest spawns" in credentials, f"{target_name}: missing manifest-spawn diagnostic"
        else:
            absent = credentials.split("## The tool is absent", 1)[1].split("## Where the key comes from", 1)[0]
            assert "plugin manifest spawns" not in credentials, f"{target_name}: Vibe's plugin declares no server"
            assert "`mcp/vibe-mcp.toml`" in absent, f"{target_name}: Vibe's message must point at the shipped MCP fragment"
            assert "append the plugin's `mcp/vibe-mcp.toml`, which is `plugins/pipelex-code/mcp/vibe-mcp.toml` in that file's directory" in absent, (
                f"{target_name}: Vibe's message must say where the entry to append is, in words every shell's user can follow"
            )
            assert "`$VIBE_HOME/config.toml` when `VIBE_HOME` is set" in absent, f"{target_name}: name the file Vibe reads (L-260912-cd8054)"
            assert "rewrite a list on one `mcp_servers = [...]` line as `[[mcp_servers]]` tables" in absent, (
                f"{target_name}: an inline array must become tables (L-260912-fdbf27)"
            )
            assert absent.index("delete the `mcp_servers = []` line") < absent.index("Then append"), (
                f"{target_name}: the deletion that keeps Vibe starting comes before the command that appends"
            )
            assert "env" not in absent, f"{target_name}: the entry carries no key, so the stop line sends the user to no env table"

    @pytest.mark.parametrize("target_name", ["claude", "codex", "mistral"])
    def test_credential_sentence_names_the_platform_channel(self, target_name: str) -> None:
        """Where the workshop gets its API key from differs per harness, so the
        sentence differs per harness — it used to be shared by Claude and Codex.
        It lives in `shared/credentials.md`, read when a problem in the `account`
        domain is about the key, and no skill restates it.

        On every harness the workshop takes the host's key first and the key its
        login saved in `~/.pipelex/.env` otherwise, so the login is the answer to
        a key error (L-261012-ea374d). The host's key differs: on Claude the
        plugin configuration's, which the launcher promotes into the spawn
        environment, and on Claude Desktop the only one, since a GUI launch
        carries no shell environment; on Codex the session's, forwarded by name;
        on Vibe none but an `env` table the user adds, since it passes a stdio
        server only a few basic shell variables, none of the `PIPELEX_` ones."""
        bodies, body = self._render_mcp_skills(target_name)
        for skill, skill_body in bodies.items():
            assert "(../shared/credentials.md#where-the-key-comes-from)" in skill_body, (
                f"{target_name}/{skill}: the config stop must point at the key reference"
            )
            assert "The server authenticates to the API with" not in skill_body, (
                f"{target_name}/{skill}: the credential sentence lives in shared/credentials.md"
            )
        # The user types it, so it names the spelling Windows PowerShell 5.1 runs too (L-261128-8b0b26).
        login = "**`npx -y @pipelex/code-mcp@latest login`** (`npx.cmd` on Windows)"
        assert login in body, f"{target_name}: a key error is answered by the workshop's login"
        assert "does not count" not in body, f"{target_name}: a key saved by a login reaches the server now"
        assert "The pipelex CLI's `pipelex login` saves to the same file, so a key it saved counts too." in body
        assert "the saved one is never consulted until that key is removed or replaced" in body, f"{target_name}: a host key shadows the file"
        assert "skips validating it against the API" in body, f"{target_name}: the hook reads no saved key"
        if target_name == "claude":
            assert "the key entered in the **plugin configuration**" in body, f"{target_name}: Claude's host key is the plugin configuration's"
            assert "OS keychain" in body, f"{target_name}: say where the configured key is kept"
            assert "Claude Desktop" in body, f"{target_name}: name the host where the shell environment does not exist"
        elif target_name == "codex":
            assert "a `PIPELEX_API_KEY` exported in the shell Codex starts from, forwarded by name" in body
            assert "plugin configuration" not in body, f"{target_name}: Codex has no plugin configuration prompt"
        else:
            assert (
                "passes a stdio MCP server only a few basic variables of your shell, such as `HOME` and `PATH`, and none of your `PIPELEX_` ones"
                in body
            ), f"{target_name}: Vibe passes the server none of the PIPELEX_ variables"
            assert "exporting `PIPELEX_API_KEY` in the shell Mistral Vibe starts from restores that stage" in body
            assert "plugin configuration" not in body, f"{target_name}: Vibe has no plugin configuration prompt"


class TestPerSkillPartials:
    """A per-skill partial holds a sentence an outside target replaces in one skill, so that skill includes it once and no
    other template does: a second includer would change with the replacement it never asked for."""

    SKILLS = Path(__file__).parents[2] / "templates" / "skills"

    def test_each_partial_is_included_once_by_its_own_skill_alone(self) -> None:
        parts = sorted(self.SKILLS.glob("*/parts/*.md.j2"))
        assert parts
        for part in parts:
            skill_dir = part.parent.parent
            include = f'{{% include "skills/{skill_dir.name}/parts/{part.name}" %}}'
            for template in self.SKILLS.rglob("*.j2"):
                expected = 1 if template == skill_dir / "SKILL.md.j2" else 0
                assert template.read_text(encoding="utf-8").count(include) == expected, f"{template} includes {part.name}"


class TestSharedSkillIncludes:
    """Box J of the design behind L-260921-cfb760: the blocks the MCP-backed
    skills used to copy live in `templates/skills/shared/` and are included.

    The cost of the copies was concrete — the wrong Claude credential sentence
    (`L-260912-65d6fc`) sat in five templates — so these tests pin the property
    that made it expensive: each shared block has exactly one source. A new
    skill that pastes a block instead of including it fails here."""

    REPO_TEMPLATES = Path(__file__).parents[2] / "templates"

    # A sentence from each shared block, and the include that owns it.
    SHARED_BLOCK_OWNERS: ClassVar[dict[str, str]] = {
        "The Pipelex Code plugin's MCP server isn't connected —": "skills/shared/credentials.md.j2",
        "The server authenticates to the API with": "skills/shared/credentials.md.j2",
        "the Pipelex workshop isn't connected: STOP": "skills/shared/mcp-requirements.md.j2",
        "Prefer the path form ": "skills/shared/validate-call.md.j2",
        "now stale and offer": "skills/shared/stale-types-notice.md.j2",
        "`PipeFunc` is experimental": "skills/shared/pipefunc-warning.md.j2",
        "**Save the linked method's draft.**": "skills/shared/saved-copy-notice.md.j2",
        "One search, from the working directory down and ignored files included,": "skills/shared/catalog-id-bridge.md.j2",
        "read [the catalog-id reference]({{ shared_dir }}/catalog-id.md) before reading any file": "skills/shared/catalog-id-pointer.md.j2",
        "a `setup.py` or a `requirements.txt` at or above the working directory": "skills/shared/project-root.md.j2",
        "read [methods-dir.md]({{ shared_dir }}/methods-dir.md) before choosing": "skills/shared/methods-dir-pointer.md.j2",
        "the strongest sign: at least one of its subdirectories holds a `.mthds` file": "skills/shared/methods-dir.md.j2",
        "stands for the directory holding this `SKILL.md`": "skills/shared/skill-dir.md.j2",
        "relative to that file's directory, say so, and check again": "skills/shared/git-ignore.md.j2",
        "so one still not ignored is not written until the user says so": "skills/shared/git-ignore.md.j2",
        "give the page's `path` before the text flow": "skills/shared/graph-page.md.j2",
        "**Report a valid verdict's `warnings`**": "skills/shared/validate-warnings.md.j2",
        "say the catalog stores no template file yet: the draft reports it missing": "skills/shared/template-not-stored.md.j2",
        "A carrier fetches the inputs, starts the run": "skills/shared/fit-carriers.md.j2",
        "Say that the assistant the user is talking to does this": "skills/shared/fit-carriers.md.j2",
        ", and at the lab's first move": "skills/shared/fit-carriers.md.j2",
        "**Inside a method, nothing that reaches another service.**": "skills/shared/fit-carriers.md.j2",
        "State the limit once, as a property of the product": "skills/shared/fit-carriers.md.j2",
        "**What gets decided or written?**": "skills/shared/framing.md.j2",
        "Whatever a reviewer compares against": "skills/shared/framing.md.j2",
        "**Replace the draft only from a read that holds all of the method**": "skills/shared/workspace-replace.md.j2",
        "show the draft now, whether or not the user asked to try it": "skills/shared/show-draft.md.j2",
        "**Name each method this conversation created, once**": "skills/shared/propose-name.md.j2",
        "gets a template even when the user asked for no layout of their own": "skills/shared/branding-pointer.md.j2",
    }

    @pytest.mark.parametrize("sentence, owner", sorted(SHARED_BLOCK_OWNERS.items()))
    def test_shared_block_has_exactly_one_source(self, sentence: str, owner: str) -> None:
        carriers = sorted(
            str(path.relative_to(self.REPO_TEMPLATES)) for path in self.REPO_TEMPLATES.rglob("*.j2") if sentence in path.read_text(encoding="utf-8")
        )
        assert carriers == [owner], f"{sentence!r} should live only in {owner}, found in {carriers}"

    def test_the_pipefunc_warning_reaches_the_skills_that_ship_it(self) -> None:
        """An include nothing includes ships nowhere. The partial landed with the
        shared-includes phase and is wired into every skill where a user meets a
        `PipeFunc`: design says it twice — once while the contract is still the
        user's to change, once at delivery — explain says it when it meets one,
        and run says it at step 8, where a failed run is routed and a `PipeFunc`
        is named as a suspect for a failure nothing upstream could have caught.

        Run was the one that shipped late, because `pipelex-run` did not exist
        when the partial landed, and in the meantime its table restated the
        warning in its own words — the same drift this test caught in the
        authoring reference, where two copies of one sentence were free to part."""
        include = "skills/shared/pipefunc-warning.md.j2"
        design = _skill_source(self.REPO_TEMPLATES / "skills" / "pipelex-design")
        explain = _skill_source(self.REPO_TEMPLATES / "skills" / "pipelex-explain")
        run = _skill_source(self.REPO_TEMPLATES / "skills" / "pipelex-run")
        assert design.count(include) == 2, "design warns in the contract line and again at delivery"
        assert include in explain
        assert include in run

    def test_the_graph_page_is_given_where_a_skill_presents_the_flow_and_nowhere_else(self) -> None:
        """`mthds_validate` writes `method-graph.html` beside `{ path }` files, whichever skill
        called it. Explain, design's delivery and run's dry run present a method's flow, so each
        gives the page's path before its text flow (L-260926-d89a39, then L-260926-14cb83); every
        other skill that validates by path leaves the page without a word, as `docs/decisions.md`
        records. A skill that starts naming the page, or stops, changes that ruling, so the roster
        is pinned here."""
        include = "skills/shared/graph-page.md.j2"
        carriers = sorted(
            path.parent.name for path in (self.REPO_TEMPLATES / "skills").glob("*/SKILL.md.j2") if include in _skill_source(path.parent)
        )
        assert carriers == ["pipelex-design", "pipelex-explain", "pipelex-run"]

    @pytest.mark.parametrize("target_name", ["claude", "codex", "mistral"])
    def test_the_language_reference_carries_the_same_warning(self, target_name: str) -> None:
        """The language reference is where a designer reads what a PipeFunc is; a
        warning absent there is a warning the author never meets. It used to be a
        static asset of `pipelex-design`, copied verbatim and never rendered, so it
        held a copy of the sentence that only this test kept in step. It is now a
        rendered shared reference, so it includes the partial like any skill, and
        the rendered file is held to the partial's own body."""
        reference_template = (self.REPO_TEMPLATES / "skills" / "shared" / "writing-mthds.md.j2").read_text(encoding="utf-8")
        assert 'include "skills/shared/pipefunc-warning.md.j2"' in reference_template
        partial = (self.REPO_TEMPLATES / "skills" / "shared" / "pipefunc-warning.md.j2").read_text(encoding="utf-8")
        warning = re.sub(r"\{#.*?#\}", "", partial, flags=re.DOTALL).strip()
        assert warning, "the partial rendered to nothing — its comment wrapper moved"
        repo_root = self.REPO_TEMPLATES.parent
        config = load_target_config(repo_root / "targets", target_name)
        rendered = render_templates(self.REPO_TEMPLATES, repo_root, config.template_vars, include_skills=[], target_name=config.name)
        reference = next(content for path, content in rendered.items() if path.match("skills/shared/writing-mthds.md"))
        assert warning in reference, f"{target_name}: the rendered language reference lost the PipeFunc warning"

    def test_no_skill_restates_the_sandbox_beside_a_pipefunc(self) -> None:
        """The one-source test proves a block has one source; it is blind to a
        restatement, which is how `pipelex-run`'s failure table came to say "its
        Python runs in a network-blocked sandbox" in its own words for a phase,
        beside no include at all — the skill was written against a `dev` that
        had no partial to include. The sandbox is the partial's fact: a skill
        template that names `PipeFunc` and the sandbox on one line is restating
        it, whatever the words, and the fact reaches a skill through the include
        or not at all. `pipelex-inputs` names the sandbox in its by-address
        refusal reading, beside in-process Python and never beside `PipeFunc`,
        and stays clear."""
        offenders = [
            f"{path.relative_to(self.REPO_TEMPLATES)}:{number}"
            for path in sorted((self.REPO_TEMPLATES / "skills").glob("*/SKILL.md.j2"))
            for number, line in enumerate(_skill_source(path.parent).splitlines(), start=1)
            if "PipeFunc" in line and "sandbox" in line
        ]
        assert offenders == [], f"the sandbox fact reaches a skill through the include or not at all: {offenders}"

    @pytest.mark.parametrize("skill", ["pipelex-inputs", "pipelex-lab", "pipelex-run"])
    def test_the_ignore_procedure_reaches_every_skill_that_writes_the_user_s_data(self, skill: str) -> None:
        """Three skills write what holds the user's data into a project that is usually a
        repository: `pipelex-inputs` the copies of the user's files, `pipelex-lab` a case of
        them and its key, and `pipelex-run` the saved output, which carries the facts the run
        extracted from them. Each keeps it out of version control with the same procedure,
        and each used to word it for itself until run needed it too. The partial is the one
        source, and each skill names only what it checks and the entry it writes."""
        body = _skill_source(self.REPO_TEMPLATES / "skills" / skill)
        assert body.count('include "skills/shared/git-ignore.md.j2"') == 1
        assert "{% set git_ignore_paths %}" in body
        assert "{% set git_ignore_entry %}" in body

    def test_no_skill_restates_the_ignore_check(self) -> None:
        """The one-source test is blind to a paraphrase: a fourth skill that words the check
        for itself passes it while dropping the tracked-path guard. `git check-ignore` reaches
        a skill template through the partial or not at all; the scaffold's scripts run it
        themselves and are not templates."""
        offenders = [
            str(path.relative_to(self.REPO_TEMPLATES))
            for path in sorted((self.REPO_TEMPLATES / "skills").glob("*/SKILL.md.j2"))
            if "check-ignore" in _skill_source(path.parent)
        ]
        assert offenders == [], f"the ignore check reaches a skill through skills/shared/git-ignore.md.j2 alone: {offenders}"

    @pytest.mark.parametrize("target_name", ["claude", "codex", "mistral"])
    def test_the_submission_convention_names_the_workshop_s_path_containment(self, target_name: str) -> None:
        """`L-260923-019e50`: the local workshop refuses a `{ path }` item that resolves
        outside its own working directory, an absolute one included (`pipelex-code-mcp`,
        `src/local/files.ts`). The include used to say "pass an absolute one" as though
        that were enough, so a session launched below or beside the bundle met the
        refusal with no cure. Every skill that submits a bundle now names the refusal
        and the relaunch that cures it. All but the catalog keep the inline fallback: a
        save is the one submission the inline form leaves unlinked. The fallback no
        longer claims to be the one form the hosted console accepts: the console's
        tools are `pipelex_*` and take no files at all.

        Every skill but the catalog's save passes the bundle directory as `method_dir`, and the workshop
        finds the `.mthds` files and the template files their `PipeDocGen` steps name, lists
        what it sent in `files_sent`, and keeps out what a `.gitignore` inside the folder
        excludes, which is how a saved run stays out of the method (`pipelex-code-mcp`, SPEC.md,
        "The method folder"). Its sentence ends on the pointer to the language reference's
        fallback for a workshop older than the folder form, which lists the files instead.
        The catalog's save keeps the listing form, since `mthds_save_method` takes no folder.
        Integrate passed the listing too, the set its call site loaded, until its call site sent
        the bundle directory as the method's tree, which the same standard's lister lists: the
        folder's `files_sent` is that tree's set, so it takes the folder form like the rest. A
        template file travels only from disk, so in both forms the inline fallback is one for a
        bundle with no template file, and a templated bundle out of the workshop's reach is a stop
        and the relaunch. The catalog's save sends no template file, since `mthds_save_method`
        takes `.mthds` and `.py` files alone.

        In the listing form the workshop reads every `{ path }` item from at or under the
        directory of the first one, so the root `.mthds` file goes first; the catalog states
        that order at its own save step, with the listed description as a second reason."""
        includers = sorted(
            path.parent.name
            for path in (self.REPO_TEMPLATES / "skills").glob("*/SKILL.md.j2")
            if 'include "skills/shared/validate-call.md.j2"' in _skill_source(path.parent)
        )
        listing = sorted(
            path.parent.name
            for path in (self.REPO_TEMPLATES / "skills").glob("*/SKILL.md.j2")
            if "{% set validate_call_folder = false %}" in _skill_source(path.parent)
        )
        assert listing == ["pipelex-catalog"], "only the catalog's save lists the files"
        assert set(listing) < set(includers)
        repo_root = self.REPO_TEMPLATES.parent
        config = load_target_config(repo_root / "targets", target_name)
        rendered = render_templates(self.REPO_TEMPLATES, repo_root, config.template_vars, include_skills=includers, target_name=config.name)
        cure = "relaunching the harness from a directory holding the bundle cures that"
        templated_stop = "is the fallback for a bundle with no template file; **for a templated one, stop and ask for that relaunch**."
        folder = (
            "Pass the bundle directory as `method_dir`: the workshop sends its `.mthds` files"
            " and the templates their steps name, listed in `files_sent`."
        )
        folder_fallback = (
            "Inline `files` (the bundle's `.mthds` files outside `runs/`, root file first, as `{content, uri}`)"
            " are the fallback for a bundle with no template file;"
            " **for a templated one, stop and ask for that relaunch**."
        )
        older = (
            "A workshop whose tools lack `method_dir`, or answer it *Provide MTHDS files*, is older:"
            " read [the reference](../shared/writing-mthds.md#template-files) first."
        )
        template_files = "and every template file a `PipeDocGen` step names"
        root_first = "**the root `.mthds` file first**, as nothing above its directory is read"
        tree_only = (
            "**Nothing else sends the call site's tree: a bundle out of its reach, or a workshop whose tools lack `method_dir`"
            " or answer it *Provide MTHDS files*, is a stop**; ask for that relaunch or a current workshop."
        )
        for skill in includers:
            body = next(content for path, content in rendered.items() if path.match(f"skills/{skill}/SKILL.md"))
            assert cure in body, f"{target_name}/{skill}: the cure is unnamed"
            assert "pass an absolute one" not in body, f"{target_name}/{skill}: an absolute path outside the workshop is refused too"
            assert "hosted console" not in body, f"{target_name}/{skill}: the console takes no files, so it has no say in how a bundle is submitted"
            if skill in listing:
                assert "The workshop refuses a path outside **its own** working directory" in body, f"{target_name}/{skill}: the refusal is unnamed"
                assert folder not in body and older not in body, f"{target_name}/{skill}: the listing form names no folder"
            else:
                assert body.count(folder) == 1, f"{target_name}/{skill}: the bundle directory is not passed as method_dir"
                assert "It refuses one outside **its own** working directory" in body, f"{target_name}/{skill}: the refusal is unnamed"
                if skill == "pipelex-integrate":
                    # Its call site sends the folder's tree, which no fallback sends: the inline form sends the listing's set,
                    # named in `files_sent` by tree paths a gate cannot find, and an older workshop's fallback is the listing.
                    assert folder_fallback not in body and older not in body, f"{target_name}/{skill}: a fallback is not the call site's tree"
                    assert tree_only in body, f"{target_name}/{skill}: a bundle the folder cannot reach is not a stop"
                else:
                    assert folder_fallback in body, f"{target_name}/{skill}: the inline fallback is gone"
                    assert body.count(older) == 1, f"{target_name}/{skill}: an older workshop is not sent to the reference's fallback"
                    assert tree_only not in body, f"{target_name}/{skill}: only integrate replaces the fallbacks with a stop"
                assert "Prefer the path form" not in body and template_files not in body, f"{target_name}/{skill}: the folder form lists no file"
            if skill == "pipelex-catalog":
                assert templated_stop not in body, "the save tool is the workshop's alone, and the inline form leaves a save unlinked"
                assert template_files not in body, "the catalog stores no template file, and the save refuses one"
                assert root_first not in body, "the catalog states the order at its save step, with its own reason"
                assert "with the **root file first**" in body and "the workshop reads nothing above its directory" in body
            elif skill == "pipelex-integrate":
                assert "record and hash what step 2's `files_sent` lists." in body, f"{target_name}/{skill}: the folder's set is not what it records"

    def test_no_skill_that_passes_the_folder_lists_the_bundle_s_files_elsewhere(self) -> None:
        """A skill that passes the bundle directory as `method_dir` to one call and lists its files to
        the next sends different sets, the folder's rule and a hand-made list, and loses the
        template files the folder finds. So a skill in the folder form names `method_dir` wherever it
        calls a folder-taking tool on the bundle again, and the listing is left to the catalog's save,
        which sets the include's listing form. Integrate's references are left out of the sweep: the Python
        reference's branch for an SDK from before the method tree reads the bundle's files by hand."""
        listings = ("whole-bundle `files`", "with `files` for every file", "the same files", "the file set step 5 submits", "bundle `files`")
        for path in sorted((self.REPO_TEMPLATES / "skills").glob("*/SKILL.md.j2")):
            body = _skill_source(path.parent)
            if 'include "skills/shared/validate-call.md.j2"' not in body or "{% set validate_call_folder = false %}" in body:
                continue
            for listing in listings:
                assert listing not in body, f"{path.parent.name} still lists the bundle's files: {listing!r}"
        references = Path(__file__).parents[2] / "skills"
        for reference in sorted(references.glob("*/references/*.md")):
            if reference.parent.parent.name in ("pipelex-catalog", "pipelex-integrate"):
                continue
            text = reference.read_text(encoding="utf-8")
            for listing in listings:
                assert listing not in text, f"{reference.relative_to(references)} still lists the bundle's files: {listing!r}"

    @pytest.mark.parametrize("target_name", ["claude", "codex", "mistral"])
    def test_a_folder_form_skill_names_files_only_where_the_folder_cannot_go(self, target_name: str) -> None:
        """The structural half of the sweep above, which a rewording cannot slip past: in every skill
        that passes the folder, `files` is named only where the folder cannot go. That is the
        include's inline fallback in every one of them but integrate, which has none, explain's single
        file, whose folder may hold other methods, and in inputs the stop row of a workshop that answers
        a prepare at `files`. Every other mention would be a listing the folder replaced."""
        folder_form = sorted(
            path.parent.name
            for path in (self.REPO_TEMPLATES / "skills").glob("*/SKILL.md.j2")
            if 'include "skills/shared/validate-call.md.j2"' in _skill_source(path.parent)
            and "{% set validate_call_folder = false %}" not in _skill_source(path.parent)
        )
        assert {"pipelex-design", "pipelex-edit", "pipelex-explain", "pipelex-inputs", "pipelex-organize", "pipelex-run"} <= set(folder_form)
        everywhere = "Inline `files` ("
        exceptions = {
            "pipelex-explain": "**A single file goes as `files` instead**",
            "pipelex-inputs": "refused at `files`",
        }
        repo_root = self.REPO_TEMPLATES.parent
        config = load_target_config(repo_root / "targets", target_name)
        rendered = render_templates(self.REPO_TEMPLATES, repo_root, config.template_vars, include_skills=folder_form, target_name=config.name)
        for skill in folder_form:
            body = next(content for path, content in rendered.items() if path.match(f"skills/{skill}/SKILL.md"))
            assert body.count(everywhere) == (0 if skill == "pipelex-integrate" else 1), (
                f"{target_name}/{skill}: the inline fallback is not named once"
            )
            allowed = body.count(everywhere)
            if skill in exceptions:
                assert body.count(exceptions[skill]) == 1, f"{target_name}/{skill}: its own use of `files` is gone"
                allowed += 1
            assert body.count("`files`") == allowed, f"{target_name}/{skill} names `files` outside the inline fallback and its known exception"

    @pytest.mark.parametrize("target_name", ["claude", "codex", "mistral"])
    def test_every_save_says_the_catalog_keeps_no_template_file(self, target_name: str) -> None:
        """Design, edit and organize end by saving the linked draft without the bundle's template files, which
        `mthds_save_method` does not take, so the saved draft reports its template missing. The catalog's save says
        so before its call; the linked save said nothing, so its report now carries the same sentence, from one
        partial both include."""
        sentence = (
            "With a `template_file`, say the catalog stores no template file yet: the draft reports it missing and runs only from this directory."
        )
        notice = (self.REPO_TEMPLATES / "skills" / "shared" / "saved-copy-notice.md.j2").read_text(encoding="utf-8")
        assert 'include "skills/shared/template-not-stored.md.j2"' in notice
        repo_root = self.REPO_TEMPLATES.parent
        config = load_target_config(repo_root / "targets", target_name)
        savers = ["pipelex-design", "pipelex-edit", "pipelex-meaning", "pipelex-organize", "pipelex-catalog"]
        rendered = render_templates(self.REPO_TEMPLATES, repo_root, config.template_vars, include_skills=savers, target_name=config.name)
        for skill in savers:
            body = next(content for path, content in rendered.items() if path.match(f"skills/{skill}/SKILL.md"))
            assert body.count(sentence) == 1, f"{target_name}/{skill}: the save does not say what it leaves out, once"
            if skill != "pipelex-catalog":
                save = next(line for line in body.splitlines() if "**Save the linked method's draft.**" in line)
                assert sentence in save and "and no template file —" in save, f"{target_name}/{skill}: the sentence is not at the save"

    def test_a_valid_verdicts_warnings_are_read_where_a_skill_reports_the_verdict(self) -> None:
        """`mthds_validate` relays a valid verdict's advisory `warnings`, a `PipeDocGen` step's template check
        among them. The skills that report a verdict read them: design, edit and meaning, which fix what they wrote,
        explain's verdict line and run's proof before spending credit. Integrate's validation is a gate it
        reports nothing of, and the save, the inputs template and organize's proof carry no such verdict, so the
        roster is pinned here, with the pointer to where a `pipelex.docgen.template_warning` is read."""
        include = "skills/shared/validate-warnings.md.j2"
        carriers = sorted(
            path.parent.name for path in (self.REPO_TEMPLATES / "skills").glob("*/SKILL.md.j2") if include in _skill_source(path.parent)
        )
        assert carriers == ["pipelex-design", "pipelex-edit", "pipelex-explain", "pipelex-meaning", "pipelex-run"]
        partial = (self.REPO_TEMPLATES / "skills" / "shared" / include.rsplit("/", 1)[1]).read_text(encoding="utf-8")
        assert "({{ shared_dir }}/writing-mthds.md#template-files) before acting on a `pipelex.docgen.template_warning`" in partial

    @pytest.mark.parametrize("skill", MCP_SKILLS)
    def test_mcp_backed_skill_includes_the_requirements_block(self, skill: str) -> None:
        body = _skill_source(self.REPO_TEMPLATES / "skills" / skill)
        assert 'include "skills/shared/mcp-requirements.md.j2"' in body

    def test_pipefunc_warning_states_the_sandbox_the_experiment_and_the_risk(self) -> None:
        """Box G: PipeFunc is warned about, never refused. The warning is written
        before any skill includes it, so the later phases only add the include."""
        body = (self.REPO_TEMPLATES / "skills" / "shared" / "pipefunc-warning.md.j2").read_text(encoding="utf-8")
        assert "sandbox with no network access" in body
        assert "still in development" in body
        assert "validates can still fail when it runs" in body


class TestPipelexRunSkill:
    """`pipelex-run` owns the run lifecycle, and the boundary is what these pin.

    A run spends the user's inference credit, so the expensive mistakes are all
    boundary mistakes: preparing inputs here instead of routing, running a
    method that was never validated, re-running a failure to see what happens,
    or losing the run id — the only handle a later session has on the run."""

    REPO_ROOT = Path(__file__).parents[2]
    TEMPLATES = REPO_ROOT / "templates" / "skills"

    @property
    def run_skill(self) -> str:
        return _skill_source(self.TEMPLATES / "pipelex-run")

    @property
    def inputs_skill(self) -> str:
        return _skill_source(self.TEMPLATES / "pipelex-inputs")

    def test_it_has_two_entries_and_names_them(self) -> None:
        body = self.run_skill
        assert "## Start a run" in body
        assert "## Follow a run" in body

    def test_the_run_id_is_reported_before_anything_else(self) -> None:
        """The id is the only durable handle on the run: a session that loses it
        before the run finishes has paid for a result nobody can fetch."""
        body = self.run_skill
        assert "**Report that id the moment it returns, before anything else.**" in body

    def test_either_target_is_validated_before_credit_is_spent(self) -> None:
        """A scaffold is a *valid* bundle and `mthds_inputs_template` answers validity
        alone, so the template call cannot stand in for validation on the by-id path:
        a stored method with pending signatures would reach the run and burn its
        implemented pipes before stopping at the one that is not. Validation now runs
        before the template call, so the order says it and the sentence that did went."""
        body = self.run_skill
        assert "Prove the target before spending credit" in body
        assert "Never run a method that did not pass." in body
        assert "the same call with `method_id` in place of `method_dir`" in body
        assert "does not stand in for it" not in body

    def test_validation_comes_before_the_inputs(self) -> None:
        """The inputs step reads which inputs are optional from the validate verdict's
        `main_pipe`, which the inputs template does not carry, so the verdict has to exist
        before the check (box E of the design behind L-260927-87d267). A dry run is the
        validation step and ends the turn, so it now stops before any input is read by the
        order alone, and the detour that sent it ahead went with the sentence saying so."""
        body = self.run_skill
        validate = body.index("### 2. Prove the target before spending credit")
        inputs = body.index("### 3. The inputs")
        assert validate < body.index("**A dry run is this step, shown.**") < inputs < body.index("Then call **`mthds_inputs_template`** once")
        assert "a dry run is step 2, shown" in body
        assert "the values step 3 settled on, verbatim" in body
        assert "goes to step 3 first" not in body
        # The dry run reads no input, so its report no longer says what the inputs still need.
        assert "Say that no model ran and nothing was spent." in body
        assert "what the inputs still need" not in body

    def test_the_bundle_sweep_excludes_the_artifact_tree(self) -> None:
        """Step 7 saves under `runs/`, an artifact keeps its filename extension, and
        the folder sends every `.mthds` file beneath the bundle that its `.gitignore`
        files leave in — so a method that emits or echoes one would submit its own output
        as source. The workshop writes a `.gitignore` of `*` into a `runs/` it creates; a
        `runs/` saved into before it did carries none, so step 2 writes one before the
        first call that reads the folder. The same sweep marks what an earlier release of
        `/pipelex-inputs` left beside the bundle (`L-261022-b695eb`), a folder nothing migrates
        since the skill stopped writing there (`L-260924-208499`): an `inputs/` beside an
        `inputs.json` holds the user's documents, and `inputs.prepared.json` the run's values,
        neither of which the membership rule keeps out on its own. Each mark
        is written only where it is missing, so a second run announces nothing and appends no
        second line, and an `inputs/` whose own `.gitignore` lacks `*` still gets the line."""
        body = self.run_skill
        assert 'include "skills/shared/validate-call.md.j2"' in body
        assert "validate_call_folder" not in body, "run passes the folder"
        mark = (
            "**first write a `.gitignore` holding `*` into each `runs/` in it that lacks one and whose folders hold `main_stuff.json`; "
            "add `*` to the `.gitignore` of each `inputs/` beside an `inputs.json`, and `/inputs.prepared.json` to the one beside that file, "
            "wherever the line is missing**,"
            " saying so, then one `mthds_validate` call on it."
        )
        step_2 = body[body.index("### 2. Prove the target before spending credit") : body.index("### 3. The inputs")]
        assert mark in step_2
        assert step_2.index(mark) < step_2.index('include "skills/shared/validate-call.md.j2"'), "the mark comes before the folder is read"

    def test_a_refused_dir_is_retried_into_the_default_folder(self) -> None:
        """`dir` is relative to the workshop's own working directory and an absolute
        path is refused before the run is read. Since `@pipelex/code-mcp` 0.18.0 an omitted
        `dir` saves into `runs/<run_id>/`, not the working directory itself, so the retry
        without it lands where step 7 would have saved, and a completed run must not
        read as a failed save."""
        body = self.run_skill
        assert "Pass `dir` only for a folder the user named, relative to that directory." in body
        # The ignore check exempts a `dir` the user named, so the fallback into `runs/<run_id>/` takes it first.
        assert ("refuses a `dir` the user named | take step 7's ignore check, then call again without it, which saves into `runs/<run_id>/`") in body
        assert "A refused `dir` is not a failed save" in body

    def test_user_values_are_laid_over_a_prepared_set(self) -> None:
        """Restating one input of a filled set is ordinary; without the merge it drops
        every other key and fails the template check as drift. A sample with an `https`
        document needs no preparation, so no prepared file exists and the base is
        `inputs.json` (`L-260927-235a99`): "prove it on the sample with the question asked
        in French" keeps the sample's document. The paid run's line names the replaced keys.
        A prepared file is written in a lab case alone since `L-260924-208499`, so only a
        lab case's is a base."""
        body = self.run_skill
        assert "laid over a current `inputs.prepared.json` in a lab case, `lab/<method>/cases/<case>/`, else over `inputs.json`" in body
        assert "replace only the keys the user named and keep every other" in body
        assert "With neither file, the request's values are the whole set." in body
        assert "With no prepared file, the request's values are the whole set." not in body
        assert "where the inputs came from and which keys the request replaced" in body

    def test_a_run_by_id_finds_its_sample_where_it_is(self) -> None:
        """The catalog never holds an `inputs.json`: a save sends `.mthds` and `.py` files
        alone, so a saved method's sample lives only in a directory on disk, the one
        `/pipelex-inputs` writes for an id or the one its link file names (`L-260927-d7c594`).
        The two are peers, since ranking them picks one sample over another in silence, and
        a run on the wrong sample is paid, so two candidates holding one is a question. The two places are
        the id's branch, so they are named in the id reference, which an id target reads at step 1, and step 3
        keeps the directory the user named, the choice and its guard."""
        body = self.run_skill
        assert (
            "For an id, in the one the user named, else where [by-id.md](references/by-id.md) says: "
            "take the one holding an `inputs.json`, and say which."
        ) in body
        assert "**When several do, ask which; never choose.**" in body
        assert "by default `./<method_id>/`" not in body
        by_id = (self.REPO_ROOT / "skills" / "pipelex-run" / "references" / "by-id.md").read_text(encoding="utf-8")
        assert ("in `./mt_abc123/`, and in any directory below the working directory whose `.pipelex/method.json` names `mt_abc123`") in by_id
        assert "The two are peers: when both hold an `inputs.json`, step 3 asks which." in by_id

    def test_a_missing_optional_input_is_not_drift_on_the_main_pipe(self) -> None:
        """The light template lists every declared input and marks none optional, so a sample
        that leaves an optional input out read as drift (`L-260927-7f577e`). The validate
        verdict's `main_pipe` says which are optional, and it is always the entry pipe's
        signature: on a pipe the user named, its flags belong to another signature, so the
        allowance stops at the main pipe until `mthds_validate` takes a `pipe_ref`."""
        body = self.run_skill
        assert (
            "the key set, where a key the inputs lack is fine when the run is on the main pipe "
            "and step 2's verdict marks it `required: false`, and per key"
        ) in body

    def test_an_enveloped_input_is_checked_by_its_content(self) -> None:
        """The `{concept, content}` envelope is a first-class form the runtime reads key by
        key, and every cookbook sample writes it, so comparing it with the light template's
        shape read it as drift (`L-260927-0e6ba4`). Its content is compared instead, where a
        native scalar's one-field content stands for the bare value the template shows; the
        clause is limited to an envelope the template does not show, since a dynamic input's
        template is the envelope itself."""
        body = self.run_skill
        assert (
            "A `{concept, content}` envelope the template does not show is checked by its `content`, "
            'a one-field `{"text": …}` standing for a bare value, and a file input'
        ) in body
        assert "is the prepare rewrite; neither is drift." in body

    def test_the_worked_examples_write_where_step_5_does(self) -> None:
        """The example is the most-copied part of a skill, so it says what step 5 does.
        Since `L-260924-208499` a method's folder gets no prepared file: the returned
        values are written over `inputs.json`, which is then run-ready as it stands, and
        only a lab case keeps `inputs.json` naming its copies with the prepared values
        beside it. An example still writing a prepared file beside a method, or still
        saying that preparation never rewrites `inputs.json`, teaches the retired layout."""
        references = self.REPO_ROOT / "pipelex-code-claude" / "skills" / "pipelex-inputs" / "references"
        texts = {"SKILL.md.j2": self.inputs_skill} | {path.name: path.read_text(encoding="utf-8") for path in sorted(references.glob("*.md"))}
        for name, text in texts.items():
            for retired in (
                "prepare never rewrites it",
                "beside an unchanged `inputs.json`",
                "leaving `inputs.json` as saved",
            ):
                assert retired not in text, f"{name} still teaches the prepared file beside a method: {retired!r}"
        assert "which is written over `inputs.json`" in texts["user-data.md"]
        assert "the run-ready list would go to `inputs.prepared.json` beside it" in texts["user-data.md"]
        assert "writes the run-ready form over `inputs.json`" in texts["synthetic.md"]

    def test_preparation_is_skipped_only_for_values_already_remote(self) -> None:
        """`data:` URLs and inline bytes are not local files but still need uploading,
        so a skip condition phrased as "no local file" blesses a set that
        `/pipelex-run` then refuses."""
        body = self.inputs_skill
        assert "**when every file-ish value is already an `http(s)` URL or a `pipelex-storage://` reference**" in body
        assert "Skip the call for the Template strategy" in body
        assert "or step 5 skipped it because nothing needed uploading" in body
        assert "no input is a local file" not in body
        assert "no value was a local file" not in body

    def test_an_earlier_prepared_file_is_deleted_before_preparing(self) -> None:
        """A skipped, declined or failed preparation writes no prepared file, and one an
        earlier pass left would still be read: `/pipelex-run` hands a not-current one back
        here, which skips again, and takes a current-looking one as run-ready. So the
        deletion comes before the pass-through skip and before the user can decline the
        upload, and after the Template strategy's skip: a template pass prepares nothing,
        and the prepared file may be the only run-ready copy of values it just replaced.
        Since `L-260924-208499` only a lab case's copies get a prepared file, so the
        deletion is theirs."""
        body = self.inputs_skill
        delete = body.index("Otherwise, for a case's copies, **first delete any `inputs.prepared.json` an earlier prepare left in `<output_dir>`**")
        assert body.index("Skip the call for the Template strategy") < delete
        assert delete < body.index("Skip the call too **when every file-ish value is already")
        assert delete < body.index("If the user declines, stop before the call")
        errors = (Path(__file__).parents[2] / "pipelex-code-claude" / "skills" / "pipelex-inputs" / "references" / "prepare-errors.md").read_text(
            encoding="utf-8"
        )
        assert "the skill's step 5 deleted any earlier one before the call" in errors

    def test_a_list_input_keeps_its_files_in_a_directory_of_its_own(self) -> None:
        """An indexed list item `photo_1.png` is also the copy of a scalar input called
        `photo_1`, a list file kept under its own name `invoice.pdf` is also the copy of
        an input called `invoice`, and a renamed duplicate `shoe_1.jpg` is also a real
        file of that name: each time one file silently replaces another and two values
        upload the same bytes. A directory per list input, its files named by position,
        leaves no name two values can share — and a worked example is what a model
        copies, so none of them may show a list flat under `inputs/`."""
        references = Path(__file__).parents[2] / "pipelex-code-claude" / "skills" / "pipelex-inputs" / "references"
        user_data = (references / "user-data.md").read_text(encoding="utf-8")
        synthetic = (references / "synthetic.md").read_text(encoding="utf-8")
        assert "A list input's files go in a directory named after the input, each named by its position" in user_data
        assert "`<tmp>/<input_variable>/1.<ext>`" in synthetic
        for text in (user_data, synthetic):
            assert "`<input_variable>_1.<ext>`" not in text
            assert not re.search(r"\[\s*\"inputs/[^/\"]+\"", text), "a list example puts its files flat under inputs/"

    def test_a_case_s_copy_is_never_linked(self) -> None:
        """The reference used to offer a symlink beside a copy in the bundle's folder, which the
        workshop refuses as a method's folder (`pipelex-code-mcp`, SPEC.md, "The method folder"). Since
        `L-260924-208499` only a lab case gets copies, and a link there names a path on this machine,
        so the case would not run from another clone. A link an earlier preparation left behind is
        replaced by a copy of its target."""
        user_data = (Path(__file__).parents[2] / "pipelex-code-claude" / "skills" / "pipelex-inputs" / "references" / "user-data.md").read_text(
            encoding="utf-8"
        )
        assert "or symlink" not in user_data
        assert "**Never link it there**: a link names a path on this machine, which no other clone holds." in user_data
        assert "A link an earlier preparation left in `inputs/` is replaced by a copy of the file it points to, under the same name" in user_data
        assert "calls `mthds_prepare_inputs` with the same `method_dir` and these `inputs`" in user_data

    def test_the_offer_names_whichever_file_the_run_reads(self) -> None:
        """No prepared file is written when nothing needed uploading, so an offer that
        hard-codes `inputs.prepared.json` names a file that is not there."""
        body = self.inputs_skill
        assert "`inputs.prepared.json` where prepare wrote one, else `inputs.json`" in body

    def test_it_routes_a_failure_and_never_bisects(self) -> None:
        body = self.run_skill
        assert "never bisected" in body or "never bisects" in body
        assert "Per-pipe bisection is not this skill's" in body
        assert "Do not re-run a failed method with altered inputs" in body
        assert "`run_error` **verbatim**" in body

    def test_a_stuck_run_is_named_rather_than_waited_on(self) -> None:
        """A durable run sitting in RUNNING with no error may be a workflow task that
        failed out of sight — waiting on one cost a project hours — but the status cannot
        tell it from a slow run, so the skill stops waiting and reports rather than diagnoses."""
        body = self.run_skill
        assert "a workflow task that failed out of sight" in body
        assert "stop waiting" in body

    def test_it_prepares_nothing_and_routes_instead(self) -> None:
        body = self.run_skill
        assert "Do not prepare inputs here." in body
        assert "inputs.prepared.json" in body, "the run reads the prepared file; it does not write one"

    def test_every_completed_run_is_saved_whole(self) -> None:
        """A run whose output references no stored file used to leave nothing on disk,
        and a model asked for the results as files retyped them (the proof lab of
        2026-09-24). `mthds_download_artifacts` now writes the whole output as
        `main_stuff.json` into `runs/<run_id>/` by default, so step 7 saves every
        completed run with the run id alone and passes no `dir` of its own."""
        body = self.run_skill
        assert "save the run, file or no file" in body
        assert "with the run id alone writes the output as `main_stuff.json`" in body
        assert "into `runs/<run_id>/` under the workshop's working directory" in body
        assert 'dir: "runs/<run_id>"' not in body, "the default folder is the tool's; the skill no longer passes it"
        assert "report the paths the tool returns" in body
        assert '**"save run X"**' in body
        assert "download the files from run X" not in body

    @pytest.mark.parametrize("target_name", ["claude", "codex", "mistral"])
    def test_the_run_tools_left_pipelex_inputs(self, target_name: str) -> None:
        """The four run tools are pipelex-run's. A rendered pipelex-inputs that
        still declares them would let it run a method behind the hand-off."""
        config = load_target_config(self.REPO_ROOT / "targets", target_name)
        rendered = render_templates(
            self.REPO_ROOT / "templates",
            self.REPO_ROOT,
            config.template_vars,
            include_skills=["pipelex-inputs", "pipelex-run"],
            target_name=config.name,
        )
        inputs = next(content for path, content in rendered.items() if path.match("skills/pipelex-inputs/SKILL.md"))
        run = next(content for path, content in rendered.items() if path.match("skills/pipelex-run/SKILL.md"))
        for tool in ("mthds_run", "mthds_run_status", "mthds_run_results", "mthds_download_artifacts"):
            assert f"{CLAUDE_TOOL_PREFIX}{tool}" not in inputs, f"{target_name}: pipelex-inputs still declares {tool}"
        assert f"`{config.template_vars['skill_prefix']}pipelex-run`" in inputs, f"{target_name}: pipelex-inputs must hand the run over"
        if target_name == "claude":
            for tool in ("mthds_run", "mthds_run_status", "mthds_run_results", "mthds_download_artifacts"):
                assert f"{CLAUDE_TOOL_PREFIX}{tool}" in run, f"{target_name}: pipelex-run must declare {tool}"

    def test_prepare_writes_over_inputs_json_and_a_case_keeps_its_source(self) -> None:
        """The prepared file kept `inputs.json` readable with local paths, and was gitignored
        for its references, scoped to one organization on one plane. Since `L-260924-208499`
        a method's folder gets no prepared file: the references go into `inputs.json`, which
        then works only inside the organization that uploaded its files, a trade-off the
        design accepts. A lab case keeps the old split, since its `inputs.json` names the
        copies so that the case runs from any clone."""
        body = self.inputs_skill
        assert "**write the returned `inputs` over `<output_dir>/inputs.json`**" in body
        assert "leaving `inputs.json` and the copies exactly as they are" in body
        assert "no envelope, no hash and no sidecar" in body
        # A case's prepared file carries every value of its `inputs.json` word for word, so it takes the shared
        # ignore procedure, second check and tracked-path guard included, rather than a rule of step 5's own.
        assert (
            "{% set git_ignore_paths %}`inputs.json` when a value holds a file's text, a case's copies before writing them "
            "and its `inputs.prepared.json` before step 5's call{% endset -%}"
        ) in body
        assert "`inputs.json` or `inputs.prepared.json`, anchored with a leading `/`,{% endset -%}" in body
        assert "add `inputs.prepared.json` to the nearest `.gitignore`" not in body

    def test_design_points_at_the_run_without_running(self) -> None:
        design = _skill_source(self.TEMPLATES / "pipelex-design")
        assert "`{{ skill_prefix }}pipelex-run` runs the method" in design
        assert f"{CLAUDE_TOOL_PREFIX}mthds_run" not in design


class TestPipelexCatalogSkill:
    """`pipelex-catalog` owns every gesture between a bundle directory and the
    organization's catalog, and the expensive mistakes are all irreversible ones.

    Since the drafts campaign (`L-261007-6deb87`) a save writes the method's
    draft, which callers of the bare id do not run, so it needs no confirmation;
    a publish makes the draft the version every caller of the bare id runs, and
    a published version is never taken back, so it is made only on the user's
    request. A save over a draft it never saw, or one carrying a `.py` file that
    is not the method's, still cannot be taken back. The pull is the same hazard
    pointing the other way: it writes into a directory the user is standing in."""

    REPO_ROOT = Path(__file__).parents[2]
    TEMPLATES = REPO_ROOT / "templates" / "skills"

    @property
    def catalog_skill(self) -> str:
        return _skill_source(self.TEMPLATES / "pipelex-catalog")

    def catalog_reference(self, name: str) -> str:
        """A branch the size diet moved out of `SKILL.md`, read on its condition."""
        return (self.REPO_ROOT / "skills" / "pipelex-catalog" / "references" / name).read_text(encoding="utf-8")

    def test_it_has_the_three_gestures_and_names_them(self) -> None:
        body = self.catalog_skill
        assert "## List and find" in body
        assert "## Save" in body
        assert "## Pull" in body

    def test_the_publish_line_says_a_publish_is_a_deployment(self) -> None:
        """Box Q's one non-optional sentence, moved from the save to the publish by the
        drafts campaign. A publish reaches production call sites on their next call and is
        never taken back, so a user who was not told that cannot have consented to it."""
        body = self.catalog_skill
        assert (
            "This is a deployment: every caller of the bare id, a production call site included, "
            "runs it from its next call, and a published version is never taken back."
        ) in body
        assert "the user's request is the consent" in body
        assert "This is a deployment: every caller of that id" not in body, "a save is no longer a deployment"

    def test_it_saves_freely_and_publishes_only_on_request(self) -> None:
        """A save writes the draft, so it needs no confirmation and other skills may make one;
        a publish is the deployment, so it waits for the user's request, and the description
        says so too, since that is what a host reads before the body."""
        body = self.catalog_skill
        assert "**A save writes the draft and needs no confirmation; a publish is made only when the user asks for one**" in body
        assert "**Publish only when the user asks for a publish**" in body
        assert "this skill publishes only when the user asks" in body
        assert "**A save is never proposed as a side effect of other work**" not in body
        assert "never saves on its own initiative" not in body

    def test_it_takes_no_verdict_of_its_own(self) -> None:
        """`mthds_save_method` reads, validates and saves in one call, and since the drafts
        campaign it stores an invalid bundle as the draft with the verdict beside it, while a
        publish answers its own verdict. The question `mthds_validate` used to answer here,
        *would this save?*, no longer has an answer other than yes, so the tool went."""
        body = self.catalog_skill
        assert "mthds_validate" not in body
        assert "would this save" not in body

    def test_an_invalid_bundle_is_a_verdict_and_not_an_error(self) -> None:
        """A draft is work in progress, so the workshop saves an invalid bundle all the same
        and a publish is where validity is required."""
        body = self.catalog_skill
        assert "a **produced verdict**, not an error: the save stored the draft anyway, and the publish published nothing" in body
        assert "A **valid bundle with pending signatures is saved**" in body

    def test_the_bundle_sweep_excludes_the_artifact_tree(self) -> None:
        """`/pipelex-run` saves artifacts under `runs/` and an artifact keeps its
        extension, so a method that emits or echoes a `.mthds` file would otherwise
        have its own output saved to the catalog as part of its source."""
        body = self.catalog_skill
        assert 'include "skills/shared/validate-call.md.j2"' in body
        assert "{% set validate_call_folder = false %}" in body, "the save takes no folder, so the catalog lists the files"
        assert "validate_call_file_set" not in body, "catalog submits the shared file set, runs/ exclusion included"
        partial = (self.REPO_ROOT / "templates" / "skills" / "shared" / "validate-call.md.j2").read_text(encoding="utf-8")
        assert "except anything under a `runs/` directory" in partial
        assert "root file first" in body

    def test_a_save_takes_the_path_form_and_an_unlinkable_one_waits_for_a_yes(self) -> None:
        """The workshop writes `pipelex-method.json` only beside a `{ path }` root file
        (`pipelex-code-mcp`, `src/capabilities/catalog-write.ts`, `linkDirectoryOf`), and
        `link_dir` is bounded by the same working directory as a path is. So a method
        created from inline files is linked to nothing, and the directory's next save
        creates a second one, which only an admin can delete. The skill says it through
        the include's parameter rather than a pasted variant of the convention."""
        body = self.catalog_skill
        assert "{% set validate_call_inline %}" in body
        assert "**a save takes the path form**" in body
        assert "read [link-file.md](references/link-file.md) before offering to save inline, which waits for the user's yes" in body
        assert "Never pass `link_dir`" in body
        link_file = self.catalog_reference("link-file.md")
        assert "Say that this session cannot write the link, and what that costs" in link_file
        assert "Save inline only on the user's yes." in link_file
        # The update arm too: an inline update leaves the link's `synced_updated_at` behind the catalog, so the
        # directory's next save is refused at `expected_updated_at`, a conflict with this session's own save.
        assert "after an update, the next save from here is refused as a conflict with this one" in link_file

    def test_an_inline_update_carries_the_link_s_token_by_hand(self) -> None:
        """The workshop sends the link's token only beside a `{ path }` root file (`linkDirectoryOf`
        answers nothing for inline files, so `draftTokenOf` finds no link), which makes an inline update
        last-writer-wins. So that one save passes `synced_updated_at` itself, and is never made from a
        link recording a pulled version, which would restore it unasked."""
        body = self.catalog_skill
        assert "an inline update loses the guard against a newer draft" in body
        assert "**Never pass its `synced_updated_at` or its `name`** unless a reference says to" in body
        link_file = self.catalog_reference("link-file.md")
        assert "pass the link's `synced_updated_at` as `expected_updated_at` yourself" in link_file
        assert "Never save inline from a link recording a `synced_version`" in link_file

    def test_a_conflict_with_this_session_s_own_save_is_not_called_somebody_else_s(self) -> None:
        """A save whose link write failed, an inline one always, leaves the link's sync time behind the
        catalog, so the next save from the directory is refused as though somebody had saved over the
        method. The reference recognises the case by the stored `updated_at` this session's own save
        reported, says so, and carries the save on with that `updated_at` as the expectation; step 5
        names the cure for the stale link, a pull into the same directory, rather than a bare save again."""
        conflict = self.catalog_reference("conflict.md")
        own = conflict.split("**Then, is it this session's own save?**", 1)[1].split("\n\n", 1)[0]
        assert "Only for a link that records no `synced_version`" in own
        assert "never say that somebody saved over the method" in own
        assert "with `expected_updated_at` set to that stored `updated_at`" in own
        assert "relaunched from a directory holding the bundle" in own
        # A pulled version is recognised first: its refusal names the link's token, which can equal this
        # session's own last save, and the own-save branch would then restore the version unasked.
        assert (
            conflict.index("**First, does the directory hold a pulled version?**")
            < conflict.index("**Then, is it this session's own save?**")
            < conflict.index("somebody saved over the draft")
        )
        body = self.catalog_skill
        assert "unless it finds this session's own save, give the user the timestamps" in body
        link_file = self.catalog_reference("link-file.md")
        assert "a pull of this method's draft into this directory rewrites the link alone while the files still match what was saved" in link_file
        assert "fix whatever blocked the write and save again" not in body + link_file

    def test_python_is_chosen_and_never_swept(self) -> None:
        """The workshop gates on the `.py` extension and on bundle containment and
        nothing else, so which files are the method's is this skill's judgement —
        and a file sent by mistake is uploaded to the organization's catalog."""
        body = self.catalog_skill
        assert "which `.py` files are the method's is this skill's judgement, not the tool's**" in body
        assert "**A bundle with no `PipeFunc` sends no `python` at all**" in body
        assert "do not sweep the directory" in body
        assert "sending `[]` clears them" in body

    def test_a_conflict_stops_with_both_timestamps_and_picks_neither_way(self) -> None:
        body = self.catalog_skill
        assert "**Never choose between them.**" in body
        assert "both timestamps" in body
        conflict = self.catalog_reference("conflict.md")
        assert "on an explicit yes and nothing less" in conflict
        assert "the user's to remove once the comparison is done" in conflict, "the skill takes nothing off disk but a dead link"

    def test_the_pull_refusals_are_relayed_and_overwrite_needs_a_yes(self) -> None:
        """The link records no hashes, so a pull into a linked directory cannot tell
        whose change it is looking at. `overwrite: true` is the caller's assertion
        that the user was asked, and nothing else makes it true."""
        body = self.catalog_skill
        assert "**Ask the user**, showing both timestamps, and only on an explicit yes call again with `overwrite: true`" in body
        assert "the difference is local work this directory never saved" in body
        assert "every refusal writes nothing at all" in body

    def test_the_pull_uses_the_written_arm_and_leaves_the_inline_one_to_explain(self) -> None:
        body = self.catalog_skill
        assert "Always use the **written arm**" in body
        assert "{{ skill_prefix }}pipelex-explain" in body

    def test_unmanaged_files_are_named_and_never_deleted(self) -> None:
        """A pull writes what the catalog holds now; it does not make the directory
        match it. Nothing on hand tells a file the catalog dropped from one the user
        keeps beside the method, and deleting on that guess is unrecoverable."""
        body = self.catalog_skill
        assert "**delete nothing**" in body
        assert "`unmanaged_truncated`" in body

    def test_a_create_is_never_retried_after_a_transport_fault(self) -> None:
        """`POST /v1/methods` honours an idempotency key that the SDK cannot send
        yet, so a retry whose first response was lost mints a second method — and
        delete is admin-only, so nobody can remove it."""
        body = self.catalog_skill
        assert "**does not retry.**" in body
        assert "list the catalog first" in body

    def test_it_writes_no_file_itself(self) -> None:
        """The link file is the workshop's, because the workshop is the only party
        that knows which API host it talks to. A hand-written one records the wrong
        host and makes an unknown id undiagnosable."""
        body = self.catalog_skill
        assert "**This skill writes no file itself.**" in body
        assert "Never hand-write or hand-edit a link file." in body

    def test_delete_is_named_as_the_studio_s_gesture(self) -> None:
        body = self.catalog_skill
        assert "name the Pipelex Studio: deletion" in body
        assert "deletion is admin-only on the platform and erases every run the method produced" in body

    def test_the_file_based_skills_may_save_a_draft_and_never_publish(self) -> None:
        """Box Q, amended by the drafts campaign: design, edit, meaning and organize end by saving the
        linked method's draft, so each declares the save tool; the publish and the pull stay
        the catalog's, so none declares those."""
        for skill in ("pipelex-design", "pipelex-edit", "pipelex-meaning", "pipelex-organize"):
            body = _skill_source(self.TEMPLATES / skill)
            assert f"{CLAUDE_TOOL_PREFIX}mthds_save_method" in body, f"{skill} must declare the save tool"
            assert "mthds_publish_method" not in body, f"{skill} must not declare the publish tool"
            assert "mthds_get_method" not in body, f"{skill} must not declare the get tool"
        for skill in ("pipelex-design", "pipelex-edit"):
            body = _skill_source(self.TEMPLATES / skill)
            assert "{{ skill_prefix }}pipelex-catalog" in body, f"{skill} must point at the catalog skill"

    def test_the_python_rule_reads_function_name_as_an_import_path(self) -> None:
        """Since MTHDS standard 7.0.0 and the pipelex release that retired the function
        registry, `function_name` is the function's import path from the method's root,
        so its module path names the file to send. The catalog still stores no `.py`
        file in a subdirectory, which the reference says before a save is refused, and
        the helpers a module imports still go with it, since `python` replaces rather
        than merges."""
        python = self.catalog_reference("python.md")
        assert "**A `function_name` names its module.**" in python
        assert "**The catalog stores no `.py` file in a subdirectory yet**" in python
        assert "every file of the directory it imports from" in python
        for text in (self.catalog_skill, python):
            assert "flat, process-wide function registry" not in text, "the registry reading is retired and must not come back"
            assert "never an import path" not in text, "the registry reading is retired and must not come back"

    def test_a_problem_at_method_id_is_not_read_as_an_unknown_id(self) -> None:
        """A rejected payload, an organization-context failure, a version suffix and the
        workshop's own refusal when the link names another method all land on the same
        id. Reading the location alone removes a good `pipelex-method.json` and mints a
        duplicate nothing in this plugin can delete, so the reference reads the code."""
        unknown_id = self.catalog_reference("unknown-id.md")
        assert "**the problem's `code` tells them apart**, never its location or its wording" in unknown_id
        assert "Only `pipelex.catalog.not_found` whose `params.resource` is `method` is a miss" in unknown_id
        assert "`client.target_exists` at `method_id`" in unknown_id
        assert "**A version suffix is refused there, as `version_suffix`, and is not a miss.**" in unknown_id
        assert "report the miss **with the `api_host` the link file records**" in unknown_id
        assert "read [unknown-id.md](references/unknown-id.md) before concluding anything" in self.catalog_skill

    def test_the_landing_path_is_stated_relative_to_the_workshop(self) -> None:
        """`output_dir` resolves against the workshop's working directory, not the
        session's, and a path inside the workshop is legal wherever it points — so
        the rule has to name the root it is measured from."""
        body = self.catalog_skill
        assert "relative to the workshop's own working directory**" in body

    def test_the_catalog_name_becomes_one_directory_segment(self) -> None:
        """A catalog name is unvalidated free text at every layer. Spelled into
        `methods/<name>/` verbatim, `../../src` resolves inside the workshop root,
        where the containment check still passes."""
        body = self.catalog_skill
        assert "**A name never contributes a path**" in body
        assert "ask the user for the directory name" in body

    def test_the_pull_stops_on_a_method_app(self) -> None:
        """`npm run add-method` writes the action trio, the narrower and the registry
        entry around the bundle, so a plain write leaves the app unable to see it.
        The pull mirrors the stop `/pipelex-design` already makes. Both name the npm
        script, never the make target, which a Windows machine without make cannot run."""
        body = self.catalog_skill
        assert "npm run add-method" in body
        assert "make add-method" not in body
        design = _skill_source(self.TEMPLATES / "pipelex-design")
        assert "npm run add-method" in design, "the pull mirrors design's stop, so design must still carry it"
        assert "make add-method" not in design
        for text in (body, design):
            assert "add-method --" not in text, "PowerShell can drop a `--` before npm's shim sees it"

    def test_a_failed_link_write_is_never_reported_as_unlinked(self) -> None:
        """The workshop distinguishes linked-but-stale from genuinely-unlinked, and
        telling a still-linked directory it is unlinked advises passing a `method_id`
        by hand — which is how the wrong method gets overwritten."""
        body = self.catalog_skill
        assert "**Never tell this directory it is unlinked** unless the tool says no link survives" in body
        assert "on `written: false`, read [link-file.md](references/link-file.md) before saying anything about the link" in body
        link_file = self.catalog_reference("link-file.md")
        assert "**Linked but stale**" in link_file
        assert "**Rewritten by another call**" in link_file
        assert "**Genuinely unlinked**" in link_file
        # The workshop's save also answers that the link cannot be read, which refuses every save from the
        # directory until the user repairs or removes it.
        assert "**Unreadable**" in link_file

    def test_a_save_sends_neither_the_link_s_token_nor_its_name(self) -> None:
        """The workshop reads the link's token itself and treats an explicit one as the
        caller's informed decision, so passing `synced_updated_at` by hand turns a save from
        a directory holding a pulled version into an unconfirmed restore; and the link's
        `name` may predate a rename made in the Studio. The forced save of the conflict
        reference passes the draft's current token, which the refusal names, so the
        platform's compare-and-swap still holds; it never omits the token."""
        body = self.catalog_skill
        assert "**Never pass its `synced_updated_at` or its `name`**" in body
        assert "keep the `name` it records" not in body
        conflict = self.catalog_reference("conflict.md")
        assert "the same call with `expected_updated_at` set to the draft's current `updated_at`" in conflict
        assert "`expected_updated_at` omitted" not in conflict
        assert "**The name goes with it**" not in conflict
        assert "no compare-and-swap" not in conflict

    def test_a_pulled_version_is_restored_only_on_request(self) -> None:
        """A pull of `mt_…@<n>` records the version in the link, and saving from there
        replaces the draft with it. The workshop refuses that save without a token; the
        reference makes the restore only on the user's request, and sends the version's
        Python, since an omitted `python` keeps the draft's."""
        conflict = self.catalog_reference("conflict.md")
        assert "**First, does the directory hold a pulled version?**" in conflict
        assert "made only on the user's request or an explicit yes" in conflict
        # The token is the draft as the version pull found it, so a draft saved since refuses the restore;
        # before a requested restore there is no refusal to take one from.
        assert "with `expected_updated_at` set to the `updated_at` the version pull reported" in conflict
        assert "Never take the draft's current `updated_at` for a restore before that refusal" in conflict
        assert "`python` as the version's `.py` files, or `[]` when it has none" in conflict
        assert "read [conflict.md](references/conflict.md) first" in self.catalog_skill

    def test_a_pulled_version_s_local_edits_are_never_overwritten_in_passing(self) -> None:
        """The workshop's draft pull writes over a pulled version's untouched files and refuses one
        edited since, so the way forward that pulls the draft back must not read as harmless, and the
        refusal is never answered with `overwrite: true` unless the user is told the edits are lost."""
        conflict = self.catalog_reference("conflict.md")
        assert "refuses a file edited since the version pull" in conflict
        assert "never answer that refusal with `overwrite: true` without saying the edits are lost" in conflict
        assert "which writes over the version's files freely" not in conflict

    def test_a_save_s_miss_is_checked_against_a_read(self) -> None:
        """A platform older than drafts serves no draft save, and its refusal reads like an unknown id;
        offering to unlink and create would mint a duplicate and lose the link to the real method."""
        unknown = self.catalog_reference("unknown-id.md")
        assert "**A save's miss is checked against a read first.**" in unknown
        assert unknown.index("**A save's miss is checked against a read first.**") < unknown.index("offer to save the directory as a **new** method")

    def test_a_publish_takes_a_token_the_user_has_seen(self) -> None:
        """`mthds_publish_method` refuses a draft that moved since its token, so the token is
        what proves the user saw what is published: a save's or a draft pull's, never a
        version pull's, which carries the draft's token without its content, and never the
        one a refusal names."""
        body = self.catalog_skill
        assert "**Publish the draft the user has seen.**" in body
        assert "never a version's" in body
        # With no linked directory, the draft is read inline rather than pulled, so a publish by id writes
        # nothing into the project; the user is told what the draft holds before it is published.
        assert "read its draft with `mthds_get_method` without `output_dir`, tell the user what it holds" in body
        assert "**never under the token the refusal names**" in body

    def test_a_refused_publish_is_routed_by_its_reason(self) -> None:
        """`mthds_publish_method` refuses with `reason: invalid`, carrying `validation_errors[]`, or
        `reason: not_runnable`, a valid draft with pending signatures and no errors to report; the
        second is design work, not an invalid save's fix."""
        body = self.catalog_skill
        assert "`invalid` is routed as an invalid save is" in body
        assert "`not_runnable` names the signatures `{{ skill_prefix }}pipelex-design` finishes" in body

    def test_publishing_to_github_is_named_as_another_gesture(self) -> None:
        """Decision box 3 of the drafts campaign: "publish" names the catalog's gesture, and
        giving a method a GitHub address is "publishing to GitHub", which no skill here
        performs, so a user who asks to publish is never sent to a skill that would ask
        them for an address instead."""
        body = self.catalog_skill
        assert "publishing to GitHub is another gesture, which no skill here performs" in body
        assert "`/pipelex-integrate` publishes" not in body

    @pytest.mark.parametrize("target_name", ["claude", "codex", "mistral"])
    def test_the_catalog_tools_are_declared_and_nothing_that_writes_files_is(self, target_name: str) -> None:
        """Pre-approval, not restriction: an unlisted tool still asks, so the narrow
        set is what makes a write in this skill stop for the user. A bare `Bash`
        defeats that on its own — `cat > pipelex-method.json` needs no `Write` — so
        the only command pre-approved here is the read-only one the skill runs
        unprompted."""
        config = load_target_config(self.REPO_ROOT / "targets", target_name)
        rendered = render_templates(
            self.REPO_ROOT / "templates",
            self.REPO_ROOT,
            config.template_vars,
            include_skills=["pipelex-catalog"],
            target_name=config.name,
        )
        body = next(content for path, content in rendered.items() if path.match("skills/pipelex-catalog/SKILL.md"))
        if target_name == "claude":
            for tool in ("mthds_list_methods", "mthds_save_method", "mthds_publish_method", "mthds_get_method"):
                assert f"{CLAUDE_TOOL_PREFIX}{tool}" in body, f"{target_name}: pipelex-catalog must declare {tool}"
            assert "mthds_validate" not in body, f"{target_name}: a save returns its own verdict"
            frontmatter = body.split("---")[1]
            assert "- Write" not in frontmatter, "a skill that writes no file pre-approves no writer"
            assert "- Edit" not in frontmatter, "a skill that writes no file pre-approves no editor"
            assert "- Bash(git status:*)" in frontmatter, "the one command the skill runs unprompted is the only Bash it pre-approves"
            assert "- Bash\n" not in frontmatter, "a bare Bash entry pre-approves the very write this skill promises will stop"
            assert "- Read" in frontmatter
        else:
            assert "allowed-tools" not in body, f"{target_name}: allowed-tools is a Claude field"


class TestVibeMcpFragment:
    """The Vibe target ships the workshop launcher as the `[[mcp_servers]]` entry the user appends.

    Vibe starts a server its plugin declares in the plugin's own directory, where the workshop would
    refuse every file of the project, so the launcher lives in the user's configuration instead. These
    tests render the real template with the real target variables and read the result the way Vibe
    does: as TOML holding one stdio server entry.
    """

    REPO_ROOT = Path(__file__).parents[2]

    def _render(self, target_name: str) -> dict[Path, str]:
        config = load_target_config(self.REPO_ROOT / "targets", target_name)
        return render_templates(self.REPO_ROOT / "templates", self.REPO_ROOT, config.template_vars, include_skills=[], target_name=config.name)

    def _fragment(self) -> str:
        return self._render("mistral")[self.REPO_ROOT / "mcp" / "vibe-mcp.toml"]

    def test_fragment_declares_the_launcher_from_defaults(self) -> None:
        config = load_target_config(self.REPO_ROOT / "targets", "mistral")
        mcp_server = config.template_vars["mcp_server"]
        assert isinstance(mcp_server, dict)
        servers = tomllib.loads(self._fragment())["mcp_servers"]
        assert len(servers) == 1
        server = servers[0]
        assert server["name"] == LOCAL_MCP_SERVER_NAME
        assert server["transport"] == "stdio"
        assert server["command"] == [mcp_server["command"]]
        assert server["args"] == mcp_server["args"]
        assert "npx -y @pipelex/code-mcp@latest" == " ".join([*server["command"], *server["args"]])

    def test_a_launcher_path_holding_a_space_stays_one_word(self) -> None:
        """Vibe splits a string command with `shlex`, so the fragment renders it as a one-element list (L-260912-0d6469)."""
        config = load_target_config(self.REPO_ROOT / "targets", "mistral")
        launcher: dict[str, object] = {"command": "/opt/Node JS/bin/node", "args": ["/opt/pipelex mcp/main.js"]}
        template_vars: dict[str, TemplateVarValue] = {**config.template_vars, "mcp_server": launcher}
        rendered = render_templates(self.REPO_ROOT / "templates", self.REPO_ROOT, template_vars, include_skills=[], target_name=config.name)
        server = tomllib.loads(rendered[self.REPO_ROOT / "mcp" / "vibe-mcp.toml"])["mcp_servers"][0]
        assert server["command"] == ["/opt/Node JS/bin/node"]
        assert server["args"] == ["/opt/pipelex mcp/main.js"]

    def test_fragment_carries_no_key(self) -> None:
        """The workshop reads the key its login saved in ~/.pipelex/.env, so the entry has no `env` table to paste one into."""
        server = tomllib.loads(self._fragment())["mcp_servers"][0]
        assert "env" not in server
        assert "`npx -y @pipelex/code-mcp@latest login` saves in ~/.pipelex/.env" in self._fragment()

    def test_fragment_outlasts_the_cold_npx_spawn(self) -> None:
        """Vibe's default startup timeout is 10 s and a first-ever npx spawn takes longer."""
        assert tomllib.loads(self._fragment())["mcp_servers"][0]["startup_timeout_sec"] > 10

    # The shape Vibe 2.26.1's first run writes, cut to what matters here: bare keys first, an inline
    # empty `mcp_servers`, then tables (`tomli_w.dumps(vibe.core.config.vibe_schema.create_default_config())`).
    VIBE_DEFAULT_CONFIG = 'active_model = "devstral-2"\nmcp_servers = []\nconnectors = []\n\n[session_logging]\nenabled = true\n'

    def test_fragment_installs_into_a_default_vibe_config_only_after_deleting_the_inline_array(self) -> None:
        """Appended to a fresh Vibe config as is, the fragment is invalid TOML and Vibe cannot start; with the
        `mcp_servers = []` line deleted it loads, and every top-level setting stays top-level. The fragment
        carries that step, the duplicate-name one, and the command that appends it to the end of the file.
        It starts with a blank line, so it never joins the last line of a file that lacks a final newline."""
        body = self._fragment()
        assert body.startswith("\n")
        with pytest.raises(tomllib.TOMLDecodeError):
            tomllib.loads(self.VIBE_DEFAULT_CONFIG + body)
        installed = tomllib.loads(self.VIBE_DEFAULT_CONFIG.replace("mcp_servers = []\n", "") + body)
        assert installed["active_model"] == "devstral-2"
        assert installed["connectors"] == []
        assert [server["name"] for server in installed["mcp_servers"]] == [LOCAL_MCP_SERVER_NAME]
        assert "delete the `mcp_servers = []` line" in body
        assert "refuses two servers of the same name" in body
        assert 'cat <this file> >> "${VIBE_HOME:-$HOME/.vibe}/config.toml"' in body
        assert body.index("delete the `mcp_servers = []` line") < body.index("cat <this file>"), "the deletions come before the append"
        assert "merges with a trusted project's .vibe/config.toml" in body

    def test_the_hook_ships_in_the_plugin_hooks_file(self) -> None:
        """Vibe 3.0.4 and later run a native plugin's `ai.mistral.vibe/hooks.toml`, so the hook is the plugin's own: one
        `post_tool` hook, not strict, whose command names its interpreter and the plugin root the shell expands."""
        rendered = self._render("mistral")
        assert self.REPO_ROOT / "hooks" / "vibe-hooks.toml" not in rendered
        body = rendered[self.REPO_ROOT / "ai.mistral.vibe" / "hooks.toml"]
        hooks = tomllib.loads(body)["hooks"]
        assert len(hooks) == 1
        hook = hooks[0]
        assert hook["name"] == "check-mthds"
        assert hook["type"] == "post_tool"
        assert hook["match"] == "re:^(edit|write_file)$"
        assert hook["strict"] is False
        assert hook["timeout"] == 15.0
        assert hook["command"] == 'bash "${PLUGIN_ROOT}"/hooks/check-mthds-vibe.sh --plugin-hook'
        assert "pipelex-code:check-mthds" in body, "the comment names the hook as Vibe lists it"

    def test_the_vibe_manifest_base_declares_the_extension_the_hooks_file_needs(self) -> None:
        """Vibe reads a plugin's hooks file only when its manifest declares the `ai.mistral.vibe` extension."""
        base = json.loads((self.REPO_ROOT / ".vibe-plugin" / "plugin-base.json").read_text(encoding="utf-8"))
        assert base["extensions"] == {"ai.mistral.vibe": {"schemaVersion": 1}}

    @pytest.mark.parametrize("target_name", ["claude", "codex"])
    def test_plugin_targets_do_not_ship_the_fragment(self, target_name: str) -> None:
        rendered = self._render(target_name)
        assert not any(path.name == "vibe-mcp.toml" for path in rendered)


class TestPipelexInputsSizeLimitDiscipline:
    """Pin the terminal oversized-asset branch and its propagation.

    The skill is executable guidance, so these assertions protect the exact
    behavioral boundary: size rejection stops, while an unreadable path may be
    corrected without changing the selected asset.

    The size diet (L-260923-a9bdfe, phase 3) split the two halves by what a
    model must have read before it acts. The file-fidelity rule is a guard — a
    derived file uploaded in place of the user's is silently wrong — so it stays in
    `SKILL.md`, once, at the prepare step. The failure branches announce themselves
    by the error, so they moved to `references/prepare-errors.md`, which the stop
    table points at, keyed on the problem's `code`.
    """

    REPO_ROOT = Path(__file__).parents[2]
    TEMPLATE = REPO_ROOT / "templates" / "skills" / "pipelex-inputs" / "SKILL.md.j2"
    REFERENCE = REPO_ROOT / "pipelex-code-claude" / "skills" / "pipelex-inputs" / "references" / "prepare-errors.md"
    SIZE_BRANCH = "## `upload_too_large`: a file over the storage size limit"
    NON_SIZE_BRANCH = "## A file the walk could not read or take"
    GUARDRAILS = (
        "A preflight size check may inform the report, but it is never a reason to transform, derive, or substitute the asset",
        "Do not compress, optimize, re-encode, resize, downsample, split, truncate, extract pages or content, or convert it",
        "Do not replace it with synthetic data, a public sample, another local file, or any derived file",
        "The same prohibition applies after an upload failure.",
        "Never retry preparation with altered or substitute content to evade a storage limit",
    )

    @property
    def inputs_skill(self) -> str:
        return self.TEMPLATE.read_text(encoding="utf-8")

    @property
    def reference(self) -> str:
        return self.REFERENCE.read_text(encoding="utf-8")

    def test_size_limit_is_terminal_without_asset_or_input_mutation(self) -> None:
        body = self.inputs_skill
        for guardrail in self.GUARDRAILS:
            assert guardrail in body

        size_branch = self.reference.split(self.SIZE_BRANCH, maxsplit=1)[1].split(self.NON_SIZE_BRANCH, maxsplit=1)[0]
        assert "This is a terminal branch for the current preparation attempt." in size_branch
        assert "`client.argument_invalid` at `inputs` whose `params.reason` is `upload_too_large`" in size_branch
        assert "quote the tool's exact `message` and `next_step` verbatim" in size_branch
        assert "actual file size and the allowed limit whenever the response provides them" in size_branch
        assert "preparation failed, the inputs are not run-ready, and no run will be offered" in size_branch
        assert "preserve the user's original file" in size_branch
        assert "write no `inputs.prepared.json`" in size_branch
        assert "`inputs.json` keeps its local-path form because step 5 writes the prepared values only on success" in size_branch
        assert "Continue only after the user supplies a different acceptable input or reference, or the service limit changes" in size_branch
        assert "resolve its path to absolute" not in size_branch
        # The reference names the guard rather than restating it: a guard lives in SKILL.md once.
        assert "The skill's file-fidelity guard holds throughout" in self.reference
        assert "surface both and fix *that value*" not in body

    def test_unreadable_path_recovery_preserves_the_asset(self) -> None:
        non_size_branch = self.reference.split(self.NON_SIZE_BRANCH, maxsplit=1)[1]
        assert "For an unreadable local file" in non_size_branch
        assert "resolve its path to absolute as step 5 does" in non_size_branch
        assert "retry preparation with the file bytes unchanged" in non_size_branch
        assert "must not rewrite the local relative path in `inputs.json`" in non_size_branch
        assert "retry only when the documented error policy explicitly permits" in non_size_branch
        assert "don't revalidate it" in non_size_branch

    @pytest.mark.parametrize("target_name", ["claude", "codex", "mistral"])
    def test_every_platform_renders_the_same_size_limit_guardrails(self, target_name: str) -> None:
        config = load_target_config(self.REPO_ROOT / "targets", target_name)
        rendered = render_templates(
            self.REPO_ROOT / "templates",
            self.REPO_ROOT,
            config.template_vars,
            include_skills=["pipelex-inputs"],
            target_name=config.name,
        )
        body = next(content for path, content in rendered.items() if path.match("skills/pipelex-inputs/SKILL.md"))
        for guardrail in self.GUARDRAILS:
            assert guardrail in body, f"{target_name}: missing oversized-asset guardrail: {guardrail}"
        # The stop table sends the model to the branch, and says the size limit is terminal on its own line.
        stop_row = next(line for line in body.splitlines() if line.startswith("| prepare: an `input` or `method` problem"))
        assert "](references/prepare-errors.md)" in stop_row
        assert "a storage size limit at `inputs` is terminal for this attempt" in stop_row
        shipped = resolve_output_dir(self.REPO_ROOT, config.source) / "skills" / "pipelex-inputs" / "references" / "prepare-errors.md"
        assert shipped.read_bytes() == self.REFERENCE.read_bytes(), f"{target_name}: the shipped prepare-errors.md is stale"


class TestAdaptiveDesignSkill:
    """Pin the behavioral workflow in the canonical skill templates.

    The skill is executable guidance rather than Python control flow, so these
    tests guard the observable decisions and transition invariants that agents
    must follow, plus their propagation to every rendered platform.

    Since the size diet's phase 4 the choice of mode and direct construction are
    `SKILL.md`'s, and stepwise construction and re-entry are references read on
    their condition (`skills/pipelex-design/references/stepwise.md` and
    `re-entry.md`), so each pin reads the file its sentence moved to.
    """

    REPO_ROOT = Path(__file__).parents[2]
    SKILLS = REPO_ROOT / "templates" / "skills"
    REFERENCES = REPO_ROOT / "skills" / "pipelex-design" / "references"

    @property
    def design(self) -> str:
        return _skill_source(self.SKILLS / "pipelex-design")

    @property
    def stepwise(self) -> str:
        return (self.REFERENCES / "stepwise.md").read_text(encoding="utf-8")

    @property
    def reentry(self) -> str:
        return (self.REFERENCES / "re-entry.md").read_text(encoding="utf-8")

    def test_direct_mode_covers_shallow_concrete_graphs(self) -> None:
        body = self.design
        assert "the graph is one concrete operator; or one top-level controller whose children are concrete leaf operators" in body
        assert "every pipe can be concrete in the first coherent artifact" in body
        assert "Include **no temporary `PipeSignature` declarations**" in body
        assert "a result already coherent in either mode skips it" in body

    def test_controller_count_is_not_a_hard_threshold(self) -> None:
        body = self.design
        assert "One controller is a strong fast-path signal, not a rule" in body
        assert "cross-branch concept dependencies, uncertain ownership, or unresolved child contracts" in body
        assert "Pipe count is secondary" in body

    def test_stepwise_mode_keeps_resumable_guarantees(self) -> None:
        """The skill chooses stepwise as the complement of the direct criteria, plus the two
        signals that are not complements; the reference names every signal as its entry condition."""
        assert "explicit request for a scaffold, partial design, staged work, or a resumable intermediate result" in self.design
        assert "a large graph that benefits from independently valid review checkpoints" in self.design
        body = self.stepwise
        assert "nested controllers or multiple structural layers whose child contracts are not all fixed" in body
        assert "explicit request for a scaffold, partial design, staged work, or a resumable intermediate result" in body
        assert "Drain the signature backlog breadth-first" in body
        assert "Every expansion adds exactly one new `<code>.mthds` definition file" in body
        assert "Early stopping exists only in stepwise mode" in body

    def test_direct_to_stepwise_transition_removes_the_abandoned_draft(self) -> None:
        body = self.stepwise
        assert "removes abandoned direct-only intermediate concepts and concrete child definitions" in body
        assert "Do **not** append signatures beside the abandoned concrete definitions" in body
        assert "every pipe/concept code is declared only where the stepwise model permits it" in body
        assert "Validate the root scaffold before adding definitions" in body
        assert (
            "**If the design would need a placeholder or a guessed contract, or writing or validation exposes an unresolved structural boundary**"
            in self.design
        )

    def test_existing_method_reentry_is_adaptive(self) -> None:
        body = self.reentry
        assert "Choose the re-entry mode from the affected graph, not the whole method's size" in body
        assert "**Direct coherent edit:** when the affected region is shallow" in body
        assert (
            "**Signature-driven re-entry:** when the affected region is nested, uncertain, cross-module, cross-branch, or intentionally staged"
            in body
        )
        assert "A pipe contract change includes every parent controller" in body
        assert "A concept reshape includes its introducing declaration and every consumer that field-reads it" in body
        assert "the bundle's own `description` when the main pipe's contract changed" in body
        assert "A pipe removed, renamed or moved to another domain changes the method's `METHODS.toml` too" in body
        assert "Keep or coherently edit the smallest unaffected concrete ancestor" in body
        assert "remove their old concrete definitions before validating" in body
        assert "each changed concept exactly once in the scaffold" in body
        assert "Do not predeclare deeper descendants while their parent is only a signature" in body
        assert "Never duplicate a concept already retained by a direct→stepwise transition or signature-driven re-entry" in self.stepwise

    def test_the_reentry_baseline_and_recovery_stay_in_the_skill(self) -> None:
        """What protects the user's bundle on a re-entry is a guard, so it is read before the
        reference is: the baseline, the retained original, and the restore on failure."""
        body = self.design
        assert "**Never redesign on a broken baseline**" in body
        assert "**Retain the original contents until the final verdict is restored.**" in body
        assert "restore the retained baseline contents and report the failure" in body

    @pytest.mark.parametrize("target_name", ["claude", "codex", "mistral"])
    def test_every_platform_renders_the_adaptive_workflow(self, target_name: str) -> None:
        config = load_target_config(self.REPO_ROOT / "targets", target_name)
        rendered = render_templates(
            self.REPO_ROOT / "templates",
            self.REPO_ROOT,
            config.template_vars,
            include_skills=["pipelex-design"],
            target_name=config.name,
        )
        body = next(content for path, content in rendered.items() if path.match("skills/pipelex-design/SKILL.md"))
        assert "Design a MTHDS bundle top-down at the right depth" in body
        assert "### 3. Infer the construction mode" in body
        assert "### 4. Direct construction" in body
        assert "## Re-entry" in body
        assert "read [stepwise.md](references/stepwise.md) before writing any file" in body
        assert "read [re-entry.md](references/re-entry.md) before editing any file" in body
        assert "Never ask the user to choose the workflow" in body
        assert "{%" not in body
        assert "{{" not in body
        assert self.stepwise.startswith("# Signature-driven stepwise construction")
        assert self.reentry.startswith("# Re-entering an existing method")

    @pytest.mark.parametrize("target_name", ["claude", "codex", "mistral"])
    def test_design_is_model_invocable_on_every_platform(self, target_name: str) -> None:
        """The design skill must stay reachable without a slash command.

        It shipped ``disable-model-invocation: true`` through 0.5.0, which made
        ``pipelex-edit``'s structural-change routing a dead end. Both halves of
        the fix are pinned: the flag is gone, and the description carries the
        natural-language triggers without which removing the flag is inert.
        """
        config = load_target_config(self.REPO_ROOT / "targets", target_name)
        rendered = render_templates(
            self.REPO_ROOT / "templates",
            self.REPO_ROOT,
            config.template_vars,
            include_skills=["pipelex-design"],
            target_name=config.name,
        )
        body = next(content for path, content in rendered.items() if path.match("skills/pipelex-design/SKILL.md"))
        assert "disable-model-invocation" not in body
        assert 'Use when the user says "design a method"' in body
        assert '"add a step", "rewire this pipeline"' in body

    def test_edit_hands_structural_changes_off_by_invoking_design(self) -> None:
        edit = _skill_source(self.SKILLS / "pipelex-edit")
        assert (
            'then {% if platform == "claude" %}invoke `{{ skill_prefix }}pipelex-design`'
            "{% else %}open `../pipelex-design/SKILL.md` and follow it{% endif %}" in edit
        )
        assert "hand off to `{{ skill_prefix }}pipelex-design` now, before any files change" in edit
        assert "and stop. Never attempt a partial structural edit here." not in edit

    def test_adjacent_skills_describe_organization_as_conditional(self) -> None:
        organize = _skill_source(self.SKILLS / "pipelex-organize")
        edit = _skill_source(self.SKILLS / "pipelex-edit")
        assert "Direct designs are normally coherent already and skip this skill" in organize
        assert "auto-invokes it after converged signature-driven construction or re-entry" in organize
        assert "an already coherent direct result does not invoke it solely for process compliance" in organize
        assert "re-enters existing methods adaptively" in edit


class TestSyntheticInputsSkill:
    """Pin the file-factory skill and the delegation that replaced
    `/pipelex-inputs`' inline Document Generation section.

    The skill is executable guidance, so these tests guard the identity rules a
    caller relies on (no AI for what code renders, a fixed package allowlist, ask before installing a
    tool), the delegation contract, and the fact that it needs no MCP tool.
    """

    REPO_ROOT = Path(__file__).parents[2]
    SKILLS = REPO_ROOT / "templates" / "skills"
    REFERENCES = ("pdf.md", "png.md", "office.md", "venv.md", "photograph.md")

    @property
    def synthetic(self) -> str:
        return _skill_source(self.SKILLS / "pipelex-synthetic-inputs")

    def test_identity_rules_are_stated(self) -> None:
        body = self.synthetic
        assert "**No AI for what code can render.**" in body
        assert "**Permissive packages only.**" in body
        for package in ("reportlab", "Pillow", "matplotlib", "numpy", "python-docx", "openpyxl", "python-pptx"):
            assert package in body, f"missing allowlisted package: {package}"
        assert "no PyMuPDF (AGPL)" in body
        assert "Nothing installed into the project, nothing installed onto the machine without asking" in body
        assert "Installing a *tool*" in body and "always asks first, in every mode" in body
        assert "A failure leaves nothing behind" in body

    def test_photographs_are_generated_and_handwriting_simulated(self) -> None:
        body = self.synthetic
        assert "**A photograph is generated, never drawn:**" in body
        assert "never from a procedural scene or a public image" in body
        assert "**Handwriting is simulated**" in body
        assert "never draw a stand-in" in body

    def test_environment_ladder_has_both_rungs_and_a_graceful_stop(self) -> None:
        body = self.synthetic
        assert "**Rung 1 — `uv --version` answers**" in body
        assert "**Rung 2 — no `uv`, but a Python 3 with `venv` and `pip`.**" in body
        # The venv rung is read from its reference when `uv` is absent (the size diet, phase 6), and its procedure
        # is a script every shell runs by path (the Windows campaign).
        assert "When `uv --version` fails, read [venv.md](references/venv.md) before creating anything." in body
        assert "The rung runs `{{ skill_dir }}/scripts/synth_venv.py`" in body
        venv = (self.REPO_ROOT / "skills" / "pipelex-synthetic-inputs" / "references" / "venv.md").read_text(encoding="utf-8")
        assert "pipelex-plugins/synth-venv" in venv
        assert "That is the only difference between the rungs" in venv
        assert "Call the interpreter through the runner, never by its printed path" in venv
        assert "curl -LsSf https://astral.sh/uv/install.sh" in venv
        assert 'powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"' in venv
        assert "return **no path** with the reason" in body

    def test_declares_no_mcp_tool(self) -> None:
        """The file factory is MCP-free except for a photograph, whose branch names the workshop's tools by
        their bare names and stops gracefully without them: no allowed-tools entry, and it is absent from the
        MCP-backed skill set the STOP-posture tests cover."""
        body = self.synthetic
        assert "mcp__" not in body
        assert "pipelex-synthetic-inputs" not in MCP_SKILLS

    def test_inputs_delegates_instead_of_generating(self) -> None:
        inputs = _skill_source(self.SKILLS / "pipelex-inputs")
        assert "pipelex-synthetic-inputs" in inputs
        assert "**`pipelex-synthetic-inputs` is the file factory**" in inputs
        assert "leave that one input unfilled, carry on with the others" in inputs
        # The inline recipes moved out wholesale — no second home for "make a file",
        # the synthetic strategy's reference included.
        synthetic = (self.REPO_ROOT / "pipelex-code-claude" / "skills" / "pipelex-inputs" / "references" / "synthetic.md").read_text(encoding="utf-8")
        for text in (inputs, synthetic):
            assert "### PDF Documents" not in text
            assert "## Document Generation" not in text
            assert "**Fallback Strategy:**" not in text
            assert "reportlab" not in text
            assert "openpyxl" not in text

    @pytest.mark.parametrize("target_name", ["claude", "codex", "mistral"])
    def test_every_platform_renders_the_skill_and_its_references(self, target_name: str) -> None:
        config = load_target_config(self.REPO_ROOT / "targets", target_name)
        rendered = render_templates(
            self.REPO_ROOT / "templates",
            self.REPO_ROOT,
            config.template_vars,
            include_skills=["pipelex-synthetic-inputs"],
            target_name=config.name,
        )
        body = next(content for path, content in rendered.items() if path.match("skills/pipelex-synthetic-inputs/SKILL.md"))
        assert "# Generate synthetic input files" in body
        assert "**No AI for what code can render.**" in body
        assert "{%" not in body
        assert "{{" not in body

        references_dir = resolve_output_dir(self.REPO_ROOT, config.source) / "skills" / "pipelex-synthetic-inputs" / "references"
        for reference in self.REFERENCES:
            assert (references_dir / reference).is_file(), f"{target_name}: missing references/{reference}"

    @pytest.mark.parametrize("target_name", ["claude", "codex", "mistral"])
    def test_delegation_sentence_matches_the_platform(self, target_name: str) -> None:
        """Only Claude Code can invoke a sibling skill; the others are told to
        read it off disk, which the copied-whole plugin directory makes reachable."""
        config = load_target_config(self.REPO_ROOT / "targets", target_name)
        rendered = render_templates(
            self.REPO_ROOT / "templates",
            self.REPO_ROOT,
            config.template_vars,
            include_skills=["pipelex-inputs"],
            target_name=config.name,
        )
        body = next(content for path, content in rendered.items() if path.match("skills/pipelex-inputs/SKILL.md"))
        if target_name == "claude":
            assert "Invoke it with `/pipelex-synthetic-inputs`." in body
            assert "open `../pipelex-synthetic-inputs/SKILL.md`" not in body
        else:
            assert "open `../pipelex-synthetic-inputs/SKILL.md` and follow it." in body
            assert "Invoke it with `/pipelex-synthetic-inputs`." not in body

    @pytest.mark.parametrize("target_name", ["claude", "codex", "mistral"])
    def test_the_build_copies_the_references_it_ships(self, target_name: str, tmp_path: Path) -> None:
        """Exercise the copy step, not the committed tree.

        `render_templates` does not copy static assets — `setup_static_assets`
        does, and asserting on the checked-in output directories only proved
        that three committed files were still committed. Dropping the skill from
        the copy step would have left every test green.
        """
        config = load_target_config(self.REPO_ROOT / "targets", target_name)
        setup_static_assets(self.REPO_ROOT, tmp_path, self.REPO_ROOT / "templates", config.include_skills)

        produced = tmp_path / "skills" / "pipelex-synthetic-inputs" / "references"
        source = self.REPO_ROOT / "skills" / "pipelex-synthetic-inputs" / "references"
        for reference in self.REFERENCES:
            assert (produced / reference).is_file(), f"{target_name}: the build did not copy references/{reference}"
            assert (produced / reference).read_bytes() == (source / reference).read_bytes(), (
                f"{target_name}: references/{reference} was copied but does not match its source"
            )

    @pytest.mark.parametrize("target_name", ["claude", "codex", "mistral"])
    def test_freshness_catches_a_stale_reference_copy(self, target_name: str, tmp_path: Path) -> None:
        """A reference edited without `make build` must fail `make check`.

        The copies are not rendered, so they never enter a BuildResult and the
        freshness check used to skip them entirely — a shipped plugin could carry
        recipes that differ from the ones the recipe suite ran.
        """
        config = load_target_config(self.REPO_ROOT / "targets", target_name)
        setup_static_assets(self.REPO_ROOT, tmp_path, self.REPO_ROOT / "templates", config.include_skills)
        templates_dir = self.REPO_ROOT / "templates"
        assert static_asset_mismatches(self.REPO_ROOT, tmp_path, templates_dir, config.include_skills) == []

        stale = tmp_path / "skills" / "pipelex-synthetic-inputs" / "references" / "png.md"
        stale.write_text(stale.read_text(encoding="utf-8") + "\ndrift\n", encoding="utf-8")
        assert any("STALE" in problem for problem in static_asset_mismatches(self.REPO_ROOT, tmp_path, templates_dir, config.include_skills))

        stale.unlink()
        assert any("MISSING" in problem for problem in static_asset_mismatches(self.REPO_ROOT, tmp_path, templates_dir, config.include_skills))

    @pytest.mark.parametrize("target_name", ["claude", "codex", "mistral"])
    def test_orphan_copies_are_reported_and_the_build_clears_them(self, target_name: str, tmp_path: Path) -> None:
        """Both kinds of orphaned copy, and the build's answer to them.

        A copy with no source is the one mismatch a rebuild used to be unable to
        fix, so `make check` failed pointing at `make build` — advice that did
        nothing. The check reports it and the build now removes it.
        """
        config = load_target_config(self.REPO_ROOT / "targets", target_name)
        templates_dir = self.REPO_ROOT / "templates"
        setup_static_assets(self.REPO_ROOT, tmp_path, templates_dir, config.include_skills)
        references = tmp_path / "skills" / "pipelex-synthetic-inputs" / "references"

        def orphans() -> list[Path]:
            return orphaned_outputs(self.REPO_ROOT, tmp_path, static_asset_outputs(self.REPO_ROOT, tmp_path, templates_dir, config.include_skills))

        # A file in the copy with no matching source.
        (references / "invented.md").write_text("no source file produced this\n", encoding="utf-8")
        assert orphans() == [references / "invented.md"]

        setup_static_assets(self.REPO_ROOT, tmp_path, templates_dir, config.include_skills)
        assert not (references / "invented.md").exists(), "the rebuild left an orphaned file behind"
        assert orphans() == []
        assert static_asset_mismatches(self.REPO_ROOT, tmp_path, templates_dir, config.include_skills) == []

        # A whole asset directory in the copy whose source no longer exists. The skill is picked
        # rather than named: the size diet gives references to more skills as it goes, and this
        # test named `pipelex-explain` until phase 6 gave it one.
        shipped = config.include_skills or sorted(
            path.parent.name for path in templates_dir.glob("skills/*/SKILL.md.j2") if path.parent.name not in INCLUDE_ONLY_SKILLS
        )
        bare_skill, bare_dir = next(
            (skill, asset_dir)
            for asset_dir in ("references", "scripts")
            for skill in shipped
            if not (self.REPO_ROOT / "skills" / skill / asset_dir).exists()
        )
        ghost = tmp_path / "skills" / bare_skill / bare_dir
        ghost.mkdir(parents=True)
        (ghost / "retired.md").write_text("an asset whose source was removed\n", encoding="utf-8")
        assert orphans() == [ghost / "retired.md"]

        setup_static_assets(self.REPO_ROOT, tmp_path, templates_dir, config.include_skills)
        assert not ghost.exists(), "the rebuild left a whole orphaned references/ directory behind"
        assert orphans() == []
        assert static_asset_mismatches(self.REPO_ROOT, tmp_path, templates_dir, config.include_skills) == []

    def test_check_freshness_fails_on_a_stale_reference_copy(self, tmp_path: Path) -> None:
        """The comparison must be wired into `check_freshness`, not merely exist.

        Testing the helper alone leaves the single call site uncovered: deleting
        it keeps the whole unit suite green while restoring the exact bug it was
        written to close.
        """
        tree = tmp_path / "repo"
        # `.DS_Store` too: the copy has no git to say it is ignored, so one Finder left in an output
        # directory of the checkout would be an orphan of the copy.
        shutil.copytree(self.REPO_ROOT, tree, ignore=shutil.ignore_patterns(".git", ".venv", "__pycache__", "node_modules", ".DS_Store"))
        assert check_freshness(tree, "claude") == 0, "the copied tree should start fresh"

        shipped = tree / "pipelex-code-claude" / "skills" / "pipelex-synthetic-inputs" / "references" / "png.md"
        shipped.write_text(shipped.read_text(encoding="utf-8") + "\nedited without a rebuild\n", encoding="utf-8")
        assert check_freshness(tree, "claude") == 1, "a stale reference copy must fail the freshness gate"


class TestPipelexExplainSkill:
    """Boxes F and M of the design behind L-260921-cfb760: explain is brought on
    par with the main skills — a directory target, every pipe type named, the
    workshop optional, a remote method at contract level — and it is strictly
    read-only, which the tool list is made to match."""

    REPO_ROOT = Path(__file__).parents[2]
    TEMPLATE = REPO_ROOT / "templates" / "skills" / "pipelex-explain" / "SKILL.md.j2"
    RENDERED = REPO_ROOT / "pipelex-code-claude" / "skills" / "pipelex-explain" / "SKILL.md"
    # The size diet's phase 6 moved the old step 8 — a catalog id or a published
    # address — to this reference, read before the first call on one; its guards
    # stayed in SKILL.md (`tests/unit/test_skill_guards.py`).
    NOT_ON_DISK = REPO_ROOT / "pipelex-code-claude" / "skills" / "pipelex-explain" / "references" / "not-on-disk.md"

    # Every pipe type the authoring reference documents. The old skill named
    # eight of them and left PipeCompose out entirely.
    PIPE_TYPES: ClassVar[tuple[str, ...]] = (
        "PipeLLM",
        "PipeSequence",
        "PipeBatch",
        "PipeParallel",
        "PipeCondition",
        "PipeCompose",
        "PipeExtract",
        "PipeSearch",
        "PipeImgGen",
        "PipeTranscribe",
        "PipeSpeechGen",
        "PipeFunc",
        "PipeSignature",
    )

    def body(self) -> str:
        return _skill_source(self.TEMPLATE.parent)

    @pytest.mark.parametrize("pipe_type", PIPE_TYPES)
    def test_every_pipe_type_is_named(self, pipe_type: str) -> None:
        """Box F: a reader who meets a pipe the skill cannot name learns nothing
        from the passage about it."""
        assert pipe_type in self.body(), f"{pipe_type} is never named"

    def test_a_signature_is_pending_only_when_nothing_implements_it(self) -> None:
        """Box F, as Louis precised it at ratification. Signature-driven design
        leaves satisfied headers behind in the file that declared them, so a
        header read on its own reports a gap the next file fills."""
        assert "pending only when no concrete pipe of the same code exists anywhere in the files you read" in self.body()

    def test_the_workshop_is_the_authority_on_pending_signatures(self) -> None:
        """Box F: where the skill's own reading and the verdict disagree, the
        verdict wins and the user is told, because a disagreement means a file
        was missed or a code is spelled two ways."""
        body = self.body()
        assert "`pending_signatures` is the authority" in body
        assert "disagree" in body

    def test_the_explanation_opens_on_complete_or_scaffold(self) -> None:
        """Box F: an accurate walkthrough of a half-built method, given without
        saying it is half-built, misinforms."""
        body = self.body()
        assert "**complete**" in body
        assert "**scaffold with a backlog**" in body

    def test_the_workshop_is_optional_for_a_bundle_on_disk(self) -> None:
        """Box F: the source is on disk, so the tool adds a verdict line and is
        never what makes the explanation possible."""
        body = self.body()
        assert "Never refuse to explain a local bundle because the workshop is not connected." in body
        assert "say the verdict was not checked" in body

    def test_the_absent_workshop_stop_is_scoped_to_a_remote_target(self) -> None:
        """The shared requirements block states a hard stop; this skill only has
        one for a target that is not on disk, so both its bullets are scoped."""
        body = self.body()
        assert "mcp_absent_suffix" in body
        assert "mcp_config_suffix" in body
        assert "That stop is only for a target that lives on the platform" in body

    def test_a_published_address_is_explained_at_contract_level(self) -> None:
        """Box F: a published address's internals ride a channel only views see,
        so the skill describes its contract and says so rather than implying it
        read something.

        This held for a **catalog id** too until `mthds_get_method` shipped in
        `@pipelex/code-mcp` 0.16.0 — box F.4's own caveat, that an id is explained at
        contract level "until the release that carries" the tool. Box H's phase
        spends that caveat: an id names the user's own organization's method, so
        it is now read in full, and only the address is bounded by design. The
        fallback for an id where the tool is absent is asserted beside it.

        How the address is read is the not-on-disk reference's since the size
        diet; the skill keeps the target's one-line definition."""
        body = self.body()
        assert "explained at the level of its contract, through the workshop; the source stays in the repository it names" in body
        reference = self.NOT_ON_DISK.read_text(encoding="utf-8")
        assert "the internals are not readable from here" in reference
        assert "`explicit: true`" in reference
        for text in (body, reference):
            assert "at the level of their contract" not in text, "the id and the address no longer share one reading"

    def test_one_selector_per_call(self) -> None:
        """`pipelex-code-mcp/SPEC.md`: the tooling tools take exactly one of files, an
        address or an id; a second is a no-verdict located at the extra field.
        Only a remote target can carry a second, so the rule is the not-on-disk
        reference's."""
        assert "never two" in self.NOT_ON_DISK.read_text(encoding="utf-8")

    def test_the_skill_writes_nothing_and_says_so(self) -> None:
        """Box F, amended at ratification: the first draft wrote a `README.md` on
        request. Amended 2026-09-26: the workshop's method graph page is the one
        file an explanation of a bundle on disk leaves, and the skill says so."""
        body = self.body()
        assert "writes nothing of its own" in body
        assert "the one file it leaves is the workshop's method graph page" in body
        assert "graph_page: false" not in body

    def test_the_description_no_longer_offers_to_document(self) -> None:
        """Box F: "document this pipeline" leaves the description, because it is
        the phrase that recruited the skill into writing files."""
        assert "document this pipeline" not in self.body()

    def test_the_pipefunc_warning_is_included_not_restated(self) -> None:
        """Box G's sentence has one source; explain says it when it meets one."""
        assert 'include "skills/shared/pipefunc-warning.md.j2"' in self.body()

    def test_the_tool_list_pre_approves_no_writing_tool(self) -> None:
        """Box M. `allowed-tools` pre-approves rather than restricts, so this is
        what makes a write in a read-only skill stop for the user instead of
        happening silently."""
        rendered = self.RENDERED.read_text(encoding="utf-8")
        frontmatter = rendered.split("---")[1]
        assert "  - Read" in frontmatter
        assert "  - Grep" in frontmatter
        assert "  - Glob" in frontmatter
        for writing_tool in ("  - Bash", "  - Write", "  - Edit"):
            assert writing_tool not in frontmatter, f"a read-only skill pre-approves {writing_tool.strip()}"

    def test_the_writing_skills_keep_the_default_tool_list(self) -> None:
        """Box M: explain gets the narrow list, the other skills keep today's."""
        design = (self.REPO_ROOT / "pipelex-code-claude" / "skills" / "pipelex-design" / "SKILL.md").read_text(encoding="utf-8")
        frontmatter = design.split("---")[1]
        for tool in ("  - Bash", "  - Read", "  - Write", "  - Edit", "  - Grep", "  - Glob"):
            assert tool in frontmatter, f"the default list lost {tool.strip()}"

    def test_the_offline_path_may_state_its_own_reading(self) -> None:
        """Round 1, cubic and Codex independently: the prohibition on reporting
        an unverified verdict also banned the source-derived backlog that steps
        2, 4 and 6 require when no workshop answered, so the skill both
        mandated and forbade the same sentence."""
        body = self.body()
        assert "Your own reading of the source is not a guess" in body
        assert "do not present a validation verdict, a typed signature or a pending list as the workshop's" in body

    def test_the_offline_fallback_is_denied_to_a_remote_target(self) -> None:
        """The same loosening must not reach a target with no source: there the
        tool's answer is all there is, and guessing is what the rule forbids."""
        assert "On a target that is not on disk there is no such fallback." in self.body()

    def test_an_absent_main_pipe_is_named_and_never_reconstructed(self) -> None:
        """Round 1, cubic: a positive verdict can carry no `main_pipe` — no entry
        pipe, a contract that did not come back whole, or a workshop predating
        the field — and a remote target has no source to fall back on. The
        prohibition is a guard and stays in the skill's stop row; the three
        causes and the address's conditional signature are the not-on-disk
        reference's."""
        body = self.body()
        reference = self.NOT_ON_DISK.read_text(encoding="utf-8")
        assert "when the verdict carries one" in reference
        assert "the workshop predates the field" in reference
        assert "| the verdict carries no `main_pipe` |" in body
        assert "Do not reconstruct a signature from the input template." in body

    def test_an_invalid_remote_method_is_reported_and_not_routed_to_disk(self) -> None:
        """Round 1, Codex: an invalid id or address projects no `main_pipe` and
        answers `errors[]` instead of shapes, so there is nothing to
        explain — and `/pipelex-edit` cannot reach a method that is not on disk.
        The routing is the not-on-disk reference's since the size diet; the
        stop rows stay in the skill."""
        body = self.body()
        assert "Do not route a remote target to `/pipelex-edit` or `/pipelex-design`" in self.NOT_ON_DISK.read_text(encoding="utf-8")
        assert '{% if files == "workspace" %}the **workspace\'s method**{% else %}a **local bundle**{% endif %} does not validate' in body, (
            "the stops row must be scoped to disk"
        )

    def test_an_untagged_address_is_accepted_and_said_to_float(self) -> None:
        """Box E as amended at ratification: every skill accepts an untagged
        address and says in one line that it floats. This skill is where the
        optional tag is advertised."""
        body = self.body()
        assert "An address with no `@<tag>` floats" in body
        assert "Accept it, and say so in one line." in body

    def test_explain_is_not_an_mcp_backed_skill(self) -> None:
        """Box F: it stays out of the tuple, which asserts a hard stop this skill
        does not have."""
        assert "pipelex-explain" not in MCP_SKILLS


class TestBundleHome:
    """A method's sources are loaded at runtime by the call site that runs them.

    Writing them to a directory named "wip" meant every integration was either a
    production call site loading from `pipelex-wip/`, or a copy whose original no
    longer had a sidecar naming it — so a later edit of that original reported a
    clean bill that was wrong."""

    REPO_ROOT = Path(__file__).parents[2]
    SKILLS = REPO_ROOT / "templates" / "skills"

    def _template(self, skill: str) -> str:
        return _skill_source(self.SKILLS / skill)

    def test_design_resolves_the_home_before_it_writes(self) -> None:
        body = self._template("pipelex-design")
        assert "### 2. Resolve the bundle home before writing" in body
        assert "A path the user named" in body
        assert "`<package>/methods/<name>/`" in body
        assert "`<project root>/methods/<name>/`" in body
        assert "`./methods/<name>/`" in body

    def test_design_announces_the_home_with_the_contract(self) -> None:
        """The user can only redirect the write while it has not happened."""
        body = self._template("pipelex-design")
        assert "with the bundle home resolved below in the same line" in body

    def test_the_name_follows_the_project_language_casing(self) -> None:
        body = self._template("pipelex-design")
        assert "`summarize-pdf` in TypeScript, `summarize_pdf` in Python" in body

    def test_an_existing_methods_directory_is_read_before_the_computed_home(self) -> None:
        """A `methods/` the user made says where they keep methods better than any project marker.

        Design's bundle home, the catalog's pull landing and integrate's copy of an outside bundle all
        choose a `methods/<name>/`, so all three point at the one reference that grades an existing
        `methods/`, through the one pointer include, and reach the same directory."""
        pointer = '{% include "skills/shared/methods-dir-pointer.md.j2" %}'
        bundle_home = (self.SKILLS / "pipelex-design" / "parts" / "bundle-home.md.j2").read_text(encoding="utf-8")
        assert bundle_home.count(pointer) == 1
        for skill in ("pipelex-catalog", "pipelex-integrate"):
            assert (self.SKILLS / skill / "SKILL.md.j2").read_text(encoding="utf-8").count(pointer) == 1, skill
        assert "skills/shared/methods-dir.md.j2" in SHARED_TEMPLATES

    def test_the_methods_reference_grades_by_what_the_directory_holds(self) -> None:
        """Holding methods is the strongest sign, empty a weaker one; a bundle or anything else is never a home.

        A `methods/` holding `.mthds` files directly is one method, and a method nested in it would be sent
        with it by the folder form, so it is refused like a code module named `methods`."""
        reference = (self.SKILLS / "shared" / "methods-dir.md.j2").read_text(encoding="utf-8")
        for grade in ("**It holds methods**, the strongest sign", "**It is empty**", "**It is a bundle**", "**It holds something else**"):
            assert grade in reference, grade
        assert "Never place a method inside it." in reference
        assert "never the home of a method" in reference
        # A disagreement is the user's to settle, never the agent's to pick.
        assert "Two of the same grade are a question" in reference
        assert "a wheel ships only what is inside the package" in reference
        assert "**A name already taken**" in reference

    def test_design_never_writes_into_an_occupied_home(self) -> None:
        """Two domains that fold to one `<name>` resolve to one directory, and the home is announced without
        waiting for a reply, so the write itself has to refuse an occupied home."""
        body = self._template("pipelex-design")
        assert "**Never write into an occupied home**: a home that exists and is not empty is a question." in body

    def test_nothing_a_skill_ships_still_defaults_to_pipelex_wip(self) -> None:
        """It survives only as a directory a user may already have, never as the
        default this plugin writes to nor as an example it teaches from.

        Every template under `templates/skills/` counts, shared partials included:
        a partial is inlined into each skill that includes it, so a name
        reintroduced there ships in several skills while appearing in none of
        their sources. The static `skills/*/references/` documents count too —
        they are copied verbatim into every target and are what the skills send
        the model to read."""
        shipped = sorted(self.SKILLS.rglob("*.j2")) + sorted((self.REPO_ROOT / "skills").rglob("*.md"))
        assert shipped, "found nothing to check — the layout moved"
        for path in shipped:
            body = path.read_text(encoding="utf-8")
            assert "pipelex-wip" not in body, f"{path.relative_to(self.REPO_ROOT)} still names pipelex-wip"


class TestEditClassifiesFirstAndTriggersStopColliding:
    """Box L of the design behind L-260921-cfb760.

    Two things a description cannot say twice and a step order that decides who
    pays for a verdict: `pipelex-edit` routes a structural change to
    `/pipelex-design` before it validates anything, and the trigger phrases two
    skills both claimed now belong to one each."""

    REPO_ROOT = Path(__file__).parents[2]
    SKILLS = REPO_ROOT / "templates" / "skills"

    def _template(self, skill: str) -> str:
        return _skill_source(self.SKILLS / skill)

    def _description(self, skill: str) -> str:
        for line in self._template(skill).splitlines():
            if line.startswith("description:"):
                return line
        raise AssertionError(f"{skill} has no description line")

    def test_edit_classifies_before_it_baselines(self) -> None:
        """A request routed to design must not pay for a verdict here first.

        Classification reads the files Step 1 already loaded and calls no tool,
        so putting it after the baseline call bought nothing and cost a
        validation on every structural request — which design then repeats when
        it re-enters."""
        body = self._template("pipelex-edit")
        classify = body.index("### Step 2: Classify the change")
        baseline = body.index("### Step 3: Baseline verdict")
        assert classify < baseline
        assert "hand off to `{{ skill_prefix }}pipelex-design` now, before any files change" in body
        assert "### Step 3: Classify the change" not in body
        assert "### Step 2: Baseline verdict" not in body

    def test_edit_says_why_the_order_is_what_it_is(self) -> None:
        """The skill keeps the half-sentence that marks the order as deliberate; the reason itself is
        rationale, which the size diet's phase 6 left in `docs/decisions.md` alone."""
        body = self._template("pipelex-edit")
        assert "calls no tool, so it comes before the baseline verdict on purpose" in body
        decisions = (self.REPO_ROOT / "docs" / "decisions.md").read_text(encoding="utf-8")
        assert "paid for a verdict here before being handed to `/pipelex-design`, which validates its own baseline when it re-enters" in decisions

    def test_edit_re_validates_against_the_step_that_holds_the_baseline(self) -> None:
        """Step 5's back-reference moves with the step it names."""
        body = self._template("pipelex-edit")
        assert "Same whole-bundle `mthds_validate` call as Step 3." in body
        assert "Same whole-bundle `mthds_validate` call as Step 2." not in body

    @pytest.mark.parametrize("trigger", ['"add a step"', '"remove this pipe"', '"refactor this pipeline"'])
    def test_edit_stops_advertising_work_it_cannot_do(self, trigger: str) -> None:
        """Edit cannot apply any of them, so recruiting it on the phrase only
        buys a hand-off turn. Its Step 2 routing stays as the safety net for a
        request that reaches it anyway."""
        assert trigger not in self._description("pipelex-edit")

    def test_design_carries_one_of_them_and_covers_the_rest_by_umbrella(self) -> None:
        """Only "add a step" was ever design's verbatim trigger, and nothing was
        added to its description to receive the other two — they fall under the
        umbrella clause, which is the same wording edit's own scope split uses
        for removing and refactoring. The record says so, so the test does."""
        description = self._description("pipelex-design")
        assert '"add a step", "rewire this pipeline"' in description
        assert '"refactor the flow"' in description
        assert "or asks for a structural or contract change to an existing bundle" in description
        assert "adding, removing, or rewiring steps" in self._template("pipelex-edit")

    def test_edit_still_routes_a_structural_request_that_reaches_it(self) -> None:
        body = self._template("pipelex-edit")
        assert '| "Add a step to do X" (open-ended) | structural → route to `{{ skill_prefix }}pipelex-design` |' in body
        assert '| "Refactor this pipeline" (subjective) | structural → route to `{{ skill_prefix }}pipelex-design` |' in body

    def test_scaffolding_is_the_scaffold_skills_word(self) -> None:
        """`/pipelex-scaffold` starts a project; in every other skill here a
        scaffold is a bundle with pending signatures. Design claimed the phrase
        for neither meaning."""
        assert '"scaffold a method"' not in self._description("pipelex-design")
        assert '"bootstrap a Pipelex project"' in self._description("pipelex-scaffold")

    def test_inputs_does_not_claim_the_bare_word_template(self) -> None:
        """Too generic to recruit on: the word reaches this skill from a code
        template, a project template and a prompt template alike."""
        description = self._description("pipelex-inputs")
        assert '"template"' not in description
        assert '"prepare inputs"' in description

    def test_inputs_keeps_the_word_as_a_strategy_signal(self) -> None:
        """Dropping it from the description does not drop it from the table
        that picks a strategy once the skill is already running."""
        body = self._template("pipelex-inputs")
        assert 'User says "template" / "schema" / "placeholder"' in body

    def test_no_skill_explains_what_another_skill_defaults_to(self) -> None:
        """The generic mode preamble told the reader that "each skill defines
        its own default" — inside the one skill that carries it."""
        for path in sorted(self.SKILLS.rglob("*.j2")):
            body = path.read_text(encoding="utf-8")
            assert "Each skill defines its own default" not in body, path.relative_to(self.REPO_ROOT)

    @pytest.mark.parametrize("target_name", ["claude", "codex", "mistral"])
    def test_every_platform_renders_the_modes_inputs_actually_has(self, target_name: str) -> None:
        config = load_target_config(self.REPO_ROOT / "targets", target_name)
        rendered = render_templates(
            self.REPO_ROOT / "templates",
            self.REPO_ROOT,
            config.template_vars,
            include_skills=["pipelex-inputs"],
            target_name=config.name,
        )
        body = next(content for path, content in rendered.items() if path.match("skills/pipelex-inputs/SKILL.md"))
        assert "**Default**: automatic — name the strategy and the assumptions it rests on in one line" in body
        assert "then carry it through to its own end, pausing only where a wrong guess would waste work" in body
        assert "**Go interactive** when the user asks for it" in body
        assert "when the table below lands on its no-signal row" in body
        assert "**Either mode can turn into the other mid-run**" in body
        assert "### Mode behavior" not in body
        assert "### Mode switching" not in body


class TestHookRendering:
    def test_all_platforms_declare_their_hook_templates(self) -> None:
        """Each platform declares its own hook template set, and the MCP fragment is not among them.

        Every platform has an entry, an empty one where it has no hooks, so the renderer looks a platform
        up by index and an unmapped one fails instead of rendering Claude's hooks."""
        assert set(HOOK_TEMPLATES_BY_PLATFORM) == set(Platform)
        assert HOOK_TEMPLATES_BY_PLATFORM[Platform.CLAUDE] == [
            "hooks/hooks.json.j2",
            "hooks/check-mthds.mjs.j2",
            "hooks/launch-pipelex-code-mcp.mjs.j2",
        ]
        assert HOOK_TEMPLATES_BY_PLATFORM[Platform.CODEX] == ["hooks/codex-hooks.json.j2", "hooks/check-mthds-codex.sh.j2"]
        assert HOOK_TEMPLATES_BY_PLATFORM[Platform.MISTRAL_VIBE] == ["ai.mistral.vibe/hooks.toml.j2", "hooks/check-mthds-vibe.sh.j2"]
        assert HOOK_TEMPLATES_BY_PLATFORM[Platform.AGENT_SKILLS] == []
        assert HOOK_TEMPLATES_BY_PLATFORM[Platform.HOSTED_MCP] == []
        assert MCP_TEMPLATES_BY_PLATFORM == {
            Platform.CLAUDE: [],
            Platform.CODEX: [],
            Platform.MISTRAL_VIBE: ["mcp/vibe-mcp.toml.j2"],
            Platform.AGENT_SKILLS: [],
            Platform.HOSTED_MCP: [],
        }

    def test_agent_skills_renders_skills_and_shared_files_alone(self, tmp_path: Path) -> None:
        """The outside-only platform has no hooks, no hook bundle and no MCP fragment, even where the templates exist."""
        tree = _create_codex_tree(tmp_path)
        results = render_templates(tree / "templates", tree, {**DEFAULT_VARS, "platform": "agent-skills"})
        assert {path.relative_to(tree).parts[0] for path in results} == {"skills"}

    def test_a_missing_mcp_template_is_named_for_what_it_is(self, tmp_path: Path) -> None:
        """The Vibe fragment is the workshop launcher's declaration, not a hook, and its absence says so."""
        tree = _create_codex_tree(tmp_path)
        (tree / "templates" / "mcp" / "vibe-mcp.toml.j2").unlink()
        with pytest.raises(SystemExit, match=r"^Declared MCP template not found: mcp/vibe-mcp\.toml\.j2$"):
            render_templates(tree / "templates", tree, {**DEFAULT_VARS, "platform": "mistral-vibe"})

    def test_claude_renders_hook_json_and_script(self, template_tree: Path) -> None:
        results = render_templates(template_tree / "templates", template_tree, DEFAULT_VARS)
        output_names = {path.name for path in results}
        assert "hooks.json" in output_names
        assert "check-mthds.mjs" in output_names
        assert "launch-pipelex-code-mcp.mjs" in output_names
        assert "codex-hooks.json" not in output_names

    def test_codex_renders_only_codex_hook(self, tmp_path: Path) -> None:
        tree = _create_codex_tree(tmp_path)
        results = render_templates(tree / "templates", tree, {**DEFAULT_VARS, "platform": "codex"})
        output_names = {path.name for path in results}
        assert "codex-hooks.json" in output_names
        assert "check-mthds-codex.sh" in output_names
        assert "hooks.json" not in output_names
        assert "check-mthds.mjs" not in output_names
        assert "vibe-mcp.toml" not in output_names

    def test_vibe_renders_toml_and_vibe_script(self, tmp_path: Path) -> None:
        tree = _create_codex_tree(tmp_path)
        results = render_templates(tree / "templates", tree, {**DEFAULT_VARS, "platform": "mistral-vibe"})
        assert tree / "ai.mistral.vibe" / "hooks.toml" in results
        assert tree / "hooks" / "check-mthds-vibe.sh" in results
        assert tree / "mcp" / "vibe-mcp.toml" in results
        assert not any(path.name == "vibe-hooks.toml" for path in results)

    def test_generate_makes_hook_script_executable(self, tmp_path: Path) -> None:
        tree = _create_codex_tree(tmp_path)
        generate(tree, "codex")
        hook_script = tree / "pipelex-codex" / "hooks" / "check-mthds-codex.sh"
        assert hook_script.is_file()
        assert os.access(hook_script, os.X_OK)

    @pytest.mark.cross_os
    def test_generate_writes_lf_line_endings(self, template_tree: Path) -> None:
        """The build writes `\n` whatever the OS, so a build on Windows matches the checked-in trees byte for byte."""
        generate(template_tree, "claude")
        for path in (template_tree / "pipelex").rglob("*"):
            if path.is_file():
                assert b"\r\n" not in path.read_bytes(), f"{path} was written with CRLF line endings"

    def test_all_platforms_declare_check_mjs_static_asset(self) -> None:
        """One vendored check.mjs bundle serves every hook platform, and its MIT notice ships beside it on each."""
        for platform in (Platform.CLAUDE, Platform.CODEX, Platform.MISTRAL_VIBE):
            assert STATIC_HOOK_ASSETS_BY_PLATFORM[platform] == ["hooks/assets/check.mjs", "hooks/assets/THIRD-PARTY-NOTICES.md"]
        assert STATIC_HOOK_ASSETS_BY_PLATFORM[Platform.AGENT_SKILLS] == []

    def test_static_asset_copied_verbatim_not_rendered(self, template_tree: Path) -> None:
        """check.mjs must bypass Jinja: its body (a generated bundle) may contain
        brace sequences that a template pass would mangle or reject."""
        results = render_templates(template_tree / "templates", template_tree, DEFAULT_VARS)
        asset_output = template_tree / "hooks" / "check.mjs"
        assert asset_output in results
        assert results[asset_output] == STATIC_ASSET_BODIES["hooks/assets/check.mjs"]

    def test_generate_writes_static_asset_into_target(self, template_tree: Path) -> None:
        generate(template_tree, "claude")
        for name, body in STATIC_ASSET_BODIES.items():
            asset = template_tree / "pipelex" / "hooks" / Path(name).name
            assert asset.is_file()
            assert asset.read_text() == body

    def test_missing_static_asset_raises(self, template_tree: Path) -> None:
        (template_tree / "templates" / "hooks" / "assets" / "check.mjs").unlink()
        with pytest.raises(SystemExit, match="static hook asset not found"):
            render_templates(template_tree / "templates", template_tree, DEFAULT_VARS)

    def test_check_freshness_detects_stale_static_asset(self, template_tree: Path) -> None:
        generate(template_tree, "claude")
        (template_tree / "pipelex" / "hooks" / "check.mjs").write_text("// stale bundle\n")
        assert check_freshness(template_tree, "claude") == 1

    def test_vibe_and_codex_ship_the_static_asset(self, tmp_path: Path) -> None:
        tree = _create_codex_tree(tmp_path)
        for platform in ("mistral-vibe", "codex"):
            results = render_templates(tree / "templates", tree, {**DEFAULT_VARS, "platform": platform})
            output_names = {path.name for path in results}
            assert "check.mjs" in output_names


class TestNoShippedSkillNamesAnAbsentSkill:
    """A skill that points the user at a sibling skill the target does not contain is a dead end
    the user meets and we never do: on Claude the slash command resolves to nothing, and on Codex
    and Vibe the relative `../<skill>/SKILL.md` the body tells the agent to open is not there.

    `test_pipelex_integrate_skill.py` pins the one name a cut actually removed
    (`assert "pipelex-scaffold" not in body`), which catches that spelling and no other — a
    forward reference reintroduced under any different name passes it. This resolves every
    cross-skill reference in every shipped body against the skills the target really ships, so
    the next rename or cut cannot leave a dangling one behind under a name nobody thought to
    grep for. It reads the committed target trees, because those are what a user installs.
    """

    REPO_ROOT = Path(__file__).parents[2]
    TARGETS = ("claude", "codex", "mistral")

    # A backticked slash command (`/pipelex-design`) and a relative sibling path
    # (`../pipelex-design/SKILL.md`) are the only two ways a body names another skill. The
    # leading backtick matters: without it, a cache path like `.../pipelex-plugins/synth-venv`
    # would be read as a reference to a skill named `pipelex-plugins`.
    SLASH_REFERENCE = re.compile(r"`/(pipelex-[a-z0-9-]+)`")
    SIBLING_REFERENCE = re.compile(r"\.\./([a-z0-9-]+)/SKILL\.md")

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_every_cross_skill_reference_resolves_in_the_shipped_tree(self, target_name: str) -> None:
        config = load_target_config(self.REPO_ROOT / "targets", target_name)
        skills_dir = resolve_output_dir(self.REPO_ROOT, config.source) / "skills"
        shipped = {path.name for path in skills_dir.iterdir() if path.is_dir()}
        assert shipped, f"{target_name}: no skills found under {skills_dir}"

        unresolved: list[str] = []
        for skill_md in sorted(skills_dir.glob("*/SKILL.md")):
            body = skill_md.read_text(encoding="utf-8")
            named = set(self.SLASH_REFERENCE.findall(body)) | set(self.SIBLING_REFERENCE.findall(body))
            unresolved += [f"{skill_md.parent.name} names {name}, which this target does not ship" for name in sorted(named - shipped)]

        assert not unresolved, f"{target_name}: dangling cross-skill references: " + "; ".join(unresolved)


class TestPublishedAddressTarget:
    """A published address is the third target form in `pipelex-inputs` and `pipelex-run`.

    Box E of the design behind L-260921-cfb760, ratified
    2026-09-21. An address is passed as `method_ref` exactly as a catalog id is
    passed as `method_id`, so no step grows a special case — and what these pin
    is the handful of places where an address is genuinely not like an id: it
    has no directory of its own, it pairs with no other selector, an untagged
    one floats, the method is not the user's to repair, and one refusal on the
    way is about the workshop rather than the request."""

    REPO_ROOT = Path(__file__).parents[2]
    TEMPLATES = REPO_ROOT / "templates" / "skills"

    @property
    def inputs_skill(self) -> str:
        return _skill_source(self.TEMPLATES / "pipelex-inputs")

    @property
    def run_skill(self) -> str:
        return _skill_source(self.TEMPLATES / "pipelex-run")

    def test_both_skills_carry_the_address_as_a_third_target(self) -> None:
        """The whole of box E rests on the selector reaching every call: a skill that
        names the address in its prose and then templates or runs by `files` has
        added a paragraph, not a target."""
        assert "three forms" in self.inputs_skill
        for body in (self.inputs_skill, self.run_skill):
            assert "`method_ref`" in body
            assert "github.com/<owner>/<repo>[/<selector>][@<tag>]" in body

    @property
    def inputs_address_reference(self) -> str:
        """`pipelex-inputs`' address branch, read at step 1 when the target is a `method_ref` (size diet, phase 3)."""
        return (self.REPO_ROOT / "pipelex-code-claude" / "skills" / "pipelex-inputs" / "references" / "published-address.md").read_text(
            encoding="utf-8"
        )

    @property
    def run_address_reference(self) -> str:
        """`pipelex-run`'s address branch, read at step 1 when the target is a `method_ref` (size diet, phase 6)."""
        return (self.REPO_ROOT / "skills" / "pipelex-run" / "references" / "published-address.md").read_text(encoding="utf-8")

    @property
    def run_failure_reference(self) -> str:
        """`pipelex-run`'s failure branch, read at step 8 before a failed run is routed (size diet, phase 6)."""
        return (self.REPO_ROOT / "skills" / "pipelex-run" / "references" / "failed-run.md").read_text(encoding="utf-8")

    def test_an_untagged_address_is_accepted_everywhere_and_said_to_float(self) -> None:
        """Louis's amendment at ratification: no skill refuses an untagged address
        until the catalog supports versioning. The line that it floats is what the
        user gets instead of a refusal, so its absence is the failure mode. In
        `pipelex-inputs` the instruction to say so stays at step 1, and what floating
        means is the address reference's, read before the first call. In `pipelex-run`
        both are the address reference's, which step 1 points at before the first call."""
        assert "**An address with no tag is accepted, and it floats**: say so in one line" in self.inputs_skill
        for body in (self.inputs_address_reference, self.run_address_reference):
            assert "default branch at its head" in body
        assert "never a reason to refuse the work" in self.inputs_address_reference
        assert "Say that in one line, recommend the tag, and start the run." in self.run_address_reference
        assert "](references/published-address.md) before the first call" in self.run_skill

    def test_the_output_directory_of_an_address_drops_the_tag(self) -> None:
        """An address has no directory of its own, so one is derived — and the tag has
        to come off it, or `documents@v0.1.0` becomes a directory name carrying a
        version the next run has no reason to keep."""
        for body in (self.inputs_address_reference, self.run_address_reference):
            assert "last path segment with its tag dropped" in body
            assert "gives `./documents/`" in body
        assert "](references/published-address.md) before the first call" in self.inputs_skill

    def test_an_address_pairs_with_no_other_selector(self) -> None:
        """`mthds_run` takes `files` + `method_id` together — the files run and the id
        is recorded as linkage — so "one selector per call" is not a rule an agent can
        infer from the run tool it already knows. An address is the exception and says so,
        in the address reference since the run-on-sample campaign (L-260927-87d267) moved the sentence there: the
        reference is read before the first call on an address, the only time it applies,
        and the tool refuses a second selector before anything runs."""
        body = self.run_skill
        reference = self.run_address_reference
        assert "an address pairs with nothing" in reference.lower()
        assert "complete run source" in reference
        assert "an address pairs with nothing" not in body.lower(), "the sentence moved to the reference"
        # A second selector is a refusal, not a normalization the skill performs silently
        # on the user's behalf.
        assert "drops the extra one" not in body + reference
        assert "refused as `client.argument_invalid` before anything runs" in reference
        # And the skill does not resolve the ambiguity itself: a run is paid, so two
        # targets in hand is a question for the user, not a selector to quietly omit.
        # The stop row that restated it went in the size diet; the guard at step 1 holds it.
        assert "ask which one is meant" in body
        assert "never pick one yourself" in body

    def test_a_published_method_is_not_routed_into_the_editing_skills(self) -> None:
        """Every other failing target in this skill routes to `/pipelex-design` or
        `/pipelex-edit`. A published method belongs to whoever published it, so the
        same routing would send an agent to edit source the user does not have. The
        verdict's routing is the address reference's, the run failure's is the failure
        reference's, and step 2 points at the first where an address's verdict fails."""
        body = self.run_address_reference
        assert "belongs to whoever published it" in body
        assert "A verdict that fails at step 2 is reported" in body
        assert "is not routed to `/pipelex-design` or `/pipelex-edit`" in body
        assert "an address's verdict is reported as [its reference](references/published-address.md) says" in self.run_skill
        failure = self.run_failure_reference.split("## A published address", 1)[1]
        assert "every row below the inputs one is reported rather than routed" in failure
        assert "the resolved commit SHA the skill's step 5 reported" in failure

    def test_an_address_run_reports_what_was_actually_fetched(self) -> None:
        """A floating address and a moved tag both make "which content ran" unanswerable
        after the fact. The resolved commit SHA rides the start acknowledgement and
        nothing later recovers it, so it is reported beside the run id or lost."""
        body = self.run_skill
        assert "`method_provenance`" in body
        assert "resolved commit SHA" in body

    def test_the_stale_workshop_refusal_is_read_off_the_error_it_produces(self) -> None:
        """The one thing in box E that needed checking against the workshop rather than
        the design: `mthds_prepare_inputs` did not take `method_ref` before the release
        that added it, and a host validating against the older tool schema drops the
        argument before sending it — so the error arrives at `files` saying no selector
        was supplied, NOT at `method_ref`. An agent told to look for the latter reads a
        stale workshop as a missing bundle and goes hunting for files that do not exist.
        The reading is the address reference's, and the stop table keys on the error."""
        assert "refused at `files`" in self.inputs_skill
        body = self.inputs_address_reference
        assert "Provide MTHDS files or a method_id" in body
        assert "npx -y @pipelex/code-mcp@latest" in body
        assert "predates the selector" in body
        # The refresh is not a cure on its own: the launcher decides what the NEXT spawn
        # fetches, and a workshop that carries the selector has to exist to be fetched.
        assert "restarts the server" in body
        assert "leaving them refreshing in a loop" in body

    def test_an_address_account_problem_on_prepare_is_the_credential_alone(self) -> None:
        """Prepare once read an address's signature through the run route, so a published
        package shipping in-process Python was refused there, wearing the credential's
        wording, and the reference named that second cause (L-260923-4ce273). Prepare now
        reads `POST /v1/pipe-io`, which loads the package's `.mthds` files alone, so the
        execution-locus gate never fires on it: a problem in the `account` domain is the
        credential and only the credential, and the deployment's refusal of Python meets
        the run. A template call that succeeded still rules nothing out, since preparation
        uploads with the key and templating never exercises that."""
        address_row = next(line for line in self.inputs_skill.splitlines() if line.startswith("| prepare, by address:"))
        assert "an `account` problem" in address_row
        body = self.inputs_address_reference
        assert "## Prepare, a problem in the `account` domain: the credential, and only the credential" in body
        assert "deal with the credential first" in body
        assert "rules nothing out" in body
        assert "never reaches it" in body
        assert "`pipelex.deployment.custom_code_requires_sandbox`, meets the run instead" in body
        assert "wearing the deployment's authentication wording" not in body


class TestCatalogIdInEverySkill:
    """Box H of the design behind L-260921-cfb760, with box A step 5, box F.4
    and box R's notice: a catalog id is a target every skill accepts.

    The three file-based skills reach a saved method through a directory — the
    one already linked to it, or the one `/pipelex-catalog` pulls it into — and
    say when the saved copy has fallen behind. `pipelex-run` files a run of a
    linked directory under its method. `pipelex-explain` reads a saved method's
    source in full.

    What these guard is the pair of claims that are cheap to get wrong and
    expensive to ship wrong: that the file-based skills never save on the tail
    of an edit, and that `pipelex-explain` stays read-only while gaining a tool
    whose other arm writes to disk."""

    REPO_ROOT = Path(__file__).parents[2]
    TEMPLATES = REPO_ROOT / "templates" / "skills"

    BRIDGED: ClassVar[tuple[str, ...]] = ("pipelex-design", "pipelex-edit", "pipelex-organize", "pipelex-meaning")
    # Every file-based skill reads the bridge block from the shared reference
    # `skills/shared/catalog-id.md`: `pipelex-design` since the size diet's phase 4, and
    # `pipelex-edit` and `pipelex-organize` since phase 6, so none carries it inline.
    SHARED_BRIDGE = "skills/shared/catalog-id.md.j2"

    def skill(self, name: str) -> str:
        return _skill_source(self.TEMPLATES / name)

    def run_reference(self, name: str) -> str:
        """A `pipelex-run` reference, read on its branch since the size diet's phase 6."""
        return (self.REPO_ROOT / "skills" / "pipelex-run" / "references" / name).read_text(encoding="utf-8")

    @pytest.mark.parametrize("skill", BRIDGED)
    def test_a_skill_can_bridge_through_the_shared_reference(self, skill: str) -> None:
        """The bridge block keeps one source: the shared reference includes it and sets its resume
        step, and a skill that points there says when, before reading any file, and keeps the
        bridge's two guards itself — a guard never lives only in a file read on demand."""
        shared = (self.TEMPLATES.parent / self.SHARED_BRIDGE).read_text(encoding="utf-8")
        assert 'include "skills/shared/catalog-id-bridge.md.j2"' in shared
        assert "catalog_id_bridge_resume" in shared, "the shared reference sets the resume step"
        body = self.skill(skill)
        assert 'include "skills/shared/catalog-id-bridge.md.j2"' not in body, "the block has one carrier per skill"
        assert body.count('include "skills/shared/catalog-id-pointer.md.j2"') == 1, "the pointer is said once, in the shared words"
        pointer = (self.TEMPLATES / "shared" / "catalog-id-pointer.md.j2").read_text(encoding="utf-8")
        assert "read [the catalog-id reference]({{ shared_dir }}/catalog-id.md) before reading any file" in pointer
        assert "**For a catalog id (`mt_…`) or a published address**" in pointer, "an address is the bridge's to refuse"
        assert "never choose" in pointer
        assert "**Never present a linked directory as the saved method's current content.**" in pointer

    @pytest.mark.parametrize("skill", BRIDGED)
    def test_the_file_based_skills_say_when_the_saved_copy_fell_behind(self, skill: str) -> None:
        body = self.skill(skill)
        assert 'include "skills/shared/saved-copy-notice.md.j2"' in body

    @pytest.mark.parametrize("target_name", ["claude", "codex", "mistral"])
    def test_the_bridge_resumes_at_a_named_step_on_every_target(self, target_name: str) -> None:
        """`catalog_id_bridge_resume` is interpolated bare, and `StrictUndefined`
        is what fails the render when a skill forgets to set it — a guard around
        it would suppress that failure rather than add to it. This asserts the
        other half: that the step reaches the rendered text on every target and
        carries no build-error marker, rather than trusting the build to have
        run — in the shared reference every file-based skill reads it from."""
        config = load_target_config(self.REPO_ROOT / "targets", target_name)
        rendered = render_templates(
            self.REPO_ROOT / "templates",
            self.REPO_ROOT,
            config.template_vars,
            include_skills=list(self.BRIDGED),
            target_name=config.name,
        )
        for carrier in ("skills/shared/catalog-id.md",):
            body = next(content for path, content in rendered.items() if path.match(carrier))
            assert "PIPELEX_BUILD_ERROR" not in body, f"{target_name}/{carrier}: the bridge's resume step did not resolve"
            assert "say which one, and go to **" in body, f"{target_name}/{carrier}: the bridge names no step to resume at"
        shared = next(content for path, content in rendered.items() if path.match("skills/shared/catalog-id.md"))
        assert shared.startswith("# A catalog id or a published address as the target\n\nRead this when "), (
            f"{target_name}: the shared reference opens with its entry condition"
        )
        assert "pipelex-design" not in shared, f"{target_name}: the shared reference names no skill, so edit and organize can point at it unchanged"
        # The skill that points here sends the model with a pointer, not a numbered step, so "the step that sent
        # you here" could resolve to the pointer itself and send the model back to this file.
        assert "go to **the skill that sent you here, just after its pointer to this file**" in shared, (
            f"{target_name}: the shared reference does not say where to continue"
        )
        # A published address is refused here, so the return to the sending skill is conditional on an id that
        # resolved; an unconditional one would carry the skill into its file-based flow with no directory.
        opening = shared.split("\n\n")[1]
        assert "Once a catalog id resolves to a directory, return to the skill that sent you here" in opening
        assert "a published address is the end of that skill's work" in opening

    def test_the_bridge_never_picks_between_two_linked_directories(self) -> None:
        """`/pipelex-catalog`'s conflict path deliberately creates a second
        directory carrying the same link — a comparison copy, meant for reading
        and explicitly not for saving from. A bridge that took the first grep
        hit would edit that copy about as often as it edited the work."""
        body = (self.TEMPLATES / "shared" / "catalog-id-bridge.md.j2").read_text(encoding="utf-8")
        assert "never yours" in body
        assert "comparison copy" in body
        assert "ask which one is the work" in body

    def test_the_bridge_does_not_claim_the_local_files_are_the_saved_content(self) -> None:
        """The link records no hashes, so a grep hit proves where the method
        lives locally and nothing about whether it matches the catalog."""
        body = (self.TEMPLATES / "shared" / "catalog-id-bridge.md.j2").read_text(encoding="utf-8")
        assert "records no hashes" in body
        assert "do not present the local files as the saved method's current content" in body

    def test_the_bridge_says_the_work_starts_from_the_draft(self) -> None:
        """A link records the bare id and the skills' closing save writes the draft, so a suffixed id
        cannot be edited as given. A request naming version n is told so and asked, and a hit whose
        link records a pulled version is handed to the catalog before any edit, since its save would
        be refused as a restore; the pull is of the bare id, so the draft comes down."""
        body = (self.TEMPLATES / "shared" / "catalog-id-bridge.md.j2").read_text(encoding="utf-8")
        assert "so search for the bare id" in body
        assert "**For `mt_…@<n>`, say so before any edit, and ask**" in body
        assert "**When its `pipelex-method.json` records a `synced_version`, it holds that version rather than the draft**" in body
        assert "Pass it the bare id, so it brings the draft's files to disk" in body

    def test_the_notice_saves_the_draft_and_never_publishes(self) -> None:
        """Since the drafts campaign a save writes the draft, which callers of the bare id
        do not run, so the three file-based skills save it themselves; the publish is the
        deployment and stays `/pipelex-catalog`'s. The notice is the one place three skills
        touch the catalog right after writing files, which is exactly where an autonomous
        publish would creep in."""
        body = (self.TEMPLATES / "shared" / "saved-copy-notice.md.j2").read_text(encoding="utf-8")
        assert "**Never publish here: a publish is `{{ skill_prefix }}pipelex-catalog`'s, on the user's request.**" in body
        assert "**Offer that; never do it.**" not in body
        assert "Never write or edit `pipelex-method.json`" in body
        assert "Once this skill's own final verdict has proven the change" in body

    def test_the_notice_never_forces_a_save_over_a_newer_draft(self) -> None:
        """The link records no hashes, so nothing here knows whether the catalog moved since
        the directory synced. The workshop does: it sends the link's token, and the platform
        refuses a save over a draft that moved, or from a directory holding a pulled version.
        So the notice sends nothing from the link but its id, and a refusal goes to the
        catalog, which asks the user, rather than being retried with a token or inline."""
        body = (self.TEMPLATES / "shared" / "saved-copy-notice.md.j2").read_text(encoding="utf-8")
        assert "**no `name`, no `expected_updated_at`, no `python`, no `link_dir`**" in body
        assert "never retry with a token or inline" in body
        # A link the save could not refresh makes the next save from the directory a refusal that a later
        # session reads as somebody else's save, so the notice relays the tool's words on it.
        assert "and its words on a link it could not write" in body
        # A key that may validate but not write the catalog makes the save a problem in the `account` domain; that
        # is this save's failure alone, never a reason to stop over a change already validated on disk.
        assert "when the tool is absent or refuses, a problem in the `account` domain included" in body
        assert "Leave the save to `{{ skill_prefix }}pipelex-catalog`, saying the change is not saved" in body
        bridge = (self.TEMPLATES / "shared" / "catalog-id-bridge.md.j2").read_text(encoding="utf-8")
        assert "`{{ skill_prefix }}pipelex-catalog` is what compares the two" in bridge
        assert "it is also the only way the work done here reaches the saved copy" not in bridge

    def test_edit_offers_a_publish_only_after_a_save(self) -> None:
        """With no link, or after a refused save, there is no draft of this change to publish."""
        body = self.skill("pipelex-edit")
        assert "to publish the draft once the closing save went through" in body
        assert "or to save a directory with no link as a new method" in body

    def test_organize_leaves_the_notice_to_design_when_design_called_it(self) -> None:
        """`/pipelex-design`'s delivery step invokes `/pipelex-organize` and
        carries the same notice, so an unguarded include says it twice in one
        flow. Since the size diet's phase 6 one condition governs both of
        organize's report notices, the stale-types one and this one."""
        body = self.skill("pipelex-organize")
        assert "**When invoked on its own rather than by `{{ skill_prefix }}pipelex-design`** (whose delivery step carries " in body

    def test_a_linked_run_sends_the_id_beside_the_files(self) -> None:
        """Box A step 5. A folder or files + `method_id` is the one legal selector pair
        (`pipelex-code-mcp/SPEC.md`'s Method Selectors): the folder runs and the id is
        run-history linkage."""
        body = self.skill("pipelex-run")
        assert "pipelex-method.json" in body
        assert "send its `method_id` beside step 2's source: the bundle runs" in body
        assert "filed under that method" in body

    def test_a_linked_run_does_not_read_as_the_saved_method_having_run(self) -> None:
        """The run appears under the method in the Studio's history while the
        content that ran is the directory's. Reporting the filing without that
        distinction tells the user the catalog's method ran, which is the one
        thing the pair does not mean."""
        body = self.skill("pipelex-run")
        assert "do not let the filing read as the saved method having run" in body

    def test_a_files_run_blames_the_pipefunc_only_when_the_failure_does(self) -> None:
        """Step 8's standing rule is to route once from the run's problem, `run_error`.
        Holding a `PipeFunc` is not evidence that one failed: a run that dies on
        a missing input upstream of the custom pipe would otherwise be declared
        a failure to find its function and sent to `/pipelex-catalog`, which is a
        deployment gesture and no cure for a missing input. The reading is the
        failure reference's since the size diet, and step 8 points at it before routing."""
        body = self.run_reference("failed-run.md")
        assert "Where the run's problem implicates finding or importing that function or its module" in body
        assert "**Where it says anything else, route on what it says**" in body
        assert "not evidence that it is what failed" in body
        assert "then read [failed-run.md](references/failed-run.md) before routing it" in self.skill("pipelex-run")

    def test_a_linked_run_carries_no_stored_python(self) -> None:
        """Verified in `pipelex-server`: a caller-supplied source takes
        precedence and the stored method is resolved only when no files were
        sent at all, so the assembled `.mthds` + `.py` run bundle is reached on
        the id-only path alone. A folder, like listed files, sends no `.py`, so a
        custom `PipeFunc` has no channel on any run of the directory — the skill has
        to say so, or it routes a user to bisect a failure whose cause is structural.
        It is acted on only when such a run fails, so the failure reference says it."""
        body = self.run_reference("failed-run.md")
        assert "no channel for its Python on any run of the directory" in body
        assert "never a `.py` file" in body
        assert "assembled into the run bundle server-side" in body

    def test_an_unknown_linkage_id_is_read_off_its_code(self) -> None:
        """A rejected payload and a refused execution locus on a linked run answer
        with codes of their own, located at `method_dir` or `files`, and only the
        unknown method answers `pipelex.catalog.not_found`, which names the id. The
        code is the discriminator, as it is in `/pipelex-catalog`'s save, where one
        location carries several causes. The reading is `linked-run.md`'s, which the
        stop table's row for that refusal points at."""
        body = self.run_reference("linked-run.md")
        assert "the problem's `code` is the discriminator rather than its wording" in body
        assert "api_host` the link file records" in body
        assert "without** the id" in body
        assert "| `mthds_run`: `pipelex.catalog.not_found`, on a linked run |" in self.skill("pipelex-run")

    def test_explain_reads_a_saved_method_and_writes_none_of_it(self) -> None:
        """Box F.4 amended. `mthds_get_method`'s other arm writes the sources
        and a link file to disk, so the one guard that matters for a strictly
        read-only skill is that it never passes `output_dir`."""
        body = self.skill("pipelex-explain")
        assert "mthds_get_method" in body
        assert "no `output_dir`" in body
        assert "Do not pass it, not even to a temporary directory." in body

    def test_explain_declares_only_the_read_half_of_the_catalog(self) -> None:
        """A read-only skill gains a catalog tool; the write ones stay out."""
        body = self.skill("pipelex-explain")
        assert f"{CLAUDE_TOOL_PREFIX}mthds_get_method" in body
        assert "mthds_save_method" not in body
        assert "mthds_list_methods" not in body

    def test_explain_says_a_bounded_read_is_partial(self) -> None:
        """The inline arm withholds whole files above its budget, carrying the
        name and byte size with no content. Explaining the rest as the whole
        library is step 1's own hazard, reached through a tool instead of
        through a missed file."""
        body = self.skill("pipelex-explain")
        assert "truncated" in body
        assert "the explanation is partial" in body
        assert "Never describe a withheld file's pipes as absent." in body

    def test_explain_keeps_an_empty_stored_source_distinct_from_an_unknown_id(self) -> None:
        """`method.package_invalid` and `pipelex.catalog.not_found`; one is somebody's draft and
        the other is a wrong id, and collapsing them sends the user hunting for
        a typo in an id that is correct."""
        body = self.skill("pipelex-explain")
        assert "different answers" in body
        assert "not a wrong id" in body

    def test_explain_falls_back_to_the_contract_where_the_read_tool_is_absent(self) -> None:
        """`mthds_get_method` arrived in a later workshop release than the tools
        beside it, so a workshop older than that release answers everything but
        the read, and an id there is explained at contract level. A narrower
        explanation, never a stop: explain's whole posture is that the workshop
        is optional."""
        body = self.skill("pipelex-explain")
        assert "narrower explanation, not a stop" in body

    def test_explain_names_the_one_cause_of_an_absent_read_tool(self) -> None:
        """Only a workshop older than the release carrying `mthds_get_method`
        answers the other `mthds_*` tools and not this one. The hosted console
        used to be named as a second cause, back when it served the same tool
        names; its tools are `pipelex_*` now, so it answers none of them, and
        the reference says its tools are no stand-in either. The cure is stated
        without a version, because `floors.pipelex_code_mcp` is a ceiling about the
        main-pipe signature and quoting it here would name the wrong release.
        The cause is the not-on-disk reference's since the size diet, and the
        skill's stop row names it through it."""
        body = self.skill("pipelex-explain")
        reference = (self.REPO_ROOT / "pipelex-code-claude" / "skills" / "pipelex-explain" / "references" / "not-on-disk.md").read_text(
            encoding="utf-8"
        )
        assert "a local workshop that predates the tool" in reference
        assert "npx -y @pipelex/code-mcp@latest" in reference
        assert "hosted console" not in reference, "the console serves no `mthds_*` tool, so it is no cause of this one's absence"
        assert "`pipelex_*` tools" in reference
        assert "name the cause [not-on-disk.md](references/not-on-disk.md) gives" in body

    def test_explain_validates_the_bare_id_where_suffixes_are_refused(self) -> None:
        """A platform that does not resolve versions yet refuses `mt_…@draft`, and its hint says a bare
        id reads the draft there, so the explanation keeps its verdict by validating the bare id."""
        reference = (self.REPO_ROOT / "pipelex-code-claude" / "skills" / "pipelex-explain" / "references" / "not-on-disk.md").read_text(
            encoding="utf-8"
        )
        assert "A platform that does not resolve versions yet refuses the suffix" in reference
        assert "validate the bare id then" in reference

    def test_explain_still_reads_an_invalid_catalog_id_from_its_source(self) -> None:
        """The stops table is titled for where the skill stops, so an agent
        reads it as the authority. A row collapsing an id with an address there
        — no source to explain, stop — discards the source this phase taught the
        skill to read."""
        body = self.skill("pipelex-explain")
        assert "| a **catalog id** does not validate | explain it from the source read above" in body
        assert "| a published **address** does not validate |" in body
        assert "an **id or address** does not validate" not in body

    def test_explain_stays_out_of_the_hard_stop_roster(self) -> None:
        """`MCP_SKILLS` asserts a skill that stops without the workshop. Explain
        gained a third tool and still explains local source without any."""
        assert "pipelex-explain" not in MCP_SKILLS

    def test_the_lab_stays_out_of_the_hard_stop_roster(self) -> None:
        """The lab frames a use case and writes keys with no workshop at all, and
        stops before its loop, which is the only move that reads a run."""
        assert "pipelex-lab" not in MCP_SKILLS


class TestSkillScriptsCopy:
    """A skill's `scripts/` travels beside its `references/`, executable bit and all.

    A skill runs its scripts by path, so the build must copy them into every
    target, keep the bit that lets them run, and let the freshness check see a
    copy that lost either its bytes or its bit (box E of the size diet's design).
    """

    @staticmethod
    def _repo(tmp_path: Path) -> Path:
        base = tmp_path / "repo"
        (base / "templates" / "skills" / "demo").mkdir(parents=True)
        (base / "templates" / "skills" / "demo" / "SKILL.md.j2").write_text("demo\n", encoding="utf-8")
        scripts = base / "skills" / "demo" / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "probe.sh").write_text("#!/bin/sh\necho probe-ok\n", encoding="utf-8")
        (scripts / "probe.sh").chmod(0o755)
        (base / "skills" / "demo" / "references").mkdir()
        (base / "skills" / "demo" / "references" / "branch.md").write_text("branch\n", encoding="utf-8")
        return base

    def test_scripts_are_copied_executable_and_fresh(self, tmp_path: Path) -> None:
        base = self._repo(tmp_path)
        out = tmp_path / "out"
        setup_static_assets(base, out, base / "templates", None)

        copied = out / "skills" / "demo" / "scripts" / "probe.sh"
        assert copied.read_bytes() == (base / "skills" / "demo" / "scripts" / "probe.sh").read_bytes()
        assert os.access(copied, os.X_OK), "the build dropped the script's executable bit"
        assert (out / "skills" / "demo" / "references" / "branch.md").is_file()
        assert static_asset_mismatches(base, out, base / "templates", None) == []

    def test_a_copy_that_lost_its_executable_bit_is_reported(self, tmp_path: Path) -> None:
        base = self._repo(tmp_path)
        out = tmp_path / "out"
        setup_static_assets(base, out, base / "templates", None)

        (out / "skills" / "demo" / "scripts" / "probe.sh").chmod(0o644)
        problems = static_asset_mismatches(base, out, base / "templates", None)
        assert any(problem.strip().startswith("MODE:") and "probe.sh" in problem for problem in problems), problems

    def test_a_stale_or_orphan_script_is_reported_and_a_retired_directory_is_cleared(self, tmp_path: Path) -> None:
        base = self._repo(tmp_path)
        out = tmp_path / "out"
        setup_static_assets(base, out, base / "templates", None)

        copied = out / "skills" / "demo" / "scripts" / "probe.sh"
        copied.write_text("#!/bin/sh\necho drift\n", encoding="utf-8")
        assert any("STALE" in problem for problem in static_asset_mismatches(base, out, base / "templates", None))

        shutil.rmtree(base / "skills" / "demo" / "scripts")
        assert orphaned_outputs(base, out, static_asset_outputs(base, out, base / "templates", None)) == [
            out / "skills" / "demo" / "scripts" / "probe.sh"
        ]
        setup_static_assets(base, out, base / "templates", None)
        assert not (out / "skills" / "demo" / "scripts").exists(), "a retired scripts/ directory kept shipping"
        assert static_asset_mismatches(base, out, base / "templates", None) == []


class TestRenderedFrontmatterShape:
    """The size diet's box F: the frontmatter partial leaves no blank line inside the block."""

    REPO_ROOT = Path(__file__).parents[2]

    @pytest.mark.parametrize("target", ["pipelex-code-claude", "pipelex-code-codex", "pipelex-code-vibe"])
    def test_no_blank_line_inside_the_frontmatter(self, target: str) -> None:
        for skill_md in sorted((self.REPO_ROOT / target / "skills").glob("*/SKILL.md")):
            text = skill_md.read_text(encoding="utf-8")
            block = text[4 : text.index("\n---\n", 4)]
            assert "\n\n" not in block, f"{skill_md.relative_to(self.REPO_ROOT)}: a blank line inside the frontmatter"
