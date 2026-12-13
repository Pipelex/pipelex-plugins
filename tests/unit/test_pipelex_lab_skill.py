"""Pin the shape of the pipelex-lab skill, its references, and the claims its capability map makes."""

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
REPO_ROOT = Path(__file__).parents[2]


def render(target_name: str, skill: str = "pipelex-lab") -> str:
    """The skill as the named target renders it — what a user of that harness installs."""
    config = load_target_config(REPO_ROOT / "targets", target_name)
    rendered = render_templates(
        REPO_ROOT / "templates",
        REPO_ROOT,
        config.template_vars,
        include_skills=[skill],
        target_name=config.name,
    )
    return next(content for path, content in rendered.items() if path.match(f"skills/{skill}/SKILL.md"))


def skill_prefix(target_name: str) -> object:
    """What the named target writes before a skill's name to name it: `/` on Claude Code and Codex, `/pipelex:` on Vibe."""
    return load_target_config(REPO_ROOT / "targets", target_name).template_vars["skill_prefix"]


def description(skill: str) -> str:
    """A skill's `description:` line, read from its template, which every target renders unchanged."""
    template = (REPO_ROOT / "templates" / "skills" / skill / "SKILL.md.j2").read_text(encoding="utf-8")
    return next(line for line in template.splitlines() if line.startswith("description: "))


def the_move(body: str, number: int) -> str:
    """Move `number`, from its heading to the next second-level heading."""
    return body.split(f"\n## {number}. ", 1)[1].split("\n## ", 1)[0]


class TestPipelexLabSkill:
    """`pipelex-lab` owns the loop around a method that the proof lab's driver ran by hand: frame a use case,
    write each case's answer key before its first run, agree a budget, then run, score and log every run,
    fixing the method until the pass bar or a stop (the design behind L-260924-37b97b, ratified 2026-09-24). It is
    written to the read-before-act rule from the start: the three moves with their guards and the loop's stops in
    `SKILL.md`, and the branches — framing, the key's format, the log's format — in references read at their move.
    What these pin is that shape. The guards themselves are registered in `test_skill_guards.py`."""

    REFERENCES_DIR = REPO_ROOT / "skills" / "pipelex-lab" / "references"
    REFERENCES = ("frame.md", "key.md", "log.md")

    def reference(self, name: str) -> str:
        return (self.REFERENCES_DIR / name).read_text(encoding="utf-8")

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_each_reference_is_pointed_at_where_its_move_starts(self, target_name: str) -> None:
        """A pointer only in the closing index is a branch that will not be read, so each reference is named at
        the move that needs it, with the instruction to read it before acting."""
        body = render(target_name)
        assert "Read [framing.md](../shared/framing.md) and [frame.md](references/frame.md) before asking anything" in the_move(body, 1)
        assert "Read [fit.md](../shared/fit.md) with them, before any candidate" in the_move(body, 1)
        assert "Read [key.md](references/key.md) before writing a key." in the_move(body, 2)
        assert "Read [log.md](references/log.md) before the first entry" in the_move(body, 3)
        index = body.split("## References", 1)[1]
        for name in self.REFERENCES:
            assert f"(references/{name})" in index, f"{target_name}: the reference index does not name {name}"
        assert "- [framing.md](../shared/framing.md): at the first move, before asking anything." in index

    def test_the_references_are_static_and_say_when_they_are_read(self) -> None:
        """References are copied verbatim into every target and never rendered, so a template expression in one
        ships as literal braces; and each opens by naming the condition that sends the model to it."""
        for name in self.REFERENCES:
            text = self.reference(name)
            assert "{{" not in text and "{%" not in text, f"references/{name} carries template syntax, which is never rendered"
            first_paragraph = text.split("\n\n")[1]
            assert first_paragraph.startswith("Read this "), f"references/{name} does not open with its entry condition"
            assert "cross-skill invocation" not in text, f"references/{name} carries a per-target sentence"

    def test_a_reference_never_sends_the_model_to_another(self) -> None:
        """References are one level deep: one read is enough to take a branch."""
        for name in self.REFERENCES:
            text = self.reference(name)
            for other in self.REFERENCES:
                if other != name:
                    assert other not in text, f"references/{name} sends the model on to references/{other}"
            assert not re.findall(r"\]\(([^)]+)\)", text), f"references/{name} links another file"

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_every_target_ships_the_references_byte_for_byte(self, target_name: str) -> None:
        """The committed target copies are the ones a user installs, so compare against those."""
        config = load_target_config(REPO_ROOT / "targets", target_name)
        installed = resolve_output_dir(REPO_ROOT, config.source) / "skills" / "pipelex-lab" / "references"
        assert sorted(path.name for path in installed.iterdir()) == sorted(self.REFERENCES), f"{target_name}: stale or missing references"
        for name in self.REFERENCES:
            assert (installed / name).read_bytes() == (self.REFERENCES_DIR / name).read_bytes(), f"{target_name}: references/{name} is stale"

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_the_skill_fits_what_a_compaction_keeps(self, target_name: str) -> None:
        """The loop runs long, so a compaction mid-loop is the expected case, and the stops must survive it."""
        size = len(render(target_name))
        assert size <= SKILL_CEILING_CHARS, f"{target_name}: pipelex-lab renders {size} characters, over the {SKILL_CEILING_CHARS} ceiling"

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_every_platform_renders_the_skill(self, target_name: str) -> None:
        body = render(target_name)
        assert "# Experiment with a method" in body
        assert "{%" not in body
        assert "{{" not in body
        if target_name == "claude":
            assert "cross-skill invocation" not in body
        else:
            assert "mcp__" not in body
            assert "open that skill's `SKILL.md` beside this one and follow it" in body

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_each_case_is_its_own_inputs_directory(self, target_name: str) -> None:
        """Two cases written beside the bundle overwrite each other's `inputs.json`, inside the directory the lab
        must stay out of. So the lab names each case's directory to `/pipelex-inputs` and to `/pipelex-run`, and
        both of them take a directory the caller names for a local bundle."""
        body = render(target_name)
        assert "each case's directory, `cases/<case>/`, as its `<output_dir>`" in the_move(body, 2)
        assert "naming `cases/<case>/` as the directory of its inputs" in the_move(body, 3)
        assert "usually the one holding `main.mthds`, unless the caller names another" in render(target_name, "pipelex-inputs")
        assert "They sit beside the bundle unless the caller named another directory" in render(target_name, "pipelex-run")

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_a_case_is_kept_out_of_version_control_by_its_directory(self, target_name: str) -> None:
        """The case directory will hold the key, whose facts come from the user's files, and `inputs.json`, so it is
        the directory that is checked: a copied PDF under a `.gitignore` of `*.pdf` reads ignored, and a check of
        the copies would add no entry and leave the key and `inputs.json` to the next `git add .`."""
        move = the_move(render(target_name), 2)
        assert (
            "**A case of the user's own files stays out of version control**: in a git repository, "
            "`git check-ignore -q` `lab/<method>/cases/<case>/` itself, never a file in it, before anything is copied into it. "
            "For a path not ignored, add `lab/<method>/cases/<case>/` to the nearest `.gitignore`"
        ) in move
        assert "the case's paths" not in move

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_a_case_keeps_its_copies_and_its_prepared_file(self, target_name: str) -> None:
        """`L-260924-208499` stopped the input skills copying a user's file beside a method: it is uploaded where it
        lies, a test file is made in a temporary directory, and `inputs.json` names each by its address. A lab case is
        the one exception, ruled on 2026-10-23: it sits outside every method, so neither leak applies, and a case made
        only of synthetic files is committed with the lab, since no render gives back its files byte for byte. So the
        lab asks `/pipelex-inputs` for the case's copies, which it makes only on that request: the files under the
        case's `inputs/`, unmarked, `inputs.json` naming them so that the case runs from any clone, and the run-ready
        values in `inputs.prepared.json` beside it, which `/pipelex-run` reads for a lab case alone."""
        move = the_move(render(target_name), 2)
        inputs_line = next(line for line in move.splitlines() if line.startswith("2. **Inputs.**"))
        assert (
            "as its `<output_dir>`, and **ask it for the case's copies**: its files under `inputs/`, named by `inputs.json` there, "
            "and the run-ready values in `inputs.prepared.json`, so that the case runs from any clone and no case writes over another."
        ) in inputs_line
        assert "The factory, called directly" not in inputs_line, "the factory writes into a temporary directory; the copies are /pipelex-inputs'"
        assert "A case made only of synthetic files is committed with the lab, since its files cannot be rendered again byte for byte." in inputs_line
        assert "unmarked" not in move, "nothing marks a case's `inputs/` any more, so the lab asks for no exemption"
        inputs = render(target_name, "pipelex-inputs")
        assert "unless the calling skill asks for a case's copies, as `" in inputs
        assert (
            "or for a case's copies **into `<output_dir>/inputs.prepared.json`, leaving `inputs.json` and the copies exactly as they are**" in inputs
        )
        run = render(target_name, "pipelex-run")
        assert "2. **A lab case's current `inputs.prepared.json`**. **Current** means" in run
        assert ".gitignore` holding `*` first" not in render(target_name, "pipelex-synthetic-inputs")

    @pytest.mark.skipif(shutil.which("git") is None, reason="the reading is git's")
    def test_git_reads_the_case_directory_as_the_lab_needs(self, tmp_path: Path) -> None:
        """The two readings the lab relies on: a rule that ignores the copies does not ignore the case directory, and
        a case directory not yet created reads ignored under a lab git already ignores, so it gains no second entry."""

        def ignored(path: str) -> bool:
            # This machine's excludes file is left out, so that a developer's own rules cannot change the reading.
            command = ["git", "-c", f"core.excludesFile={os.devnull}", "-C", str(tmp_path), "check-ignore", "-q", path]
            return subprocess.run(command, check=False).returncode == 0

        subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
        gitignore = tmp_path / ".gitignore"
        gitignore.write_text("*.pdf\n", encoding="utf-8")
        assert ignored("lab/m/cases/c/inputs/lease.pdf")
        assert not ignored("lab/m/cases/c/")
        gitignore.write_text("*.pdf\nlab/m/cases/c/\n", encoding="utf-8")
        assert ignored("lab/m/cases/c/")
        gitignore.write_text("lab/\n", encoding="utf-8")
        assert ignored("lab/m/cases/new-case/")

    def test_the_lab_reads_runs_and_never_starts_one(self) -> None:
        """The lab hands every run to `/pipelex-run`, which owns the credit guard and the run id, and every fix to
        `/pipelex-edit` or `/pipelex-design`. So on Claude it pre-approves the tools that read a run and none that
        starts one, saves a method or validates a bundle."""
        frontmatter = render("claude").split("\n---\n", 1)[0]
        tools = re.findall(rf"{re.escape(CLAUDE_TOOL_PREFIX)}(\w+)", frontmatter)
        assert sorted(tools) == ["mthds_download_artifacts", "mthds_run_results", "mthds_run_status"]

    def test_the_workshop_stops_only_the_loop(self) -> None:
        """Framing and setting up need only files, so an absent workshop stops the loop and nothing before it. That
        is not the hard stop `MCP_SKILLS` asserts in `test_gen_skill_docs.py`, and the stop's recovery is the shared
        connection reference."""
        requirements = render("claude").split("## Requirements", 1)[1].split("\n## ", 1)[0]
        assert "frame and set up, then stop before the loop" in requirements
        assert "](../shared/credentials.md#the-tool-is-absent)" in requirements

    def test_the_loop_has_every_stop_the_ruling_bounds_it_with(self) -> None:
        """DB5 was ruled an autonomous loop, bounded by stops rather than by a go per round. Each stop is one numbered
        item of the list that ends the turn, so none can drift into prose a model skims past."""
        loop = the_move(render("claude"), 3)
        stops = loop.split("**The loop stops, and ends the turn on the scorecard**, when:", 1)[1]
        numbered = re.findall(r"^(\d+)\. ", stops, flags=re.MULTILINE)
        assert numbered == [str(n) for n in range(1, 8)], f"the loop's stops are numbered {numbered}"
        for needle in (
            "pass bar",
            "past the budget",
            "traces to the inputs",
            "no fix in sight",
            "best round so far",
            "not the method's",
            "interrupts",
        ):
            assert needle in stops, f"the loop has no stop for {needle!r}"


class TestLabTriggers:
    """A trigger phrase has one owner (`docs/decisions.md`, 2026-09-21): a phrase in two descriptions recruits the
    wrong skill half the time. The lab arrived last, beside skills that already own "run it again", "generate test
    data" and "create test files", so each of its phrases is held to appear in no other description."""

    SKILLS_DIR = REPO_ROOT / "templates" / "skills"

    def test_no_lab_trigger_is_claimed_by_another_skill(self) -> None:
        lab_phrases = re.findall(r'"([^"]+)"', description("pipelex-lab"))
        assert lab_phrases, "the lab's description quotes no trigger phrase"
        others = [path.parent.name for path in self.SKILLS_DIR.glob("*/SKILL.md.j2") if path.parent.name != "pipelex-lab"]
        for skill in others:
            theirs = description(skill).lower()
            for phrase in lab_phrases:
                assert f'"{phrase.lower()}"' not in theirs, f"{phrase!r} is claimed by both pipelex-lab and {skill}"

    @pytest.mark.parametrize("phrase", ["run it again", "generate test data", "mock inputs", "create test files", "do a dry run first"])
    def test_the_lab_leaves_the_phrases_others_own(self, phrase: str) -> None:
        assert f'"{phrase}"' not in description("pipelex-lab")


class TestIntegrationPoints:
    """The other skills point at the lab where a builder reaches it without asking for it (phase 2 of
    the plan behind L-260924-37b97b). Design's hand-off names it beside the test files it already offers. A run the lab did
    not start is still credit spent, and "run it again" belongs to `/pipelex-run`, so that skill offers the lab a run
    of a lab case, and the lab logs it outside its rounds. The file factory lists every file's planted facts, which a
    key takes as they are. Every one of those skills sits at the size ceiling, so each point is one sentence, pinned
    here so that a later trim cannot drop it without saying so."""

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_design_hands_off_to_the_lab(self, target_name: str) -> None:
        hand_off = render(target_name, "pipelex-design").split("**Hand off**:", 1)[1].split("\n", 1)[0]
        assert f"`{skill_prefix(target_name)}pipelex-lab` writes answer keys and scores the runs" in hand_off

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_a_case_is_handed_to_inputs_with_no_run_offer(self, target_name: str) -> None:
        """The lab hands each case to `/pipelex-inputs` at its second setup item, before the third writes the case's
        key, and that skill ends by offering the run. A yes to the offer would run the case before its key exists,
        which breaks the lab's first guard. So the lab asks it to stop at run-ready, and the inputs skill waives the
        offer on a calling skill's request, the one exemption among the offer's conditions."""
        setup = the_move(render(target_name), 2)
        hand_off = next(line for line in setup.splitlines() if line.startswith("2. **Inputs.**"))
        assert "**Ask it to stop at run-ready, with no run offer**" in hand_off
        offer = render(target_name, "pipelex-inputs").split("### 6. Offer the run", 1)[1].split("\n## ", 1)[0]
        conditions = offer.split("Offer only when:", 1)[1]
        assert "- no calling skill asked to stop at run-ready" in conditions

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_a_run_of_a_case_the_lab_did_not_start_is_offered_to_it(self, target_name: str) -> None:
        """Only a run on a case's inputs is offered: a run on any other inputs has no key to be scored against, and
        the lab would have to improvise one with the output already in view."""
        results = render(target_name, "pipelex-run").split("### 7. ", 1)[1].split("\n### ", 1)[0]
        offer = f"offer `{skill_prefix(target_name)}pipelex-lab`"
        assert f"When the inputs came from a lab case and the lab did not start this run, {offer}" in results

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_the_lab_logs_a_run_it_is_handed_outside_its_rounds(self, target_name: str) -> None:
        """A run the lab is handed has already spent its credit. It is scored and logged, and it starts nothing; it
        belongs to no round, so it moves neither a series' budget nor its best round."""
        loop = the_move(render(target_name), 3)
        assert f"**A run of a case that the lab did not start**, handed over by `{skill_prefix(target_name)}pipelex-run`" in loop
        assert "it starts no run and makes no fix" in loop
        log = (REPO_ROOT / "skills" / "pipelex-lab" / "references" / "log.md").read_text(encoding="utf-8")
        assert "## A run the loop did not start" in log
        assert "in no round: a series' budget, its best round and the fifth stop read only the runs of its rounds" in log

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_the_factory_reports_every_files_planted_facts(self, target_name: str) -> None:
        """Only a photograph's report listed its planted facts, so the key of a code-rendered file had to take them
        from a draft in the scrollback. The report now lists them for every file, and the lab's key reference reads
        them from there."""
        report = render(target_name, "pipelex-synthetic-inputs").split("### Step 6: Report", 1)[1].split("\n## ", 1)[0]
        assert "the facts planted in it, from step 3's draft" in report
        key = (REPO_ROOT / "skills" / "pipelex-lab" / "references" / "key.md").read_text(encoding="utf-8")
        assert "take them from its report, which lists them for every file" in key


class TestCapabilityMap:
    """The capability map in the shared `fit.md` is what the lab tells a builder the platform can do, before a method exists,
    and a wrong claim there sends a design to its first run to fail — as a Word-transcript method did in the proof
    lab. So each row names a pipe that the MTHDS reference documents, and the claims that carry a limit are held to
    the reference's own words, so the two cannot drift apart."""

    MTHDS_REFERENCE = REPO_ROOT / "templates" / "skills" / "shared" / "writing-mthds.md.j2"
    SHARED = REPO_ROOT / "templates" / "skills" / "shared"

    def rows(self) -> list[list[str]]:
        fit = (self.SHARED / "fit.md.j2").read_text(encoding="utf-8")
        table = fit.split("## What the platform can do", 1)[1].split("\n## ", 1)[0]
        lines = [line for line in table.splitlines() if line.startswith("| ") and not line.startswith("| In the builder")]
        return [[cell.strip() for cell in line.strip("|").split("|")] for line in lines]

    def test_every_row_names_a_pipe_the_reference_documents(self) -> None:
        reference = self.MTHDS_REFERENCE.read_text(encoding="utf-8")
        rows = self.rows()
        assert rows, "the capability map has no rows"
        for _, pipe, _ in rows:
            name = pipe.strip("`")
            assert f"\n### {name} — " in reference, f"fit.md's {name} row names a pipe the MTHDS reference does not document"

    @pytest.mark.parametrize(
        ("claim", "anchor"),
        [
            (
                "It reads a PDF, an image or a web page, and on the hosted platform a Word, Excel or PowerPoint file too.",
                "It reads a PDF, an image, a web page and, on Pipelex's hosted platform, a Word, Excel or PowerPoint file.",
            ),
            (
                "A step that needs a PDF of an Office file reads one the platform converts, "
                "which leaves out comments, hidden sheets and speaker notes and clips a cell's text where the next cell is filled.",
                "It leaves out a Word document's comments, a workbook's hidden sheets and a presentation's speaker notes",
            ),
        ],
    )
    def test_the_extraction_limit_is_the_references_own(self, claim: str, anchor: str) -> None:
        """What extraction reads, and what the platform's conversion of an Office file drops, said where the shared
        reference says it, so the capability map cannot claim more than the reference teaches."""
        reference = " ".join(self.MTHDS_REFERENCE.read_text(encoding="utf-8").split())
        assert anchor in reference, f"the MTHDS reference no longer says {anchor!r}"
        assert any(claim in row[2] for row in self.rows()), f"fit.md no longer says {claim!r}"

    def test_the_web_page_model_and_the_search_output_are_the_references(self) -> None:
        reference = self.MTHDS_REFERENCE.read_text(encoding="utf-8")
        cells = {row[0]: row[2] for row in self.rows()}
        assert "`@default-extract-web-page`" in cells["Read a web page"] and "`@default-extract-web-page`" in reference
        assert "title, a URL and a snippet" in cells["Search the web"]
        assert "`sources` list with title, URL, and snippet" in reference

    def test_audio_is_a_capability_and_video_is_the_gap(self) -> None:
        """A recording is transcribed and a text spoken by steps of their own, whose limits the reference says too. What stays
        beyond the runtime is video and a live conversation, so the gap row never sends a builder with a recording away."""
        reference = self.MTHDS_REFERENCE.read_text(encoding="utf-8")
        pipes = {row[1].strip("`"): row[2] for row in self.rows()}
        assert "A prompt never listens to a recording" in pipes["PipeTranscribe"]
        assert "No model listens to an `Audio` through a prompt" in reference
        assert "The file says that its voice is generated" in pipes["PipeSpeechGen"]
        assert "`source_text`, which says that its voice is generated" in reference
        fit = (self.SHARED / "fit.md.j2").read_text(encoding="utf-8")
        gap = next(line for line in fit.splitlines() if line.startswith("| **Beyond the runtime today** |"))
        assert "Video" in gap
        assert "Audio" not in gap
        assert "Video is not supported" in reference

    def test_the_only_list_of_what_a_method_can_do_stays_where_a_target_pins_it(self) -> None:
        """An outside target replaces `fit-carriers.md.j2` and pins `fit.md.j2`, so a gap named in the partial would be a
        gap the target could drop, and a carrier named in `fit.md.j2` one it could not replace."""
        fit = (self.SHARED / "fit.md.j2").read_text(encoding="utf-8")
        carriers = (self.SHARED / "fit-carriers.md.j2").read_text(encoding="utf-8")
        for heading in ("## What a method is", "## What the platform can do", "## The parts of a request", "## The kinds of request"):
            assert f"\n{heading}\n" in fit, f"{heading} left fit.md.j2"
            assert heading not in carriers, f"fit-carriers.md.j2 also holds {heading}"
        for heading in ("## The carriers", "## The code you write", "## The answer"):
            assert f"\n{heading}\n" in carriers, f"{heading} left fit-carriers.md.j2"
            assert heading not in fit, f"fit.md.j2 also holds {heading}"
        assert "**Beyond the runtime today**" in fit
        assert "**Beyond the runtime today**" not in carriers
        assert "import also_read_when, agent_work with context" in fit, "fit.md.j2 no longer takes both phrases from the partial"
        assert fit.endswith('\n\n{% include "skills/shared/fit-carriers.md.j2" %}\n'), "the carriers are no longer included at the end of fit.md.j2"

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_the_rendered_reference_reads_as_one_file(self, target_name: str) -> None:
        """The Agent work row takes its last cell from the partial, whose body follows the kinds of request in order."""
        config = load_target_config(REPO_ROOT / "targets", target_name)
        files = render_templates(REPO_ROOT / "templates", REPO_ROOT, config.template_vars, include_skills=[], target_name=config.name)
        body = next(content for path, content in files.items() if path.match("skills/shared/fit.md"))
        assert (
            "| **Agent work** | Initiative, conversation, memory, open-ended exploration | "
            "Say that the assistant the user is talking to does this, and offer a method for the procedural core if it recurs |\n"
        ) in body
        assert re.findall(r"^## (.+)$", body, flags=re.MULTILINE) == [
            "What a method is",
            "What the platform can do",
            "The parts of a request",
            "The kinds of request",
            "The carriers",
            "The code you write",
            "The answer",
        ]
        assert '"reply to the customer"), and at the lab\'s first move. It says what a method can and cannot do' in body
        assert body.startswith("# What a method does, and what carries the rest\n")
        assert body.endswith("Which one?\n")
