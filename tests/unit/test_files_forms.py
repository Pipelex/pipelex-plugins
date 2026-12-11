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


SELECTORS = ("method_dir", "method_id")


def _render(files: str, skills: list[str], selector: str = "method_dir") -> dict[Path, str]:
    config = load_target_config(REPO_ROOT / "targets", "prod")
    overrides: dict[str, object] = {"files": files, "workspace": {"selector": selector}}
    template_vars: dict[str, TemplateVarValue] = merge_template_vars(config.template_vars, overrides)
    rendered = render_templates(REPO_ROOT / "templates", REPO_ROOT, template_vars, include_skills=skills, target_name=config.name)
    return {path.relative_to(REPO_ROOT): text for path, text in rendered.items()}


def _skill(skill: str, selector: str) -> str:
    """A skill's workspace form for the selector: the build assistant's `method_dir` or the chat target's `method_id`."""
    return _render("workspace", [skill], selector)[Path(f"skills/{skill}/SKILL.md")]


def _section(body: str, heading: str) -> str:
    """The text under `heading`, up to the next heading of any level."""
    _, rest = body.split(f"{heading}\n", 1)
    return rest.split("\n#", 1)[0]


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
        template = source / "templates/skills/pipelex-inputs/references/prepare-errors.md.j2"
        template.parent.mkdir(parents=True)
        template.write_text("# Ours\n", encoding="utf-8")
        target_file = source / "outside-forms.toml"
        target_file.write_text(
            '[render]\noutput = "../rendered"\n\n[skills]\ninclude = ["pipelex-inputs"]\n\n'
            '[vars]\nplatform = "agent-skills"\nharness_name = "the harness"\nskill_dir = "<skill-dir>"\n',
            encoding="utf-8",
        )
        target = load_outside_target(target_file)
        with pytest.raises(SystemExit, match=r"pipelex-inputs/references/prepare-errors\.md: produced both by a rendered reference"):
            render_outside(target)

    @pytest.mark.parametrize("selector", SELECTORS)
    def test_organize_proves_the_layout_by_the_swap_alone(self, selector: str) -> None:
        """A workspace's validate reads only the files written, so no unwritten composition can be validated:
        Step 3 sends nothing inline and leaves the proof to Step 4's confirmation and rollback, and the stop for a
        candidate that keeps differing has nothing to fire on."""
        body = _skill("pipelex-organize", selector)
        proof = _section(body, "### Step 3 — The proof comes with the swap")
        assert "nothing here proves a composition before it is written: skip to Step 4" in proof
        assert "composed candidate set" not in body
        assert "read from disk" not in body
        assert "the candidate still differs from the baseline" not in body

    @pytest.mark.parametrize("selector", SELECTORS)
    def test_organize_asks_nothing_mid_swap(self, selector: str) -> None:
        """A host that posts every text as a message, or whose model writes once at the end of its turn, cannot
        ask the user to hold off mid-swap: the swap runs through, re-reading each file before it touches it."""
        swap = _section(_skill("pipelex-organize", selector), "### Step 4 — Swap the layout")
        assert "not to change the method elsewhere" not in swap
        assert swap.strip().startswith(
            "**Ask the user nothing until the swap ends, proven or rolled back, and read each file again right before overwriting or deleting it**"
        )

    @pytest.mark.parametrize("selector", SELECTORS)
    def test_organize_rollback_restores_what_the_swap_deleted(self, selector: str) -> None:
        """Step 4 deletes the superseded `.mthds` files before its confirmation, so a failed confirmation finds them
        absent: that absence is the swap's own deletion, to restore, not somebody else's change to leave. A file the
        swap wrote holds what the formatter left of the text sent, which is what it is compared with."""
        rollback = _section(_skill("pipelex-organize", selector), "### Step 4 — Swap the layout").strip().split("\n")[-1]
        assert rollback.startswith("4. **If that confirmation fails, restore the original layout")
        assert "which is nothing for a `.mthds` file the swap deleted, so write its Step 1 content back" in rollback
        assert "for a file the swap wrote, what item 1 read back, never the text sent" in rollback
        write = _section(_skill("pipelex-organize", selector), "### Step 4 — Swap the layout").strip().split("\n")[2]
        assert write.startswith("1. Write every file of the new layout, and read each back once written, keeping what it holds")
        assert "Step 1's content for one the swap had not reached yet" in rollback
        assert "Step 1's content for a file it never wrote" not in rollback

    @pytest.mark.parametrize("selector", SELECTORS)
    def test_a_template_write_rechecks_its_step(self, selector: str) -> None:
        """Every write here returns the verdict on the whole method with the written file in place, a text template's
        included, so a template written after its step needs no second write of the `.mthds` file."""
        reference = _render("workspace", ["pipelex-design"], selector)[Path("skills/shared/writing-mthds.md")]
        section = _section(reference, "#### Template files")
        assert "**Write the template file before the `.mthds` file that names it**" in section
        assert "A template written afterwards gets that verdict too, its steps included" in section
        assert "the `.mthds` file is never written again for it" in section
        assert "does not check the step again" not in section
        assert "once more" not in section

    @pytest.mark.parametrize(
        ("selector", "guard"),
        [
            (
                "method_dir",
                "**For the open method's own id with a version suffix (`mt_…@<n>`)**, the workspace holds its draft, not version n: "
                "say so before any edit, and ask whether to work on the draft or to start from version n",
            ),
            (
                "method_id",
                "**A version suffix (`mt_…@<n>`) names a published version, which nothing here changes**: "
                "say so before any edit, and ask whether to work on the method's draft",
            ),
        ],
    )
    @pytest.mark.parametrize("skill", ["pipelex-design", "pipelex-edit", "pipelex-meaning", "pipelex-organize"])
    def test_a_version_suffix_is_said_and_asked_before_any_edit(self, skill: str, selector: str, guard: str) -> None:
        """The disk bridge's guard for `mt_…@<n>` holds in the workspace forms: the work changes the draft, so a
        version named, the open method's own included, is said to be something else and asked about first."""
        body = _skill(skill, selector)
        assert guard in body
        if selector == "method_dir":
            assert "losing every change the draft holds beyond version n: say so in the question" in body
            description = body.split("\n---\n", 1)[0]
            assert "bundle directory" not in description and "pulls to disk" not in description

    def test_inputs_in_the_workspace_has_no_prepare_path_git_or_run_skill(self) -> None:
        """The build assistant's file inputs reach `inputs.json` by the address its own upload returns: no workshop
        prepare, no `inputs.prepared.json`, no path, no git, and the run starts from its run form."""
        body = _skill("pipelex-inputs", "method_dir").split("\n---\n", 1)[1]
        for leftover in (
            "mthds_prepare_inputs",
            "inputs.prepared.json",
            "git check-ignore",
            "path-relative-to-this-inputs-file",
            "pipelex-run",
            "pipelex-integrate",
            "prepare-errors.md",
            "published-address.md",
            "<output_dir>",
            "leave the machine",
        ):
            assert leftover not in body, leftover
        assert "**A file input holds an `http(s)` URL or a `pipelex-storage://` address, never a path**" in body
        assert "### 5. A file input takes its address" in body
        assert "**Upload the exact file that was selected, generated or referenced for an input — never a derived one**" in body
        assert (
            "**Offer the run, never start it**: it spends inference credit, so the user's yes buys it, and the user starts it from the Preview form."
            in body
        )
        assert "**The method's files live in its workspace, not on a disk**" in body
        description = _skill("pipelex-inputs", "method_dir").split("\n---\n", 1)[0]
        assert "published method's address" not in description and "local .mthds bundle" not in description

    @pytest.mark.parametrize("selector", SELECTORS)
    def test_edit_points_to_no_graph_view(self, selector: str) -> None:
        """A workspace's validate returns a verdict, not a view, so the report has no graph to point to."""
        report = _section(_skill("pipelex-edit", selector), "### Step 7: Report")
        assert "MCP views" not in report
        assert report.strip().startswith("State what changed (files and constructs), give the verdict line from the summary. If inputs")

    def test_explain_in_the_workspace_names_no_disk_pull(self) -> None:
        """The get tool writes nothing here, so the warning against its disk arm is gone, and a catalog id's verdict
        names the same `method_id`, as the not-on-disk reference says."""
        body = _skill("pipelex-explain", "method_dir")
        assert "output_dir" not in body
        assert "pipelex-catalog" not in body
        assert "An id's source comes from `mthds_get_method` with the `method_id`." in body
        assert "**A catalog id read through `mthds_get_method` is validated by the same `method_id` instead**" in _section(body, "### 3. The verdict")

    def test_the_not_on_disk_verdicts_name_no_disk_skill_in_the_workspace(self) -> None:
        """The build assistant has no `/pipelex-catalog`, no `/pipelex-integrate` and no workshop: an invalid stored
        method other than the open one is fixed in its own workspace, and a positive verdict without `main_pipe` has
        two causes, not the workshop's three. The disk form keeps both sentences."""
        workspace = _render("workspace", ["pipelex-explain"])[NOT_ON_DISK]
        disk = _render("disk", ["pipelex-explain"])[NOT_ON_DISK]
        verdicts = _section(workspace, "## Verdicts that leave nothing to explain")
        for leftover in ("pipelex-catalog", "pipelex-integrate", "workshop", "to disk"):
            assert leftover not in workspace, leftover
        assert "**Do not route another method's id to `/pipelex-edit` or `/pipelex-design`**: they change only the method open here" in verdicts
        assert "name which of the two the tool's own message points to" in verdicts
        assert "`/pipelex-catalog` is what brings it to disk first" in disk
        assert "the same three causes `/pipelex-integrate` names" in disk
        for text in (workspace, disk):
            assert "\n\n\n" not in text and "{%" not in text

    @pytest.mark.parametrize("selector", SELECTORS)
    def test_explain_names_no_workshop_cause_in_the_workspace(self, selector: str) -> None:
        """A verdict without `main_pipe` has the two causes the host's tools can give in the stop table, as in the
        not-on-disk reference; the disk form keeps the workshop's third."""
        assert "predates the field" not in _skill("pipelex-explain", selector)
        assert "or the workshop predates the field" in _render("disk", ["pipelex-explain"])[Path("skills/pipelex-explain/SKILL.md")]

    @pytest.mark.parametrize("selector", SELECTORS)
    @pytest.mark.parametrize("name", ["synthetic.md", "user-data.md"])
    def test_the_inputs_references_reach_a_file_by_its_address_in_the_workspace(self, selector: str, name: str) -> None:
        """The inputs references are rendered, so their workspace form writes a file's address, never its path, and
        names no workshop prepare, no `inputs.prepared.json` and no case's copies; the disk form keeps them."""
        reference = Path(f"skills/pipelex-inputs/references/{name}")
        workspace = _render("workspace", ["pipelex-inputs"], selector)[reference]
        disk = _render("disk", ["pipelex-inputs"])[reference]
        for leftover in (
            "mthds_prepare_inputs",
            "inputs.prepared.json",
            "<output_dir>",
            "as a bare string, absolute",
            "the file's absolute path",
            'kind: "test"',
            "pipelex-lab",
            "a local bundle",
            "a workshop without",
            "a case's cop",
            "/Users/jane",
            "in its temporary directory",
            "the converted file's path",
            "the run skill",
        ):
            assert leftover not in workspace, leftover
        assert '{"url": "pipelex-storage://…"}' in workspace
        assert "the host's upload" in workspace
        assert "mthds_prepare_inputs" in disk
        for text in (workspace, disk):
            assert "\n\n\n" not in text and "{%" not in text and "{#" not in text
