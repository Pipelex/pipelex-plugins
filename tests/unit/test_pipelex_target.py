"""The Pipelex target: the Pipelex plugin, `pipelex`, rendered as a Claude plugin and as an Agent Plugins 1.0 package,
for hosts that reach the Pipelex MCP, most with no shell (docs/build-targets.md, "The Pipelex plugin"). Its one-skill
package, the same skills rendered once more and laid out as one, has its own tests in test_pipelex_vibe_package.py."""

from __future__ import annotations

import functools
import json
import re
import shutil
import sys
import zipfile
from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType

import pytest

from scripts.check import (
    check_marketplace_plugins,
    check_pipelex_plugin_no_command,
    check_pipelex_plugin_packages,
    check_pipelex_plugin_skills,
    check_pipelex_plugin_test_marketplace,
    check_pipelex_plugin_tool_names,
)
from scripts.gen_skill_docs import (
    INCLUDE_ONLY_SKILLS,
    Platform,
    TemplateVarValue,
    build_target,
    load_target_config,
    render_templates,
    with_variant,
)
from scripts.package_zips import PIPELEX_TARGET, package, zip_package
from scripts.reference_split import ReferenceSplit, SplitError, SplitPart, parse_split, rewrite_reference_links, split_reference

REPO_ROOT = Path(__file__).resolve().parents[2]
# What packaging reads: the sources the build renders from and every package it checks the build against.
PACKAGED = ("targets", "templates", "skills", "pipelex", "pipelex-agent", "pipelex-vibe", ".claude-plugin", ".agent-plugin")
SKILL_MD_MAX_CHARS = 13_000
# The skills the Pipelex plugin leaves out: each runs commands of its own, works on the user's disk or holds the workshop's
# catalog. `pipelex-run` is not among them: it has a hosted form, which runs through the Pipelex MCP alone.
LEFT_OUT = ("pipelex-catalog", "pipelex-integrate", "pipelex-scaffold", "pipelex-lab", "pipelex-synthetic-inputs")


# A small reference to split: a repeated heading, and a heading-like line inside a fence.
SPLIT_TEXT = "# Ref\n\nIntro.\n\n## A\n\nSee [b](#b).\n\n## B\n\nBody.\n\n```\n## not a heading\n```\n\n## A\n\nAgain.\n"
SPLIT = ReferenceSplit(
    reference="skills/shared/ref.md",
    parts=(SplitPart(file="ref-a.md", topic="the first", starts="## A"), SplitPart(file="ref-b.md", topic="the rest", starts="## B")),
)


@functools.cache
def _rendered() -> Mapping[str, str]:
    """The Pipelex target's build, by path relative to the repository: rendered once for every test, so read-only."""
    config = load_target_config(REPO_ROOT / "targets", PIPELEX_TARGET)
    result = build_target(REPO_ROOT, config, dry_run=True)
    return MappingProxyType({path.relative_to(REPO_ROOT).as_posix(): content for path, content in result.files.items()})


def _package_copy(tmp_path: Path) -> Path:
    """A copy of what the Pipelex plugin's checks read: the targets, the packaging files and its packages."""
    for name in ("targets", "packaging", "pipelex", "pipelex-agent", "pipelex-vibe", ".claude-plugin"):
        shutil.copytree(REPO_ROOT / name, tmp_path / name)
    for target in (tmp_path / "targets").glob("*.toml"):
        if target.stem not in ("defaults", PIPELEX_TARGET):
            target.unlink()
    return tmp_path


def _packaging_copy(tmp_path: Path) -> Path:
    """A copy of what packaging reads: the sources the build renders from and the packages it checks the build against."""
    for name in PACKAGED:
        shutil.copytree(REPO_ROOT / name, tmp_path / name)
    return tmp_path


class TestPipelexTarget:
    def test_the_public_claude_marketplace_takes_both_plugins_claude_packages(self) -> None:
        listed = {platform for platform in Platform if platform.is_listed_in_claude_marketplace}
        assert listed == {Platform.CLAUDE, Platform.HOSTED_MCP}

    def test_both_packages_carry_the_same_skills_and_their_own_manifests(self) -> None:
        files = _rendered()
        claude = {rel.removeprefix("pipelex/"): text for rel, text in files.items() if rel.startswith("pipelex/")}
        agent = {rel.removeprefix("pipelex-agent/"): text for rel, text in files.items() if rel.startswith("pipelex-agent/")}
        assert {rel: text for rel, text in claude.items() if rel.startswith("skills/")} == {
            rel: text for rel, text in agent.items() if rel.startswith("skills/")
        }
        assert {rel for rel in claude if not rel.startswith("skills/")} == {".claude-plugin/plugin.json", ".mcp.json", "README.md"}
        assert {rel for rel in agent if not rel.startswith("skills/")} == {"plugin.json", "mcp.json", "README.md"}

    def test_every_skill_fits_the_ceiling(self) -> None:
        for rel, text in _rendered().items():
            if rel.endswith("/SKILL.md"):
                assert len(text) <= SKILL_MD_MAX_CHARS, f"{rel}: {len(text)} characters"

    @pytest.mark.parametrize("old_name", ["Pipelex connector", "Pipelex console", "console's", "this chat", "the chat", "chat's settings"])
    def test_what_the_plugin_tells_names_the_pipelex_mcp(self, old_name: str) -> None:
        """The plugin calls its server the Pipelex MCP and names no host: "connector" is left to the host's own button,
        and so is "this chat", a choice of Vibe's approval prompt that the Vibe README quotes in bold."""
        for rel, text in _rendered().items():
            if rel.endswith(".md") or rel.endswith(".json"):
                prose = text.replace("**Always allow for**, set to **this chat**", "") if rel == "pipelex-vibe/README.md" else text
                assert old_name not in prose, f"{rel} says {old_name!r}"

    def test_the_entry_skill_opens_with_the_model_recommendation(self) -> None:
        text = _rendered()["pipelex/skills/pipelex-build/SKILL.md"]
        body = text.split("---", 2)[2]
        opening = "\n".join(body.strip().splitlines()[:6])
        assert "Sonnet 5.5 or Opus 5.5" in opening
        assert "GPT-6.2 Sol" in opening

    @pytest.mark.parametrize("rel", ["pipelex/skills/pipelex-build/SKILL.md", "pipelex-vibe/pipelex/SKILL.md"])
    def test_a_publish_takes_the_token_of_the_draft_shown(self, rel: str) -> None:
        """The Pipelex MCP publishes only with the `draft_updated_at` a show of `mt_…@draft` returned, so the publish step
        shows the draft first when it moved since, and a build asked to publish shows before it publishes."""
        text = _rendered()[rel]
        step = text[text.index("### 4. Publish, when the user asks") : text.index("## Stops")]
        assert step.index("`pipelex_show_method` of `mt_…@draft`") < step.index("call `pipelex_publish_method`")
        assert "with the method's id and the `draft_updated_at` that show returned" in step

    @pytest.mark.parametrize("skill", ["pipelex-design", "pipelex-edit", "pipelex-meaning"])
    def test_a_finished_build_ends_by_showing_the_draft(self, skill: str) -> None:
        """A build the user did not ask to test still ends with the run form (L-261211-c6d438): design's hand-off, edit's
        report and a meaning pass neither of them invoked each call the show on the draft, once, and never start a run."""
        text = _rendered()[f"pipelex/skills/{skill}/SKILL.md"]
        show = "**Once the verdict is runnable, show the draft now, whether or not the user asked to try it**, and before any publish"
        assert text.count(show) == 1
        assert '`method_id: "mt_…@draft"`' in text
        assert "never start one yourself, and never list or ask for the inputs" in text
        assert "which `pipelex-build` shows for the draft" not in text
        assert "or code the same request asked for, which come next, as `pipelex-build`'s steps 4 and 5 say. Call `pipelex_show_method`" in text
        assert "publish first" not in text
        # A requested publish, and requested code, survive the hand-off's stop: the turn ends only once they are made.
        assert "send the user to the form, then publish or make the code if asked to, and only then stop: the user starts the run from it" in text
        assert "send the user to the form, and stop there" not in text

    def test_the_studio_link_comes_at_the_end_of_a_build(self) -> None:
        """The method's Studio link is given with the closing show, after the meaning pass, and nowhere earlier (L-261221-98da49)."""
        files = _rendered()
        for skill in ("pipelex-design", "pipelex-edit", "pipelex-meaning"):
            text = files[f"pipelex/skills/{skill}/SKILL.md"]
            link = "**Only now give the method's Studio link**, `editor_url`."
            assert text.count(link) == 1
            assert text.index("show the draft now") < text.index(link)
        build = files["pipelex/skills/pipelex-build/SKILL.md"]
        assert "**Only now give the method's Studio link**" in build[build.index("### 3. Try it") : build.index("### 4. Publish")]
        assert "Studio link" not in build[build.index("### 1. Open the method") : build.index("### 3. Try it")]
        # Organize has no closing show: on its own it gives the link in its report, and inside a design it gives none.
        organize = files["pipelex/skills/pipelex-organize/SKILL.md"]
        assert organize.index("**When invoked on its own") < organize.index("**Then give the method's Studio link**, `editor_url`.")
        for rel, text in files.items():
            assert "the user can follow the method there" not in text, rel

    @pytest.mark.parametrize(
        "rel",
        [
            "pipelex/skills/pipelex-design/SKILL.md",
            "pipelex-agent/skills/pipelex-design/SKILL.md",
            "pipelex-vibe/pipelex/pipelex-design/SKILL.md",
        ],
    )
    def test_design_shows_the_flowchart_before_the_meaning_pass(self, rel: str) -> None:
        """The user sees the flow as soon as the gate passes, while the agent goes on (L-261219-8b54bf): the flowchart alone
        opens the delivery, under its conditions, and the full show still ends it."""
        text = _rendered()[rel]
        delivery = text[text.index("### 6. The runnable gate and delivery") : text.index("## Re-entry")]
        gate = delivery.index("this verdict is the runnable gate")
        early = delivery.index("1. **Show the flow now**")
        organize = delivery.index("2. **Organize only when the layout needs it.**")
        template = delivery.index("3. **Project the input schema**")
        meaning = delivery.index("5. **Pass 2, never skipped**")
        final = delivery.index("6. **Hand off to the run form**")
        assert gate < early < organize < template < meaning < final
        step = delivery[early:organize]
        assert "for a new method or a structural change, never for a small edit or a scaffold with pending signatures" in step
        assert "call `pipelex_show_flowchart` with the method's id, once per build and on its own" in step
        assert "When its result says the user sees it, add one line" in step
        assert "If the tool is missing, the draft is a scaffold or no flowchart is drawn, give the flow as concise text instead." in step
        assert "**Never call `pipelex_show_method` here**" in step
        assert "**This step does not end your turn**" in step
        assert text.count("pipelex_show_flowchart") == 1
        assert 'Call `pipelex_show_method` with `method_id: "mt_…@draft"`' in delivery[final:]

    def test_no_other_skill_shows_the_flowchart_alone(self) -> None:
        """An edit would draw two nearly identical cards, and the meaning pass runs after the card: only design calls it."""
        carriers = {rel for rel, text in _rendered().items() if "pipelex_show_flowchart" in text}
        assert carriers == {
            "pipelex/README.md",
            "pipelex/skills/pipelex-design/SKILL.md",
            "pipelex-agent/README.md",
            "pipelex-agent/skills/pipelex-design/SKILL.md",
            "pipelex-vibe/README.md",
            "pipelex-vibe/pipelex/pipelex-design/SKILL.md",
        }

    def test_saved_inputs_show_the_draft_again(self) -> None:
        """The form drawn before `inputs.json` was saved is not prefilled, so inputs re-show the draft after the save."""
        text = _rendered()["pipelex/skills/pipelex-inputs/SKILL.md"]
        assert "which `pipelex-build` shows for the draft" not in text
        assert text.count("**Once `inputs.json` is saved, show the draft again**") == 1
        assert 'call `pipelex_show_method` with `method_id: "mt_…@draft"`, send the user to the form, and stop there' in text
        assert "Where none is drawn, offer that run instead, and stop there." in text
        assert "or where none is drawn on a yes to the run `pipelex-run` makes in the conversation" in text

    @pytest.mark.parametrize("skill", ["pipelex-design", "pipelex-edit", "pipelex-meaning", "pipelex-organize"])
    def test_a_method_with_no_id_links_the_entry_skill_by_path(self, skill: str) -> None:
        """A specialist invoked by name opens `pipelex-build` by its relative path to create a method (L-261212-c15d6f)."""
        text = _rendered()[f"pipelex/skills/{skill}/SKILL.md"]
        assert text.count("a method with no id yet starts in [`pipelex-build`](../pipelex-build/SKILL.md)") == 1

    def test_a_new_method_is_created_under_the_users_name_or_none(self) -> None:
        """A name the user gave goes in at creation; otherwise the method keeps the placeholder until the proposal (L-261212-f6219b)."""
        text = _rendered()["pipelex/skills/pipelex-build/SKILL.md"]
        assert "call `pipelex_create_method` with the name the user gave it, if they gave one, and otherwise with no name" in text
        assert "a short name for it" not in text

    @pytest.mark.parametrize("skill", ["pipelex-build", "pipelex-design"])
    def test_a_new_method_is_named_once_its_purpose_is_settled(self, skill: str) -> None:
        """The entry skill's opening step and design's contract, where a new method's purpose is settled, each name it once."""
        text = _rendered()[f"pipelex/skills/{skill}/SKILL.md"]
        assert text.count("call `pipelex_propose_method_name` with its `method_id`") == 1
        assert "as soon as what it does is settled" in text

    @pytest.mark.parametrize("readme", ["pipelex/README.md", "pipelex-agent/README.md"])
    def test_the_readme_allows_the_tools_every_new_method_calls(self, readme: str) -> None:
        """Creating, naming and drawing a method are called on every new one, so the README's allow list names all three: an
        approval asked for the flowchart would stop the build in the middle of its turn."""
        allow_list = next(line for line in _rendered()[readme].splitlines() if "allow them always" in line)
        assert "`pipelex_create_method`" in allow_list
        assert "`pipelex_propose_method_name`" in allow_list
        assert "`pipelex_show_flowchart`" in allow_list

    def test_no_other_skill_names_a_method(self) -> None:
        for rel, text in _rendered().items():
            # The one-skill package's root is its entry skill, pipelex-build.
            if rel.endswith("/SKILL.md") and not re.search(
                r"(/skills/pipelex-(build|design)|^pipelex-vibe/pipelex(/pipelex-design)?)/SKILL\.md$", rel
            ):
                assert "pipelex_propose_method_name" not in text, rel

    def test_the_entry_skill_shows_the_draft_unasked(self) -> None:
        text = _rendered()["pipelex/skills/pipelex-build/SKILL.md"]
        assert "Every finished build or change ends here." in text
        assert "whether or not the user asked to try it" in text

    @pytest.mark.parametrize("rel", ["pipelex/skills/pipelex-build/SKILL.md", "pipelex-vibe/pipelex/SKILL.md"])
    def test_the_entry_skill_makes_code_through_the_command_the_tool_returns(self, rel: str) -> None:
        """Code around a method is the platform's to prepare and the agent's shell to make (L-261215-022653): the skill runs
        the returned command, spells none, leaves the version to the user, and points elsewhere without a shell or the tool."""
        text = _rendered()[rel]
        step = text[text.index("### 5. Make code around it, when the user asks") : text.index("## Stops")]
        assert "call `pipelex_prepare_code` with the method's id" in step
        assert "follow the `guidance` beside it" in step
        assert "npm" not in step.replace("install npm packages", "") and "npx" not in step
        assert "ask which the user wants, unless they already said: publish first, as step 4 does, or the draft." in step
        elsewhere = step[step.index("**Without a shell, or when `pipelex_prepare_code` is not among your tools**") :]
        assert "the Pipelex Studio" in elsewhere and "the Pipelex Code plugin" in elsewhere and "and stop." in elsewhere
        assert "with no change to the method: find its id as above, then go straight to step 5." in text
        assert "When the request also changes the method, make the change first, through steps 2 and 3." in text
        try_it = text[text.index("### 3. Try it") : text.index("### 4. Publish, when the user asks")]
        assert "go on to step 5 after this show, and after the publish if it asked for one too." in try_it
        assert "or you know its draft changed since, ask which" in step
        assert "nothing here runs a command or makes a file" not in text

    @pytest.mark.parametrize(
        "rel", ["pipelex/skills/pipelex-build/SKILL.md", "pipelex-agent/skills/pipelex-build/SKILL.md", "pipelex-vibe/pipelex/SKILL.md"]
    )
    def test_the_entry_skill_improvises_nothing_where_the_shell_is_blocked(self, rel: str) -> None:
        """A shell that refuses npm or the network counts as none (L-261216-bc7587): the step says it before the call and beside
        the order to run the command, never only in a closing sentence a model runs past."""
        text = _rendered()[rel]
        step = text[text.index("### 5. Make code around it, when the user asks") : text.index("## Stops")]
        blocked = step.index("**A shell that cannot install npm packages or reach the network counts as no shell here.**")
        call = step.index("call `pipelex_prepare_code` with the method's id")
        run = step.index("**Run the `command` it returns in your shell, exactly as given**")
        stop = step.index("**when your shell refuses the packages or the network, stop**: do only what the last paragraph of this step says.")
        assert blocked < call < run < stop < step.index("follow the `guidance` beside it")
        last_paragraph = step.strip().split("\n\n")[-1]
        assert last_paragraph.startswith("**Without a shell, or when `pipelex_prepare_code` is not among your tools**")
        assert "**Never write a page, an app or a script of your own in place of the project" in last_paragraph
        assert "nor anything that takes the user's Pipelex key.**" in last_paragraph

    def test_the_reference_is_split_into_parts_under_the_limit(self) -> None:
        files = _rendered()
        parts = [rel for rel in files if re.fullmatch(r"pipelex/skills/shared/writing-mthds-[a-z-]+\.md", rel)]
        assert parts, "the reference was not split"
        for rel in parts:
            assert len(files[rel].encode()) < 100_000, rel
        index = files["pipelex/skills/shared/writing-mthds.md"]
        assert "## The parts" in index
        for rel in parts:
            assert f"]({rel.rsplit('/', 1)[1]})" in index

    def test_a_part_may_not_replace_another_rendered_file(self, tmp_path: Path) -> None:
        """A part named like another file beside the reference would silently replace it in both packages."""
        targets = tmp_path / "targets"
        shutil.copytree(REPO_ROOT / "targets", targets)
        target = targets / f"{PIPELEX_TARGET}.toml"
        target.write_text(
            target.read_text(encoding="utf-8").replace('file = "writing-mthds-basics.md"', 'file = "native-content-types.md"'), encoding="utf-8"
        )
        config = load_target_config(targets, PIPELEX_TARGET)
        with pytest.raises(SystemExit, match="would replace another file this target renders"):
            build_target(REPO_ROOT, config, dry_run=True)

    def test_a_skill_names_another_by_its_bare_name(self) -> None:
        """Each host of the Pipelex plugin qualifies a plugin's skills its own way, so no rendered skill hands the user a slash name."""
        files = _rendered()
        for rel, content in files.items():
            if rel.endswith(".md") and "/references/" not in rel:
                assert not re.search(r"(?<![.\w])/pipelex-[a-z]", content), rel

    def test_the_skills_name_no_skill_the_packages_leave_out(self) -> None:
        files = _rendered()
        for rel, content in files.items():
            if rel.startswith("pipelex/") and rel.endswith(".md"):
                for skill in LEFT_OUT:
                    assert f"`{skill}`" not in content and f"/{skill}`" not in content, (rel, skill)

    def test_an_attached_file_follows_the_console_s_route_where_no_form_shows(self) -> None:
        files = _rendered()
        inputs = files["pipelex/skills/pipelex-inputs/SKILL.md"]
        assert "nothing here uploads a file" not in inputs and "never reaches a run" not in inputs
        assert "as [`pipelex-run`](../pipelex-run/SKILL.md) says" in inputs
        reference = files["pipelex/skills/pipelex-run/references/files-in-chat.md"]
        for tool in ("pipelex_upload_link", "pipelex_list_files", "pipelex_upload_attachments"):
            assert f"`{tool}`" in reference, tool

    def test_the_run_where_no_form_is_drawn_is_the_run_skill_s(self) -> None:
        """`pipelex-build`'s try step and the hand-off where a build ends offer a run where no form is drawn, never start one
        unasked, and send it to `pipelex-run` by its path rather than restating it (L-261212-b49dab); neither names the run
        tools any more."""
        files = _rendered()
        entry = files["pipelex/skills/pipelex-build/SKILL.md"]
        assert "offer to run the draft in the conversation, and on a yes open [`pipelex-run`](../pipelex-run/SKILL.md)" in entry
        assert "| `../pipelex-run/SKILL.md` |" in entry
        for tool in ("pipelex_run`", "pipelex_run_status", "pipelex_run_results"):
            assert tool not in entry, tool
        for skill in ("pipelex-design", "pipelex-edit", "pipelex-meaning"):
            text = files[f"pipelex/skills/{skill}/SKILL.md"]
            assert "Where none is drawn, offer the run; [`pipelex-run`](../pipelex-run/SKILL.md) makes it on a yes." in text, skill
            assert "`pipelex-build`'s step 3" not in text, skill

    def test_the_run_skill_shows_first_and_asks_for_inputs_in_chat_where_no_form_is_drawn(self) -> None:
        """The hosted run shows the method, hands a drawn form to the user's click, and where none is drawn asks the show
        for the inputs with `inputs_in_chat`, then follows the run with the results tool, never a status call first."""
        text = _rendered()["pipelex/skills/pipelex-run/SKILL.md"]
        show, inputs, run, follow = (
            text.index("### 2. Show it"),
            text.index("### 3. The inputs, in chat"),
            text.index("### 5. Run it"),
            text.index("### 6. Follow it"),
        )
        assert show < inputs < run < follow
        assert "`inputs_in_chat: true`" in text[show:inputs]
        assert "`wait_seconds: 15`" in text[follow:]
        assert "step 7 on `completed`, step 8 on `failed`" in text[follow:]
        assert '"get the results of run X"** → step 6, which goes on by the run\'s `state`' in text
        assert "runner's role, which runs methods and builds none" not in text
        for tool in ("pipelex_list_templates", "pipelex_file_links", "pipelex_show_images", "pipelex_upload_link"):
            assert f"`{tool}`" in text, tool

    def test_the_hosted_run_runs_the_main_pipe_alone(self) -> None:
        """The Pipelex MCP runs a method from its main pipe and its show and run take no pipe selector (L-261218-f22de8),
        so the hosted run names `pipe_ref` in its one guard alone and answers no pipe problem with one, while the
        Pipelex Code plugin's run, whose `mthds_*` tools still take a pipe, keeps carrying it."""
        files = _rendered()
        for rel in ("pipelex/skills/pipelex-run/SKILL.md", "pipelex-vibe/pipelex/pipelex-run/SKILL.md"):
            text = files[rel]
            assert text.count("`pipe_ref`") == 1, rel
            assert "never pass a `pipe_ref` to `pipelex_show_method` or `pipelex_run`" in text, rel
            assert "the Pipelex MCP runs the method from its main pipe" in text, rel
            for code in ("request.pipe_not_found", "request.pipe_ambiguous"):
                assert code not in text, (rel, code)
        for output in ("pipelex-code-claude", "pipelex-code-codex", "pipelex-code-vibe"):
            text = (REPO_ROOT / output / "skills" / "pipelex-run" / "SKILL.md").read_text(encoding="utf-8")
            assert "**carry its `pipe_ref` through every call**" in text, output

    def test_the_hosted_inputs_template_the_main_pipe_alone(self) -> None:
        """The saved `inputs.json` prefills the run form, which runs the main pipe alone, so the hosted inputs template that
        pipe and name no other (L-261220-627fb6), while the Pipelex Code plugin's inputs keep their pipe selector."""
        files = _rendered()
        for rel in ("pipelex/skills/pipelex-inputs/SKILL.md", "pipelex-vibe/pipelex/pipelex-inputs/SKILL.md"):
            text = files[rel]
            assert "pipe_ref" not in text, rel
            assert "the template is the main pipe's" in text, rel
            for code in ("request.pipe_not_found", "request.pipe_ambiguous"):
                assert code not in text, (rel, code)
        for output in ("pipelex-code-claude", "pipelex-code-codex", "pipelex-code-vibe"):
            text = (REPO_ROOT / output / "skills" / "pipelex-inputs" / "SKILL.md").read_text(encoding="utf-8")
            assert "or the one `pipe_ref` (`domain.pipe_code`) names" in text, output

    def test_the_run_skill_s_chat_reference_ships_in_its_hosted_form_alone(self) -> None:
        """`files-in-chat.md` renders empty in the disk form, which links no such reference, and is then not shipped."""
        assert (REPO_ROOT / "pipelex" / "skills" / "pipelex-run" / "references" / "files-in-chat.md").is_file()
        for output in ("pipelex-code-claude", "pipelex-code-codex", "pipelex-code-vibe"):
            assert not (REPO_ROOT / output / "skills" / "pipelex-run" / "references" / "files-in-chat.md").exists(), output

    def test_a_published_contract_is_shown_never_refused(self) -> None:
        reference = _rendered()["pipelex/skills/pipelex-explain/references/not-on-disk.md"]
        assert "`pipelex_show_method` takes a published version as `method_id`" in reference
        assert "neither its source nor its contract" not in reference

    def test_the_claude_package_s_server_entry_is_one_vibe_code_loads(self) -> None:
        """Vibe Code installs the Claude package, and its model of a remote server takes `type`, `url` and `headers` alone.

        The Agent Plugins package carries ChatGPT's OAuth extension, which Vibe Code refuses, so the package the install
        page names for Vibe Code must never gain a key outside those, in the committed build or in a dev zip.
        """
        config = load_target_config(REPO_ROOT / "targets", PIPELEX_TARGET)
        dev = with_variant(config, "dev", source="dist/x/pipelex/", agent_source="dist/x/pipelex-agent/", single_skill_source="dist/x/pipelex-vibe/")
        dev_files = {path.relative_to(REPO_ROOT).as_posix(): text for path, text in build_target(REPO_ROOT, dev, dry_run=True).files.items()}
        for label, text in (
            ("committed", (REPO_ROOT / "pipelex" / ".mcp.json").read_text(encoding="utf-8")),
            ("dev", dev_files["dist/x/pipelex/.mcp.json"]),
        ):
            servers = json.loads(text)["mcpServers"]
            assert servers, label
            for name, entry in servers.items():
                assert set(entry) <= {"type", "url", "headers"}, (label, name, sorted(entry))
                assert entry.get("type", "http") in {"http", "streamable-http"}, (label, name)
                assert isinstance(entry.get("url"), str) and entry["url"].startswith("https://"), (label, name)

    def test_the_mcp_entries_name_the_pipelex_mcp_with_no_query(self) -> None:
        files = _rendered()
        claude = json.loads(files["pipelex/.mcp.json"])["mcpServers"]["pipelex"]
        assert claude == {"type": "http", "url": "https://mcp.pipelex.com/mcp"}
        agent = json.loads(files["pipelex-agent/mcp.json"])["mcpServers"]["pipelex"]
        assert agent["type"] == "streamable-http"
        assert agent["url"] == claude["url"]
        auth = agent["extensions"]["com.openai"]["auth"]
        assert auth["type"] == "oauth"
        assert auth["authorizationUrl"].startswith("https://") and auth["authorizationUrl"].endswith("/oauth2/authorize")

    def test_the_dev_variant_names_the_dev_console(self) -> None:
        config = load_target_config(REPO_ROOT / "targets", PIPELEX_TARGET)
        dev = with_variant(config, "dev", source="dist/x/pipelex/", agent_source="dist/x/pipelex-agent/", single_skill_source="dist/x/pipelex-vibe/")
        files = {path.relative_to(REPO_ROOT).as_posix(): text for path, text in build_target(REPO_ROOT, dev, dry_run=True).files.items()}
        assert json.loads(files["dist/x/pipelex/.mcp.json"])["mcpServers"]["pipelex"]["url"] == "https://mcp-dev.pipelex.com/mcp"
        assert "-dev.authkit.app/" in files["dist/x/pipelex-agent/mcp.json"]
        assert not any(path.startswith(("pipelex/", "pipelex-agent/", "pipelex-vibe/")) for path in files)

    def test_a_variant_of_a_target_with_a_one_skill_package_needs_its_directory(self) -> None:
        config = load_target_config(REPO_ROOT / "targets", PIPELEX_TARGET)
        with pytest.raises(SystemExit, match="needs a directory for the one-skill package too"):
            with_variant(config, "dev", source="dist/x/pipelex/", agent_source="dist/x/pipelex-agent/")

    @pytest.mark.parametrize(
        ("addition", "message"),
        [
            ('\n[variants."../x".vars]\nharness_name = "x"\n', "must be a lower-case hyphenated name"),
            ('\n[variants.qa]\nsource = "elsewhere/"\n', "[variants.qa] holds a `vars` table and nothing else"),
        ],
    )
    def test_a_malformed_variant_is_refused(self, tmp_path: Path, addition: str, message: str) -> None:
        targets = tmp_path / "targets"
        shutil.copytree(REPO_ROOT / "targets", targets)
        target = targets / f"{PIPELEX_TARGET}.toml"
        target.write_text(target.read_text(encoding="utf-8") + addition, encoding="utf-8")
        with pytest.raises(SystemExit, match=re.escape(message)):
            load_target_config(targets, PIPELEX_TARGET)

    def test_a_hosted_mcp_target_at_the_repository_root_is_refused(self, tmp_path: Path) -> None:
        """The root-output branch writes no manifest, so a hosted-MCP target there would write over the repository's own README."""
        targets = tmp_path / "targets"
        shutil.copytree(REPO_ROOT / "targets", targets)
        target = targets / f"{PIPELEX_TARGET}.toml"
        target.write_text(re.sub(r'(?m)^source = "pipelex/"\n', "", target.read_text(encoding="utf-8")), encoding="utf-8")
        with pytest.raises(SystemExit, match="never the repository root"):
            load_target_config(targets, PIPELEX_TARGET)

    def test_an_unknown_workspace_selector_is_refused(self) -> None:
        config = load_target_config(REPO_ROOT / "targets", PIPELEX_TARGET)
        template_vars: dict[str, TemplateVarValue] = {**config.template_vars, "workspace": {"selector": "method_path", "run_form": "the run form"}}
        with pytest.raises(SystemExit, match="workspace.selector = 'method_path'"):
            render_templates(REPO_ROOT / "templates", REPO_ROOT, template_vars, include_skills=config.include_skills, target_name=config.name)

    @pytest.mark.parametrize("target_name", ["claude", "codex", "mistral"])
    def test_the_entry_skill_reaches_no_other_target(self, target_name: str) -> None:
        assert "pipelex-build" in INCLUDE_ONLY_SKILLS
        config = load_target_config(REPO_ROOT / "targets", target_name)
        files = build_target(REPO_ROOT, config, dry_run=True).files
        assert not any("skills/pipelex-build/" in path.as_posix() for path in files)
        assert not any(re.search(r"writing-mthds-[a-z-]+\.md$", path.name) for path in files), "only the Pipelex target splits the reference"

    def test_a_duplicate_start_is_refused(self) -> None:
        with pytest.raises(SplitError, match="2 lines"):
            split_reference(SPLIT_TEXT, SPLIT)

    def test_the_index_links_each_part_and_a_repeated_heading_gets_its_part_s_anchor(self) -> None:
        text = SPLIT_TEXT.replace("## A\n\nSee", "## Start\n\nSee")
        split = SPLIT._replace(parts=(SPLIT.parts[0]._replace(starts="## Start"), SPLIT.parts[1]))
        files, anchors = split_reference(text, split)
        assert set(files) == {"ref.md", "ref-a.md", "ref-b.md"}
        assert files["ref-a.md"].startswith("# Ref: the first\n")
        assert "[B](ref-b.md#b)" in files["ref.md"]
        assert "## not a heading" in files["ref-b.md"]
        assert anchors["b"] == ("ref-b.md", "b")
        assert anchors["a"] == ("ref-b.md", "a")

    def test_links_into_the_reference_follow_their_heading(self) -> None:
        text = SPLIT_TEXT.replace("## A\n\nSee", "## Start\n\nSee")
        split = SPLIT._replace(parts=(SPLIT.parts[0]._replace(starts="## Start"), SPLIT.parts[1]))
        _, anchors = split_reference(text, split)
        skill = "Read [B](../shared/ref.md#b) and [the index](../shared/ref.md)."
        rewritten = rewrite_reference_links(skill, "skills/pipelex-x/SKILL.md", split, anchors)
        assert rewritten == "Read [B](../shared/ref-b.md#b) and [the index](../shared/ref.md)."

    def test_a_link_within_the_reference_follows_its_heading_into_another_part(self) -> None:
        """The link check reads no anchor-only link, so the split itself keeps them whole; fenced code is left alone."""
        text = SPLIT_TEXT.replace("## A\n\nSee", "## Start\n\nSee").replace("Body.", "Body, [start](#start).\n\n```\n[b](#b)\n```")
        split = SPLIT._replace(parts=(SPLIT.parts[0]._replace(starts="## Start"), SPLIT.parts[1]))
        files, anchors = split_reference(text, split)
        part_a = rewrite_reference_links(files["ref-a.md"], "skills/shared/ref-a.md", split, anchors)
        part_b = rewrite_reference_links(files["ref-b.md"], "skills/shared/ref-b.md", split, anchors)
        assert "See [b](ref-b.md#b)." in part_a
        assert "Body, [start](ref-a.md#start)." in part_b
        assert "```\n[b](#b)\n```" in part_b
        elsewhere = rewrite_reference_links("Its own [b](#b).", "skills/pipelex-x/SKILL.md", split, anchors)
        assert elsewhere == "Its own [b](#b)."

    def test_parts_out_of_order_are_refused(self) -> None:
        text = SPLIT_TEXT.replace("## A\n\nSee", "## Start\n\nSee")
        split = SPLIT._replace(parts=(SPLIT.parts[1], SPLIT.parts[0]._replace(starts="## Start")))
        with pytest.raises(SplitError, match="starts before the part listed above it"):
            split_reference(text, split)

    @pytest.mark.parametrize(
        ("raw", "message"),
        [
            ({"reference": "a.md", "parts": [], "extra": 1}, "has no key extra"),
            ({"reference": "a.txt", "parts": [{"file": "a-b.md", "topic": "t", "starts": "## B"}]}, "must name a rendered Markdown file"),
            ({"reference": "a.md", "parts": [{"file": "A B.md", "topic": "t", "starts": "## B"}]}, "lower-case hyphenated"),
            ({"reference": "a.md", "parts": [{"file": "a-b.md", "topic": "t"}]}, "takes exactly `file`, `topic` and `starts`"),
        ],
    )
    def test_a_malformed_split_is_refused(self, raw: dict[str, object], message: str) -> None:
        with pytest.raises(SplitError, match=re.escape(message)):
            parse_split(raw, "t.toml")

    def test_the_committed_packages_pass(self) -> None:
        assert check_pipelex_plugin_packages(REPO_ROOT) == []
        assert check_pipelex_plugin_no_command(REPO_ROOT) == []
        assert check_pipelex_plugin_tool_names(REPO_ROOT) == []
        assert check_pipelex_plugin_skills(REPO_ROOT) == []
        assert check_pipelex_plugin_test_marketplace(REPO_ROOT) == []

    def test_a_command_is_refused(self, tmp_path: Path) -> None:
        base = _package_copy(tmp_path)
        skill = base / "pipelex" / "skills" / "pipelex-build" / "SKILL.md"
        skill.write_text(skill.read_text(encoding="utf-8") + "\nRun `npx -y @pipelex/code-mcp@latest login`.\n\n```bash\nls\n```\n", encoding="utf-8")
        errors = check_pipelex_plugin_no_command(base)
        assert any("invokes a command" in error for error in errors)
        assert any("a `bash` block" in error for error in errors)

    def test_a_workshop_tool_name_is_refused(self, tmp_path: Path) -> None:
        base = _package_copy(tmp_path)
        skill = base / "pipelex-agent" / "skills" / "pipelex-edit" / "SKILL.md"
        skill.write_text(skill.read_text(encoding="utf-8") + "\nCall `mthds_validate`.\n", encoding="utf-8")
        assert any("names `mthds_validate`" in error for error in check_pipelex_plugin_tool_names(base))

    @pytest.mark.parametrize("name", ["pipelex_models", "pipelex_branding", "pipelex_draft_rename"])
    def test_a_tool_the_pipelex_mcp_does_not_serve_is_refused(self, tmp_path: Path, name: str) -> None:
        """A retired name, such as the bare nouns DB1 renamed, or an invented one, sends the model after a missing tool."""
        base = _package_copy(tmp_path)
        skill = base / "pipelex" / "skills" / "pipelex-design" / "SKILL.md"
        skill.write_text(skill.read_text(encoding="utf-8") + f"\nCall `{name}`.\n", encoding="utf-8")
        assert any(f"names `{name}`, which the Pipelex MCP does not serve" in error for error in check_pipelex_plugin_tool_names(base))

    def test_the_skills_name_the_renamed_tools(self) -> None:
        """DB1 of the pipelex-and-pipelex-code design: the bare noun `pipelex_models` became `pipelex_list_models`. The names
        the Pipelex MCP no longer serves are `check_pipelex_plugin_tool_names`'s to refuse, in `test_the_committed_packages_pass`."""
        files = _rendered()
        text = "\n".join(content for rel, content in files.items() if rel.endswith(".md"))
        assert "pipelex_list_models" in text

    @pytest.mark.parametrize(
        "url",
        [
            "https://mcp.pipelex.com/mcp?profile=build",
            "https://mcp.pipelex.com/mcp#build",
            "http://mcp.pipelex.com/mcp",
            "https://mcp.pipelex.com/mcp/build",
        ],
    )
    def test_the_address_carries_no_query(self, tmp_path: Path, url: str) -> None:
        """One address serves every role, so a query, a fragment or another path on it is refused, even when the target names it."""
        base = _package_copy(tmp_path)
        target = base / "targets" / f"{PIPELEX_TARGET}.toml"
        target.write_text(target.read_text(encoding="utf-8").replace('url = "https://mcp.pipelex.com/mcp"', f'url = "{url}"'), encoding="utf-8")
        for path in (base / "pipelex" / ".mcp.json", base / "pipelex-agent" / "mcp.json"):
            path.write_text(path.read_text(encoding="utf-8").replace('"https://mcp.pipelex.com/mcp"', json.dumps(url)), encoding="utf-8")
        errors = check_pipelex_plugin_packages(base)
        assert len([error for error in errors if "is not the Pipelex MCP's address" in error]) == 2, errors

    @pytest.mark.parametrize("skill", ["pipelex-integrate", "pipelex-scaffold", "pipelex-lab", "pipelex-synthetic-inputs"])
    def test_an_excluded_skill_is_refused_in_the_include_list(self, tmp_path: Path, skill: str) -> None:
        base = _package_copy(tmp_path)
        target = base / "targets" / f"{PIPELEX_TARGET}.toml"
        target.write_text(
            target.read_text(encoding="utf-8").replace('  "pipelex-inputs",\n', f'  "pipelex-inputs",\n  "{skill}",\n'), encoding="utf-8"
        )
        assert check_pipelex_plugin_skills(base) == [f"[{PIPELEX_TARGET}] [skills].include names {skill!r}, which the Pipelex plugin never carries"]

    def test_an_excluded_skill_is_refused_in_a_package_and_the_include_list_is_required(self, tmp_path: Path) -> None:
        base = _package_copy(tmp_path)
        (base / "pipelex-agent" / "skills" / "pipelex-integrate").mkdir()
        assert check_pipelex_plugin_skills(base) == [
            f"[{PIPELEX_TARGET}] pipelex-agent/skills/pipelex-integrate: a skill the Pipelex plugin never carries"
        ]
        target = base / "targets" / f"{PIPELEX_TARGET}.toml"
        target.write_text(re.sub(r"(?ms)^\[skills\]\n.*?^\]\n", "", target.read_text(encoding="utf-8")), encoding="utf-8")
        assert check_pipelex_plugin_skills(base) == [
            f"[{PIPELEX_TARGET}] has no [skills].include: the Pipelex plugin carries only the skills it names"
        ]

    def test_a_local_server_or_a_missing_oauth_is_refused(self, tmp_path: Path) -> None:
        base = _package_copy(tmp_path)
        (base / "pipelex" / ".mcp.json").write_text(
            json.dumps({"mcpServers": {"pipelex": {"command": "npx", "args": ["-y", "@pipelex/code-mcp@latest"]}}}), encoding="utf-8"
        )
        agent_mcp = base / "pipelex-agent" / "mcp.json"
        document = json.loads(agent_mcp.read_text(encoding="utf-8"))
        del document["mcpServers"]["pipelex"]["extensions"]
        agent_mcp.write_text(json.dumps(document), encoding="utf-8")
        (base / "pipelex" / "hooks").mkdir()
        errors = "\n".join(check_pipelex_plugin_packages(base))
        assert ".mcp.json" in errors
        assert 'extensions["com.openai"].auth' in errors
        assert "pipelex/hooks" in errors

    def test_the_oauth_must_sit_on_the_target_s_authorization_server(self, tmp_path: Path) -> None:
        base = _package_copy(tmp_path)
        agent_mcp = base / "pipelex-agent" / "mcp.json"
        document = json.loads(agent_mcp.read_text(encoding="utf-8"))
        auth = document["mcpServers"]["pipelex"]["extensions"]["com.openai"]["auth"]
        auth["tokenUrl"] = "https://elsewhere.example/oauth2/token"
        del auth["registrationUrl"]
        agent_mcp.write_text(json.dumps(document), encoding="utf-8")
        errors = "\n".join(check_pipelex_plugin_packages(base))
        assert "https authorizationUrl, tokenUrl, registrationUrl" in errors
        del auth["client"]
        agent_mcp.write_text(json.dumps(document), encoding="utf-8")
        errors = "\n".join(check_pipelex_plugin_packages(base))
        assert "tokenUrl 'https://elsewhere.example/oauth2/token' is not on the target's authorization server" in errors

    def test_the_packages_skills_must_match(self, tmp_path: Path) -> None:
        base = _package_copy(tmp_path)
        (base / "pipelex-agent" / "skills" / "pipelex-inputs" / "SKILL.md").write_text("---\nname: x\n---\n", encoding="utf-8")
        assert any("skills differ: skills/pipelex-inputs/SKILL.md" in error for error in check_pipelex_plugin_packages(base))

    def test_the_public_marketplace_lists_the_pipelex_plugin_by_its_claude_package(self) -> None:
        assert check_marketplace_plugins(REPO_ROOT) == []
        document = json.loads((REPO_ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        assert {"name": "pipelex", "source": "./pipelex"}.items() <= next(
            entry for entry in document["plugins"] if entry["name"] == "pipelex"
        ).items()

    def test_the_public_marketplace_must_list_the_pipelex_plugin(self, tmp_path: Path) -> None:
        base = _package_copy(tmp_path)
        marketplace = base / ".claude-plugin" / "marketplace.json"
        document = json.loads(marketplace.read_text(encoding="utf-8"))
        document["plugins"] = [entry for entry in document["plugins"] if entry["name"] != "pipelex"]
        marketplace.write_text(json.dumps(document), encoding="utf-8")
        assert "Claude target plugin 'pipelex' missing from .claude-plugin/marketplace.json plugins array" in check_marketplace_plugins(base)

    def test_the_public_marketplace_lists_the_pipelex_plugin_s_claude_package_not_its_agent_package(self, tmp_path: Path) -> None:
        base = _package_copy(tmp_path)
        marketplace = base / ".claude-plugin" / "marketplace.json"
        document = json.loads(marketplace.read_text(encoding="utf-8"))
        for entry in document["plugins"]:
            if entry["name"] == "pipelex":
                entry["source"] = "./pipelex-agent"
        marketplace.write_text(json.dumps(document), encoding="utf-8")
        assert ".claude-plugin/marketplace.json plugin 'pipelex' has source './pipelex-agent', expected './pipelex'" in check_marketplace_plugins(
            base
        )

    def test_the_test_marketplace_must_list_the_pipelex_plugin(self, tmp_path: Path) -> None:
        base = _package_copy(tmp_path)
        marketplace = base / "packaging" / "claude-test-marketplace.json"
        document = json.loads(marketplace.read_text(encoding="utf-8"))
        document["plugins"] = []
        marketplace.write_text(json.dumps(document), encoding="utf-8")
        assert check_pipelex_plugin_test_marketplace(base) == ["packaging/claude-test-marketplace.json does not list the Pipelex plugin 'pipelex'"]

    def test_a_zip_is_deterministic_and_rooted_at_its_package(self, tmp_path: Path) -> None:
        config = load_target_config(REPO_ROOT / "targets", PIPELEX_TARGET)
        files = build_target(REPO_ROOT, config, dry_run=True).files
        first, second = tmp_path / "a.zip", tmp_path / "b.zip"
        zip_package(files, REPO_ROOT / "pipelex", first)
        zip_package(files, REPO_ROOT / "pipelex", second)
        assert first.read_bytes() == second.read_bytes()
        with zipfile.ZipFile(first) as archive:
            names = archive.namelist()
            # Two zips written in one run share a clock, so the date and the mode every entry carries are pinned as well.
            assert {info.date_time for info in archive.infolist()} == {(1980, 1, 1, 0, 0, 0)}
            assert {info.external_attr >> 16 for info in archive.infolist()} == {0o644}
        assert ".claude-plugin/plugin.json" in names
        assert names == sorted(names)
        assert not any(name.startswith("bin/") for name in names)

    def test_a_zip_built_on_windows_is_the_same_bytes(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """A zip entry records the system that wrote it, which Python reads off `sys.platform`."""
        config = load_target_config(REPO_ROOT / "targets", PIPELEX_TARGET)
        files = build_target(REPO_ROOT, config, dry_run=True).files
        here, windows = tmp_path / "here.zip", tmp_path / "windows.zip"
        zip_package(files, REPO_ROOT / "pipelex", here)
        monkeypatch.setattr(sys, "platform", "win32")
        zip_package(files, REPO_ROOT / "pipelex", windows)
        monkeypatch.undo()
        assert here.read_bytes() == windows.read_bytes()

    def test_packaging_zips_what_the_build_renders_and_nothing_else(self, tmp_path: Path) -> None:
        """A stray file in a package directory, such as a Finder `.DS_Store` or an orphan not pruned yet, never ships."""
        _packaging_copy(tmp_path)
        (tmp_path / "pipelex" / ".DS_Store").write_bytes(b"\x00\x01")
        (tmp_path / "pipelex-agent" / "skills" / "retired.md").write_text("an orphan\n", encoding="utf-8")
        zips = package(tmp_path)
        rendered = build_target(tmp_path, load_target_config(tmp_path / "targets", PIPELEX_TARGET), dry_run=True).files
        with zipfile.ZipFile(zips.agent) as archive:
            assert {"plugin.json", "mcp.json"} <= set(archive.namelist())
            assert set(archive.namelist()) == {
                path.relative_to(tmp_path / "pipelex-agent").as_posix() for path in rendered if path.is_relative_to(tmp_path / "pipelex-agent")
            }
        with zipfile.ZipFile(zips.claude) as archive:
            assert {".claude-plugin/plugin.json", ".mcp.json"} <= set(archive.namelist())
            assert ".DS_Store" not in archive.namelist()

    def test_the_dev_variant_is_zipped_from_memory(self, tmp_path: Path) -> None:
        """A variant's rendering never touches the repository: nothing is written under dist/ but the zips."""
        _packaging_copy(tmp_path)
        zips = package(tmp_path, variant="dev")
        assert sorted(path.name for path in (tmp_path / "dist").iterdir()) == sorted([zips.claude.name, zips.agent.name, zips.vibe.name])
        with zipfile.ZipFile(zips.claude) as archive:
            assert "mcp-dev.pipelex.com" in archive.read(".mcp.json").decode()
        with pytest.raises(SystemExit, match="no variant 'qa'"):
            package(tmp_path, variant="qa")

    def test_a_stale_package_is_refused(self, tmp_path: Path) -> None:
        _packaging_copy(tmp_path)
        (tmp_path / "pipelex" / "README.md").write_text("edited by hand\n", encoding="utf-8")
        with pytest.raises(SystemExit, match=r"run `make build` first"):
            package(tmp_path)
