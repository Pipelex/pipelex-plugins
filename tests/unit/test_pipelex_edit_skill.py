"""Pin the shape of the pipelex-edit skill after the size diet."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts.check import SKILL_CEILING_CHARS
from scripts.gen_skill_docs import load_target_config, render_templates, resolve_output_dir

TARGETS = ("claude", "codex", "mistral")


class TestPipelexEditSkill:
    """The size diet (L-260923-a9bdfe, phase 6) rewrote the skill in the read-before-act shape:
    its scope split, mode table, steps 1 to 7 under their old headings, a stop table and a reference
    index, and no reference of its own, since its rename checklist is read on most runs. It made the
    moves `pipelex-organize` made in the same phase: the catalog-id bridge is read from the shared
    reference `skills/shared/catalog-id.md`, and the formatting-hook note left. The guards are pinned
    in `test_skill_guards.py`, the routing and the step order in
    `test_gen_skill_docs.py::TestEditClassifiesFirstAndTriggersStopColliding`, the bridge's pointer and
    guards in `test_gen_skill_docs.py::TestCatalogIdInEverySkill`."""

    REPO_ROOT = Path(__file__).parents[2]
    TEMPLATE = REPO_ROOT / "templates" / "skills" / "pipelex-edit" / "SKILL.md.j2"

    def render(self, target_name: str) -> str:
        """The skill as the named target renders it — what a user of that harness installs."""
        config = load_target_config(self.REPO_ROOT / "targets", target_name)
        rendered = render_templates(
            self.REPO_ROOT / "templates",
            self.REPO_ROOT,
            config.template_vars,
            include_skills=["pipelex-edit"],
            target_name=config.name,
        )
        return next(content for path, content in rendered.items() if path.match("skills/pipelex-edit/SKILL.md"))

    @staticmethod
    def section(body: str, heading: str) -> str:
        """The text under `heading`, up to the next heading of any level."""
        _, rest = body.split(f"{heading}\n", 1)
        return rest.split("\n#", 1)[0]

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_the_skill_fits_what_a_compaction_keeps(self, target_name: str) -> None:
        size = len(self.render(target_name))
        assert size <= SKILL_CEILING_CHARS, f"{target_name}: pipelex-edit renders {size} characters, over the {SKILL_CEILING_CHARS} ceiling"

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_the_catalog_id_pointer_opens_step_1(self, target_name: str) -> None:
        """The shared reference sends the model back "just after its pointer to this file", so the
        pointer is step 1's first paragraph and the read is what follows it — the step the inline
        bridge used to resume at."""
        paragraphs = self.section(self.render(target_name), "### Step 1: Read the bundle").strip().split("\n\n")
        assert paragraphs[0].startswith("**For a catalog id (`mt_…`) or a published address**, read [the catalog-id reference]")
        assert paragraphs[1].startswith("Read **every** `.mthds` file of the bundle directory outside `runs/`")

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_the_formatting_note_is_not_an_edit_step(self, target_name: str) -> None:
        """A stop by the read-before-act test, as for `pipelex-design`: the hook's block names the syntax
        error, and the harness refuses an edit to a file changed since it was read."""
        assert "**Formatting is automatic.**" not in self.render(target_name)
        for source in (self.TEMPLATE, *sorted((self.TEMPLATE.parent / "parts").glob("*.md.j2"))):
            assert 'include "skills/shared/formatting-hook.md.j2"' not in source.read_text(encoding="utf-8"), source.name

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_the_authoring_reference_is_pointed_at_where_edits_are_made(self, target_name: str) -> None:
        """Box B puts a pointer at its condition, never only in the closing index."""
        body = self.render(target_name)
        pointer = "Before editing a construct you have not touched recently, read [the MTHDS reference](../shared/writing-mthds.md)."
        assert pointer in self.section(body, "### Step 4: Apply the edits")
        assert "[MTHDS reference](../shared/writing-mthds.md): before editing a construct you have not touched recently." in body

    @pytest.mark.parametrize("output", ["pipelex-code-claude/skills", "pipelex-code-codex/skills", "pipelex-code-vibe/skills"])
    def test_a_rename_on_disk_reaches_a_manifest_above_the_bundle(self, output: str) -> None:
        """On disk, the bundle may sit under its package's `METHODS.toml`, whose other bundles may call the renamed pipe,
        so the manifest is looked for above the bundle and the search covers its whole directory."""
        self.check_a_rename_reaches_the_manifest(
            output, where=" or in a directory above it", search=", or every `.mthds` file under the manifest's directory when that is above it,"
        )

    @pytest.mark.parametrize("output", ["pipelex/skills", "pipelex-agent/skills", "pipelex-vibe/pipelex"])
    def test_a_rename_in_a_draft_reaches_its_manifest(self, output: str) -> None:
        """A draft's manifest is always at its root."""
        self.check_a_rename_reaches_the_manifest(output, where="", search="")

    def check_a_rename_reaches_the_manifest(self, output: str, *, where: str, search: str) -> None:
        """A `METHODS.toml` holds pipe codes in its `main_pipe` and its `[exports.<domain>]` lists, and one left naming
        the old code leaves the method with no pipe to start at while the verdict stays valid. So the manifest is read,
        renamed and searched again after the verdict. The closing search is a guard, pinned in `test_skill_guards.py`."""
        body = (self.REPO_ROOT / output / "pipelex-edit" / "SKILL.md").read_text(encoding="utf-8")
        read = self.section(body, "### Step 1: Read the bundle")
        assert f"the method's `METHODS.toml`, if there is one at the bundle's top{where}, and find where the change lands" in read
        edits = self.section(body, "### Step 4: Apply the edits")
        assert f"search `METHODS.toml` and the whole bundle{search} for the old code" in edits
        rename = next(line for line in edits.splitlines() if line.startswith("- **Rename a pipe**"))
        assert "where `METHODS.toml` names it, its `main_pipe` and the `[exports.<domain>]` list of the pipe's domain" in rename
        assert "A renamed domain renames that table too." in rename
        proof = self.section(body, "### Step 5: Re-validate")
        assert "**A stale `METHODS.toml` still validates**" in proof
        assert "The same name in another domain, or on another pipe's input, is not one." in proof

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_it_ships_no_reference_of_its_own(self, target_name: str) -> None:
        config = load_target_config(self.REPO_ROOT / "targets", target_name)
        installed = resolve_output_dir(self.REPO_ROOT, config.source) / "skills" / "pipelex-edit"
        assert not (installed / "references").exists(), f"{target_name}: edit grew a references directory"
        assert not (self.REPO_ROOT / "skills" / "pipelex-edit").exists()
