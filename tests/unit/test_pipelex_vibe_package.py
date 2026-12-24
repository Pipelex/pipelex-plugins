"""The Pipelex target's one-skill package: its skills laid out as the one skill Mistral Vibe on the web and on the desktop
imports as a folder (docs/build-targets.md, "The one-skill package")."""

from __future__ import annotations

import dataclasses
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest
import yaml

from scripts.check import (
    _single_skill_frontmatter_errors,  # pyright: ignore[reportPrivateUsage]
    check_pipelex_plugin_no_command,
    check_pipelex_plugin_skills,
    check_pipelex_plugin_tool_names,
    check_pipelex_vibe_skill,
)
from scripts.gen_skill_docs import TargetConfig, build_target, git_ignored, list_targets, load_target_config, resolve_output_dir
from scripts.package_zips import PIPELEX_TARGET, package
from scripts.single_skill import (
    DESCRIPTION_MAX_CHARS,
    FILE_MAX_BYTES,
    SingleSkill,
    SingleSkillError,
    drop_skill_slashes,
    folder_errors,
    lay_out,
    parse_single_skill,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
SPEC = SingleSkill(source="out/", name="one", entry="entry", description="Does one thing.", vars={})


def _config() -> TargetConfig:
    return load_target_config(REPO_ROOT / "targets", PIPELEX_TARGET)


def _spec() -> SingleSkill:
    spec = _config().single_skill
    assert spec is not None, "the Pipelex target has no [single_skill]"
    return spec


def _folder() -> Path:
    spec = _spec()
    return resolve_output_dir(REPO_ROOT, spec.source) / spec.name


def _rendered() -> dict[str, str]:
    """The Pipelex target's build, by path relative to the repository."""
    result = build_target(REPO_ROOT, _config(), dry_run=True)
    return {path.relative_to(REPO_ROOT).as_posix(): content for path, content in result.files.items()}


def _target_copy(tmp_path: Path, table: str) -> Path:
    """A copy of targets/ whose Pipelex target ends with `table` in place of its own [single_skill]."""
    targets = tmp_path / "targets"
    shutil.copytree(REPO_ROOT / "targets", targets)
    target = targets / f"{PIPELEX_TARGET}.toml"
    text = target.read_text(encoding="utf-8")
    target.write_text(text[: text.index("[single_skill]")] + table, encoding="utf-8")
    return targets


def _folder_copy(tmp_path: Path) -> Path:
    folder = tmp_path / "pipelex"
    shutil.copytree(_folder(), folder)
    return folder


def _files(folder: Path) -> list[Path]:
    """The folder's files, less those git ignores, such as the `.DS_Store` a file picker leaves: the build owns the rest."""
    files = [path for path in folder.rglob("*") if path.is_file()]
    ignored = git_ignored(folder, files)
    return sorted(path for path in files if path not in ignored)


class TestLayout:
    def test_the_entry_skill_is_the_root_and_the_others_sit_beside_it(self) -> None:
        spec, config = _spec(), _config()
        folder = f"{spec.source}{spec.name}"
        files = {path for path in _rendered() if path.startswith(spec.source)}
        assert f"{folder}/SKILL.md" in files
        assert f"{spec.source}README.md" in files
        assert not any(path.startswith(f"{folder}/{spec.entry}/") for path in files)
        assert config.include_skills is not None
        for skill in config.include_skills:
            if skill != spec.entry:
                assert f"{folder}/{skill}/SKILL.md" in files, f"the sub-skill {skill} is missing"
        assert any(path.startswith(f"{folder}/shared/") for path in files)

    def test_the_root_takes_the_package_frontmatter(self) -> None:
        spec = _spec()
        text = (_folder() / "SKILL.md").read_text(encoding="utf-8")
        frontmatter = yaml.safe_load(text[4 : text.index("\n---\n", 4)])
        assert frontmatter == {"name": spec.name, "description": spec.description}
        assert len(spec.description) <= DESCRIPTION_MAX_CHARS

    def test_the_description_opens_the_skill_for_code_around_a_method(self) -> None:
        """Vibe opens the skill by its description alone, and a request for a web app may name no Pipelex tool."""
        text = (_folder() / "SKILL.md").read_text(encoding="utf-8")
        description = yaml.safe_load(text.split("---\n")[1])["description"]
        assert "to make a web app, a method app, a website or any code around a method" in description

    def test_every_path_is_corrected_for_the_move(self) -> None:
        folder = _folder()
        root = (folder / "SKILL.md").read_text(encoding="utf-8")
        assert "| `pipelex-design/SKILL.md` |" in root
        assert "(shared/branded-documents.md)" in root
        # The root climbs nowhere: the only `../` it writes is the one it tells a sub-skill about.
        assert root.count("../") == 1
        assert "climbs one folder with `../`" in root
        sub_skill = (folder / "pipelex-run" / "SKILL.md").read_text(encoding="utf-8")
        assert "](../SKILL.md)" in sub_skill
        assert "pipelex-build" not in "".join(path.read_text(encoding="utf-8") for path in _files(folder))

    def test_the_vibe_wording_is_rendered(self) -> None:
        root = (_folder() / "SKILL.md").read_text(encoding="utf-8")
        assert "**Works best with Mistral Large 4 at high effort.**" in root
        assert "**This skill is a folder of several files, and this file is only its entry.**" in root
        assert "Open the sub-skill for the work and follow it:" in root
        assert "on Vibe's Connectors page" in root
        assert "on the plugin's page in their host's settings" not in root

    def test_the_root_routes_a_run_before_any_build_tool_stop(self) -> None:
        """A runner's role is offered the run tools and no build tool, so a run must reach `pipelex-run` before the root's stop."""
        root = (_folder() / "SKILL.md").read_text(encoding="utf-8")
        route = root.index(
            "**When the user only wants to run a method, follow a run or get its results, open [`pipelex-run`](pipelex-run/SKILL.md) now"
        )
        assert route < root.index("STOP")
        assert route < root.index("## Requirements")
        assert (
            "**If the user wants a method built or changed, or, when you have a shell, code made around one, and the Pipelex MCP's build tools"
            " are absent from this session**, STOP." in root
        )
        assert "are required to build or change a method, or to make code around one: nothing here does either without them." in root

    def test_the_root_keeps_a_change_and_run_here(self) -> None:
        """ "Change X and run it" is a build first: the root routes only a plain run to `pipelex-run`, so the change is made and
        its draft tried rather than the unchanged published version run."""
        root = (_folder() / "SKILL.md").read_text(encoding="utf-8")
        assert "A request to change a method and run it stays here: make the change first, then try its draft (`mt_…@draft`) as step 3 says." in root

    def test_the_plugin_packages_keep_their_build_requirements(self) -> None:
        """The run route and the narrowed stop are the one-skill package's: each plugin's `pipelex-run` is a skill its host opens itself."""
        for plugin_dir in ("pipelex", "pipelex-agent"):
            text = (REPO_ROOT / plugin_dir / "skills" / "pipelex-build" / "SKILL.md").read_text(encoding="utf-8")
            assert "follow a run or get its results, open [`pipelex-run`]" not in text, plugin_dir
            assert "are required: nothing here builds a method without them." in text, plugin_dir
            assert "**If the Pipelex MCP's build tools are absent from this session**, STOP." in text, plugin_dir

    def test_the_run_hands_over_a_picture_as_its_link(self) -> None:
        """Vibe drops a tool result's pictures, so the one-skill package sends a picture through `pipelex_file_links` alone. The
        sentence each package says it with is in the registry of test_skill_guards.py."""
        run = (_folder() / "pipelex-run" / "SKILL.md").read_text(encoding="utf-8")
        assert "`pipelex_run_status` and `pipelex_file_links`** are optional" in run
        assert "so never call `pipelex_show_images`" in run
        assert run.count("pipelex_show_images") == 1
        for plugin_dir in ("pipelex", "pipelex-agent"):
            text = (REPO_ROOT / plugin_dir / "skills" / "pipelex-run" / "SKILL.md").read_text(encoding="utf-8")
            assert "`pipelex_run_status`, `pipelex_show_images` and `pipelex_file_links`** are optional" in text, plugin_dir
            assert "**When the user asks to see one**" not in text, plugin_dir

    def test_the_run_never_shows_a_method_again_for_its_form(self) -> None:
        """The Pipelex MCP draws Vibe's form on every show and ignores `inputs_in_chat` there, so the one-skill package never
        asks for it; the plugins keep the terminal's route, since Claude Code's terminal is read as a host that draws views."""
        run = (_folder() / "pipelex-run" / "SKILL.md").read_text(encoding="utf-8")
        assert "inputs_in_chat" not in run
        assert "**This host draws the form on every show**: never show the method again to get the form or its inputs." in run
        assert "**When the user says they see no form**, point them to the method in the Pipelex Studio" in run
        for plugin_dir in ("pipelex", "pipelex-agent"):
            text = (REPO_ROOT / plugin_dir / "skills" / "pipelex-run" / "SKILL.md").read_text(encoding="utf-8")
            assert "show the method again with the same arguments and `inputs_in_chat: true`" in text, plugin_dir
            assert "**This host draws the form on every show**" not in text, plugin_dir

    def test_a_build_never_shows_the_draft_again_for_its_form(self) -> None:
        """Where the Pipelex MCP draws the form on every show (`hosted.form_always_drawn`), the entry's try step and the
        hand-off where a build ends never offer a run in chat nor show the draft again, and send a user who sees no form to
        the Pipelex Studio; the plugins render both sentences as before."""
        folder = _folder()
        root = (folder / "SKILL.md").read_text(encoding="utf-8")
        assert (
            "This host draws the form on every show, so never show the draft again to get it. **When the user says they see no form**,"
            " point them to the method in the Pipelex Studio, which runs it too." in root
        )
        assert "Where no form is drawn" not in root
        for skill in ("pipelex-design", "pipelex-edit", "pipelex-meaning"):
            text = (folder / skill / "SKILL.md").read_text(encoding="utf-8")
            assert (
                "This host draws the form on every show, so never show the draft again for it; send a user who sees none to the method"
                " in the Pipelex Studio." in text
            ), skill
            assert "Where none is drawn, offer the run" not in text, skill
        for plugin_dir in ("pipelex", "pipelex-agent"):
            entry = (REPO_ROOT / plugin_dir / "skills" / "pipelex-build" / "SKILL.md").read_text(encoding="utf-8")
            assert "Where no form is drawn, as in Claude Code's terminal, offer to run the draft in the conversation" in entry, plugin_dir
            assert "This host draws the form on every show" not in entry, plugin_dir
            for skill in ("pipelex-design", "pipelex-edit", "pipelex-meaning"):
                text = (REPO_ROOT / plugin_dir / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
                assert "Where none is drawn, offer the run; [`pipelex-run`](../pipelex-run/SKILL.md) makes it on a yes." in text, (plugin_dir, skill)
                assert "This host draws the form on every show" not in text, (plugin_dir, skill)

    def test_the_package_checks_read_the_one_skill_package(self, tmp_path: Path) -> None:
        for name in ("targets", "pipelex", "pipelex-agent", "pipelex-vibe"):
            shutil.copytree(REPO_ROOT / name, tmp_path / name)
        sub_skill = tmp_path / "pipelex-vibe" / "pipelex" / "pipelex-edit" / "SKILL.md"
        sub_skill.write_text(sub_skill.read_text(encoding="utf-8") + "\nCall `mthds_validate`, then run `pipelex validate`.\n", encoding="utf-8")
        (tmp_path / "pipelex-vibe" / "pipelex" / "pipelex-lab").mkdir()
        assert any("pipelex-vibe/pipelex/pipelex-edit/SKILL.md" in error for error in check_pipelex_plugin_tool_names(tmp_path))
        assert any("pipelex-vibe/pipelex/pipelex-edit/SKILL.md" in error for error in check_pipelex_plugin_no_command(tmp_path))
        assert any("pipelex-vibe/pipelex/pipelex-lab" in error for error in check_pipelex_plugin_skills(tmp_path))

    def test_the_tool_name_scan_skips_an_ignored_binary_file(self, tmp_path: Path) -> None:
        """A `.DS_Store` a file picker leaves in the folder is ignored by git, ships nowhere and is never read as text."""
        subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
        (tmp_path / ".gitignore").write_text(".DS_Store\n", encoding="utf-8")
        for name in ("targets", "pipelex", "pipelex-agent", "pipelex-vibe"):
            shutil.copytree(REPO_ROOT / name, tmp_path / name)
        binary = b"\x00\x00\x00\x01Bud1\xff\xfe\x80\x81"
        for folder in (tmp_path / "pipelex-vibe", tmp_path / "pipelex-vibe" / "pipelex"):
            (folder / ".DS_Store").write_bytes(binary)
        assert check_pipelex_plugin_tool_names(tmp_path) == []
        assert check_pipelex_vibe_skill(tmp_path) == []


class TestMistralDeploy:
    """Hosting a method on Mistral (L-261223-435ea0): a sub-skill of this package alone, since the Pipelex MCP serves its two
    tools to Mistral Vibe alone."""

    TOOLS = ("pipelex_prepare_mistral_project", "pipelex_mistral_project_status")

    @staticmethod
    def _sub_skill() -> str:
        return (_folder() / "pipelex-mistral-deploy" / "SKILL.md").read_text(encoding="utf-8")

    def test_no_other_package_carries_it_or_names_its_tools(self) -> None:
        assert _spec().include == ("pipelex-mistral-deploy",)
        for target in list_targets(REPO_ROOT / "targets"):
            result = build_target(REPO_ROOT, load_target_config(REPO_ROOT / "targets", target), dry_run=True)
            for path, text in result.files.items():
                rel = path.relative_to(REPO_ROOT).as_posix()
                if not rel.startswith(_spec().source):
                    for name in ("pipelex-mistral-deploy", *self.TOOLS):
                        assert name not in rel and name not in text, f"{rel} names {name}"

    def test_the_check_refuses_its_tools_in_a_plugin_package(self, tmp_path: Path) -> None:
        for name in ("targets", "pipelex", "pipelex-agent", "pipelex-vibe"):
            shutil.copytree(REPO_ROOT / name, tmp_path / name)
        assert check_pipelex_plugin_tool_names(tmp_path) == []
        skill = tmp_path / "pipelex" / "skills" / "pipelex-run" / "SKILL.md"
        skill.write_text(skill.read_text(encoding="utf-8") + f"\nCall `{self.TOOLS[0]}`.\n", encoding="utf-8")
        errors = check_pipelex_plugin_tool_names(tmp_path)
        assert len(errors) == 1 and errors[0].startswith("pipelex/skills/pipelex-run/SKILL.md:")

    def test_the_root_routes_hosting_before_the_code_step(self) -> None:
        root = (_folder() / "SKILL.md").read_text(encoding="utf-8")
        description = yaml.safe_load(root.split("---\n")[1])["description"]
        assert "to host or deploy a method on Mistral as a Mistral Workflow" in description
        route = root.index("open [`pipelex-mistral-deploy`](pipelex-mistral-deploy/SKILL.md) and follow it, never step 5.")
        assert route < root.index("## Requirements")
        assert "the projects for it built without deploying them" in root[:route]
        assert "to build a Mistral worker from a method" in description
        assert (
            "| to host it on Mistral, build the projects for that, or update it there | `pipelex-mistral-deploy/SKILL.md` |\n\nRead the verdict"
            in root
        )
        step = root[root.index("### 5. Make code around it") :]
        assert step.index("pipelex-mistral-deploy") < step.index("pipelex_prepare_code")
        assert "or for a web app with no word of Mistral hosting, is no such request" in root

    def test_absent_tools_are_told_apart_from_a_missing_connection(self) -> None:
        text = self._sub_skill()
        assert "**If every Pipelex MCP tool is absent from this session**, STOP. The Pipelex MCP isn't connected" in text
        runner = text.index("When `pipelex_create_method` is absent too, the user is signed in with a runner's role")
        assert runner < text.index("does not offer hosting on Mistral yet")

    def test_the_deployment_order(self) -> None:
        text = self._sub_skill()
        steps = (
            "up to the extraction and no further",
            "matches `archive.sha256`",
            "outside any Git repository",
            "For a build-only request, give the two folders and stop here.",
            "**Deploy the worker from its own folder**",
            "**Deploy the method app from its own folder**",
            "**Wait until the user says the settings are in place.**",
            "Then deploy both again from the same folders, the worker first",
        )
        positions = [text.index(step) for step in steps]
        assert positions == sorted(positions)

    def test_an_update_settles_its_settings_and_its_worker_before_the_method_app(self) -> None:
        text = self._sub_skill()
        update = text[text.index("### 6. Update a deployment") : text.index("## When something goes wrong")]
        steps = (
            "wait until they say it is in place",
            "Deploy the worker from its new folder.",
            "**An updated worker must be healthy before you deploy its method app**",
            "Then deploy the method app",
        )
        positions = [update.index(step) for step in steps]
        assert positions == sorted(positions)

    def test_storage_is_the_guide_s_to_explain(self) -> None:
        """The answer carries the guide's address, so the skill holds none and names no setting whose list could drift."""
        text = self._sub_skill()
        assert "`storage_guide_url`" in text
        assert "http" not in text
        assert re.search(r"\b[A-Z0-9]+_[A-Z0-9_]+\b", text) is None

    def test_mistral_s_console_is_never_called_the_studio_alone(self) -> None:
        for match in re.finditer(r"(\w+) Studio\b", self._sub_skill()):
            assert match.group(1) in {"Mistral", "Pipelex", "the"}, match.group(0)
        assert self._sub_skill().count("the Studio") == 1  # the shared guard on the Pipelex Studio's link


class TestLayOut:
    FILES = {  # noqa: RUF012 — read only
        "entry/SKILL.md": (
            "---\nname: entry\ndescription: x\n---\n\n"
            "Open `../other/SKILL.md` or [it](../other/SKILL.md#step), see [ref](../shared/ref.md), run /other.\n\n"
            "```\n../other/SKILL.md /other\n```\n"
        ),
        "other/SKILL.md": (
            "---\nname: other\ndescription: y\n---\n\n"
            "Back to [`entry`](../entry/SKILL.md), or `../shared/ref.md`, or `../missing/SKILL.md`;"
            " see https://example.com/a/b.md and [x](/other-docs).\n"
        ),
        "shared/ref.md": "# Ref\n\nSee `../entry/SKILL.md`.\n",
    }

    def test_links_and_inline_paths_follow_the_move(self) -> None:
        laid = lay_out(self.FILES, SPEC)
        assert set(laid) == {"SKILL.md", "other/SKILL.md", "shared/ref.md"}
        root = laid["SKILL.md"]
        assert root.startswith('---\nname: "one"\ndescription: "Does one thing."\n---\n')
        assert "Open `other/SKILL.md` or [it](other/SKILL.md#step), see [ref](shared/ref.md), run other." in root
        # A fenced block is an example, left as it is written.
        assert "```\n../other/SKILL.md /other\n```" in root
        other = laid["other/SKILL.md"]
        assert (
            "Back to [`entry`](../SKILL.md), or `../shared/ref.md`, or `../missing/SKILL.md`; see https://example.com/a/b.md and [x](/other-docs)."
            in other
        )
        assert laid["shared/ref.md"] == "# Ref\n\nSee `../SKILL.md`.\n"

    def test_a_collision_is_refused(self) -> None:
        files = {**self.FILES, "shared/x.md": "", "entry/shared/x.md": ""}
        with pytest.raises(SingleSkillError, match="which another file of the skill already takes"):
            lay_out(files, SPEC)

    def test_an_entry_rendering_no_skill_is_refused(self) -> None:
        with pytest.raises(SingleSkillError, match="renders no SKILL.md"):
            lay_out({"other/SKILL.md": "---\nname: other\n---\n"}, SPEC)

    @pytest.mark.parametrize(
        ("name", "description"),
        [
            ("one", '"Quoted" at its start.'),
            ("one", "'Single' at its start."),
            ("one", "*Starred* at its start."),
            ("one", "Ends in a colon:"),
            ("one", "Holds a colon: and # a hash."),
            ("one", "yes"),
            ("on", "true"),
            ("yes", "null"),
            ("one", "A back\\slash and a tab\tinside."),
        ],
    )
    def test_the_frontmatter_holds_any_value_as_the_string_it_is(self, tmp_path: Path, name: str, description: str) -> None:
        """A bare scalar would read `yes` as a boolean and refuse a leading quote or `*`; the root quotes both values."""
        root = lay_out(self.FILES, dataclasses.replace(SPEC, name=name, description=description))["SKILL.md"]
        assert yaml.safe_load(root[4 : root.index("\n---\n", 4)]) == {"name": name, "description": description}
        skill_md = tmp_path / name / "SKILL.md"
        skill_md.parent.mkdir()
        skill_md.write_text(root, encoding="utf-8")
        assert _single_skill_frontmatter_errors(skill_md, name, tmp_path) == []

    def test_only_the_rendering_s_skills_lose_their_slash(self) -> None:
        text = (
            "Run /pipelex-run. Then `/pipelex-design`, or /pipelex-run, as you like.\n"
            "Clone it into ~/pipelex-plugins, read [the docs](/pipelex-docs) or /pipelex-plugins,"
            " and see /pipelex-run/notes.md or /pipelex-run.md.\n"
            "Leave ~/pipelex-run, [these docs](/pipelex-run-docs) and /pipelex-run2 alone too.\n"
        )
        assert drop_skill_slashes(text, ["pipelex-run", "pipelex-design"]) == (
            "Run pipelex-run. Then `pipelex-design`, or pipelex-run, as you like.\n"
            "Clone it into ~/pipelex-plugins, read [the docs](/pipelex-docs) or /pipelex-plugins,"
            " and see /pipelex-run/notes.md or /pipelex-run.md.\n"
            "Leave ~/pipelex-run, [these docs](/pipelex-run-docs) and /pipelex-run2 alone too.\n"
        )


class TestFolderCheck:
    def test_an_inline_path_leaving_the_folder_is_refused(self, tmp_path: Path) -> None:
        folder = _folder_copy(tmp_path)
        root = folder / "SKILL.md"
        root.write_text(root.read_text(encoding="utf-8") + "\nSee `../pipelex-design/SKILL.md`.\n", encoding="utf-8")
        errors = folder_errors(folder, _files(folder), tmp_path)
        assert any("leaves the skill's folder" in error for error in errors)

    def test_a_file_over_the_size_limit_is_refused(self, tmp_path: Path) -> None:
        folder = _folder_copy(tmp_path)
        reference = folder / "shared" / "writing-mthds.md"
        reference.write_text(reference.read_text(encoding="utf-8") + "x" * FILE_MAX_BYTES, encoding="utf-8")
        errors = folder_errors(folder, _files(folder), tmp_path)
        assert any(error.startswith("pipelex/shared/writing-mthds.md:") and f"over the {FILE_MAX_BYTES}" in error for error in errors)

    def test_what_an_import_drops_is_refused(self, tmp_path: Path) -> None:
        folder = _folder_copy(tmp_path)
        (folder / ".hidden").mkdir()
        (folder / ".hidden" / "note.md").write_text("x\n", encoding="utf-8")
        (folder / "shared" / "logo.png").write_bytes(b"\x89PNG")
        (folder / "shared" / "orphan.md").write_text("# Orphan\n", encoding="utf-8")
        errors = folder_errors(folder, _files(folder), tmp_path)
        assert "pipelex/.hidden/note.md: in a dot-folder or a dot file, which an import drops" in errors
        assert "pipelex/shared/logo.png: not a Markdown file; the skill ships Markdown alone" in errors
        assert "pipelex/shared/orphan.md: shipped but named by no other file of the skill" in errors

    def test_a_link_to_a_file_not_shipped_is_refused(self, tmp_path: Path) -> None:
        """A file on disk that the package does not ship, such as one git ignores, resolves no link: the zip would lack it."""
        folder = _folder_copy(tmp_path)
        (folder / "shared" / "local-notes.md").write_text("# Notes\n", encoding="utf-8")
        root = folder / "SKILL.md"
        root.write_text(
            root.read_text(encoding="utf-8") + "\nSee [the notes](shared/local-notes.md), `shared/local-notes.md` and `shared/missing.md`.\n",
            encoding="utf-8",
        )
        shipped = [path for path in _files(folder) if path.name != "local-notes.md"]
        errors = folder_errors(folder, shipped, tmp_path)
        assert "pipelex/SKILL.md: link to `shared/local-notes.md` names no file of the skill" in errors
        assert "pipelex/SKILL.md: inline-code path `shared/local-notes.md` names no file of the skill" in errors
        assert "pipelex/SKILL.md: inline-code path `shared/missing.md` names no file of the skill" in errors

    def test_a_folder_without_its_root_skill_is_refused(self, tmp_path: Path) -> None:
        folder = _folder_copy(tmp_path)
        (folder / "SKILL.md").unlink()
        errors = folder_errors(folder, _files(folder), tmp_path)
        assert any("no SKILL.md at the folder's root" in error for error in errors)

    def test_an_over_long_description_in_the_committed_folder_is_refused(self, tmp_path: Path) -> None:
        for name in ("targets", "pipelex-vibe"):
            shutil.copytree(REPO_ROOT / name, tmp_path / name)
        root = tmp_path / "pipelex-vibe" / "pipelex" / "SKILL.md"
        root.write_text(root.read_text(encoding="utf-8").replace("description: ", "description: " + "x" * DESCRIPTION_MAX_CHARS, 1), encoding="utf-8")
        errors = check_pipelex_vibe_skill(tmp_path)
        assert any(f"over the {DESCRIPTION_MAX_CHARS}" in error for error in errors)

    def test_the_entry_skill_named_in_the_folder_is_refused(self, tmp_path: Path) -> None:
        for name in ("targets", "pipelex-vibe"):
            shutil.copytree(REPO_ROOT / name, tmp_path / name)
        sub_skill = tmp_path / "pipelex-vibe" / "pipelex" / "pipelex-edit" / "SKILL.md"
        sub_skill.write_text(sub_skill.read_text(encoding="utf-8") + "\nAsk pipelex-build.\n", encoding="utf-8")
        errors = check_pipelex_vibe_skill(tmp_path)
        assert any("names 'pipelex-build'" in error for error in errors)


class TestTable:
    VALID = '[single_skill]\nsource = "out/"\nname = "one"\nentry = "pipelex-build"\ndescription = "Does one thing."\n'

    def test_a_valid_table_is_read(self, tmp_path: Path) -> None:
        config = load_target_config(_target_copy(tmp_path, self.VALID), PIPELEX_TARGET)
        assert config.single_skill == SingleSkill(source="out/", name="one", entry="pipelex-build", description="Does one thing.", vars={})
        assert "out/" in config.sources

    def test_a_description_strict_yaml_would_misread_bare_is_read(self, tmp_path: Path) -> None:
        """The frontmatter quotes the description, so a colon, a hash, a leading `*` or a bare `yes` is no reason to refuse it."""
        table = self.VALID.replace("Does one thing.", "*Use it: always* # yes")
        config = load_target_config(_target_copy(tmp_path, table), PIPELEX_TARGET)
        assert config.single_skill is not None
        assert config.single_skill.description == "*Use it: always* # yes"

    @pytest.mark.parametrize(
        ("table", "refusal"),
        [
            ('[single_skill]\nsource = "out/"\nname = "one"\nentry = "pipelex-build"\n', "needs description"),
            (VALID + 'extra = "x"\n', "has no key extra"),
            (VALID.replace('"out/"', '"out"'), "trailing slash"),
            (VALID.replace('"out/"', '"pipelex/"'), "apart from the target's packages"),
            (VALID.replace('"one"', '"One"'), "lower-case hyphenated"),
            (VALID.replace('"pipelex-build"', '"pipelex-lab"'), r"\[skills\]\.include"),
            (VALID.replace("Does one thing.", "x" * (DESCRIPTION_MAX_CHARS + 1)), f"over the {DESCRIPTION_MAX_CHARS} a description may hold"),
            (VALID.replace("Does one thing.", "Takes [a] file."), "slash completion"),
            (VALID.replace("Does one thing.", "Does\\none thing."), "is one line"),
            (VALID + 'include = "pipelex-mistral-deploy"\n', "must be a list of skill names"),
            (VALID + 'include = ["pipelex-run"]\n', "pipelex-run, which the package already carries"),
            (VALID + '[single_skill.vars.hosted]\nentry_skill = "x"\n', "may not set entry_skill"),
        ],
    )
    def test_a_malformed_table_is_refused(self, tmp_path: Path, table: str, refusal: str) -> None:
        with pytest.raises(SystemExit, match=refusal):
            load_target_config(_target_copy(tmp_path, table), PIPELEX_TARGET)

    def test_an_included_skill_with_no_template_is_refused(self, tmp_path: Path) -> None:
        config = load_target_config(_target_copy(tmp_path, self.VALID + 'include = ["pipelex-missing"]\n'), PIPELEX_TARGET)
        with pytest.raises(SystemExit, match="pipelex-missing, which has no template"):
            build_target(REPO_ROOT, config, dry_run=True)

    def test_a_table_is_refused_on_a_target_running_commands(self, tmp_path: Path) -> None:
        targets = tmp_path / "targets"
        shutil.copytree(REPO_ROOT / "targets", targets)
        target = targets / "claude.toml"
        target.write_text(target.read_text(encoding="utf-8") + "\n" + self.VALID, encoding="utf-8")
        with pytest.raises(SystemExit, match="renders none"):
            load_target_config(targets, "claude")

    def test_parse_refuses_a_table_that_is_not_one(self) -> None:
        with pytest.raises(SingleSkillError, match="must be a table"):
            parse_single_skill("x", "t.toml", ["pipelex-build"])


class TestOtherPackages:
    def test_the_one_skill_package_leaves_the_other_packages_as_they_were(self) -> None:
        config = _config()
        with_package = build_target(REPO_ROOT, config, dry_run=True).files
        without_package = build_target(REPO_ROOT, dataclasses.replace(config, single_skill=None), dry_run=True).files
        spec = _spec()
        vibe_dir = resolve_output_dir(REPO_ROOT, spec.source)
        assert {path: text for path, text in with_package.items() if not path.is_relative_to(vibe_dir)} == without_package


class TestZip:
    def test_the_zip_holds_the_skill_folder_as_its_one_top_folder(self, packaging_copy: Path) -> None:
        zips = package(packaging_copy)
        assert zips.vibe.name.endswith("-vibe.zip")
        with zipfile.ZipFile(zips.vibe) as archive:
            names = archive.namelist()
        assert "README.md" in names and "pipelex/SKILL.md" in names
        assert {name.split("/", 1)[0] for name in names if "/" in name} == {"pipelex"}
        assert {name for name in names if "/" not in name} == {"README.md"}

    def test_a_release_takes_the_same_zips_under_permanent_names(self, packaging_copy: Path) -> None:
        """The names are published in `releases/latest/download/` links, so they carry no version, and the pages link no other."""
        versioned, release = package(packaging_copy), package(packaging_copy, release=True)
        assert [path.name for path in release] == ["pipelex-claude-plugin.zip", "pipelex-chatgpt-plugin.zip", "pipelex-vibe-skill.zip"]
        assert sorted((packaging_copy / "dist" / "release").iterdir()) == sorted(release)
        assert [path.read_bytes() for path in release] == [path.read_bytes() for path in versioned]
        for page in ("docs/install-pipelex.md", "pipelex-vibe/README.md"):
            linked = re.findall(r"releases/latest/download/([\w.-]+)", (REPO_ROOT / page).read_text(encoding="utf-8"))
            assert linked and set(linked) <= {path.name for path in release}, page

    def test_a_release_takes_no_variant(self, tmp_path: Path) -> None:
        with pytest.raises(SystemExit, match="takes no variant"):
            package(tmp_path, variant="dev", release=True)

    def test_the_dev_zip_differs_only_in_its_readme(self, packaging_copy: Path) -> None:
        production, dev = package(packaging_copy).vibe, package(packaging_copy, variant="dev").vibe
        with zipfile.ZipFile(production) as left, zipfile.ZipFile(dev) as right:
            assert left.namelist() == right.namelist()
            differing = [name for name in left.namelist() if left.read(name) != right.read(name)]
            assert differing == ["README.md"]
            assert "https://mcp-dev.pipelex.com/mcp" in right.read("README.md").decode()
