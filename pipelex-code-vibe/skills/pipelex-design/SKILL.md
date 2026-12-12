---
name: pipelex-design
description: Design a MTHDS method bundle (.mthds files) top-down, contract-first. Use when the user says "design a method", "build a .mthds", "create a pipeline", "write a method that does X", "turn this workflow into MTHDS", or asks for a structural or contract change to an existing bundle — "add a step", "rewire this pipeline", "change what this pipe takes or produces", "refactor the flow". A re-entry takes a bundle directory or a catalog id (mt_…).
---

# Design a MTHDS bundle top-down at the right depth

Design a `.mthds` method **contract-first**, directly or stepwise (step 3). A structural change to an existing method is a [re-entry](#re-entry); a contract-preserving tweak is `/pipelex-code:pipelex-edit`'s.

## Requirements

- **`mthds_validate`** and **`mthds_inputs_template`** are required: this skill never guesses at validity.
- **If the tools are absent from this session**, the Pipelex workshop isn't connected: STOP, and tell the user in one line what [the connection reference](../shared/credentials.md#the-tool-is-absent) says for Mistral Vibe. Do not write `.mthds` files without validation available.
- **If a call returns a problem in the `account` domain, or `client.unreachable`** (missing or rejected `PIPELEX_API_KEY`, unreachable API), STOP the same way and relay its `next_step` verbatim; when it is about the key, read [where the key comes from](../shared/credentials.md#where-the-key-comes-from) before saying anything more. Never silently skip validation.

## Guards

- **Every claimed checkpoint or completion state comes from `mthds_validate` over all bundle files.**
- **Never write `inputs.json`.** Only a sample input, or a run on real data, goes to `/pipelex-code:pipelex-inputs`.
- **An example's values, numbers too, stay out of the method and any test input but a given sample input.**
- **This skill never runs a method**: a run needs inputs and spends inference credit.

## Process

### 1. Capture the contract

**Requirements may come as a file: read it and [file-roles.md](../shared/file-roles.md) before fixing the contract.**

**When the request also says where its input comes from, where the result goes, when it runs or what it acts on, read [fit.md](../shared/fit.md) before fixing the contract, and design only the method's part.**

Read [writing-mthds.md](../shared/writing-mthds.md) **before writing**. For what it does not cover, write the closest in-scope equivalent and call out the deviation.

Fix the **input concept(s)**, the **output concept** and the **description**, and specify every boundary concept fully now. Shape each concept from all its known consumers: it must be structured if any consumer field-reads it (`$x.field`, a construct's `from`), else it can stay simple. Declare each concept exactly once, complete, owned by the root boundary or the controller introducing it.

**Announce the captured contract in one line** (inputs → output, one-sentence semantics), with the bundle home resolved below in the same line, before writing, without waiting. **If the design will emit a `PipeFunc`, say so in that same line**, warning rather than refusing: **`PipeFunc` is experimental on the hosted plane.** Its Python runs in a sandbox with no network access, and the feature is still in development, so a method that validates can still fail when it runs. **A `PipeFunc` computes; it never calls another service or holds a credential.** Discuss only genuine ambiguity, or when asked to collaborate.

### 2. Resolve the bundle home before writing

**A path the user named** wins; otherwise, in order: `<package>/methods/<name>/` in a packaged Python project or one owning a codegen harness; `<project root>/methods/<name>/` in any other project, the project being the nearest directory holding a `package.json`, a `pyproject.toml`, a `setup.py` or a `requirements.txt` at or above the working directory; otherwise `./methods/<name>/`. **When a `methods/` exists in or above the working directory, or in a Python package, read [methods-dir.md](../shared/methods-dir.md) before choosing.** `<name>` is the `domain`, `summarize-pdf` in TypeScript, `summarize_pdf` in Python and with no project, a dot becoming that separator. **Never write into an occupied home**: a home that exists and is not empty is a question. **On a method app, ask first**: `npm run add-method` also writes the action trio, narrower and registry entry. A bundle that already lives elsewhere stays there.

### 3. Infer the construction mode

**Never ask the user to choose the workflow.**

- **Direct** when the complete graph can be authored without placeholders or speculative contracts: the graph is one concrete operator; or one top-level controller whose children are concrete leaf operators; no child is a controller unless the whole nested graph and every contract is fixed and a direct layout is still clearly safer; every branch, iteration, mapping and intermediate owner is decided; every concept shape can be fixed from its consumers; every pipe can be concrete in the first coherent artifact. One controller is a strong fast-path signal, not a rule. Pipe count is secondary: cross-branch concept dependencies, uncertain ownership, or unresolved child contracts make even a lone controller stepwise.
- **Stepwise** otherwise, and even where direct holds, for a large graph that benefits from independently valid review checkpoints or on an explicit request for a scaffold, partial design, staged work, or a resumable intermediate result: read [stepwise.md](references/stepwise.md) before writing any file.

When borderline, take the simplest path written **completely**.

### 4. Direct construction

Design the whole graph in memory, then write `main.mthds` in the bundle home, top-down — metadata, concepts, the concrete main pipe, its leaves — with concept codes checked library-wide and explicit `inputs` and `output` on every pipe. More than one file only at a natural module boundary, never one per pipe. Include **no temporary `PipeSignature` declarations**. **If the design would need a placeholder or a guessed contract, or writing or validation exposes an unresolved structural boundary**, stop extending the draft and read [stepwise.md](references/stepwise.md) before changing any file.

### 5. Validate

Call `mthds_validate`. Pass the bundle directory as `method_dir`: the workshop sends its `.mthds` files and the templates their steps name, listed in `files_sent`. It refuses one outside **its own** working directory; relaunching the harness from a directory holding the bundle cures that. Inline `files` (the bundle's `.mthds` files outside `runs/`, root file first, as `{content, uri}`) are the fallback for a bundle with no template file; **for a templated one, stop and ask for that relaunch**. A workshop whose tools lack `method_dir`, or answer it *Provide MTHDS files*, is older: read [the reference](../shared/writing-mthds.md#template-files) first.

Branch on the **structured verdict**, never on transport: `is_valid: true` is complete with `is_runnable: true` and nothing pending, else a scaffold whose backlog is the summary's `## Pending signatures`; on `is_valid: false`, fix from `errors[]`, then re-validate. **Report a valid verdict's `warnings`**, and read [template files](../shared/writing-mthds.md#template-files) before acting on a `pipelex.docgen.template_warning`.

### 6. The runnable gate and delivery

For a completed method, validate once more and confirm **`is_valid: true`, `is_runnable: true`, and an empty `pending_signatures`**: this verdict is the runnable gate, so fix and re-validate until it passes. **A re-entry rewrites each stale `description`, the bundle's too,** then restores at least its baseline verdict instead. Then:

1. **Organize only when the layout needs it.** A converged stepwise construction or signature-driven re-entry normally opens `../pipelex-organize/SKILL.md` and follows it; a result already coherent in either mode skips it.
2. **Project the input schema**: `mthds_inputs_template` with the gate's source and `explicit: false`; show the compact template.
3. **Present the flow** as concise text. **When the verdict carries `graph_page.written: true`, give the page's `path` before the text flow**, for a browser to open. Pass on a new page's note that a project under git may want to ignore it. A `graph_page.error` gets one line, and the verdict stands.
4. **Warn again for a `PipeFunc`**, naming its pipes: **`PipeFunc` is experimental on the hosted plane.** Its Python runs in a sandbox with no network access, and the feature is still in development, so a method that validates can still fail when it runs.
5. **Pass 2, never skipped**: open `../pipelex-meaning/SKILL.md` and follow it on the bundle now.
6. **Hand off**: `/pipelex-code:pipelex-inputs` prepares sample inputs, or test files with planted facts, then `/pipelex-code:pipelex-run` runs the method, and `/pipelex-code:pipelex-lab` writes answer keys and scores the runs; `/pipelex-code:pipelex-catalog` saves it under an `mt_…` id; `/pipelex-code:pipelex-integrate` wires it into a codebase (a `package.json` or a `pyproject.toml`), and with neither, `/pipelex-code:pipelex-scaffold` creates an app around it.
7. Search the whole project, ignored files included, for `sources.json` files carrying `"generator": "pipelex-integrate"`, which sit beside each generated tree, never beside the bundle. Keep each one whose `sources` name a `.mthds` file this change rewrote, moved or removed, or whose `templates` name a template file it changed, **or whose `bundle_dir` holds a `.mthds` file this change created** — a new file is in no `sources` map, yet the call site loads every `.mthds` file under that directory. For each, say the generated types in that directory are now stale and offer `/pipelex-code:pipelex-integrate` to refresh them: it regenerates in place and touches the call site only if the types no longer fit it.

**Save the linked method's draft.** A `pipelex-method.json` beside the root `.mthds` file links this directory to a saved method, which lacks this change. Once this skill's own final verdict has proven the change, call `mthds_save_method` with the validated `.mthds` files as `{ path }`, root first, and the link's `method_id`, and nothing else: **no `name`, no `expected_updated_at`, no `python`, no `link_dir`**, and no template file — the workshop sends the link's token itself. Report it by name and id, with what the tool says `mt_…@draft` and the bare id now run, and its words on a link it could not write. With a `template_file`, say the catalog stores no template file yet: the draft reports it missing and runs only from this directory. **Never publish here: a publish is `/pipelex-code:pipelex-catalog`'s, on the user's request.** Leave the save to `/pipelex-code:pipelex-catalog`, saying the change is not saved, when the tool is absent or refuses, a problem in the `account` domain included, when the workshop will not read the path, or when this work changed a `PipeFunc`'s Python; never retry with a token or inline. No link file means there is nothing to save to. Never write or edit `pipelex-method.json`: it is the workshop's.

## Re-entry

**For a catalog id (`mt_…`) or a published address**, read [the catalog-id reference](../shared/catalog-id.md) before reading any file. **When several directories are linked to the method, ask which is the work; never choose.** **Never present a linked directory as the saved method's current content.**

**The baseline, before every edit**: read every `.mthds` file outside `runs/`, validate the whole bundle, and record whether it is runnable or a scaffold, with its exact pending set. Then read [re-entry.md](references/re-entry.md) before editing any file, [writing-mthds.md](../shared/writing-mthds.md) before writing one, [file-roles.md](../shared/file-roles.md) for a given file, and [stepwise.md](references/stepwise.md) too for a signature-driven re-entry. **Never redesign on a broken baseline**: repair it first. **Retain the original contents until the final verdict is restored.** **If a post-edit call returns no verdict, or the edited region cannot be made valid after two focused fixes, restore the retained baseline contents and report the failure**; otherwise deliver as step 6 says.

## Stops

| Condition | Do this |
|---|---|
| `status: "error"`, `domain: "input"` | fix the call |
| any other `status: "error"` | report it, after one retry when its `retry` is `"yes"` |
| validation fails twice on the same construct, or the client contract looks wrong | pause and show the user |

## References

These references name a skill by its bare `/pipelex-<name>`; to the user, write it `/pipelex-code:pipelex-<name>`, the only name Mistral Vibe resolves.

- [writing-mthds.md](../shared/writing-mthds.md): before writing any `.mthds` file.
- [stepwise.md](references/stepwise.md): stepwise, or a signature-driven re-entry.
- [re-entry.md](references/re-entry.md): a re-entry.
