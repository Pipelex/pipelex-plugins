"""Pin the second pass of authoring: `pipelex-meaning`, which writes a method's meaning over a method that validates.

A method states what its values are, what part they play and how its run reads through the MTHDS 9.2.0 meaning keys:
input roles, output parts, units, bounds, option labels and tones, examples, activities, intent hints and a manifest's
result line. Pass 1, `pipelex-design` or `pipelex-edit`, writes concepts and pipes and validates them; both then hand
off to this skill, which is never skipped, and a user may call it on any method that has no meaning yet. Its rules of
thumb per method shape live in `references/shapes.md`, whose worked examples are complete bundles: the suite runs each
through the vendored hook offline, whose lint embeds the MTHDS JSON Schema, so an example holding a key the standard
does not define fails here rather than teaching it. The rationale is `docs/decisions.md`, "Meaning is a second pass".
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

import pytest

from scripts.check import SKILL_CEILING_CHARS
from scripts.gen_skill_docs import load_target_config, render_templates

TARGETS = ("claude", "codex", "mistral")
REPO_ROOT = Path(__file__).parents[2]
SHAPES = REPO_ROOT / "skills" / "pipelex-meaning" / "references" / "shapes.md"
CHECK_MJS = REPO_ROOT / "templates" / "hooks" / "assets" / "check.mjs"
SECTION_ANCHOR = "writing-mthds.md#12-meaning-what-a-method-tells-people"
# The pipe vocabularies of MTHDS 11.2.0 (`mthds/docs/spec/intent-hints.md`, "The Pipe Vocabularies").
PIPE_STAGES = ("intake", "research", "analysis", "judgment", "drafting", "delivery", "review", "support")
PIPE_TASKS = (
    "extraction",
    "classification",
    "scoring",
    "comparison",
    "decision",
    "summarization",
    "writing",
    "translation",
    "transformation",
    "consolidation",
    "planning",
    "verification",
    "ranking",
    "calculation",
    "inspection",
)
PIPE_FOCUSES = ("key", "standard", "minor")
SHAPE_HEADINGS = ("## A review with a verdict", "## An extraction into a table", "## A generator", "## A classifier")


def render(target_name: str, skill: str) -> dict[str, str]:
    config = load_target_config(REPO_ROOT / "targets", target_name)
    rendered = render_templates(REPO_ROOT / "templates", REPO_ROOT, config.template_vars, include_skills=[skill], target_name=config.name)
    return {str(path): content for path, content in rendered.items()}


def skill_body(target_name: str, skill: str) -> str:
    return next(content for path, content in render(target_name, skill).items() if path.endswith(f"skills/{skill}/SKILL.md"))


def shape_examples() -> list[tuple[str, str]]:
    """Each fenced TOML example of the shapes reference, keyed by the shape it sits under."""
    text = SHAPES.read_text(encoding="utf-8")
    examples: list[tuple[str, str]] = []
    for heading in SHAPE_HEADINGS:
        section = text.split(f"\n{heading}\n", 1)[1].split("\n## ", 1)[0]
        examples += [(heading.removeprefix("## "), block) for block in re.findall(r"```toml\n(.*?)```", section, flags=re.DOTALL)]
    return examples


class TestPipelexMeaningSkill:
    @pytest.mark.parametrize("target_name", TARGETS)
    def test_the_skill_fits_what_a_compaction_keeps(self, target_name: str) -> None:
        size = len(skill_body(target_name, "pipelex-meaning"))
        assert size <= SKILL_CEILING_CHARS, f"{target_name}: pipelex-meaning renders {size} characters"

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_the_keys_and_the_shapes_are_read_before_acting(self, target_name: str) -> None:
        body = skill_body(target_name, "pipelex-meaning")
        step = body.split("### 2. Know the keys and the shape\n", 1)[1].split("\n### ", 1)[0]
        assert f"({'../shared/' + SECTION_ANCHOR}) before writing a key" in step
        assert "[shapes.md](references/shapes.md) before choosing anything" in step
        index = body.split("## References\n", 1)[1]
        assert "(references/shapes.md)" in index and SECTION_ANCHOR in index

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_the_rule_comes_before_any_layout(self, target_name: str) -> None:
        assert "**Meaning goes into the method before any taste goes into a layout.**" in skill_body(target_name, "pipelex-meaning")

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_the_language_reference_holds_the_section_it_points_at(self, target_name: str) -> None:
        shared = next(content for path, content in render(target_name, "pipelex-meaning").items() if path.endswith("skills/shared/writing-mthds.md"))
        assert "\n## 12. Meaning: what a method tells people\n" in shared
        section = shared.split("## 12. Meaning", 1)[1]
        keys = ("role", "part", "intent", "exclusive_minimum", "aggregate", "tone", "activity", "output_filename", "result_line")
        for key in (*keys, "action", "file_formats", "stage", "task", "focus", "stakes"):
            assert f"`{key}`" in section, f"{target_name}: section 12 does not teach `{key}`"

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_the_language_reference_holds_the_pipe_vocabularies_of_mthds_11_2_0(self, target_name: str) -> None:
        """The pipe hints' words are closed sets the standard pins; an agent writes only what the reference lists."""
        shared = next(content for path, content in render(target_name, "pipelex-meaning").items() if path.endswith("skills/shared/writing-mthds.md"))
        section = shared.split("## 12. Meaning", 1)[1]
        for word in (*PIPE_STAGES, *PIPE_TASKS, *PIPE_FOCUSES):
            assert f"\n| `{word}` |" in section, f"{target_name}: section 12 has no row for `{word}`"
        assert "`stakes` takes one word, `high`" in section


class TestTheShapes:
    def test_the_reference_opens_with_its_condition_and_is_static(self) -> None:
        text = SHAPES.read_text(encoding="utf-8")
        assert text.split("\n\n", 1)[1].startswith("Read this when ")
        assert "{{" not in text and "{%" not in text, "a static reference is copied verbatim, never rendered"

    def test_the_skill_corrects_the_readings_rather_than_predicting_them(self) -> None:
        """Validation returns the method's default readings, as the MTHDS standard defines them, so the reference no
        longer restates how a step or an input reads without hints, a prose copy that drifted from the one
        implementation. It says how to read the readings, compacted or missing ones included, and to write a hint only
        where a returned reading is wrong."""
        text = SHAPES.read_text(encoding="utf-8")
        readings = text.split("\n## The readings\n", 1)[1].split("\n## ", 1)[0]
        assert "**Correct a reading, never copy one.**" in readings
        assert "`readings-compacted`" in readings and "from `pipes`" in readings and "from `inputs`" in readings
        assert "**No readings.**" in readings and "by the method's intent alone" in readings
        assert "`readings-truncated`" in readings
        assert "Without hints, a reader takes a step's part" not in text, "the reference restates the derivation rules"
        rule = next(line for line in text.splitlines() if line.startswith("- **A pipe hint only where"))
        assert "a step's reading is wrong" in rule

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_the_skill_records_the_readings_and_writes_hints_and_roles_only_where_they_are_wrong(self, target_name: str) -> None:
        body = skill_body(target_name, "pipelex-meaning")
        assert "the exact `pending_signatures` and the `readings`" in body
        choose = body.split("### 3. Choose the meaning, site by site\n", 1)[1].split("\n### ", 1)[0]
        assert "a `role` as the guard allows" in choose and "a pipe's `hints` as step 5 says" in choose

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_every_input_role_is_compared_again_once_one_is_written(self, target_name: str) -> None:
        """An input's role derives from its position and from the roles stated on the others, so `role = "reference"`
        on a policy declared before a contract the same step reads turns the contract into a reference too, and the method validates with no
        subject. The comparison belongs to the validation that already follows the write, before any step hint."""
        validate = skill_body(target_name, "pipelex-meaning").split("### 5. Validate\n", 1)[1].split("\n### ", 1)[0]
        recheck = "**Recheck every input's `role`, since writing one can change another's**: state any now wrong and validate again."
        assert recheck in validate
        assert validate.index(recheck) < validate.index("Only then add the hints the readings call for")
        readings = SHAPES.read_text(encoding="utf-8").split("\n## The readings\n", 1)[1].split("\n## ", 1)[0]
        rule = next(line for line in readings.splitlines() if line.startswith("- **Roles come first, and are checked twice.**"))
        assert "compare every input's role again in the validation that follows" in rule
        assert "validate again before choosing any pipe's hint" in rule
        assert "So choose roles from the baseline's `inputs`" not in readings, "the reference has the agent stop at the baseline's roles"

    def test_every_shape_has_its_rules_and_an_example(self) -> None:
        shapes = {shape for shape, _ in shape_examples()}
        assert shapes == {heading.removeprefix("## ") for heading in SHAPE_HEADINGS}

    def test_the_examples_write_the_step_and_file_keys_where_they_correct_a_guess(self) -> None:
        """Every step an example titles carries its `action`, and the examples show each kind of pipe hint and a file's formats."""
        examples = "\n".join(example for _, example in shape_examples())
        activities = re.findall(r"^activity\s*=", examples, flags=re.MULTILINE)
        actions = re.findall(r"^action\s*=", examples, flags=re.MULTILINE)
        assert activities and len(actions) == len(activities), "an `action` stands beside every `activity`"
        for written in (
            'hints = { stakes = "high" }',
            'hints       = { focus = "key" }',
            'hints       = { task = "classification" }',
            "file_formats = [",
        ):
            assert written in examples, f"no example writes {written}"
        assert "stage =" not in examples, "`stage` is written rarely, and no shape needs one"

    def test_a_file_input_takes_formats_only_where_its_description_states_them(self) -> None:
        """`file_formats` refuses every other file, so an input whose description names no format stays open."""
        examples = "\n".join(example for _, example in shape_examples())
        for line in examples.splitlines():
            if "file_formats" in line:
                assert re.search(r"as (a )?PDFs?\b", line), f"a list on a slot whose description names no format: {line}"
        assert 'policy = { concept = "Document", description = "Your purchasing policy, with its numbered rules", hints' in examples

    def test_a_concept_lists_formats_only_when_every_use_takes_them(self) -> None:
        """A concept's `file_formats` holds at every site it types, an input slot included, so copying a `PipeDocGen`'s
        printed format onto an output concept that a `PipeStructure` also reads as CSV makes the method refuse CSV. The
        rule of thumb writes a concept's list only when every use of the concept takes it, and the generator's rule no
        longer gives its output concept the printed format unconditionally."""
        text = SHAPES.read_text(encoding="utf-8")
        rule = next(line for line in text.splitlines() if line.startswith("- **A file's formats only where they are stated.**"))
        assert "**A list on a concept holds at every site the concept types**" in rule
        assert "write one there only when every use of the concept takes those formats; otherwise leave the concept open" in rule
        assert "put it on that slot, whose list replaces its concept's" in rule
        assert "only when nothing else in the method uses that concept in another format" in rule
        assert 'keeps no list, since `["xlsx"]` there would refuse the CSV' in rule
        assert "A file the method writes takes it on its output concept, when the method declares one refining `Document`: the format" not in rule
        generator = text.split("\n## A generator\n", 1)[1].split("```toml", 1)[0]
        line = next(line for line in generator.splitlines() if "`output_filename`" in line)
        assert "only when every other use of that concept takes the same format" in line
        assert "a concept also used elsewhere stays open" in line

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_the_language_reference_says_a_concept_s_list_holds_wherever_it_is_used(self, target_name: str) -> None:
        shared = next(content for path, content in render(target_name, "pipelex-meaning").items() if path.endswith("skills/shared/writing-mthds.md"))
        line = next(line for line in shared.splitlines() if "**A concept's list holds wherever the concept is used**" in line)
        assert "So a concept lists only formats every use of it takes" in line

    @pytest.mark.parametrize(("shape", "example"), shape_examples(), ids=lambda value: value if len(value) < 40 else "toml")
    def test_each_example_passes_the_hook_offline(self, shape: str, example: str, node: str, tmp_path: Path) -> None:
        """The hook's lint embeds the MTHDS JSON Schema, so a key the standard does not define blocks the write."""
        method = tmp_path / "main.mthds"
        method.write_text(example, encoding="utf-8")
        environment = {key: value for key, value in os.environ.items() if not key.startswith(("PIPELEX_", "CLAUDE_PLUGIN_OPTION_"))}
        payload = json.dumps({"hook_event_name": "PostToolUse", "tool_name": "Write", "tool_input": {"file_path": str(method)}})
        result = subprocess.run(
            [node, str(CHECK_MJS), "--platform=claude"], input=payload, capture_output=True, text=True, env=environment, timeout=60, check=False
        )
        assert result.returncode == 0 and not result.stdout.strip(), f"{shape}: the hook refused the example: {result.stdout}{result.stderr}"


class TestTheHandOffs:
    @staticmethod
    def reaches_meaning(target_name: str, line: str) -> bool:
        """Claude invokes a sibling skill; Codex and Vibe have no cross-skill invocation, so they open its file."""
        if target_name == "claude":
            return "invoke `/pipelex-meaning`" in line
        return "open `../pipelex-meaning/SKILL.md` and follow it" in line and "invoke" not in line

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_design_starts_pass_2_after_the_runnable_gate(self, target_name: str) -> None:
        body = skill_body(target_name, "pipelex-design")
        delivery = body.split("### 6. The runnable gate and delivery\n", 1)[1].split("\n## ", 1)[0]
        line = next(line for line in delivery.splitlines() if "**Pass 2, never skipped**" in line)
        assert self.reaches_meaning(target_name, line)
        assert delivery.index("**Project the input schema**") < delivery.index("**Pass 2, never skipped**") < delivery.index("**Hand off**")

    @pytest.mark.parametrize("target_name", TARGETS)
    def test_edit_routes_meaning_and_ends_with_pass_2(self, target_name: str) -> None:
        body = skill_body(target_name, "pipelex-edit")
        config = load_target_config(REPO_ROOT / "targets", target_name)
        prefix = config.template_vars["skill_prefix"] if config.template_vars["platform"] == "mistral-vibe" else "/"
        assert f"- **Meaning alone** (route to `{prefix}pipelex-meaning`)" in body
        routing = next(line for line in body.splitlines() if line.startswith("- **Meaning alone**"))
        for key in ("`file_formats`", "`action`", "a step's own hints"):
            assert key in routing, f"{target_name}: a request about {key} goes to the meaning pass, under its guards"
        report = body.split("### Step 7: Report\n", 1)[1].split("\n## ", 1)[0]
        line = next(line for line in report.splitlines() if "**Then pass 2, never skipped**" in line)
        assert (
            self.reaches_meaning(target_name, line)
            and (
                "on the bundle, naming what the edit changed, so that on a method that already has meaning"
                " it writes only what the edit touched or made stale"
            )
            in line
        )
        pass_2 = report.index(line)
        assert pass_2 < report.index("**Generated types may now be stale.**") < report.index("**Save the linked method's draft.**"), (
            "the draft is saved before pass 2 writes"
        )
