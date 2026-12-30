# Pin what the shared MTHDS language reference teaches about `PipeDocGen`, `PipeFunc` and the natives.
#
# `writing-mthds.md` is the reference `pipelex-design` reads before every write and the other authoring
# skills read for a syntax question; `native-content-types.md` beside it gives each native's attributes. An
# agent reaches only for what they teach: until `PipeDocGen` had a section, no designed method printed a
# document, and a natives table without `Choice` and `Rating` invited a concept of either name, which the
# runtime refuses. These tests hold the two files to each other and to the places that enumerate the
# operators again, so a pipe or a native added to one cannot go missing from the rest. The rationale is
# `docs/decisions.md`, "PipeDocGen is taught whole, and the runner says what it cannot print", and
# "A `PipeFunc` names its function by import path" for the `function_name` sweep.


from __future__ import annotations

import keyword
import re
import sys
import unicodedata
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import openpyxl
import pytest
from openpyxl.worksheet.formula import ArrayFormula, DataTableFormula
from pydantic import BaseModel

from scripts.gen_skill_docs import load_target_config, render_templates

TARGETS = ("claude", "codex", "mistral")
REPO_ROOT = Path(__file__).parents[2]
PAID_PLUGIN_NAMES = ("docgen-template", "pipelex-doc-gen", "document generation plugin", "Docgen")


def rendered_shared(target_name: str, name: str) -> str:
    """A shared reference as the named target renders it."""
    config = load_target_config(REPO_ROOT / "targets", target_name)
    rendered = render_templates(
        REPO_ROOT / "templates",
        REPO_ROOT,
        config.template_vars,
        include_skills=["pipelex-edit"],
        target_name=config.name,
    )
    return next(content for path, content in rendered.items() if path.match(f"skills/shared/{name}"))


def section(text: str, heading: str) -> str:
    """The text under `heading`, up to the next heading of its level or above. A TOML example holds `# `
    comments, so only a `##` or `###` line ends a section."""
    assert text.count(f"\n{heading}") == 1, f"expected one {heading!r} heading"
    _, rest = text.split(f"\n{heading}", 1)
    return re.split(r"\n#{2,3} ", rest, maxsplit=1)[0]


def import_path_violation(function_name: str) -> str | None:
    """Why a `function_name` is not an import path by MTHDS standard 7.0.0's rules, or None when it is one."""
    name = unicodedata.normalize("NFC", function_name)
    if "." not in name:
        return "it holds no dot"
    for segment in name.split("."):
        if not segment.isidentifier():
            return f"`{segment}` is not a Python identifier"
        if keyword.iskeyword(segment):
            return f"`{segment}` is a Python keyword"
        if unicodedata.normalize("NFKC", segment) != segment:
            return f"`{segment}` changes under NFKC normalization"
    return None


def shipped_text_files() -> list[Path]:
    """Every Markdown and Jinja source the plugin ships from or renders, the vendored corpus and the hook bundle
    aside, which this repository never edits."""
    roots = [REPO_ROOT / "templates" / "skills", REPO_ROOT / "skills"]
    roots += [REPO_ROOT / output / "skills" for output in ("pipelex-code-claude", "pipelex-code-codex", "pipelex-code-vibe")]
    return sorted(path for root in roots for path in root.rglob("*") if path.is_file() and path.suffix in {".md", ".j2"})


def table_codes(table: str) -> list[str]:
    """The backticked code in the first cell of each body row of a Markdown table."""
    codes: list[str] = []
    for line in table.splitlines():
        match = re.match(r"\| `([A-Za-z]+)` \|", line)
        if match:
            codes.append(match.group(1))
    return codes


class TestLanguageReference:
    @pytest.mark.parametrize("target_name", TARGETS)
    def test_both_tables_name_the_same_natives(self, target_name: str) -> None:
        reference_table = section(rendered_shared(target_name, "writing-mthds.md"), "## 3. Native Concepts")
        summary = section(rendered_shared(target_name, "native-content-types.md"), "## Content Type Summary")
        in_reference = table_codes(reference_table)
        in_summary = table_codes(summary)
        assert in_reference, "the reference's natives table has no rows"
        assert sorted(in_reference) == sorted(in_summary), (
            f"{target_name}: the natives differ between the reference ({sorted(set(in_reference) - set(in_summary))} only there) "
            f"and the content types summary ({sorted(set(in_summary) - set(in_reference))} only there)"
        )

    @pytest.mark.parametrize("native", ["Markdown", "Choice", "Rating", "Audio", "Transcript"])
    def test_the_newer_natives_are_taught(self, native: str) -> None:
        """A native missing from the tables is a concept an author may declare, and the runtime refuses that."""
        reference = rendered_shared("claude", "writing-mthds.md")
        assert f"| `{native}` |" in section(reference, "## 3. Native Concepts")
        assert "`native_concept_redeclaration`" in reference
        content_types = rendered_shared("claude", "native-content-types.md")
        assert f"\n### {native} — `{native}Content`\n" in content_types, f"native-content-types.md gives {native} no section"
        assert f'"concept": "native.{native}"' in content_types, f"native-content-types.md shows no {native} input"

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_accepting_a_failure_is_taught_with_its_limit(self, target_name: str) -> None:
        """An agent writes `??` on costly work done once per item without being asked, and never where a gap would make
        the answer wrong. The example and the `PipeBatch` one carry both markers, which validation wants together."""
        reference = rendered_shared(target_name, "writing-mthds.md")
        markers = section(reference, "## 4. Multiplicity and Presence")
        assert "| `ConceptName??` |" in markers and "| `ConceptName?[]` |" in markers
        accepting = section(reference, "### Accepting a failure")
        assert "without being asked, **write `??` on the output of a pipe that costs money and runs once per item**" in accepting
        assert "**Never write it where a gap makes the answer wrong**" in accepting
        assert 'output      = "Image??"' in accepting and 'visuals = "Image?[]"' in accepting
        assert "{% if item %}{{ item.name }}{% else %}" in accepting, "the guard must render literally"
        assert 'output           = "Summary?[]"' in section(reference, "### PipeBatch — ")

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_a_list_with_gaps_keeps_its_places_through_controllers(self, target_name: str) -> None:
        """A controller that declares the list `X[]` gets it without its gaps, so a second `PipeBatch` moves the later items
        up, and validation accepts it. A parallel's structure cannot hold such a list, which validation does refuse."""
        reference = rendered_shared(target_name, "writing-mthds.md")
        accepting = section(reference, "### Accepting a failure")
        assert "**A `PipeBatch`, a sequence or any other controller that receives the list declares it `Image?[]`**" in accepting
        assert "**A `PipeParallel` giving a structured concept cannot hold `X?[]` in a field**" in accepting
        assert "declared with `[]`, or `?[]` for a list that may have gaps" in section(reference, "### PipeBatch — ")

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_the_audio_operators_are_taught_with_their_limits(self, target_name: str) -> None:
        """A recording reaches a method through `PipeTranscribe` alone, and a produced voice through `PipeSpeechGen`. The
        formats phones record are the ones the hosted default does not read, so the reference names the preset that does."""
        reference = rendered_shared(target_name, "writing-mthds.md")
        transcribe = section(reference, "### PipeTranscribe — ")
        assert 'type        = "PipeTranscribe"' in transcribe
        assert "exactly one, an `Audio` or a concept refining it, neither a list nor optional" in transcribe
        assert "refused with a `Text` output" in transcribe
        assert 'sets `model = "$transcribe-any-format"`' in transcribe
        assert "**The step names its `model` unless the user said the method runs only on a deployment with a default**" in transcribe
        speak = section(reference, "### PipeSpeechGen — ")
        assert 'type        = "PipeSpeechGen"' in speak
        assert "**Required:** `text`" in speak
        assert "**Everything the template renders is spoken, and nothing else.**" in speak
        assert "**The step names its `model` unless the user said the method runs only on a deployment with a default**" in speak
        assert "{% raw %}" not in speak and "{{ meeting_title }}" in speak, "the Jinja example must render literally"
        for price_mark in ("$0.", "USD", " per million", " per minute"):
            assert price_mark not in transcribe + speak, f"{target_name}: the audio sections state a model price"
        llm = section(reference, "### PipeLLM — ")
        assert "**No hearing:** a prompt or a system prompt reading an `Audio`" in llm
        assert "An operator whose output is an `Image`, a `Document` or an `Audio`" in section(reference, "### 12g. ")

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_every_taught_audio_step_names_its_model_preset(self, target_name: str) -> None:
        """The open runtime's deck has no default transcription or speech model, so a `PipeTranscribe` or a
        `PipeSpeechGen` that names none fails validation on a runner the user hosts. A clean session in the plugin
        acceptance of 2026-12-03 wrote a speech step with no `model` for a user who would validate on their own
        machine, following the hosted default the reference described. The rule names the presets pipelex's kit decks
        define, and every audio example the reference and the natives' reference give names one, since an author copies
        the example."""
        reference = rendered_shared(target_name, "writing-mthds.md")
        models = section(reference, "### Model references")
        assert "**A `PipeTranscribe` and a `PipeSpeechGen` name their model preset, whether or not the user asked**" in models
        for preset in ("`$transcribe-speakers`", "`$transcribe-any-format`", "`$speech-narration`", "`$speech-narration-fr`"):
            assert preset in models, f"{target_name}: the audio rule does not name {preset}"
        assert "or the step is a `PipeTranscribe` or a `PipeSpeechGen`**" in models, "the rule that omits `model` must make the audio exception"
        content_types = rendered_shared(target_name, "native-content-types.md")
        examples = re.findall(r"```toml\n(.*?)```", reference, re.DOTALL) + re.findall(r"```toml\n(.*?)```", content_types, re.DOTALL)
        audio_steps = [
            step
            for block in examples
            for step in re.split(r"\n(?=\[pipe\.)", block)
            if re.search(r'^type += "Pipe(Transcribe|SpeechGen)"', step, re.MULTILINE)
        ]
        assert len(audio_steps) >= 3, f"{target_name}: expected the audio examples of both references"
        for step in audio_steps:
            assert re.search(r'^model += "\$(transcribe-speakers|transcribe-any-format|speech-narration|speech-narration-fr)"', step, re.MULTILINE), (
                f"{target_name}: an audio example names no model preset:\n{step}"
            )

    def test_a_rating_carries_its_label(self) -> None:
        """`RatingContent` has an optional `label`, the selected level's name, which is what `$var` renders."""
        content_types = rendered_shared("claude", "native-content-types.md")
        summary = section(content_types, "## Content Type Summary")
        rating_row = next(line for line in summary.splitlines() if line.startswith("| `Rating` |"))
        for attribute in ("`level`", "`label`", "`confidence`", "`probabilities`", "`position`"):
            assert attribute in rating_row, f"the summary's Rating row lacks {attribute}"
        assert "| `label` |" in section(content_types, "### Rating — `RatingContent`")

    def test_a_page_view_comes_from_a_pdf_or_an_office_file(self) -> None:
        """The hosted platform converts an Office file to PDF for a step that sets `page_views = true`, so the content
        types reference no longer says a page view needs a PDF, and names the runner without a converter instead."""
        content_types = " ".join(rendered_shared("claude", "native-content-types.md").split())
        assert "PDFs only" not in content_types
        assert content_types.count("on a PDF, or on an Office file the hosted platform converts to PDF") == 3
        assert "a runner with no converter configured refuses an Office file" in content_types

    def test_a_document_reaches_a_model_that_reads_it(self) -> None:
        """A `PipeLLM` sends a `Document` named in its prompt to its model, as the reference's own `PipeLLM`
        example does; the content types reference used to say a document could not reach a model at all."""
        content_types = rendered_shared("claude", "native-content-types.md")
        assert "Documents cannot be sent directly to LLMs" not in content_types
        document = section(content_types, "### Document — `DocumentContent`")
        assert "A PipeLLM whose prompt names the document" in document
        assert "is refused only when that step runs, after the steps before it may have spent credit" in document, (
            "the pre-run format check walks the entry pipe's inputs alone, so a document made mid-run is refused at its step"
        )
        assert "**Produced by PipeDocGen**" in document

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_the_section_teaches_every_field(self, target_name: str) -> None:
        docgen = section(rendered_shared(target_name, "writing-mthds.md"), "### PipeDocGen — ")
        assert 'type        = "PipeDocGen"' in docgen
        assert "**Required:** `format`, one of `pdf`, `xlsx`, `docx` or `pptx`" in docgen
        for field in ("template", "template_file", "filename", "model"):
            assert f"| `{field}` |" in docgen, f"{target_name}: the fields table lacks `{field}`"
        assert "**Output** MUST be `Document` or a concept refining it" in docgen
        assert "{% raw %}" not in docgen and "{{ invoice.invoice_number }}" in docgen, "the Jinja examples must render literally"

    def test_a_report_for_a_document_is_markdown(self) -> None:
        """A `Text` report prints its Markdown marks as they are; the canonical case declares `Markdown`."""
        docgen = section(rendered_shared("claude", "writing-mthds.md"), "### PipeDocGen — ")
        assert 'output      = "Markdown"' in docgen
        assert 'inputs      = { report = "Markdown" }' in docgen
        assert "**So the report an LLM writes for a document is declared `Markdown`**" in docgen

    def test_a_pdf_without_a_template_is_laid_out_and_pptx_never_is(self) -> None:
        docgen = section(rendered_shared("claude", "writing-mthds.md"), "### PipeDocGen — ")
        assert "**Without a template, the step lays its inputs out itself**, for `pdf`, `xlsx` and `docx`" in docgen
        assert "`pptx` has no layout of its own and always takes a `template_file`" in docgen

    def test_a_template_file_sits_beside_the_bundle_and_travels_with_it(self) -> None:
        """A bundle loaded from a string, as a runner receiving submitted files does, has no directory to find a
        template file in, so every submission sends the template files beside the `.mthds` files. The skills pass the
        bundle directory as `method_dir`, and the workshop finds each template from the step naming it, keyed by
        that step, and lists what it sent; listed in `files`, a template goes as a path. The section used to fall
        back to an inline template when the runner refused the file; the workshop now takes it, so a refusal names
        an older workshop and its refresh, never a rewrite of the step."""
        docgen = section(rendered_shared("claude", "writing-mthds.md"), "### PipeDocGen — ")
        assert "A template file beside the bundle, its path relative to the `.mthds` file that names it" in docgen
        assert "#### Template files" in docgen
        assert "**A template file travels with the bundle**" in docgen
        assert "**The workshop finds it**: given the bundle directory as `method_dir`" in docgen
        assert "lists every file it sent in `files_sent`" in docgen
        assert "**Listed in `files` instead**, a template file goes as a `{path}` item beside the `.mthds` files, never inline" in docgen
        assert "the `method-graph.html` page `mthds_validate` writes beside the bundle" in docgen
        assert "about 7.4 MiB beside a small bundle" in docgen
        assert "**The limits are the workshop's and the runner's today**" in docgen
        assert "at most 16 `.mthds` files of at most 1 MiB each, which a folder is held to before anything is sent" in docgen
        assert "its `.html` templates at most 512 KiB in all, which the runner refuses past that as too large" in docgen
        assert "**A workshop older than template files refuses one** as *Path is not a .mthds file*" in docgen
        assert "refresh with `npx -y @pipelex/code-mcp@latest`" in docgen
        assert "Never rewrite the step to do without its template to get past it." in docgen
        assert "write an inline `template` for a `pdf`, or none for the layout, in its place" not in docgen

    @pytest.mark.parametrize("target_name", ["claude", "codex", "mistral"])
    def test_what_belongs_to_the_folder_is_said_and_a_saved_run_is_kept_out(self, target_name: str) -> None:
        """The workshop's membership rule decides what a `method_dir` sends, and it reads the `.gitignore` files
        inside the folder, which is how a saved run is kept out of the method: `mthds_download_artifacts` writes a
        `.gitignore` of `*` into a `runs/` it creates. A symbolic link refuses the folder, so a file is copied in.
        The reference is rendered for an outside target too, which may not ship `/pipelex-run`, so the section
        names no skill."""
        docgen = section(rendered_shared(target_name, "writing-mthds.md"), "### PipeDocGen — ")
        assert "**What belongs to the folder**" in docgen
        assert "a `.gitignore` inside the folder excludes, read as git reads it; a `.gitignore` above the folder does not count" in docgen
        assert "A symbolic link the rule does not exclude refuses the folder, so a file is copied into it, never linked." in docgen
        assert "`mthds_download_artifacts` writes one holding `*` into each `runs/` it creates" in docgen
        assert "/pipelex-" not in section(docgen, "#### Template files")

    @pytest.mark.parametrize("target_name", ["claude", "codex", "mistral"])
    def test_an_older_workshop_is_refreshed_and_the_files_listed_meanwhile_said_aloud(self, target_name: str) -> None:
        """A workshop older than the folder form drops `method_dir`, an argument it does not know, and answers that
        no method was given. The cure is the cached release's refresh, which needs the host to restart the server;
        until then the skills list the files, the convention the folder replaced, and say that they do. The listing
        is the include's listing form, never a second copy of it, and a run never pairs the dropped folder with a
        `method_id`, which would run the saved method instead."""
        docgen = section(rendered_shared(target_name, "writing-mthds.md"), "### PipeDocGen — ")
        older = docgen[docgen.index("**A workshop older than the folder form does not take `method_dir`**") :]
        older = older[: older.index("\n\n")]
        assert "*Provide MTHDS files, a method_ref address, or a method_id.*" in older
        assert "refresh with `npx -y @pipelex/code-mcp@latest`, which takes effect once the host restarts the server" in older
        assert "Say so, and until then list the bundle's files, saying that you do." in older
        listing = (
            "Submit every `.mthds` file beneath the bundle directory **except anything under a `runs/` directory**,"
            " and every template file a `PipeDocGen` step names."
        )
        assert listing in older
        assert "Prefer the path form `{path: <absolute path>}`, **the root `.mthds` file first**" in older
        assert "least of all beside a `method_id` on a run: it drops the folder and runs the saved method instead." in older
        source = (REPO_ROOT / "templates" / "skills" / "shared" / "writing-mthds.md.j2").read_text(encoding="utf-8")
        assert '{% set validate_call_folder = false %}{% include "skills/shared/validate-call.md.j2" %}' in source
        assert "Prefer the path form" not in source, "the listing reaches the reference through the include alone"

    @pytest.mark.parametrize("target_name", ["claude", "codex", "mistral"])
    def test_a_template_is_written_before_the_step_that_names_it(self, target_name: str) -> None:
        """The edit hook sends no template it cannot find, so the API refuses a step whose template is not written
        yet and blocks the edit, and writing the template afterwards runs no hook. The order is said, and the cure
        when the block came first, which is a save of the `.mthds` file again, never an edit of the step."""
        docgen = section(rendered_shared(target_name, "writing-mthds.md"), "### PipeDocGen — ")
        assert "**Write the template file before the `.mthds` file that names it.**" in docgen
        assert "writing the template afterwards does not run the hook again" in docgen
        assert "save the `.mthds` file again once the template exists; never edit the step to get past it." in docgen
        source = (REPO_ROOT / "templates" / "skills" / "shared" / "writing-mthds.md.j2").read_text(encoding="utf-8")
        branch = source[: source.index("**Write the template file before the `.mthds` file that names it.**")]
        assert branch.rstrip().endswith('{% if platform != "agent-skills" %}'), "an outside target has no hook, so it has no such block"

    def test_the_catalog_and_the_template_check_are_said_where_template_files_are(self) -> None:
        """`mthds_save_method` takes `.mthds` and `.py` files alone, so a saved method whose step names a template
        file does not load by its id; and a valid verdict's `pipelex.docgen.template_warning` is acted on by whoever wrote
        the template, which the skills that report a verdict point at."""
        docgen = section(rendered_shared("claude", "writing-mthds.md"), "### PipeDocGen — ")
        assert "**The catalog stores no template file yet**" in docgen
        assert "does not load by its id, while its directory still validates and runs as `method_dir`" in docgen
        assert "**A `pipelex.docgen.template_warning` in a valid verdict's `warnings`**" in docgen
        # pipelex's registry names the parameters `template` and `finding` (pipelex-error-registry.json).
        assert "located at the step's pipe (`location.pipe`) whose `params` carry `template`, the file as the step names it, and `finding`" in docgen
        # The section validate-warnings links to carves out the warning every `template_input` step's verdict carries.
        assert "**A `template_input` step's warning is the exception**" in docgen
        assert "no skill fixes it, asks about it or reports it as a finding" in docgen
        assert "It never changes `is_valid`, but the printed file may show it." in docgen
        assert "a template the user supplied is theirs, so name the finding and ask before changing it" in docgen

    def test_a_missing_engine_is_reported_by_validation_and_told(self) -> None:
        """On the hosted plane on 2026-10-12 a templated `pdf` validated as refused at load, naming its engine;
        the PDF laid out from the inputs validated. The section says which prints where, and that the user is told."""
        docgen = section(rendered_shared("claude", "writing-mthds.md"), "### PipeDocGen — ")
        assert "A `pdf` laid out from its inputs prints on the built-in engine." in docgen
        assert "so `mthds_validate` reports it before any run spends credit" in docgen
        assert "Tell the user, and offer the PDF laid out from the inputs rather than changing the format in silence." in docgen

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_a_plain_sheet_is_read_and_filled_through_sheet_range(self, target_name: str) -> None:
        """Most workbooks hold no Excel Table, so the reference teaches `sheet_range` on both operators, the named
        range `table` reaches, and the rules a plain range is refused by. A `PipeDocGen` list fills a sheet the
        method names, because a user's sheet is as often `Sheet1` as `Expenses`, and `replace` is refused on one."""
        reference = rendered_shared(target_name, "writing-mthds.md")
        structure = section(reference, "### PipeStructure — ")
        assert "a named range (Formulas > Define Name)" in structure
        assert "#### A range on a plain sheet" in structure
        assert 'sheet_range = { sheet = "Expenses", header_row = 3 }' in structure
        for rule in (
            "**The header**",
            "**Nothing below, nothing beside.**",
            "**A totals line is not a record.**",
            "**Footer rows**",
            "**Pre-filled rows**",
            "**Merges.**",
        ):
            assert rule in structure, f"{target_name}: the sheet range rules lack {rule}"
        assert "a lone aggregate of that column's data rows" in structure and "over two rows at least" in structure
        assert "a cumulative column such as `=SUM($D$4:D4)` filled down, are columns of the records" in structure
        docgen = section(reference, "### PipeDocGen — ")
        assert "| `sheet_range` |" in docgen
        assert "#### Filling a range on a plain sheet" in docgen
        assert 'sheet_range    = { list = "expenses" }' in docgen
        assert 'sheet = "Sheet1"' not in docgen, f"{target_name}: the example hard-codes a sheet name users' sheets rarely share"
        assert "a null or empty list emptying it" in docgen and "a null or empty list appending nothing" in docgen
        assert "a record's null field leaving its new cell empty, save a calculated column's formula, which it keeps" in docgen
        assert "unlike `replace` and `append`, whose nulls the `table_fill` paragraph above describes" in docgen
        assert "empties what the template holds" not in docgen, f"{target_name}: a null under `append` empties nothing"
        assert "A Table's own totals row (Table Design > Total Row) is refused under `replace` and `append`" in docgen
        assert "is an error of the template check" in docgen
        assert "`sheet_range` under `replace`, the default, is refused when the method loads" in docgen
        assert "**`list` is required.**" in docgen

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_an_append_moves_the_totals_down_and_a_named_range_is_filled(self, target_name: str) -> None:
        """The Excel engine appends under a totals line by moving it down and extending the formulas over the
        column, so the reference never tells the user a total is in the way; it names what is refused instead, the
        single sample row above a total among it. A list of records fills a named range as it fills a Table."""
        docgen = section(rendered_shared(target_name, "writing-mthds.md"), "### PipeDocGen — ")
        assert "in the way" not in docgen
        assert "**The totals line and its footer rows move down**" in docgen
        assert "A formula covering a column's whole data, such as `=SUM(D4:D20)`, is extended to the new rows" in docgen
        assert "when pre-filled rows lie below the totals line" in docgen
        assert "**A total under a single sample row is refused.**" in docgen
        assert "unless that formula is the cell above's filled down" in docgen and "`=COUNTA(B$1:B2)`" in docgen
        assert "when a merge reaches onto the totals rows from other rows" in docgen
        assert "only as a warning saying how many appended records reach it" in docgen
        assert "the template check flagging such a field only under `update`" in docgen
        assert "`=SUM(C4)` and `=SUM(B4:D4)`, which name that one record, are kept and warned about" in docgen
        assert "add a second sample row, move the total out of the range's columns, or turn the range into a Table" in docgen
        assert "**An update matches and writes the data rows**" in docgen
        assert "or the named range of that name (below)" in docgen
        assert "**A named range** (Formulas > Define Name)" in docgen and "**is filled as a Table is**" in docgen
        assert (
            "**A null leaves a named range of several cells exactly as written**, whether the null matches it or a null structure holds it" in docgen
        )
        assert "a replace that shrinks it rewrites none" in docgen
        assert "A workbook name holding a constant or a formula, such as `={0.1,0.2}`" in docgen
        assert "reaching neither a Table nor a named range of the workbook is refused" in docgen
        assert "matching no Table of the workbook" not in docgen

    def test_the_engine_is_checked_never_listed(self) -> None:
        """The workshop's lookup takes `doc_gen` in a check alone: the listing holds no document engines."""
        reference = rendered_shared("claude", "writing-mthds.md")
        models = section(reference, "### Model references")
        model_field = next(line for line in models.splitlines() if line.startswith("Every pipe with a `model` field"))
        assert "`PipeDocGen`" in model_field
        assert "A `PipeDocGen`'s document engine is only ever checked, with `doc_gen`" in models

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_pipefunc_names_its_function_by_import_path(self, target_name: str) -> None:
        """MTHDS standard 7.0.0 reads `function_name` as the function's import path from the method tree's root,
        and the pipelex release that retired the function registry refuses a flat name and `@pipe_func(name=…)`.
        The section teaches that reading, its rules, the marker without its argument and the migration, and none
        of the registry's."""
        pipefunc = section(rendered_shared(target_name, "writing-mthds.md"), "### PipeFunc — ")
        assert "**`function_name` is the function's Python import path from the root of the method's tree" in pipefunc
        assert 'function_name = "funcs.text_utils.capitalize"' in pipefunc
        assert "@pipe_func()\ndef capitalize(working_memory: WorkingMemory) -> TextContent:" in pipefunc
        assert "**Never write `@pipe_func(name=…)`**" in pipefunc
        assert "The name holds at least one dot." in pipefunc
        assert "that NFKC normalization leaves unchanged" in pipefunc
        assert "is refused as ambiguous" in pipefunc
        assert "`pipe_func_function_refused`" in pipefunc
        assert "`pipelex fix function-names <method dir>`" in pipefunc
        assert "a step keeps its `function_name` when its bundle file moves, unlike a `template_file`" in pipefunc
        for retired in ("is a registry key, not an import path", "must already be registered", "call a registered Python function"):
            assert retired not in pipefunc, f"{target_name}: the registry reading is retired: {retired!r}"
        assert "`PipeFunc` is experimental on the hosted plane." in pipefunc

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_a_pipefunc_opens_the_files_of_its_declared_inputs(self, target_name: str) -> None:
        """pipelex 0.137.0 hands a `PipeFunc`'s function a local copy of every file of the inputs its step declares,
        reached with `working_memory.file_path(content)`, and the hosted platform does so within fixed limits. Until
        the reference taught it, an agent asked for a workbook's exact cells added an extraction model, or wrote a
        function that tried to read the document's URL. The section teaches the accessor with a runnable example,
        when to choose it over a model, the limits, read-only mode for a large workbook and the links it loses, and
        how the function returns the method's own concept; the routes for Office files point at it."""
        reference = rendered_shared(target_name, "writing-mthds.md")
        pipefunc = section(reference, "### PipeFunc — ")
        opening = pipefunc.split("#### Opening the file of an input\n", 1)[1]
        assert "**`working_memory.file_path(content)` returns a `pathlib.Path` to a local copy of the file**" in opening
        assert 'path = working_memory.file_path(working_memory.get_stuff_as_document("budget"))' in opening
        assert "stored = openpyxl.load_workbook(path, data_only=True).worksheets[0]" in opening
        assert "**A formula's value is what a spreadsheet program last calculated.**" in opening
        assert 'function_name = "budget_cells.read_cells"' in opening
        assert "from structures import budget_cells__BudgetCell" in opening
        assert "`from structures import <domain>__<Concept>`" in opening
        assert "a `PipeFunc` opens the file and reads them with no model" in opening
        assert "every file of the inputs the step declares in `inputs`, at any depth" in opening
        assert "50 MiB for one file and 100 MiB for all the files of one call" in opening
        assert "1 GiB of memory and 60 seconds" in opening
        assert "`openpyxl.load_workbook(path, read_only=True, data_only=True)`" in opening
        assert "**Read-only mode gives no links and no comments**" in opening
        assert "Only use this when a step needs the user's own Python code, or exact values read from a file of its inputs" in pipefunc
        extract = section(reference, "### PipeExtract — ")
        assert "- **Exact values of a workbook that are not one table's rows**" in extract
        assert "[Opening the file of an input](#opening-the-file-of-an-input)" in extract

    def test_the_workbook_example_reads_every_kind_of_formula(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """An agent copies the workbook example into a user's method, so it runs here on a real workbook, with the
        pipelex modules it imports stood in for and the record's fields typed as Pipelex generates them. `openpyxl`
        returns an array formula and a what-if data table as objects, which a text field refuses: one such cell failed
        the whole step."""
        opening = rendered_shared("claude", "writing-mthds.md").split("#### Opening the file of an input\n", 1)[1]
        example = opening.split("```python\n", 1)[1].split("```", 1)[0]

        path = tmp_path / "budget.xlsx"

        class BudgetCell(BaseModel):
            address: str
            value: str | None = None
            formula: str | None = None
            link: str | None = None

        class ListContent[ItemType](BaseModel):
            items: list[ItemType]

        def pipe_func() -> Callable[[object], object]:
            def mark(function: object) -> object:
                return function

            return mark

        class WorkingMemory:
            def get_stuff_as_document(self, name: str) -> str:
                return name

            def file_path(self, content: str) -> Path:
                assert content == "budget"
                return path

        stand_ins: dict[str, dict[str, Any]] = {
            "pipelex.core.memory.working_memory": {"WorkingMemory": WorkingMemory},
            "pipelex.core.stuffs.list_content": {"ListContent": ListContent},
            "pipelex.system.registries.func_registry": {"pipe_func": pipe_func},
            "structures": {"budget_cells__BudgetCell": BudgetCell},
        }
        for name, attributes in stand_ins.items():
            parts = name.split(".")
            for depth in range(1, len(parts)):
                monkeypatch.setitem(sys.modules, ".".join(parts[:depth]), ModuleType(".".join(parts[:depth])))
            module = ModuleType(name)
            vars(module).update(attributes)
            monkeypatch.setitem(sys.modules, name, module)

        workbook = openpyxl.Workbook()
        sheet = workbook.worksheets[0]
        sheet["A1"] = 12
        sheet["A2"] = "=A1+1"
        sheet["B1"] = ArrayFormula("B1:B2", "=A1:A2*2")
        sheet["C1"] = DataTableFormula(ref="C1:C2", dtr=True, r1="A1")
        workbook.save(path)

        namespace: dict[str, Any] = {}
        exec(compile(example, "budget_cells.py", "exec"), namespace)
        cells = {cell.address: cell for cell in namespace["read_cells"](WorkingMemory()).items}
        assert {address: cell.formula for address, cell in cells.items()} == {
            "A1": None,
            "B1": "=A1:A2*2",
            "C1": "data table over C1:C2",
            "A2": "=A1+1",
        }
        assert cells["A1"].value == "12"

    def test_every_shipped_function_name_is_an_import_path(self) -> None:
        """An agent copies the examples it reads, so every `function_name = "…"` a shipped source shows is an import
        path the runtime accepts, and no `@pipe_func(…)` call passes an argument; the retired forms are named only in
        prose, as what not to write."""
        assignments = 0
        for path in shipped_text_files():
            text = path.read_text(encoding="utf-8")
            for match in re.finditer(r'^function_name\s*=\s*"([^"]*)"', text, flags=re.MULTILINE):
                assignments += 1
                violation = import_path_violation(match.group(1))
                assert violation is None, f"{path.relative_to(REPO_ROOT)}: `{match.group(1)}` is no import path: {violation}"
            for match in re.finditer(r"^@pipe_func\((.*)\)", text, flags=re.MULTILINE):
                assert match.group(1) == "", f"{path.relative_to(REPO_ROOT)}: `@pipe_func({match.group(1)})` takes no argument"
        assert assignments > 0, "the sweep found no `function_name` example: the reference's PipeFunc example moved"

    @pytest.mark.parametrize(
        ("function_name", "is_import_path"),
        [
            ("funcs.text_utils.capitalize", True),
            ("text_utils.capitalize", True),
            ("capitalize", False),
            ("funcs.text-utils.capitalize", False),
            ("funcs.class.capitalize", False),
            ("ﬁles.load", False),
        ],
    )
    def test_the_sweep_reads_the_standard_s_rules(self, function_name: str, is_import_path: bool) -> None:
        assert (import_path_violation(function_name) is None) is is_import_path

    def operators(self) -> list[str]:
        """The operators the reference documents, each a `### PipeX — ` heading of section 6 that is neither a
        controller nor the signature: every place that enumerates the operators again names each of them."""
        reference = rendered_shared("claude", "writing-mthds.md")
        pipe_types = reference.split("\n## 6. Pipe Type Reference\n", 1)[1].split("\n## 7. ", 1)[0]
        names = re.findall(r"^### (Pipe[A-Za-z]+) — ", pipe_types, flags=re.MULTILINE)
        controllers = {"PipeSequence", "PipeBatch", "PipeParallel", "PipeCondition", "PipeSignature"}
        operators = [name for name in names if name not in controllers]
        assert {"PipeLLM", "PipeExtract", "PipeCompose", "PipeFunc", "PipeDocGen"} <= set(operators), f"section 6 reads as {names}"
        return operators

    def test_the_signature_leaf_list_names_every_operator(self) -> None:
        reference = rendered_shared("claude", "writing-mthds.md")
        leaves = next(line for line in reference.splitlines() if line.startswith("- **Operator (leaf)**"))
        for name in self.operators():
            assert f"`{name}`" in leaves, f"the signature's leaf list lacks `{name}`"

    def test_the_stepwise_leaf_list_names_every_operator(self) -> None:
        stepwise = (REPO_ROOT / "skills" / "pipelex-design" / "references" / "stepwise.md").read_text(encoding="utf-8")
        leaves = next(line for line in stepwise.splitlines() if line.startswith("3. For a leaf, write the concrete operator"))
        for name in self.operators():
            assert f"`{name}`" in leaves, f"stepwise.md's leaf list lacks `{name}`"

    def test_explain_names_every_operator(self) -> None:
        explain = (REPO_ROOT / "templates" / "skills" / "pipelex-explain" / "SKILL.md.j2").read_text(encoding="utf-8")
        leaves = next(line for line in explain.splitlines() if line.startswith("Name every pipe with its type"))
        for name in self.operators():
            assert f"`{name}`" in leaves, f"pipelex-explain's list of leaves lacks `{name}`"

    def test_no_shipped_source_names_the_paid_plugin(self) -> None:
        """Whether this public plugin names the paid Docgen plugin or its `docgen-template` skill is an unruled
        product question, so no source the plugin ships from names either; the runtime's own refusal may."""
        sources = [*(REPO_ROOT / "templates" / "skills").rglob("*.j2"), *(REPO_ROOT / "skills").rglob("*.md")]
        assert sources
        for path in sources:
            text = path.read_text(encoding="utf-8")
            for term in PAID_PLUGIN_NAMES:
                assert term not in text, f"{path.relative_to(REPO_ROOT)} names {term!r}"
