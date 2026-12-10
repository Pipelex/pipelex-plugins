"""Where a method's files live: the `files` variable, and the workspace forms it selects.

`files = "disk"` is every in-repo target's form, which the freshness check holds byte for byte to what the
build rendered before the variable existed. `files = "workspace"` renders the forms the Studio's build
assistant kept as forks of its own until they moved here: `pipelex-inputs` templating only the method open
in the workspace, and the not-on-disk reference of `pipelex-explain` for tools that read a bare id as the
draft and take no published address (docs/build-targets.md, "Where a method's files live"). A reference that
differs by form is rendered from a template, which neither renderer lets a static file shadow.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from scripts.gen_skill_docs import TemplateVarValue, build_target, load_target_config, merge_template_vars, render_templates
from scripts.outside_render import declaration_errors, load_outside_target, render_outside

REPO_ROOT = Path(__file__).parents[2]
NOT_ON_DISK = Path("skills/pipelex-explain/references/not-on-disk.md")


def _render(files: str, skills: list[str]) -> dict[Path, str]:
    config = load_target_config(REPO_ROOT / "targets", "prod")
    template_vars: dict[str, TemplateVarValue] = merge_template_vars(config.template_vars, {"files": files})
    rendered = render_templates(REPO_ROOT / "templates", REPO_ROOT, template_vars, include_skills=skills, target_name=config.name)
    return {path.relative_to(REPO_ROOT): text for path, text in rendered.items()}


class TestFilesForms:
    def test_disk_is_the_default(self) -> None:
        config = load_target_config(REPO_ROOT / "targets", "prod")
        assert config.template_vars["files"] == "disk"

    def test_another_value_is_refused(self) -> None:
        """Every template branches on `files == "workspace"`, so a misspelled value would render the disk form silently."""
        with pytest.raises(SystemExit, match="files = 'workspaces'"):
            _render("workspaces", ["pipelex-inputs"])

    def test_inputs_templates_only_the_method_in_the_workspace(self) -> None:
        body = _render("workspace", ["pipelex-inputs"])[Path("skills/pipelex-inputs/SKILL.md")]
        assert "### 1. The target\n\nThe template reads only the method's workspace" in body
        assert "three forms" not in body
        assert "never template the workspace in its place" in body
        assert "read [published-address.md](references/published-address.md) before the first call" not in body, "no tool here takes an address"
        assert "An `Audio` input is never made up here" in body
        assert "whose `SKILL.md` sits beside this one" not in body

    def test_inputs_on_disk_keeps_its_three_forms(self) -> None:
        body = _render("disk", ["pipelex-inputs"])[Path("skills/pipelex-inputs/SKILL.md")]
        assert "### 1. The target: three forms\n\n- **A local bundle**" in body
        assert "The template reads only the method's workspace" not in body
        assert "An `Audio` input is never made up here" not in body

    def test_the_not_on_disk_reference_takes_the_workspace_form(self) -> None:
        workspace = _render("workspace", ["pipelex-explain"])[NOT_ON_DISK]
        disk = _render("disk", ["pipelex-explain"])[NOT_ON_DISK]
        assert "## A published address: not readable here" in workspace
        assert "## Without `mthds_get_method`" not in workspace
        assert "## A published address: its contract" in disk
        assert "## A published address: not readable here" not in disk
        for text in (workspace, disk):
            assert text.startswith("# A method that is not on disk\n\nRead this when ")
            assert "\n\n\n" not in text and "{%" not in text

    def test_the_explain_pointer_names_the_version_by_the_selector_in_the_workspace(self) -> None:
        """The workspace's tools return no `version`, as the workspace reference says, so the skill's own pointer agrees."""
        workspace = _render("workspace", ["pipelex-explain"])[Path("skills/pipelex-explain/SKILL.md")]
        disk = _render("disk", ["pipelex-explain"])[Path("skills/pipelex-explain/SKILL.md")]
        assert "from the selector you passed, since the result carries no `version`" in workspace
        assert "as the result's `version` says" not in workspace
        assert "the draft or version n, as the result's `version` says." in disk

    def test_the_build_refuses_a_static_file_beside_a_rendered_reference(self, tmp_path: Path) -> None:
        for name in ("templates", "skills", "targets"):
            shutil.copytree(REPO_ROOT / name, tmp_path / name)
        static = tmp_path / NOT_ON_DISK
        static.parent.mkdir(parents=True, exist_ok=True)
        static.write_text("# A stale copy\n", encoding="utf-8")
        config = load_target_config(tmp_path / "targets", "prod")
        with pytest.raises(SystemExit, match="produced both by a template"):
            build_target(tmp_path, config)
        assert not (tmp_path / config.source).exists(), "the refusal comes before the build writes or copies anything"

    def test_an_outside_target_replaces_the_template_rather_than_the_file(self, tmp_path: Path) -> None:
        """A static file at a rendered reference's path, which is how the build assistant's replacement of the
        reference looked before it moved upstream, is refused with the template to replace instead."""
        source = tmp_path / "src"
        (source / NOT_ON_DISK).parent.mkdir(parents=True)
        (source / NOT_ON_DISK).write_text("# Ours\n", encoding="utf-8")
        target_file = source / "outside-forms.toml"
        target_file.write_text(
            '[render]\noutput = "../rendered"\n\n[vars]\nplatform = "agent-skills"\nharness_name = "the harness"\nskill_dir = "<skill-dir>"\n',
            encoding="utf-8",
        )
        errors = declaration_errors(load_outside_target(target_file))
        assert any(
            "templates/skills/pipelex-explain/references/not-on-disk.md.j2" in error and "replace the template" in error for error in errors
        ), errors

    def test_an_outside_rendered_reference_never_hides_behind_a_static_file(self, tmp_path: Path) -> None:
        """An outside template rendering a reference at an upstream static file's path is refused rather than
        silently replaced by the static file, which would ship with every check green."""
        source = tmp_path / "src"
        template = source / "templates/skills/pipelex-inputs/references/synthetic.md.j2"
        template.parent.mkdir(parents=True)
        template.write_text("# Ours\n", encoding="utf-8")
        target_file = source / "outside-forms.toml"
        target_file.write_text(
            '[render]\noutput = "../rendered"\n\n[skills]\ninclude = ["pipelex-inputs"]\n\n'
            '[vars]\nplatform = "agent-skills"\nharness_name = "the harness"\nskill_dir = "<skill-dir>"\n',
            encoding="utf-8",
        )
        target = load_outside_target(target_file)
        with pytest.raises(SystemExit, match=r"pipelex-inputs/references/synthetic\.md: produced both by a rendered reference"):
            render_outside(target)
