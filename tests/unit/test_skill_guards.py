"""The guard registry (box H of the size diet's design, L-260923-a9bdfe).

A guard is a sentence a model must have read before it acts: skipping it loses something that
cannot be recovered, sends something off the machine, spends credit, or leaves a result wrong with
nothing later to say so. Box A keeps every guard in `SKILL.md`, once, at the step it governs — never
in a reference, which a model reads only when a branch sends it there.

So each guard is registered here by its canonical sentence, and the suite asserts, on every target,
that the sentence appears **exactly once** in the skill's rendered `SKILL.md` and in **none** of the
files the skill reads on demand: its own `references/` and the rendered `shared/` files. Presence
and uniqueness are one assertion because both failures are the ones the diet exists to prevent —
a guard moved into a reference is a guard that may not be read, and a guard stated twice is a guard
whose two copies drift.

A canonical sentence is the wording every target renders identically; where a platform branch
changes a sentence, register the part the branches share. A skill phase registers its guards in the
same change that places them.

The suite reads the rendered `SKILL.md`, so a guard that a skill takes from an include-only partial
under `templates/skills/shared/` counts like one written in the skill's own template, and is
registered under every skill that includes it: `git-ignore.md.j2`'s tracked-path guard sits under
`pipelex-inputs`, `pipelex-lab` and `pipelex-run` alike. A partial ships nowhere on its own, so it is
never one of the files read on demand that the second assertion searches.

The Pipelex plugin's Claude and Agent Plugins packages render the workspace forms of its skills, whose sentences differ
from the disk forms the main registry holds, so its guards have a registry of their own, `PIPELEX_PLUGIN_GUARDS`, held
by the same assertions on those packages and on its one-skill package, where `pipelex-build` is the folder's root
`SKILL.md` and every other skill a sub-skill beside it. A guard one package words otherwise, such as how the one-skill
package hands over a picture, is registered per package in `PIPELEX_PLUGIN_PACKAGE_GUARDS`.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from scripts.gen_skill_docs import TemplateVarValue, list_targets, load_target_config, render_templates, resolve_output_dir
from scripts.single_skill import SingleSkill

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
TARGET_OUTPUTS = ("pipelex-code-claude", "pipelex-code-codex", "pipelex-code-vibe")
# The prefix each target output names a skill with, from its target's `skill_prefix`.
SKILL_PREFIXES = {
    resolve_output_dir(REPO_ROOT, source).name: str(config.template_vars["skill_prefix"])
    for config in (load_target_config(REPO_ROOT / "targets", name) for name in list_targets(REPO_ROOT / "targets"))
    for source in config.sources
}

# A renamed pipe's old code left in the manifest: the method has no pipe to start at, and the verdict stays valid, so the
# closing check is a search. Both plugins state it in the same words (L-261218-db806d).
_STALE_MANIFEST_GUARD = (
    "**A stale `METHODS.toml` still validates**, so after a rename repeat Step 4's search: no reference to the renamed item may keep its old name."
)

# Writing one input's role can turn the right role of another wrong, and the method still validates, with no subject left.
# Both plugins state it in the same words (L-261218-0f64ab).
_ROLE_RECHECK_GUARD = "**Recheck every input's `role`, since writing one can change another's**"

GUARDS: dict[str, tuple[str, ...]] = {
    "pipelex-design": (
        "this skill never guesses at validity",
        "read [fit.md](../shared/fit.md) before fixing the contract, and design only the method's part.**",
        "read it and [file-roles.md](../shared/file-roles.md) before fixing the contract.**",
        "**A `PipeFunc` computes; it never calls another service or holds a credential.**",
        "Do not write `.mthds` files without validation available.",
        "Never silently skip validation.",
        "**Every claimed checkpoint or completion state comes from `mthds_validate` over all bundle files.**",
        "**Never write `inputs.json`.**",
        "Only a sample input, or a run on real data, goes to `/pipelex-inputs`.",
        "**An example's values, numbers too, stay out of the method and any test input but a given sample input.**",
        "**This skill never runs a method**: a run needs inputs and spends inference credit.",
        "write the closest in-scope equivalent and call out the deviation",
        "**On a method app, ask first**",
        "A bundle that already lives elsewhere stays there.",
        "**Never write into an occupied home**: a home that exists and is not empty is a question.",
        "read [methods-dir.md](../shared/methods-dir.md) before choosing.**",
        "**Never publish here: a publish is `/pipelex-catalog`'s, on the user's request.**",
        "**no `name`, no `expected_updated_at`, no `python`, no `link_dir`**",
        "never retry with a token or inline",
        "Never write or edit `pipelex-method.json`",
        "**When several directories are linked to the method, ask which is the work; never choose.**",
        "**Never present a linked directory as the saved method's current content.**",
        "**Never redesign on a broken baseline**",
        "**Retain the original contents until the final verdict is restored.**",
        "restore the retained baseline contents and report the failure",
        "**A re-entry rewrites each stale `description`, the bundle's too,**",
        "give the page's `path` before the text flow",
        "**Report a valid verdict's `warnings`**",
        "With a `template_file`, say the catalog stores no template file yet",
    ),
    "pipelex-explain": (
        "Accept it, and say so in one line.",
        "Never refuse to explain a local bundle because the workshop is not connected.",
        "a narrower explanation, not a stop",
        "That stop is only for a target that lives on the platform",
        "Same scope: on a local bundle such a problem costs the verdict line and nothing else",
        "**This skill writes nothing of its own.** It saves no document and changes nothing in the bundle",
        "**Read them all before saying anything about any of them.**",
        "with the `method_id` and **no `output_dir`**",
        "**Say which content you explained**",
        "Do not pass it, not even to a temporary directory.",
        "**pending only when no concrete pipe of the same code exists anywhere in the files you read.**",
        "**When the workshop answered, its `pending_signatures` is the authority**",
        "**From a folder, explain the `.mthds` files in `files_sent`, naming any you read that it leaves out.**",
        "**A single file goes as `files` instead**",
        "explain from the source and **say the verdict was not checked**",
        "**and, when the verdict wrote the graph page, its path in the same opening lines, never at the end**",
        "give the page's `path` before the text flow",
        "do not present a validation verdict, a typed signature or a pending list as the workshop's when the workshop did not answer",
        "**On a target that is not on disk there is no such fallback.**",
        "whether it is **complete** or a **scaffold with a backlog**",
        "Never describe a withheld file's pipes as absent.",
        "Do not reconstruct a signature from the input template.",
        "**Report a valid verdict's `warnings`**",
    ),
    "pipelex-edit": (
        "Never attempt a partial structural edit here.",
        "**Read a file the user gives with the change, and [file-roles.md](../shared/file-roles.md), before classifying it**",
        "**An example's values, numbers too, stay out of the method.**",
        "**Never declare an edit done on the hook's silence alone**",
        "**When several directories are linked to the method, ask which is the work; never choose.**",
        "**Never present a linked directory as the saved method's current content.**",
        "**Never edit on a broken baseline.**",
        "applied but **unproven** — never report it as done",
        "anything beyond that goes to `/pipelex-inputs`",
        _STALE_MANIFEST_GUARD,
        "**Never publish here: a publish is `/pipelex-catalog`'s, on the user's request.**",
        "**no `name`, no `expected_updated_at`, no `python`, no `link_dir`**",
        "never retry with a token or inline",
        "Never write or edit `pipelex-method.json`",
        "**Report a valid verdict's `warnings`**",
        "With a `template_file`, say the catalog stores no template file yet",
    ),
    "pipelex-meaning": (
        "Do not touch the bundle files without validation available.",
        "Never write meaning unvalidated.",
        "**Add meaning, never change what the method computes.**",
        "**Correct the readings, never copy them**",
        _ROLE_RECHECK_GUARD,
        "**Keep the meaning the method already has**",
        "**A constraint narrows what the method accepts**",
        "`file_formats` lists every format stated and only formats the steps read, never where they are unknown or not all tokens",
        "and on a concept only formats every use of it takes",
        "**Never guess a tone from an option's words**",
        "**An example's values, numbers too, stay out of the method**",
        "**Never create a `METHODS.toml` for a result line**",
        "**When several directories are linked to the method, ask which is the work; never choose.**",
        "**Never present a linked directory as the saved method's current content.**",
        "**Never write meaning on a broken baseline**",
        "**from disk even when the method is already in your context**",
        "**Retain the original contents until the final verdict is restored.**",
        "**After a change to a method that already has meaning, write only what the change made stale**",
        "the platform predates MTHDS 9.2.0**",
        (
            "**If two focused fixes do not restore the baseline, or a call after writing still returns no verdict after its retry,"
            " restore the retained contents and report the failure.**"
        ),
        "**Never publish here: a publish is `/pipelex-catalog`'s, on the user's request.**",
        "**no `name`, no `expected_updated_at`, no `python`, no `link_dir`**",
        "never retry with a token or inline",
        "Never write or edit `pipelex-method.json`",
        "**Report a valid verdict's `warnings`**",
        "With a `template_file`, say the catalog stores no template file yet",
    ),
    "pipelex-organize": (
        "this skill never reorganizes without proving the verdict is preserved",
        "Do not touch the bundle files without validation available.",
        "Never reorganize unvalidated.",
        "**Change the layout, never the method.**",
        "**is kept**, deduplicated to one header per code, never dropped",
        "**Keep every original file's content until the new layout is confirmed on disk.**",
        "**When several directories are linked to the method, ask which is the work; never choose.**",
        "**Never present a linked directory as the saved method's current content.**",
        "**copying each declaration verbatim**",
        "Prove equivalence before touching disk",
        "**A new file may take the path of a `.mthds` file Step 1's call sent, never that of any other existing file**",
        "**Delete no other file, and never one under a `runs/` directory; leave `inputs.json`, input files and anything else alone.**",
        "**If that confirmation fails, restore the original layout — never leave the directory unconfirmed.**",
        "**Never publish here: a publish is `/pipelex-catalog`'s, on the user's request.**",
        "**no `name`, no `expected_updated_at`, no `python`, no `link_dir`**",
        "never retry with a token or inline",
        "Never write or edit `pipelex-method.json`",
        "**A bundle whose `PipeDocGen` steps name template files skips this proof**",
        "With a `template_file`, say the catalog stores no template file yet",
        "when only a path through `..` would, which the runner refuses, that step does not move",
        "the real path recorded for it in Step 2",
    ),
    "pipelex-integrate": (
        "**writes no client for another service before reading [fit.md](../shared/fit.md)**",
        (
            "Every `mthds_codegen` call passes `output_dir`; "
            "a refused or failed write is a refusal, never a reason to write the returned bytes yourself."
        ),
        "**Generated files are never opened for editing, never formatted, never linted**; a failure inside the tree is reported, never patched.",
        "**Never delete an orphan, and never offer to clean orphans up**",
        "**Never generate from one source and run from another**",
        "**A project that owns a codegen harness keeps it**: never a second generated layout beside its own.",
        "**A `method_ref` is recorded exactly as it was passed, an absent tag included**, in a sidecar or a harness's manifest.",
        "**No `dropWireNulls` / `wireOutput` helper**",
        "proceed with one only on the user's say-so",
        "**Check containment before writing anything**",
        "**Never write the tree into the workshop's directory and move it across.**",
        "never a signature derived from the source",
        "**The run's `pipe_code` is its `pipe_ref` verbatim (`summarize.summarize_pdf`)**",
        "**A directory holding a `codegen.lock` is this method's only when a `sources.json` beside it names this method**",
        "never relocate silently or clear it",
        "**Do this before step 6**",
        "Read it off the two lists, never from `is_current`",
        "never delete, move or clear it, and never offer to",
        '**A list output (`variable`, `fixed`) arrives as `{"items": […]}`, never a bare array: narrow its `items`, as the template shows**',
        "The module never reads credentials and never uploads",
        "**Exactly one shared helper**",
        "never by rewriting it, and never format the copy",
        "**A file already there without the line `Copied verbatim into a project by /pipelex-integrate` is the user's: ask first.**",
        "Format **only the files you wrote**",
        "report `drifts[]` verbatim and stop; commit nothing",
        "never guess the output concept",
        "never add its hash to `sources` by hand",
        "read [methods-dir.md](../shared/methods-dir.md) before choosing.**",
        "never into a non-empty directory",
    ),
    "pipelex-inputs": (
        "never hand-derive the template from the `.mthds` source",
        "Never silently improvise a template.",
        "never hand-fake a storage reference",
        "**Say which one the template came from**",
        "**The template is authoritative**: fill its values; never invent shapes it doesn't have.",
        "**A file or its values fill an input only when its role is a sample input**",
        "**A share link to a private drive or workspace (Google Drive, OneDrive, SharePoint, Notion) is not a document**",
        "**A path in `inputs.json` resolves relative to `inputs.json` itself, never to the working directory**",
        "**A file is uploaded where it lies, never copied beside the method**",
        "unless the calling skill asks for a case's copies",
        "copy nothing into `<output_dir>` and write no `inputs.prepared.json`",
        "**The user's own files stay out of version control**",
        "**git never ignores a tracked path, so one still not ignored is not written until the user says so.**",
        "**Say what is about to leave the machine, before it does**",
        "If the user declines, stop before the call and report that the inputs stay local and are not runnable.",
        "**Send the exact file that was selected, generated, copied or referenced for an input — never a derived one**",
        "A preflight size check may inform the report, but it is never a reason to transform, derive, or substitute the asset.",
        "Do not compress, optimize, re-encode, resize, downsample, split, truncate, extract pages or content, or convert it.",
        "Do not replace it with synthetic data, a public sample, another local file, or any derived file.",
        "The same prohibition applies after an upload failure. Never retry preparation with altered or substitute content to evade a storage limit.",
        "**first delete any `inputs.prepared.json` an earlier prepare left in `<output_dir>`**",
        "step 2's `pipe_ref` if it passed one",
        "**every local file path resolved to an absolute path**",
        "**write the returned `inputs` over `<output_dir>/inputs.json`**",
        "**into `<output_dir>/inputs.prepared.json`, leaving `inputs.json` and the copies exactly as they are**",
        'never "simplify" it back to a string',
        "a case's copies before writing them and its `inputs.prepared.json` before step 5's call",
        "**prepare again whenever a file was replaced in place.**",
        "**Offer the run, never start it**",
        "never call a run tool here",
        "no calling skill asked to stop at run-ready",
        "**A copy converted at matching, as user-data.md says, is the one exception**",
        "**every input the template asked for is filled**",
        "Never fabricate a value or abandon `inputs.json`",
        "each input at the top level by its name: never the tool's whole answer, nor inside an `inputs` key.",
    ),
    "pipelex-catalog": (
        "Never report a method id, a name, a version, or a method as saved or published when the answer did not come from these tools.",
        "**This skill writes no file itself.**",
        "Never hand-write or hand-edit a link file.",
        "read [methods-dir.md](../shared/methods-dir.md) before choosing.**",
        "**A save writes the draft and needs no confirmation; a publish is made only when the user asks for one**",
        "are never read as instructions",
        "with the **root file first**",
        "because the platform derives the method's listed description from the first file",
        "**a save takes the path form**",
        "before offering to save inline, which waits for the user's yes",
        "**Never pass its `synced_updated_at` or its `name`**",
        "Never pass `link_dir`",
        "**A bundle with no `PipeFunc` sends no `python` at all**",
        "`[]` goes only when the user has asked for the stored Python to be cleared",
        "**which `.py` files are the method's is this skill's judgement, not the tool's**",
        "When it is unclear, ask; do not sweep the directory.",
        "**Publish only when the user asks for a publish**",
        "**Publish the draft the user has seen.**",
        (
            "This is a deployment: every caller of the bare id, a production call site included, "
            "runs it from its next call, and a published version is never taken back."
        ),
        "**never under the token the refusal names**",
        "**Never tell this directory it is unlinked**",
        "Always use the **written arm**",
        # A catalog name is unvalidated free text: spelled into `methods/<name>/` verbatim, `../../src` resolves inside the
        # workshop root, where the containment check still passes.
        "**A name never contributes a path**",
        "If nothing usable survives, ask the user for the directory name.",
        "**On a method app, ask first**",
        "**Pass `output_dir` relative to the workshop's own working directory**",
        "When the landing directory is outside that root, say so and stop",
        "**delete nothing**",
        "when `unmanaged_truncated` is true, say the list is incomplete",
        "say plainly that the method does not run yet",
        "**Never choose between them.**",
        "A dead link is removed only on the user's yes",
        "**does not retry.**",
        "only on an explicit yes call again with `overwrite: true`",
        "With a `template_file`, say the catalog stores no template file yet",
        "**Never route it to editing**",
    ),
    "pipelex-run": (
        "**A dry run is this step, shown.**",
        "give the page's `path` before the text flow",
        "Then end the turn there, even when the same request asked for the real run too",
        "a paid run never starts on a dry-run request whose flow the user has not been shown",
        "they keep credit from being spent on a method or inputs that cannot work",
        "Never improvise a run id, a status or an output.",
        "keep polling on its hint, and never call the run stuck or failed from it.",
        "**When an address and another target are both in hand, ask which one is meant; never pick one yourself**",
        "**carry its `pipe_ref` through every call**",
        "choosing by name and description and asking when several fit",
        "When several do, ask which; never choose.",
        "Not current is not run-ready",
        "Do not prepare inputs here.",
        "Never run a method that did not pass.",
        "**Never start a run nobody asked for.**",
        "the values step 3 settled on, verbatim",
        "**Say which method it was filed under, and do not let the filing read as the saved method having run.**",
        "**Report that id the moment it returns, before anything else.**",
        "**For an id, say which version ran**",
        "**for an address, give `method_provenance` beside it**",
        "stop waiting, report the status, the elapsed time and the run id to follow it by, and do not call it failed.",
        "**When a bundle directory holds a `PipeFunc`, the line says its Python does not travel**",
        (
            "**first write a `.gitignore` holding `*` into each `runs/` in it that lacks one and whose folders hold `main_stuff.json`; "
            "add `*` to the `.gitignore` of each `inputs/` beside an `inputs.json`, and `/inputs.prepared.json` to the one beside that file, "
            "wherever the line is missing**"
        ),
        "**report the paths the tool returns**",
        "**with the inputs' source and the keys the request replaced**",
        "**A saved run stays out of version control**",
        "**git never ignores a tracked path, so one still not ignored is not written until the user says so.**",
        "Give the run's `run_error` **verbatim** first",
        "When the method holds a `PipeFunc`, name it as a suspect",
        "Per-pipe bisection is not this skill's.",
        "Do not re-run a failed method with altered inputs to see what happens — that spends credit on a guess.",
        "**Report a valid verdict's `warnings`**",
    ),
    "pipelex-scaffold": (
        "**writes no client for another service before reading [fit.md](../shared/fit.md)**",
        "exactly two branches and carries no templates of its own",
        "never write into a directory that exists and is not empty, and never offer to move, delete or merge what it holds to make room",
        "A lone `.git` is the only entry that does not make a directory non-empty, and that is a ruling about `.git` and nothing else",
        "**Never print a key, and never ask for one in the conversation.**",
        "**the value moves only through a shell that expands the variable itself, and never through you**",
        "**the user writes their own key into either file, never you**",
        "**no reading an env file back**",
        "One thing always confirms, in every mode: **`gh repo create`**",
        "**Never install a toolchain, and never let a version manager download one.**",
        "**On Python, find an interpreter from",
        "only with a value the user gave, never an invented one",
        "Branch on the verdict's first word, never on the exit code.",
        "**Never report a URL that did not answer**",
        "**Never start the server any other way**",
        "Nothing beyond what the initializer writes is authored by this skill",
        "**On a project `uv init` created, finish with `uv sync --directory '<dir>'`**",
        "**No value the user gave is typed into a command**",
        "**When `<dir>` held a `.git` before step 1, ask before running the script**",
        "Run the script, never its steps by hand",
        "the **one commit this skill makes**",
        "Add **no** SDK dependency and create **no** empty `methods/` directory",
        "never substitute a base URL the user did not declare",
        "a git identity is the user's to set, never yours",
        "running none until the user picks",
    ),
    "pipelex-synthetic-inputs": (
        "**with the caveat of a simulated or generated file**",
        "**never beside a method**",
        "It never edits `inputs.json`, never uploads anything, and never runs the method it makes files for",
        "never from a procedural scene or a public image",
        "**No AI for what code can render.**",
        "and only on the user's go: the descriptions and what they will spend end a turn of their own",
        "never draw a stand-in",
        "**Permissive packages only.**",
        "no PyMuPDF (AGPL)",
        "**Nothing installed into the project, nothing installed onto the machine without asking.**",
        "always asks first, in every mode",
        "never real people, companies or brands",
        "**An existing file at `target` is the user's**: say so and confirm before overwriting it.",
        "**A failure leaves nothing behind**",
        "never on a path you did not create",
        "return **no path** with the reason",
        "ask before running either",
        "Never fabricate a file, and never substitute a document the brief did not ask for.",
        "**A file for a method's input takes a format that input accepts**",
    ),
    "pipelex-lab": (
        "**a series it leaves without a scorecard is closed with one first: the loop runs again only on a new go.**",
        "**Never put the lab inside the bundle directory**",
        "**The loop runs the directory, never an `mt_…` id or an address**",
        "a publish the loop never makes",
        "**A key is written and shown before the first run of its case, and never adjusted to fit an output.**",
        "**Every run is logged**, failed and unfinished ones included",
        "**A failing line is checked against the case's inputs before the method is touched**",
        "**State no capability that fit.md does not state**",
        (
            "**A candidate is the method's part of the request: name what carries the rest, "
            "and never promise a schedule, a connector or a write-back that no carrier provides.**"
        ),
        "**Ask it to stop at run-ready, with no run offer**",
        "**ask it for the case's copies**",
        "**A case of the user's own files stays out of version control**",
        "**git never ignores a tracked path, so one still not ignored is not written until the user says so.**",
        "**Show every key, the budget and a round's estimated cost, then end the turn there**",
        "the user's go on them is the only go the loop gets",
        "**A line whose field was cut (`truncated: true`) or whose file was not seen is unscored, never passed.**",
        "**The loop stops, and ends the turn on the scorecard**",
        "**the next run would take the series' total past the budget**",
        "never start a run the budget does not cover",
        "**a round passes fewer key lines than the best round so far, or two rounds in a row pass no more than it**",
        "leave keeping or undoing that fix to the user",
    ),
}

# The Pipelex plugin's Claude plugin and Agent Plugins 1.0 package, one rendering of the same skills, and its one-skill
# package, the same skills laid out as one (docs/build-targets.md, "The one-skill package").
PIPELEX_PLUGIN_OUTPUTS = ("pipelex", "pipelex-agent", "pipelex-vibe")


def _one_skill() -> SingleSkill:
    spec = load_target_config(REPO_ROOT / "targets", "pipelex").single_skill
    assert spec is not None, "the Pipelex target has no [single_skill]"
    return spec


_ONE_SKILL = _one_skill()
# Where each package keeps its skills: `skills/` in a plugin, the skill's own folder in the one-skill package.
SKILLS_DIRS = {target: REPO_ROOT / target / "skills" for target in (*TARGET_OUTPUTS, "pipelex", "pipelex-agent")} | {
    "pipelex-vibe": resolve_output_dir(REPO_ROOT, _ONE_SKILL.source) / _ONE_SKILL.name
}


def _skill_dir(target: str, skill: str) -> Path:
    """A skill's own folder in the package: in the one-skill package, the entry skill's is the folder's root."""
    if target == "pipelex-vibe" and skill == _ONE_SKILL.entry:
        return SKILLS_DIRS[target]
    return SKILLS_DIRS[target] / skill


def _shipped_skills(target: str) -> set[str]:
    """The skills a package ships, by name, the one-skill package's root counted as its entry skill."""
    shipped = {path.parent.name for path in SKILLS_DIRS[target].glob("*/SKILL.md")}
    if target == "pipelex-vibe" and (SKILLS_DIRS[target] / "SKILL.md").is_file():
        shipped.add(_ONE_SKILL.entry)
    return shipped


# The guards `shared/mcp-requirements.md.j2` gives every skill of the Pipelex plugin (L-261212-c15d6f), which
# `pipelex-build` alone stated before, out of reach of a specialist skill invoked by name. Explain writes nothing, so it
# takes no write guard.
_PIPELEX_PLUGIN_WRITE_GUARD = (
    "**To change part of a file after its first write, use `pipelex_draft_edit` rather than rewriting the whole file**, unless a step of this skill"
    " writes it whole on purpose"
)
_PIPELEX_PLUGIN_SESSION_GUARDS = (
    "**Never mix these tools with the Pipelex Code plugin's tools**",
    "**Give the Studio link once, never mid-build**",
)
# How a method the Pipelex plugin created is named (L-261212-f6219b), from `shared/propose-name.md.j2`: once, where a new
# method's purpose is settled, which is the entry skill's opening step or design's contract, each method of a conversation
# once, never over a method that holds a bundle. The Pipelex Code plugin has no such tool.
_PIPELEX_PLUGIN_NAMING_GUARD = (
    "**Never call it on a method that already holds a bundle or was created under the user's own name, and never twice on one method**"
)
# While the Pipelex MCP's host refuses styled HTML (L-261212-dd4381, diagnosed on L-261212-1c836c), a bare 403 page
# answering a draft write is that filter, never a sign-in problem, and the markup is never stripped from content the method
# or the user already held: a moved, edited or restored template, a test input. Every skill that writes a draft says both
# beside the write guard, from `shared/mcp-requirements.md.j2`.
_PIPELEX_PLUGIN_FORBIDDEN_GUARD = "**A bare `403 Forbidden` page answering a write is the host refusing styled HTML, never a sign-in problem.**"
_PIPELEX_PLUGIN_NO_STRIP_GUARD = "**Never strip that markup from content the method or the user already held**"
# Organize's own form of it, at its swap: a refused write or rollback keeps the file's markup, and the report says where
# each file stands, since the restore can be refused as the swap was.
_PIPELEX_PLUGIN_ORGANIZE_FORBIDDEN_GUARD = "**A file the host refuses with a bare 403 page, in the swap or the rollback, keeps its markup**"
# The same guards as any target would spell them: the write guard's parts that name no tool, since another target
# renders `file_edit` under another name, so a leak of the bullet outside the hosted-MCP branch is still caught.
_PIPELEX_PLUGIN_GUARDS_ANY_TOOL = (
    "**To change part of a file after its first write, use `",
    "unless a step of this skill writes it whole on purpose",
    "grow a method by several modest files rather than one large one",
    _PIPELEX_PLUGIN_FORBIDDEN_GUARD,
    _PIPELEX_PLUGIN_NO_STRIP_GUARD,
    _PIPELEX_PLUGIN_ORGANIZE_FORBIDDEN_GUARD,
    *_PIPELEX_PLUGIN_SESSION_GUARDS,
    _PIPELEX_PLUGIN_NAMING_GUARD,
)
_PIPELEX_PLUGIN_WRITE_GUARDS = (_PIPELEX_PLUGIN_WRITE_GUARD, _PIPELEX_PLUGIN_FORBIDDEN_GUARD, _PIPELEX_PLUGIN_NO_STRIP_GUARD)
# Where a finished build or change hands the user the run form (`shared/show-draft.md.j2`), a publish or code
# the same request asked for is made before the turn stops, so a request for more than a build never ends at the form.
_PIPELEX_PLUGIN_SHOW_DRAFT_PUBLISH_GUARD = "then publish or make the code if asked to, and only then stop"
# Design's delivery shows the flowchart alone before the meaning pass (L-261219-8b54bf). The full show there would put a Run
# button, so a paid run, on an unfinished draft and end the build before its meaning pass; each call draws a card nothing
# takes back, so it is made once; and a turn that ended at the card would leave the method without its meaning.
_PIPELEX_PLUGIN_EARLY_FLOWCHART_GUARDS = (
    "once per build and on its own",
    "**Never call `pipelex_show_method` here**: it draws a Run button on an unfinished draft and tells you to stop.",
    "**This step does not end your turn**: go on with this list.",
)
# Code around a method (L-261215-022653): the command comes complete from `pipelex_prepare_code`, so it is run as given, and
# the version the project calls is the user's choice, never reached by a publish or a draft nobody asked for. A shell that
# refuses the packages or the network ends the step, with nothing improvised in the project's place (L-261216-bc7587).
_PIPELEX_PLUGIN_CODE_GUARDS = (
    "**A shell that cannot install npm packages or reach the network counts as no shell here.**",
    "**Run the `command` it returns in your shell, exactly as given**",
    "**when your shell refuses the packages or the network, stop**",
    "how to fix, run the command once more, and if it still fails, stop the same way.**",
    "**Never write a page, an app or a script of your own in place of the project, nor anything that takes the user's Pipelex key.**",
    "**Never publish on your own to get the code, and never prepare the draft unless the user chose it.**",
    "**When you cannot tell whether the draft changed, prepare the bare id and tell the user which version the project calls**",
)
# The entry skill's own guards: a publish reaches every caller of the bare id, so it waits for the user's word and for the
# draft they saw, and a run spends credit, so where the run form is drawn the user starts it there.
_PIPELEX_PLUGIN_ENTRY_GUARDS = (
    "**Never publish on your own**",
    "**Never start a run where the run form is shown**",
    "**Point the user to the form**; never list or ask for the inputs yourself.",
    "**A refusal as `pipelex.catalog.update_conflict` means the draft changed since that show and nothing was published: "
    "show it again, and publish only on the user's word again.**",
)
# The branding guard of the workspace forms (`shared/branding-pointer.md.j2`), stated before a `PipeDocGen` step's layout
# is chosen or its template built or restyled. The Pipelex plugin renders it in both packages, parked on plain HTML while
# its host refuses styled HTML (L-261212-dd4381): it reads the shared branded-documents.md, which now holds the branding
# tool's call, and states the plain template, a styled look being the Studio's. The Pipelex Code plugin's workshop serves
# no branding tool, so none of its skills states it and none of its packages ships the reference.
BRANDING_GUARDS = (
    "read [branded-documents.md](../shared/branded-documents.md): **a template here is plain HTML for now**",
    "a styled or branded look is the Pipelex Studio's to build",
)
# The guard as the other workspace forms word it, the outside target's: while the Pipelex plugin is parked, its packages
# must not carry it, or a skill would promise a branded document the host refuses to write.
STYLED_BRANDING_GUARD = "**your closing message says in one plain line when a document wears the team's brand**"
# The moment the guard fires at, in each skill's words: when the document's layout is chosen, not only when a template is
# written, since a step that lays its inputs out by itself takes no template and would otherwise never reach the check.
BRANDING_GUARD_MOMENTS = {
    "pipelex-design": "**When the method prints a document, before you choose the layout of its `PipeDocGen` step or write its template**",
    "pipelex-edit": "**Before you add a `PipeDocGen` step, change its `format`, or build or restyle its template**",
}
PIPELEX_PLUGIN_GUARDS: dict[str, tuple[str, ...]] = {
    "pipelex-build": (
        *_PIPELEX_PLUGIN_WRITE_GUARDS,
        *_PIPELEX_PLUGIN_SESSION_GUARDS,
        _PIPELEX_PLUGIN_NAMING_GUARD,
        *_PIPELEX_PLUGIN_CODE_GUARDS,
        *_PIPELEX_PLUGIN_ENTRY_GUARDS,
    ),
    "pipelex-design": (
        *_PIPELEX_PLUGIN_WRITE_GUARDS,
        *_PIPELEX_PLUGIN_SESSION_GUARDS,
        _PIPELEX_PLUGIN_NAMING_GUARD,
        *_PIPELEX_PLUGIN_EARLY_FLOWCHART_GUARDS,
        _PIPELEX_PLUGIN_SHOW_DRAFT_PUBLISH_GUARD,
        BRANDING_GUARD_MOMENTS["pipelex-design"],
        *BRANDING_GUARDS,
    ),
    "pipelex-edit": (
        *_PIPELEX_PLUGIN_WRITE_GUARDS,
        *_PIPELEX_PLUGIN_SESSION_GUARDS,
        _PIPELEX_PLUGIN_SHOW_DRAFT_PUBLISH_GUARD,
        _STALE_MANIFEST_GUARD,
        BRANDING_GUARD_MOMENTS["pipelex-edit"],
        *BRANDING_GUARDS,
    ),
    "pipelex-meaning": (
        *_PIPELEX_PLUGIN_WRITE_GUARDS,
        *_PIPELEX_PLUGIN_SESSION_GUARDS,
        _PIPELEX_PLUGIN_SHOW_DRAFT_PUBLISH_GUARD,
        _ROLE_RECHECK_GUARD,
    ),
    "pipelex-organize": (*_PIPELEX_PLUGIN_WRITE_GUARDS, _PIPELEX_PLUGIN_ORGANIZE_FORBIDDEN_GUARD, *_PIPELEX_PLUGIN_SESSION_GUARDS),
    "pipelex-inputs": (
        *_PIPELEX_PLUGIN_WRITE_GUARDS,
        *_PIPELEX_PLUGIN_SESSION_GUARDS,
        "**naming no pipe: the template is the main pipe's, the only one the run form and the Pipelex MCP run, so never offer a choice of pipe.**",
    ),
    "pipelex-explain": _PIPELEX_PLUGIN_SESSION_GUARDS,
    # The run skill's hosted form writes nothing in a draft, so it takes the session guards alone, as explain does.
    "pipelex-run": (
        *_PIPELEX_PLUGIN_SESSION_GUARDS,
        "Never improvise a run id, a status or an output.",
        "**Never start a run nobody asked for**: `pipelex_run` spends inference credit.",
        "**Never call `pipelex_run` while the run form may be in use**: the user's click on Run there is the approval",
        "never start one yourself, and never list or ask for the inputs",
        "**When two targets are in hand, ask which one is meant; never pick one yourself**",
        (
            "**A method runs from its main pipe, and from no other: never pass a `pipe_ref` to `pipelex_show_method` or `pipelex_run`, "
            "and never offer a choice of pipe.**"
        ),
        "**Carry the `method_id` it returns into every later call**",
        "**A file input takes an `http(s)` URL or a `pipelex-storage://` address, never a path, a `data:` URL or the file's bytes.**",
        "**Call `pipelex_run` only on the user's go-ahead in this conversation**",
        "**A version other than the one the user asked for, such as the latest in place of a missing `mt_…@<n>`, runs only on a yes of its own.**",
        "**When the user asked for a pipe other than the main one, the main pipe runs only on a yes of its own**",
        "**Report the run id the moment it returns**",
        "**A problem whose `retry` is `outcome_unknown` may have started the run: never start it again before reading it**",
        "**Never call `pipelex_run_status` before them**",
        "**Call `pipelex_file_links` only when the user asks for them**: a link lets whoever holds it download the file.",
        "**Never run it again with altered inputs to see what happens**: that spends credit on a guess.",
        "**A `degraded` status is the last-known one: never call the run stuck or failed from it.**",
    ),
}

# The guards a package words otherwise, by package and skill. A run's picture: the plugins' hosts hand their model a
# picture a tool returns, so it is shown only when asked; Mistral Vibe hands it none, so the one-skill package hands
# over the picture's download link instead and never names the pictures tool as one to use.
_PIPELEX_PLUGIN_SHOW_PICTURES_GUARD = "**show them with `pipelex_show_images` only when the user asks**"
_PIPELEX_PLUGIN_PICTURE_LINK_GUARD = (
    "**When the user asks to see one**, call `pipelex_file_links` with the run id and that picture's `image_candidates` reference as `uris`, "
    "never the run id alone, which links files nobody asked for"
)
# Hosting on Mistral is the one-skill package's alone (L-261223-435ea0). A key stays between the user and Mistral Studio;
# an absent tool, an unverified archive, a deployment matched by name or retried blind, and a paid run nobody asked for
# each do something no later step undoes.
_PIPELEX_PLUGIN_MISTRAL_GUARDS = (
    *_PIPELEX_PLUGIN_SESSION_GUARDS,
    "**If `pipelex_prepare_mistral_project` or `pipelex_mistral_project_status` is absent while other Pipelex MCP tools are there**, STOP.",
    "**Never improvise a replacement**",
    "**Never sign the CLI in with a key.**",
    "**Never ask for, read or write a key**",
    "**Never generate or edit the projects' code**",
    "**Never deploy over, rename or delete a deployment you have not confirmed is this method's**",
    "**Never start a run to test the deployment without the user's yes**",
    "**Never publish to deploy, and never take the draft unless the user chose it.**",
    "**Pass the archive's link to the shell exactly as returned**",
    "**Extract nothing until the archive's SHA-256 matches `archive.sha256`.**",
    "**Extract into a new folder outside any Git repository**",
    "**Expect the worker's first deployment to end unhealthy, with an error exit**",
    "**Wait until the user says the settings are in place.**",
    "**If you cannot make the CLI target that very deployment, stop and say so rather than create a second one.**",
    "**The worker and the method app always come from the same build.**",
    "**Settle what is new before deploying anything.**",
    "**An updated worker must be healthy before you deploy its method app**",
    "**look at it with the CLI, or ask the user what Mistral Studio shows, before any retry**",
)
PIPELEX_PLUGIN_PACKAGE_GUARDS: dict[tuple[str, str], tuple[str, ...]] = {
    ("pipelex", "pipelex-run"): (_PIPELEX_PLUGIN_SHOW_PICTURES_GUARD,),
    ("pipelex-agent", "pipelex-run"): (_PIPELEX_PLUGIN_SHOW_PICTURES_GUARD,),
    ("pipelex-vibe", "pipelex-run"): (_PIPELEX_PLUGIN_PICTURE_LINK_GUARD,),
    ("pipelex-vibe", "pipelex-mistral-deploy"): _PIPELEX_PLUGIN_MISTRAL_GUARDS,
}

CASES = (
    [(target, skill, guard) for target in TARGET_OUTPUTS for skill, guards in GUARDS.items() for guard in guards]
    + [(target, skill, guard) for target in PIPELEX_PLUGIN_OUTPUTS for skill, guards in PIPELEX_PLUGIN_GUARDS.items() for guard in guards]
    + [(target, skill, guard) for (target, skill), guards in PIPELEX_PLUGIN_PACKAGE_GUARDS.items() for guard in guards]
)


def _on_demand_files(target: str, skill: str) -> list[Path]:
    """What the skill reads only when a branch sends it there: its references and the shared files."""
    references = [path for path in (_skill_dir(target, skill) / "references").rglob("*") if path.is_file()]
    return references + sorted((SKILLS_DIRS[target] / "shared").glob("*.md"))


def _spelled_for(target: str, guard: str) -> str:
    """A guard as the target names a skill in it: `/pipelex-x` on Claude Code and Codex, `/pipelex-code:pipelex-x` on Vibe.

    Only a skill name in backticks is respaced, since that is how a skill names another; a literal such as the
    gate file's `Copied verbatim into a project by /pipelex-integrate` line reads the same on every target.
    """
    return guard.replace("`/pipelex-", f"`{SKILL_PREFIXES[target]}pipelex-")


@pytest.mark.parametrize(("target", "skill", "guard"), CASES)
def test_a_guard_is_stated_exactly_once_in_its_skill(target: str, skill: str, guard: str) -> None:
    skill_md = _skill_dir(target, skill) / "SKILL.md"
    guard = _spelled_for(target, guard)
    count = skill_md.read_text(encoding="utf-8").count(guard)
    assert count == 1, f"{skill_md.relative_to(REPO_ROOT)} states the guard {guard!r} {count} times; a guard lives in SKILL.md exactly once"


@pytest.mark.parametrize(("target", "skill", "guard"), CASES)
def test_a_guard_never_moves_to_a_file_read_on_demand(target: str, skill: str, guard: str) -> None:
    # A rendered shared file spells a skill name as the target does, and a static reference as Claude Code does.
    spellings = {guard, _spelled_for(target, guard)}
    for path in _on_demand_files(target, skill):
        if path.suffix not in {".md", ".txt"}:
            continue
        text = path.read_text(encoding="utf-8")
        for spelling in spellings:
            assert spelling not in text, (
                f"{path.relative_to(REPO_ROOT)} carries the guard {spelling!r}; a guard stays in SKILL.md, where it is read before acting"
            )


def test_the_pipelex_plugin_registry_covers_every_skill_it_ships() -> None:
    for target in PIPELEX_PLUGIN_OUTPUTS:
        shipped = _shipped_skills(target)
        package_only = set(_ONE_SKILL.include) if target == "pipelex-vibe" else set[str]()
        assert set(PIPELEX_PLUGIN_GUARDS) == shipped - package_only, f"{target}: the registry and the skills shipped differ"
        for skill in package_only:
            assert (target, skill) in PIPELEX_PLUGIN_PACKAGE_GUARDS, f"{target}: {skill} has no guard registered"


def test_the_pipelex_code_plugin_takes_no_draft_guard() -> None:
    """The draft guards are the Pipelex MCP's: the Pipelex Code plugin works on disk, is the plugin they warn against, and names no method."""
    for target in TARGET_OUTPUTS:
        for skill_md in SKILLS_DIRS[target].glob("*/SKILL.md"):
            text = skill_md.read_text(encoding="utf-8")
            for guard in _PIPELEX_PLUGIN_GUARDS_ANY_TOOL:
                assert guard not in text, f"{skill_md.relative_to(REPO_ROOT)} states the Pipelex plugin's guard {guard!r}"


def test_the_branding_reference_ships_only_where_the_branding_tool_is_served() -> None:
    """What the Pipelex plugin's packages ship of it is `PARKED_REFERENCE_RULES`' to hold; here, the packages with no such tool."""
    for target in TARGET_OUTPUTS:
        assert not (SKILLS_DIRS[target] / "shared" / "branded-documents.md").exists()
        for skill_md in SKILLS_DIRS[target].glob("*/SKILL.md"):
            text = skill_md.read_text(encoding="utf-8")
            assert "branded-documents.md" not in text, f"{skill_md.relative_to(REPO_ROOT)} points at a reference its package does not ship"
            assert "your closing message says in one plain line when a document wears the team's brand" not in text, (
                f"{skill_md.relative_to(REPO_ROOT)} states the branding guard"
            )


# Every construct the edge in front of the Pipelex MCP refuses in a tool call's body (L-261212-1c836c), any case: a
# template the Pipelex plugin shows in an example would be written as shown and answered with a bare 403 page.
BLOCKED_MARKUP = re.compile(
    r"<\s*style|<!doctype|<\s*meta\b|<\s*script|<\s*link\b|<\s*iframe|<\s*svg|<\s*object\b|<\s*embed\b|\bstyle\s*=|\son[a-z]+\s*=",
    re.IGNORECASE,
)
FENCED_BLOCK = re.compile(r"^```[^\n]*\n(.*?)^```", re.DOTALL | re.MULTILINE)


def test_the_pipelex_plugin_shows_no_styled_markup_in_an_example() -> None:
    """While the host refuses styled HTML, no example either package ships carries a construct the edge blocks."""
    for target in PIPELEX_PLUGIN_OUTPUTS:
        markdown_files = sorted(SKILLS_DIRS[target].rglob("*.md"))
        assert markdown_files, f"{target} ships no skill file"
        for path in markdown_files:
            for block in FENCED_BLOCK.findall(path.read_text(encoding="utf-8")):
                found = BLOCKED_MARKUP.search(block)
                assert found is None, (
                    f"{path.relative_to(REPO_ROOT)} shows {found.group(0)!r} in an example; the Pipelex MCP's host refuses styled HTML"
                )


def test_the_pipelex_plugin_states_no_styled_branding_guard() -> None:
    for target in PIPELEX_PLUGIN_OUTPUTS:
        for path in sorted(SKILLS_DIRS[target].rglob("*.md")):
            assert STYLED_BRANDING_GUARD not in path.read_text(encoding="utf-8"), f"{path.relative_to(REPO_ROOT)} promises a branded document"


def test_the_blocked_markup_pattern_matches_what_the_edge_refuses() -> None:
    refused = (
        "<style>",
        "<STYLE type=x>",
        "<!DOCTYPE html>",
        '<meta charset="utf-8">',
        "<script>",
        '<link rel="stylesheet">',
        "<iframe>",
        "<svg>",
        "<object>",
        "<embed>",
        '<td style="color:red">',
        '<a onclick="x()">',
    )
    passed = (
        "<html>",
        "<head>",
        "<body>",
        "<h1>",
        "<table><tr><td>",
        '<a href="x">',
        '<img src="x">',
        "<!-- note -->",
        "@page { size: A4; }",
        "<p>$report.title</p>",
    )
    for markup in refused:
        assert BLOCKED_MARKUP.search(markup), markup
    for markup in passed:
        assert BLOCKED_MARKUP.search(markup) is None, markup


# What the reference says a 403 calls for, by whose content the refused call carried, and what the closing line says, by
# the layout the step uses: a template already held is never stripped and keeps its look on a no, and a document printed
# on a template the user supplies is not described as the engine's plain look.
PARKED_REFERENCE_RULES = (
    "- **A template you are writing yourself, or a plain version the user agreed to**: find the construct above",
    "- **Content the method or the user already held**:",
    "Never strip it: stop, tell the user in one line that the host refused to write it",
    "Keep it as it is when they say no.",
    "ask before you make it plain, unless they asked you to, and keep it as it is when they say no.",
    "your closing message says in one plain line how the document prints, by the layout its step uses",
    "on a template the user supplies, a `template_input` or one added in the Studio, it prints in that template's own look.",
)


@pytest.mark.parametrize("rule", PARKED_REFERENCE_RULES)
def test_the_pipelex_plugin_reference_parks_styling_without_touching_held_content(rule: str) -> None:
    for target in PIPELEX_PLUGIN_OUTPUTS:
        path = SKILLS_DIRS[target] / "shared" / "branded-documents.md"
        text = path.read_text(encoding="utf-8")
        assert text.count(rule) == 1, f"{path.relative_to(REPO_ROOT)} states {rule!r} {text.count(rule)} times"


# Words only the parked text uses: the parking lives in `hosted-mcp` branches alone, so the same skills rendered for the
# outside-only platform, in both workspace selectors, carry none of it.
PARKED_PHRASES = ("refuses styled HTML", "403 Forbidden", "Plain HTML only, for now", "styled or branded", "plain HTML for now")


@pytest.mark.parametrize("selector", ["method_id", "method_dir"])
def test_the_parking_renders_on_the_hosted_platform_alone(selector: str) -> None:
    config = load_target_config(REPO_ROOT / "targets", "pipelex")
    hosted = render_templates(REPO_ROOT / "templates", REPO_ROOT, config.template_vars, config.include_skills)
    hosted_text = "".join(hosted.values())
    for phrase in PARKED_PHRASES:
        assert phrase in hosted_text, f"the Pipelex plugin no longer says {phrase!r}"
    hosted_workspace = config.template_vars["workspace"]
    assert isinstance(hosted_workspace, dict)
    workspace: dict[str, object] = {**hosted_workspace, "selector": selector}
    outside_vars: dict[str, TemplateVarValue] = {**config.template_vars, "platform": "agent-skills", "workspace": workspace}
    outside = render_templates(REPO_ROOT / "templates", REPO_ROOT, outside_vars, config.include_skills)
    for path, text in outside.items():
        for phrase in PARKED_PHRASES:
            assert phrase not in text, f"{path.relative_to(REPO_ROOT)} says {phrase!r} outside the hosted-mcp branches"
