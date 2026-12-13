"""Pin the shape of the pipelex-run skill after the size diet, and its references."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from scripts.check import SKILL_CEILING_CHARS
from scripts.gen_skill_docs import load_target_config, render_templates, resolve_output_dir
from tests.unit.claude_plugin import CLAUDE_TOOL_PREFIX

TARGETS = ("claude", "codex", "mistral")


class TestPipelexRunSkill:
    """The size diet (L-260923-a9bdfe, phase 6) rewrote the skill in the read-before-act
    shape: the steps of Start a run with their guards, Follow a run, and a stop table holding only
    what a tool reports, in `SKILL.md`; and the branches in references read on their condition — a
    published address, a failed run, and a linked run refused at `method_id`. What these pin is that
    shape holding: each reference pointed at on the line where its branch is taken, each reference
    static and opening with its entry condition, one level deep, and shipped byte for byte. The
    rules themselves are pinned in `test_gen_skill_docs.py` (`TestPipelexRunSkill`,
    `TestPublishedAddressTarget`, `TestCatalogIdInEverySkill`), and the guards in
    `test_skill_guards.py`.
    """

    REPO_ROOT = Path(__file__).parents[2]
    REFERENCES_DIR = REPO_ROOT / "skills" / "pipelex-run" / "references"
    REFERENCES = ("by-id.md", "published-address.md", "failed-run.md", "linked-run.md")

    def render(self, target_name: str) -> str:
        """The skill as the named target renders it — what a user of that harness installs."""
        config = load_target_config(self.REPO_ROOT / "targets", target_name)
        rendered = render_templates(
            self.REPO_ROOT / "templates",
            self.REPO_ROOT,
            config.template_vars,
            include_skills=["pipelex-run"],
            target_name=config.name,
        )
        return next(content for path, content in rendered.items() if path.match("skills/pipelex-run/SKILL.md"))

    def reference(self, name: str) -> str:
        return (self.REFERENCES_DIR / name).read_text(encoding="utf-8")

    @staticmethod
    def the_line(body: str, needle: str) -> str:
        """The one line carrying `needle`. Two of them is a duplicated rule, which is its own defect."""
        lines = [line for line in body.splitlines() if needle in line]
        assert len(lines) == 1, f"expected exactly one line containing {needle!r}, found {len(lines)}"
        return lines[0]

    @staticmethod
    def the_step(body: str, number: int) -> str:
        """Step `number` of Start a run, from its heading to the next heading."""
        return body.split(f"\n### {number}. ", 1)[1].split("\n#", 1)[0]

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_each_branch_is_pointed_at_where_it_is_taken(self, target_name: str) -> None:
        """Box A of the size diet: a branch moves to a reference only behind a pointer placed at the decision
        point, read before acting — a pointer only in the closing index is a caveat that will not be read."""
        body = self.render(target_name)
        at_the_decision = {
            "as `method_ref`: read [": ("references/by-id.md", "references/published-address.md"),
            "an address's verdict is reported as [": ("references/published-address.md",),
            "Give the run's `run_error` **verbatim** first": ("references/failed-run.md",),
            "| `mthds_run`: `pipelex.catalog.not_found`": ("references/linked-run.md",),
            "1. **Values the user gave in the request**": ("../shared/team-files.md",),
        }
        for decision, targets in at_the_decision.items():
            line = self.the_line(body, decision)
            for target in targets:
                assert f"]({target})" in line, f"{target_name}: {target} is not pointed at where its branch is taken: {line!r}"
            assert "before" in line or "as [" in line, f"{target_name}: the pointer does not say to read before acting: {line!r}"
        assert "](references/published-address.md) before the first call" in self.the_step(body, 1)
        assert "](references/by-id.md) before the first call" in self.the_step(body, 1)
        assert "](references/failed-run.md) before routing it" in self.the_step(body, 8)
        index = body.split("## References", 1)[1]
        for name in self.REFERENCES:
            assert f"(references/{name})" in index, f"{target_name}: the reference index does not name {name}"

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_a_file_the_team_holds_is_looked_up_before_it_is_asked_for(self, target_name: str) -> None:
        """A request such as "run it on the invoice uploaded this morning" names a file the organization already
        holds, which `mthds_list_files` finds with its `pipelex-storage://` address, a value a run takes as it is.
        The lookup is the shared reference's, pointed at where the request's values are settled, and the tool is
        optional like the other read-only lookups: a workshop older than it answers every other tool, so its
        absence never stops a run."""
        body = self.render(target_name)
        values = self.the_line(body, "1. **Values the user gave in the request**")
        assert "For a file named but not on disk, read [team-files.md](../shared/team-files.md) before asking for it." in values
        assert "**`mthds_list_files`**: optional, never stop for one." in self.the_line(body, "**`mthds_download_artifacts`**, ")
        frontmatter = body.split("\n---\n", 1)[0]
        if target_name == "claude":
            assert f"  - {CLAUDE_TOOL_PREFIX}mthds_list_files" in frontmatter
        else:
            assert "mcp__" not in frontmatter

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_a_stuck_run_is_named_while_it_is_followed(self, target_name: str) -> None:
        """A run stuck in `RUNNING` never becomes terminal, so a reading placed with the failure routing, which a
        run reaches only once it is terminal, is never met. The size diet moved it to the step that polls."""
        body = self.render(target_name)
        assert "a workflow task that failed out of sight" in self.the_step(body, 6)
        assert "long after `created_at`" in self.the_step(body, 6), "elapsed time is the one signal the status carries"
        assert "do not call it failed" in self.the_step(body, 6), "elapsed time alone cannot tell a slow run from a dead one"
        assert "`PipeFunc`, the line says its Python does not travel" in self.the_step(body, 4), "said before credit is spent"
        # A save writes the draft alone, so only `mt_…@draft` runs the Python just saved: a bare id runs the
        # latest published version, or is refused for a method never published.
        assert "run as `mt_…@draft` carries it" in self.the_step(body, 4)
        assert "A status marked `degraded` is the last-known one" in self.the_step(body, 6), "a stale read proves nothing"
        assert "RUNNING" not in self.the_step(body, 8)
        assert "RUNNING" not in self.reference("failed-run.md")

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_a_pipe_other_than_the_main_one_runs_by_its_qualified_ref(self, target_name: str) -> None:
        """`mthds_run` takes `pipe_code` as a qualified `domain.pipe_code`, the value the template and prepare
        calls take as `pipe_ref`, and the runtime refuses a bare code two domains of the bundle declare. So
        the pipe step 1 settles is qualified by its own file's domain, and step 5 passes that same ref; the
        skill once said to pass "a pipe's code", which a model reads as the bare one."""
        body = self.render(target_name)
        assert "**carry its `pipe_ref` through every call**, the code qualified by its own file's domain." in self.the_step(body, 1)
        assert "for another pipe, pass step 1's `pipe_ref` as `pipe_code`." in self.the_step(body, 5)
        assert "a pipe's code" not in body
        assert "Running `summarize.summarize_pdf` from `summarize_pdf/`" in self.the_step(body, 4)

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_a_method_folder_runs_from_inputs_json_and_a_local_path_goes_back_to_be_uploaded(self, target_name: str) -> None:
        """`L-260924-208499`: `/pipelex-inputs` writes a method folder's run-ready values over `inputs.json` and no
        `inputs.prepared.json` beside it, so a run reads `inputs.json` there, and a value still naming a file on this
        machine has not been uploaded: it goes back to `/pipelex-inputs`, which uploads it from where it lies, and
        nothing is spent. A prepared file is read only in a lab case, the one place that keeps copies and writes one;
        one an earlier release left beside a method is not read, since nothing migrates those folders and its
        references may name another organization's uploads."""
        body = self.render(target_name)
        prefix = load_target_config(self.REPO_ROOT / "targets", target_name).template_vars["skill_prefix"]
        step_3 = self.the_step(body, 3)
        assert "2. **A lab case's current `inputs.prepared.json`**. **Current** means" in step_3
        assert "laid over a current `inputs.prepared.json` in a lab case, `lab/<method>/cases/<case>/`, else over `inputs.json`" in step_3
        assert "3. **An `inputs.json` whose every file-ish value is an `http(s)` URL or a `pipelex-storage://` reference.**" in step_3
        refused = self.the_line(step_3, "Anything else — a placeholder, a local path,")
        assert f"is not run-ready, and nothing is spent: name the input at fault and how, and hand to `{prefix}pipelex-inputs`" in refused
        # A lab case goes back with its directory, so that `/pipelex-inputs` keeps the case's copies rather than writing
        # addresses over its `inputs.json`, and a stale prepared file falls through to this one hand-off.
        assert f"hand to `{prefix}pipelex-inputs`, naming a lab case's directory as its `<output_dir>`" in refused
        assert self.the_line(step_3, "Not current is not run-ready").endswith("Not current is not run-ready.")
        assert "Do not prepare inputs here." in refused
        assert step_3.index("3. **An `inputs.json` whose every file-ish value") < step_3.index("Anything else — a placeholder, a local path,")
        assert "with the inputs in `inputs.json`. This spends inference credit." in self.the_step(body, 4)
        assert "A current `inputs.prepared.json`" not in body, "a method folder's prepared file is no longer a source"

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_the_stop_table_holds_only_what_a_tool_reports(self, target_name: str) -> None:
        """Each other condition is stated once, at its step: a row restating a step is a second copy that drifts."""
        table = self.render(target_name).split("## Stops", 1)[1].split("\n## ", 1)[0]
        rows = [line for line in table.splitlines() if line.startswith("| `mthds_")]
        assert rows, f"{target_name}: the stop table has no rows"
        assert len(rows) == len([line for line in table.splitlines() if line.startswith("| ") and not line.startswith("| Condition")])

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_a_saved_run_is_kept_out_of_version_control_before_it_is_saved(self, target_name: str) -> None:
        """Step 7 saves every completed run into `runs/<run_id>/` under the workshop's working
        directory, usually a project root in a repository, and `main_stuff.json` holds the facts
        the run extracted from the user's files. So in a git repository the save waits for
        `runs/<run_id>/` to be ignored, the entry anchored so that a source directory named
        `runs` elsewhere is left alone, and a path git still does not report ignored is not
        written until the user says so. The anchor is the workshop's own directory, which a
        `.gitignore` higher up must name, and a folder the user named with `dir` is theirs and
        takes no check. Follow a run's save goes through step 7, so it is held to the same guard
        days later."""
        body = self.render(target_name)
        guard = self.the_line(body, "**A saved run stays out of version control**")
        assert guard in self.the_step(body, 7), f"{target_name}: the ignore guard is not at the step that saves"
        step = self.the_step(body, 7)
        assert step.index(guard) < step.index("`mthds_download_artifacts` with the run id alone"), (
            f"{target_name}: the ignore check reads after the save it guards"
        )
        assert guard.startswith("**A saved run stays out of version control**: in a git repository, ")
        assert "`git check-ignore -q` `runs/<run_id>/` before saving, not for a `dir` the user named." in guard
        assert (
            "add the workshop's `runs/`, anchored (`/runs/`, or `/app/runs/` for a workshop in `app/`), "
            "to the nearest `.gitignore`, relative to that file's directory, say so, and check again"
        ) in guard
        assert guard.endswith("**git never ignores a tracked path, so one still not ignored is not written until the user says so.**")
        follow = body.split("## Follow a run", 1)[1].split("\n## ", 1)[0]
        assert "`mthds_download_artifacts`, as step 7 says" in follow, f"{target_name}: a later save no longer goes through step 7's guard"

    @pytest.mark.skipif(shutil.which("git") is None, reason="the reading is git's")
    def test_the_entry_is_anchored_at_the_workshop_s_directory(self, tmp_path: Path) -> None:
        """A workshop in `app/` under a repository whose nearest `.gitignore` is the root's: `/runs/` there names a
        `runs/` beside the root and leaves the saved run unignored, so every save would wait on the user, while
        `/app/runs/` ignores it and still leaves a package named `runs` elsewhere alone."""

        def ignored(path: str) -> bool:
            # This machine's excludes file is left out, so that a developer's own rules cannot change the reading.
            command = ["git", "-c", f"core.excludesFile={os.devnull}", "-C", str(tmp_path), "check-ignore", "-q", path]
            return subprocess.run(command, check=False).returncode == 0

        subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
        (tmp_path / "app").mkdir()
        root_gitignore = tmp_path / ".gitignore"
        root_gitignore.write_text("/runs/\n", encoding="utf-8")
        assert not ignored("app/runs/run-1/")
        root_gitignore.write_text("/app/runs/\n", encoding="utf-8")
        assert ignored("app/runs/run-1/")
        assert not ignored("app/src/runs/")
        root_gitignore.write_text("", encoding="utf-8")
        (tmp_path / "app" / ".gitignore").write_text("/runs/\n", encoding="utf-8")
        assert ignored("app/runs/run-1/")

    def test_the_references_are_static_and_say_when_they_are_read(self) -> None:
        """References are copied verbatim into every target and never rendered, so a template expression in one
        ships as literal braces; and each opens by naming the condition that sends the model to it."""
        for name in self.REFERENCES:
            text = self.reference(name)
            assert "{{" not in text and "{%" not in text, f"references/{name} carries template syntax, which is never rendered"
            first_paragraph = text.split("\n\n")[1]
            assert first_paragraph.startswith("Read this "), f"references/{name} does not open with its entry condition"

    def test_a_reference_never_sends_the_model_to_another(self) -> None:
        """References are one level deep: one read is enough to take a branch. A reference may name the skill's
        steps and guards, but never another reference. It links no shared file: a static reference is copied
        verbatim, and where the shared files sit differs between layouts."""
        for name in self.REFERENCES:
            text = self.reference(name)
            for other in self.REFERENCES:
                if other != name:
                    assert other not in text, f"references/{name} sends the model on to references/{other}"
            for target in re.findall(r"\]\(([^)]+)\)", text):
                assert target.startswith("#"), (
                    f"references/{name} links {target}; a static reference is copied verbatim, so it links only its own headings"
                )

    def test_the_references_carry_no_per_target_spelling(self) -> None:
        """A static reference is the same file on every target, so the hand-off sentence that differs per harness
        stays in the template, and so does the `PipeFunc` warning, which is a shared include."""
        for name in self.REFERENCES:
            text = self.reference(name)
            assert "cross-skill invocation" not in text
            assert "`PipeFunc` is experimental" not in text, f"references/{name} restates the shared PipeFunc warning"

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_every_target_ships_the_references_byte_for_byte(self, target_name: str) -> None:
        """The committed target copies are the ones a user installs, so compare against those."""
        config = load_target_config(self.REPO_ROOT / "targets", target_name)
        installed = resolve_output_dir(self.REPO_ROOT, config.source) / "skills" / "pipelex-run" / "references"
        assert sorted(path.name for path in installed.iterdir()) == sorted(self.REFERENCES), f"{target_name}: stale or missing references"
        for name in self.REFERENCES:
            assert (installed / name).read_bytes() == (self.REFERENCES_DIR / name).read_bytes(), f"{target_name}: references/{name} is stale"

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_the_skill_fits_what_a_compaction_keeps(self, target_name: str) -> None:
        """The diet brought this skill under the ceiling; this holds the phase's result whether or not `make check`
        enforces the ceiling yet."""
        size = len(self.render(target_name))
        assert size <= SKILL_CEILING_CHARS, f"{target_name}: pipelex-run renders {size} characters, over the {SKILL_CEILING_CHARS} ceiling"

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_a_dry_run_gives_the_graph_page_before_the_numbered_flow(self, target_name: str) -> None:
        """A dry run is step 2 shown, and on a bundle validated by path that call writes the method's
        flowchart beside it, so the dry run gives the page's path and then the numbered flow. The skill used
        to say the graph never reaches the model, which stopped being the whole truth once the page reached
        the user (L-260926-14cb83). A real run says nothing of the page: its reply is the run."""
        body = self.render(target_name)
        dry_run = self.the_line(body, "**A dry run is this step, shown.**")
        assert dry_run.index("give the page's `path` before the text flow") < dry_run.index("Show the flow as numbered text")
        assert "never reaches you" not in body
        assert body.count("graph_page") == 2, "the page is named in the dry run alone"

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_every_platform_renders_the_skill(self, target_name: str) -> None:
        body = self.render(target_name)
        assert "# Run an MTHDS method" in body
        assert "{%" not in body
        assert "{{" not in body
        if target_name == "claude":
            assert f"{CLAUDE_TOOL_PREFIX}mthds_run" in body
            assert "cross-skill invocation" not in body
        else:
            assert "mcp__" not in body
            assert "so open that skill's `SKILL.md` beside this one and follow it" in self.the_step(body, 3)
