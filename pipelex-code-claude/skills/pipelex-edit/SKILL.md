---
name: pipelex-edit
description: Edit an existing MTHDS method bundle (.mthds files). Use when the user says "change this pipe", "update the prompt", "rename this concept", "rename this pipe", "change the model", "tweak the instructions", "modify the method", "edit mt_abc123", or wants any modification to an existing .mthds bundle. Takes a bundle directory, or a registered method's catalog id (mt_…), which it resolves to the directory linked to it or pulls to disk first. Applies contract-preserving edits directly and routes structural or contract changes to /pipelex-design.
allowed-tools:
  - Bash
  - Read
  - Write
  - Edit
  - Grep
  - Glob
  - mcp__plugin_pipelex-code_pipelex-code__mthds_validate
  - mcp__plugin_pipelex-code_pipelex-code__mthds_inputs_template
  - mcp__plugin_pipelex-code_pipelex-code__mthds_models
  - mcp__plugin_pipelex-code_pipelex-code__mthds_save_method
---

# Edit a MTHDS bundle

Modify an existing MTHDS method bundle. This skill applies the first kind of change below and routes the others:

- **Contract-preserving edits** (this skill): prompt and instruction text, `description` and `system_prompt` wording, model references, operator settings, and mechanical renames of pipes, concepts or input variables. The method's structure — which pipes exist, how they wire, what each one takes and produces — stays the same.
- **Structural or contract changes** (route to `/pipelex-design`): adding, removing, or rewiring steps; changing any pipe's `inputs`/`output` beyond a pure rename; reshaping a concept's structure; refactoring the flow. These are design work: say in one line which pipe(s) the change touches, then invoke `/pipelex-design`, which re-enters existing methods adaptively. Never attempt a partial structural edit here.
- **Meaning alone** (route to `/pipelex-meaning`): input roles, output parts and the verdict, units, bounds and the `file_formats` a file may be ("only accept PDFs"), option labels, descriptions and tones, examples, a step's `activity` and `action`, intent hints and a step's own hints ("mark this step high-stakes"), the result line. A different concept for a file, such as an `Image` in place of a `Document`, is a contract change.

## Requirements

- **`mthds_validate`** is required: it proves every edit. **Never declare an edit done on the hook's silence alone**: its semantic stage is skipped without an API key.
- **If the tool is absent from this session**, the Pipelex workshop isn't connected: STOP, and tell the user in one line what [the connection reference](../shared/credentials.md#the-tool-is-absent) says for Claude Code.
- **If a call returns a problem in the `account` domain, or `client.unreachable`** (missing or rejected `PIPELEX_API_KEY`, unreachable API), STOP the same way and relay its `next_step` verbatim; when it is about the key, read [where the key comes from](../shared/credentials.md#where-the-key-comes-from) before saying anything more.
- **`mthds_inputs_template`** is needed only by Step 6, when the edit could have touched the input template. **`mthds_models`** serves a model change in Step 4, and its absence is no stop: the model references say what to do without it.

## Mode Selection

Automatic for clear, specific changes: state the planned edits in one line and proceed. Interactive for ambiguous or multi-part ones: present the planned edits and ask "Does this plan look right?" before applying.

| Signal | Mode |
|--------|------|
| "Rename X to Y" | automatic |
| "Update the prompt in pipe Z" with new text provided | automatic |
| "Add a step to do X" (open-ended) | structural → route to `/pipelex-design` |
| "Refactor this pipeline" (subjective) | structural → route to `/pipelex-design` |
| "Label the options", "mark the verdict" | meaning → route to `/pipelex-meaning` |
| Multiple changes requested at once | interactive (confirm the plan first) |

## Process

### Step 1: Read the bundle

**For a catalog id (`mt_…`) or a published address**, read [the catalog-id reference](../shared/catalog-id.md) before reading any file. **When several directories are linked to the method, ask which is the work; never choose.** **Never present a linked directory as the saved method's current content.**

Read **every** `.mthds` file of the bundle directory outside `runs/` — the root, usually `main.mthds`, carries the `domain` header, `description` and `main_pipe`; module files carry the pipes and concepts — and the method's `METHODS.toml`, if there is one at the bundle's top or in a directory above it, and find where the change lands.

### Step 2: Classify the change

Check the requested change against the scope split at the top. **Read a file the user gives with the change, and [file-roles.md](../shared/file-roles.md), before classifying it**: a file given as what the result should look like, such as "make it look like this", is an example output, and when following it adds, drops or reshapes an output field, the change is a contract change; one that moves only a prompt's wording or format stays here. **An example's values, numbers too, stay out of the method.** Structural or contract-changing → hand off to `/pipelex-design` now, before any files change; meaning alone → to `/pipelex-meaning`. Everything else proceeds to the baseline. Classification calls no tool, so it comes before the baseline verdict on purpose.

### Step 3: Baseline verdict

Validate the whole bundle **before editing**: call `mthds_validate` on the bundle directory, and branch on the structured verdict, never on transport. Pass the bundle directory as `method_dir`: the workshop sends its `.mthds` files and the templates their steps name, listed in `files_sent`. It refuses one outside **its own** working directory; relaunching the harness from a directory holding the bundle cures that. Inline `files` (the bundle's `.mthds` files outside `runs/`, root file first, as `{content, uri}`) are the fallback for a bundle with no template file; **for a templated one, stop and ask for that relaunch**. A workshop whose tools lack `method_dir`, or answer it *Provide MTHDS files*, is older: read [the reference](../shared/writing-mthds.md#template-files) first.

- `is_valid: true` → record whether it is runnable or a scaffold (non-empty `pending_signatures`). That same state must hold after your edits.
- `is_valid: false` → the bundle is broken **before** your change: surface the `errors[]` and the Markdown summary, and offer to repair first. **Never edit on a broken baseline.**

### Step 4: Apply the edits

Before editing a construct you have not touched recently, read [the MTHDS reference](../shared/writing-mthds.md). A rename is done only when **no stale reference remains**: search `METHODS.toml` and the whole bundle, or every `.mthds` file under the manifest's directory when that is above it, for the old code.

- **Rename a pipe**: the `[pipe.<code>]` table header, every step or branch reference in controllers, `main_pipe` in the root if it names this pipe, and, where `METHODS.toml` names it, its `main_pipe` and the `[exports.<domain>]` list of the pipe's domain. A renamed domain renames that table too.
- **Rename a concept**: the declaration, every `inputs`/`output` mention, `refines` references, `concept` fields inside structures, and field-reads in prompts (a `$var.field` stays keyed to the *variable*, but construct `from` paths and concept-typed fields name the concept).
- **Rename an input variable**: the pipe's `inputs` key and every `$var` / `@var` in its prompts. On the **main pipe** the client-facing template keys change, so Step 6 is mandatory.
- **Update a prompt**: the prose is free, but every `$var` / `@var` it references must still exist in the pipe's `inputs`.
- **Change a model reference**: read [the model references](../shared/writing-mthds.md#model-references) before writing one: they say when to leave `model` out, and how to look a reference up and check it with `mthds_models`.

### Step 5: Re-validate

Same whole-bundle `mthds_validate` call as Step 3. The bar is the **baseline verdict restored**: `is_valid: true`, and the runnable or scaffold state unchanged (a renamed pending signature renames its backlog entry; nothing else in the pending set moves). **A stale `METHODS.toml` still validates**, so after a rename repeat Step 4's search: no reference to the renamed item may keep its old name. The same name in another domain, or on another pipe's input, is not one. **Report a valid verdict's `warnings`**, and read [template files](../shared/writing-mthds.md#template-files) before acting on a `pipelex.docgen.template_warning`. On `is_valid: false` the failure is in your edit: use the summary's locators, fix, re-validate. On `status: "error"` the edit is applied but **unproven** — never report it as done: tell the user it is on disk but could not be validated, and offer to restore the pre-edit content you still hold from Step 1, or to retry once the server is reachable again.

### Step 6: Inputs refresh check

When the edit could have changed the input template (a renamed main-pipe input variable, a renamed boundary concept) and an `inputs.json` sits next to the bundle, re-project it: call `mthds_inputs_template` with Step 3's source and `explicit: false`, and compare its keys with `inputs.json`. Pure key renames may be applied in place; anything beyond that goes to `/pipelex-inputs`. Otherwise skip this step.

### Step 7: Report

State what changed (files and constructs), give the verdict line from the summary, and where the host renders MCP views, point to the method graph that accompanied the valid verdict. If inputs were refreshed or invalidated, say so. Suggest `/pipelex-inputs` when the user wants to prepare inputs, `/pipelex-run` when they want to run the method, and `/pipelex-catalog` to publish the draft once the closing save went through, when the user wants it published, or to save a directory with no link as a new method.

**Then pass 2, never skipped**: once the edit's verdict holds, invoke `/pipelex-meaning` on the bundle, naming what the edit changed, so that on a method that already has meaning it writes only what the edit touched or made stale, and give these two notices after it.

**Generated types may now be stale.** Search the whole project, ignored files included, for `sources.json` files carrying `"generator": "pipelex-integrate"`, which sit beside each generated tree, never beside the bundle. Keep each one whose `sources` name a `.mthds` file this change rewrote, moved or removed, or whose `templates` name a template file it changed, **or whose `bundle_dir` holds a `.mthds` file this change created** — a new file is in no `sources` map, yet the call site loads every `.mthds` file under that directory. For each, say the generated types in that directory are now stale and offer `/pipelex-integrate` to refresh them: it regenerates in place and touches the call site only if the types no longer fit it.

**Save the linked method's draft.** A `pipelex-method.json` beside the root `.mthds` file links this directory to a saved method, which lacks this change. Once this skill's own final verdict has proven the change, call `mthds_save_method` with the validated `.mthds` files as `{ path }`, root first, and the link's `method_id`, and nothing else: **no `name`, no `expected_updated_at`, no `python`, no `link_dir`**, and no template file — the workshop sends the link's token itself. Report it by name and id, with what the tool says `mt_…@draft` and the bare id now run, and its words on a link it could not write. With a `template_file`, say the catalog stores no template file yet: the draft reports it missing and runs only from this directory. **Never publish here: a publish is `/pipelex-catalog`'s, on the user's request.** Leave the save to `/pipelex-catalog`, saying the change is not saved, when the tool is absent or refuses, a problem in the `account` domain included, when the workshop will not read the path, or when this work changed a `PipeFunc`'s Python; never retry with a token or inline. No link file means there is nothing to save to. Never write or edit `pipelex-method.json`: it is the workshop's.

## Stops

| Condition | Do this |
|---|---|
| `status: "error"`, `domain: "input"` | fix the call |
| any other `status: "error"` | report it, after one retry when its `retry` is `"yes"` |
| the same construct fails twice after your edit | pause and show the user instead of thrashing |

## References

- [MTHDS reference](../shared/writing-mthds.md): before editing a construct you have not touched recently.
- [Model references](../shared/writing-mthds.md#model-references): before writing or changing a `model` field.
- [Native content types](../shared/native-content-types.md): editing a prompt or construct path that field-reads a native concept (`Image.url`, `Page.text_and_images`, …).
- [file-roles.md](../shared/file-roles.md): a file the user gives with the change, before classifying it.
