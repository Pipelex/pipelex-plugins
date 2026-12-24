"""The tool vocabulary: every template names a tool through `[vars.tools]`, and a target's table renames them all.

The skills used to write the workshop's tool names bare, which every target so far could call. A host whose
server names its tools otherwise renders the same templates with its own table (docs/build-targets.md, "The
tool vocabulary"), so what these pin is that no template spells a name, that the check holding that rule
catches each way of breaking it, and that an override reaches every rendered file.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from scripts.check import TOOL_NAME_PATTERN, check_tool_vocabulary, load_tool_vocabulary
from scripts.gen_skill_docs import load_target_config, merge_template_vars, render_templates

REPO_ROOT = Path(__file__).parents[2]
TARGETS = ("claude", "codex", "mistral", "pipelex")


def _layout(tmp_path: Path, tools: dict[str, str], templates: dict[str, str]) -> Path:
    """A repository holding only what `check_tool_vocabulary` reads: the defaults' `[vars.tools]` and some templates."""
    defaults = "[vars.tools]\n" + "".join(f'{role} = "{name}"\n' for role, name in tools.items())
    (tmp_path / "targets").mkdir()
    (tmp_path / "targets" / "defaults.toml").write_text(defaults, encoding="utf-8")
    for rel, text in templates.items():
        path = tmp_path / "templates" / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return tmp_path


class TestToolVocabulary:
    def test_the_repository_names_every_tool_through_the_vocabulary(self) -> None:
        assert check_tool_vocabulary(REPO_ROOT) == []

    def test_a_spelled_name_the_table_holds_is_refused_naming_its_role(self, tmp_path: Path) -> None:
        base = _layout(
            tmp_path,
            {"validate": "mthds_validate"},
            {"skills/a/SKILL.md.j2": "Call `{{ tools.validate }}`, then `mthds_validate` again.\n"},
        )
        errors = check_tool_vocabulary(base)
        assert len(errors) == 1
        assert "templates/skills/a/SKILL.md.j2:1" in errors[0]
        assert "{{ tools.validate }}" in errors[0]

    def test_a_claude_tool_name_is_refused_too(self, tmp_path: Path) -> None:
        """The frontmatter's `allowed-tools` spells the name after Claude's server prefix, where `\\b` sees no boundary."""
        base = _layout(
            tmp_path,
            {"validate": "mthds_validate"},
            {"skills/a/SKILL.md.j2": "{{ tools.validate }}\n  - {{ claude_tool_prefix }}mthds_validate\n"},
        )
        assert len(check_tool_vocabulary(base)) == 1

    def test_a_name_the_table_lacks_is_refused_asking_for_a_role(self, tmp_path: Path) -> None:
        base = _layout(
            tmp_path,
            {"validate": "mthds_validate"},
            {"skills/a/SKILL.md.j2": "{{ tools.validate }} then `mthds_brand_new`.\n"},
        )
        errors = check_tool_vocabulary(base)
        assert len(errors) == 1
        assert "has no role for" in errors[0]

    def test_a_named_lookalike_is_not_a_tool(self, tmp_path: Path) -> None:
        base = _layout(
            tmp_path,
            {"validate": "mthds_validate"},
            {"skills/shared/writing-mthds.md.j2": '{{ tools.validate }}\nmthds_version = ">=9.2.0"\n'},
        )
        assert check_tool_vocabulary(base) == []

    def test_a_role_no_template_reads_is_refused(self, tmp_path: Path) -> None:
        base = _layout(
            tmp_path,
            {"validate": "mthds_validate", "codegen": "mthds_codegen"},
            {"skills/a/SKILL.md.j2": "{{ tools.validate }}\n"},
        )
        errors = check_tool_vocabulary(base)
        assert len(errors) == 1
        assert "`codegen` is read by no template" in errors[0]

    def test_a_role_named_only_in_a_comment_is_unread(self, tmp_path: Path) -> None:
        """A Jinja comment renders nothing, so overriding a role only a comment mentions changes no skill."""
        base = _layout(
            tmp_path,
            {"validate": "mthds_validate", "codegen": "mthds_codegen"},
            {"skills/a/SKILL.md.j2": "{#- the codegen step calls {{ tools.codegen }} -#}\n{{ tools.validate }}\n"},
        )
        errors = check_tool_vocabulary(base)
        assert len(errors) == 1
        assert "`codegen` is read by no template" in errors[0]

    def test_a_misspelled_role_in_a_target_is_refused(self) -> None:
        """A role the defaults lack would merge in unread and leave every default name in place."""
        config = load_target_config(REPO_ROOT / "targets", "claude")
        with pytest.raises(SystemExit, match=r"\[vars\.tools\] inputs_templates: no such role"):
            merge_template_vars(config.template_vars, {"tools": {"inputs_templates": "host_template"}})

    @staticmethod
    def _renamed_skills(target_name: str) -> str:
        """Every skill file `target_name` renders when each role is renamed `host_<role>`, after checking none names a default."""
        config = load_target_config(REPO_ROOT / "targets", target_name)
        defaults = load_tool_vocabulary(REPO_ROOT)
        renamed = {role: f"host_{role}" for role in defaults}
        include_skills = config.include_skills
        template_vars = merge_template_vars(config.template_vars, {"tools": renamed})
        if config.single_skill is not None:
            # The one-skill package renders every skill of the target and its own.
            include_skills = [*(include_skills or []), *config.single_skill.include]
        rendered = render_templates(REPO_ROOT / "templates", REPO_ROOT, template_vars, include_skills=include_skills, target_name=config.name)
        skills = {path: text for path, text in rendered.items() if path.relative_to(REPO_ROOT).parts[0] == "skills"}
        default_names = set(defaults.values())
        for path, text in skills.items():
            left = sorted({match.group(0) for match in TOOL_NAME_PATTERN.finditer(text)} & default_names)
            assert left == [], f"{target_name}: {path.relative_to(REPO_ROOT)} still names {left}"
        return "\n".join(skills.values())

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_every_rendered_file_takes_the_targets_names(self, target_name: str) -> None:
        """A target that renames every tool ships no rendered file naming a default one."""
        self._renamed_skills(target_name)

    def test_every_role_reaches_a_target(self) -> None:
        """Each role reaches some target's rendering. The file roles are the workspace forms' alone, so a disk
        target never renders them, and the workshop's catalog roles are the disk forms' alone."""
        everything = "\n".join(self._renamed_skills(target_name) for target_name in TARGETS)
        for role in load_tool_vocabulary(REPO_ROOT):
            assert re.search(rf"\bhost_{role}\b", everything), f"role `{role}` reaches no target's rendered file"

    def test_a_partial_override_keeps_the_other_names(self) -> None:
        """A table merges key by key, so a target renaming one tool keeps the defaults' other names."""
        config = load_target_config(REPO_ROOT / "targets", "claude")
        template_vars = merge_template_vars(config.template_vars, {"tools": {"validate": "host_validate"}})
        tools = template_vars["tools"]
        assert isinstance(tools, dict)
        assert tools["validate"] == "host_validate"
        assert tools["run"] == "mthds_run"
