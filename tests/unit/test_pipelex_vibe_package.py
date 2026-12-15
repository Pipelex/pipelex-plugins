"""The Pipelex target's one-skill package: its skills laid out as the one skill Mistral Vibe on the web and on the desktop
imports as a folder (docs/build-targets.md, "The one-skill package")."""

from __future__ import annotations

import dataclasses
import shutil
import zipfile
from pathlib import Path

import pytest
import yaml

from scripts.check import check_pipelex_plugin_no_command, check_pipelex_plugin_skills, check_pipelex_plugin_tool_names, check_pipelex_vibe_skill
from scripts.gen_skill_docs import TargetConfig, build_target, load_target_config, resolve_output_dir
from scripts.package_zips import PIPELEX_TARGET, package
from scripts.single_skill import (
    DESCRIPTION_MAX_CHARS,
    FILE_MAX_BYTES,
    SingleSkill,
    SingleSkillError,
    folder_errors,
    lay_out,
    parse_single_skill,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
PACKAGED = ("targets", "templates", "skills", "pipelex", "pipelex-agent", "pipelex-vibe", ".claude-plugin", ".agent-plugin")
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
    return sorted(path for path in folder.rglob("*") if path.is_file())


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

    def test_the_committed_folder_is_the_build(self) -> None:
        spec = _spec()
        rendered = {path: text for path, text in _rendered().items() if path.startswith(spec.source)}
        committed = {path.relative_to(REPO_ROOT).as_posix(): path.read_text(encoding="utf-8") for path in _files(REPO_ROOT / spec.source)}
        assert committed == rendered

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

    def test_the_committed_folder_passes_its_check(self) -> None:
        assert check_pipelex_vibe_skill(REPO_ROOT) == []

    def test_the_package_checks_read_the_one_skill_package(self, tmp_path: Path) -> None:
        for name in ("targets", "pipelex", "pipelex-agent", "pipelex-vibe"):
            shutil.copytree(REPO_ROOT / name, tmp_path / name)
        sub_skill = tmp_path / "pipelex-vibe" / "pipelex" / "pipelex-edit" / "SKILL.md"
        sub_skill.write_text(sub_skill.read_text(encoding="utf-8") + "\nCall `mthds_validate`, then run `pipelex validate`.\n", encoding="utf-8")
        (tmp_path / "pipelex-vibe" / "pipelex" / "pipelex-lab").mkdir()
        assert any("pipelex-vibe/pipelex/pipelex-edit/SKILL.md" in error for error in check_pipelex_plugin_tool_names(tmp_path))
        assert any("pipelex-vibe/pipelex/pipelex-edit/SKILL.md" in error for error in check_pipelex_plugin_no_command(tmp_path))
        assert any("pipelex-vibe/pipelex/pipelex-lab" in error for error in check_pipelex_plugin_skills(tmp_path))


class TestLayOut:
    FILES = {  # noqa: RUF012 — read only
        "entry/SKILL.md": (
            "---\nname: entry\ndescription: x\n---\n\n"
            "Open `../other/SKILL.md` or [it](../other/SKILL.md#step), see [ref](../shared/ref.md), run /pipelex-other.\n\n"
            "```\n../other/SKILL.md /pipelex-other\n```\n"
        ),
        "other/SKILL.md": (
            "---\nname: other\ndescription: y\n---\n\n"
            "Back to [`entry`](../entry/SKILL.md), or `../shared/ref.md`, or `../missing/SKILL.md`; see https://example.com/a/b.md.\n"
        ),
        "shared/ref.md": "# Ref\n\nSee `../entry/SKILL.md`.\n",
    }

    def test_links_and_inline_paths_follow_the_move(self) -> None:
        laid = lay_out(self.FILES, SPEC)
        assert set(laid) == {"SKILL.md", "other/SKILL.md", "shared/ref.md"}
        root = laid["SKILL.md"]
        assert root.startswith("---\nname: one\ndescription: Does one thing.\n---\n")
        assert "Open `other/SKILL.md` or [it](other/SKILL.md#step), see [ref](shared/ref.md), run pipelex-other." in root
        # A fenced block is an example, left as it is written.
        assert "```\n../other/SKILL.md /pipelex-other\n```" in root
        other = laid["other/SKILL.md"]
        assert "Back to [`entry`](../SKILL.md), or `../shared/ref.md`, or `../missing/SKILL.md`; see https://example.com/a/b.md." in other
        assert laid["shared/ref.md"] == "# Ref\n\nSee `../SKILL.md`.\n"

    def test_a_collision_is_refused(self) -> None:
        files = {**self.FILES, "shared/x.md": "", "entry/shared/x.md": ""}
        with pytest.raises(SingleSkillError, match="which another file of the skill already takes"):
            lay_out(files, SPEC)

    def test_an_entry_rendering_no_skill_is_refused(self) -> None:
        with pytest.raises(SingleSkillError, match="renders no SKILL.md"):
            lay_out({"other/SKILL.md": "---\nname: other\n---\n"}, SPEC)


class TestFolderCheck:
    def test_a_broken_inline_code_path_is_refused(self, tmp_path: Path) -> None:
        folder = _folder_copy(tmp_path)
        root = folder / "SKILL.md"
        root.write_text(root.read_text(encoding="utf-8").replace("`pipelex-design/SKILL.md`", "`pipelex-designer/SKILL.md`"), encoding="utf-8")
        errors = folder_errors(folder, _files(folder), tmp_path)
        assert "pipelex/SKILL.md: inline-code path `pipelex-designer/SKILL.md` names no file of the skill" in errors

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

    def test_an_over_long_description_is_refused(self, tmp_path: Path) -> None:
        table = self.VALID.replace("Does one thing.", "x" * (DESCRIPTION_MAX_CHARS + 1))
        with pytest.raises(SystemExit, match=f"over the {DESCRIPTION_MAX_CHARS} a description may hold"):
            load_target_config(_target_copy(tmp_path, table), PIPELEX_TARGET)

    @pytest.mark.parametrize(
        ("table", "refusal"),
        [
            ('[single_skill]\nsource = "out/"\nname = "one"\nentry = "pipelex-build"\n', "needs description"),
            (VALID + 'extra = "x"\n', "has no key extra"),
            (VALID.replace('"out/"', '"out"'), "trailing slash"),
            (VALID.replace('"out/"', '"pipelex/"'), "apart from the target's packages"),
            (VALID.replace('"one"', '"One"'), "lower-case hyphenated"),
            (VALID.replace('"pipelex-build"', '"pipelex-lab"'), r"\[skills\]\.include"),
            (VALID.replace("Does one thing.", "Use it: always."), "strict YAML"),
            (VALID.replace("Does one thing.", "Takes [a] file."), "strict YAML"),
            (VALID + '[single_skill.vars.hosted]\nentry_skill = "x"\n', "may not set entry_skill"),
        ],
    )
    def test_a_malformed_table_is_refused(self, tmp_path: Path, table: str, refusal: str) -> None:
        with pytest.raises(SystemExit, match=refusal):
            load_target_config(_target_copy(tmp_path, table), PIPELEX_TARGET)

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
    def test_the_zip_holds_the_skill_folder_as_its_one_top_folder(self, tmp_path: Path) -> None:
        for name in PACKAGED:
            shutil.copytree(REPO_ROOT / name, tmp_path / name)
        zips = package(tmp_path)
        assert zips.vibe.name.endswith("-vibe.zip")
        with zipfile.ZipFile(zips.vibe) as archive:
            names = archive.namelist()
        assert "README.md" in names and "pipelex/SKILL.md" in names
        assert {name.split("/", 1)[0] for name in names if "/" in name} == {"pipelex"}
        assert {name for name in names if "/" not in name} == {"README.md"}

    def test_the_dev_zip_differs_only_in_its_readme(self, tmp_path: Path) -> None:
        for name in PACKAGED:
            shutil.copytree(REPO_ROOT / name, tmp_path / name)
        production, dev = package(tmp_path).vibe, package(tmp_path, variant="dev").vibe
        with zipfile.ZipFile(production) as left, zipfile.ZipFile(dev) as right:
            assert left.namelist() == right.namelist()
            differing = [name for name in left.namelist() if left.read(name) != right.read(name)]
            assert differing == ["README.md"]
            assert "https://mcp-dev.pipelex.com/mcp" in right.read("README.md").decode()
