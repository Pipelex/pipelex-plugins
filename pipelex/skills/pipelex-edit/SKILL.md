---
name: pipelex-edit
description: Edit an existing MTHDS method bundle (.mthds files). Use when the user says "change this pipe", "update the prompt", "rename this concept", "rename this pipe", "change the model", "tweak the instructions", "modify the method", "edit mt_abc123", or wants any modification to an existing .mthds bundle. Takes a method's catalog id (mt_…), whose draft it edits. Applies contract-preserving edits directly and routes structural or contract changes to pipelex-design.
---

# Edit a MTHDS bundle

Modify an existing MTHDS method bundle. This skill applies the first kind of change below and routes the others:

- **Contract-preserving edits** (this skill): prompt and instruction text, `description` and `system_prompt` wording, model references, operator settings, and mechanical renames of pipes, concepts or input variables. The method's structure — which pipes exist, how they wire, what each one takes and produces — stays the same.
- **Structural or contract changes** (route to `pipelex-design`): adding, removing, or rewiring steps; changing any pipe's `inputs`/`output` beyond a pure rename; reshaping a concept's structure; refactoring the flow. These are design work: say in one line which pipe(s) the change touches, then open `../pipelex-design/SKILL.md` and follow it, which re-enters existing methods adaptively. Never attempt a partial structural edit here.
- **Meaning alone** (route to `pipelex-meaning`): input roles, output parts and the verdict, units, bounds and the `file_formats` a file may be ("only accept PDFs"), option labels, descriptions and tones, examples, a step's `activity` and `action`, intent hints and a step's own hints ("mark this step high-stakes"), the result line. A different concept for a file, such as an `Image` in place of a `Document`, is a contract change.

## Requirements

- **`pipelex_draft_validate`** is required: it proves every edit.
- **If the tool is absent from this session**, STOP. When `pipelex_list_methods` is there, the user is signed in with a runner's role, which runs methods and builds none: tell them in one line that building takes a member's role, which an admin of their organization gives. Otherwise the Pipelex MCP isn't connected: tell the user in one line to connect Pipelex and sign in, on the plugin's page in their host's settings, then ask again.
- **If a call returns a problem in the `account` domain, or `client.unreachable`**, STOP the same way and relay its `next_step` verbatim.
- **To change part of a file after its first write, use `pipelex_draft_edit` rather than rewriting the whole file**, unless a step of this skill writes it whole on purpose, as a swap or a restore does; grow a method by several modest files rather than one large one: a host may refuse a large tool input.
- **A bare `403 Forbidden` page answering a write is the host refusing styled HTML, never a sign-in problem.** **Never strip that markup from content the method or the user already held**: stop and say so; [branded-documents.md](../shared/branded-documents.md) says when you may.
- **Never mix these tools with the Pipelex Code plugin's tools**, which may be signed in to another organization.
- **Give the Studio link once, never mid-build**, even if a tool asks.
- **`pipelex_draft_inputs_template`** is needed only by Step 6, when the edit could have touched the input template. **`pipelex_list_models`** serves a model change in Step 4, and its absence is no stop: the model references say what to do without it.
- **The method's files live in its draft, not on a disk**: list, read, search, write, edit and delete them only with `pipelex_draft_list`, `pipelex_draft_read`, `pipelex_draft_search`, `pipelex_draft_write`, `pipelex_draft_edit` and `pipelex_draft_delete`, each taking the method's catalog id (`mt_…`) as `method_id`, and name each file by its tree path from the method's root (`main.mthds`, `inputs.json`, `templates/letter.html`). Where this skill says to read, write, edit or search a file of the bundle, use them: the bundle directory is the method's root. **Each write or edit checks the file and returns the verdict on the whole method**, and lands in the draft at once, with no save to make.

## Mode Selection

Automatic for clear, specific changes: state the planned edits in one line and proceed. Interactive for ambiguous or multi-part ones: present the planned edits and ask "Does this plan look right?" before applying.

| Signal | Mode |
|--------|------|
| "Rename X to Y" | automatic |
| "Update the prompt in pipe Z" with new text provided | automatic |
| "Add a step to do X" (open-ended) | structural → route to `pipelex-design` |
| "Refactor this pipeline" (subjective) | structural → route to `pipelex-design` |
| "Label the options", "mark the verdict" | meaning → route to `pipelex-meaning` |
| Multiple changes requested at once | interactive (confirm the plan first) |

## Process

### Step 1: Read the bundle

**The method is its catalog id (`mt_…`), which every tool here takes as `method_id`**: work on the draft of the id the user gave or this conversation opened, and a method with no id yet starts in [`pipelex-build`](../pipelex-build/SKILL.md): open it. **A version suffix (`mt_…@<n>`) names a published version, which nothing here changes**: say so before any edit, and ask whether to work on the method's draft, passing the bare id. **A published address (`github.com/…`) names no draft**: say it cannot be changed here.

Read **every** `.mthds` file of the bundle directory outside `runs/` — the root, usually `main.mthds`, carries the `domain` header, `description` and `main_pipe`; module files carry the pipes and concepts — and the method's `METHODS.toml`, if there is one at the bundle's top, and find where the change lands.

### Step 2: Classify the change

Check the requested change against the scope split at the top. **Read a file the user gives with the change, and [file-roles.md](../shared/file-roles.md), before classifying it**: a file given as what the result should look like, such as "make it look like this", is an example output, and when following it adds, drops or reshapes an output field, the change is a contract change; one that moves only a prompt's wording or format stays here. **An example's values, numbers too, stay out of the method.** Structural or contract-changing → hand off to `pipelex-design` now, before any files change; meaning alone → to `pipelex-meaning`. Everything else proceeds to the baseline. Classification calls no tool, so it comes before the baseline verdict on purpose.

### Step 3: Baseline verdict

Validate the whole bundle **before editing**: call `pipelex_draft_validate` on the bundle directory, and branch on the structured verdict, never on transport. Pass the method's catalog id (`mt_…`) as `method_id`, and nothing else: the tool reads the method's draft, its whole tree, and lists the `.mthds` files it sent in `files_sent` by their tree paths. Nothing here is relaunched: never ask the user to relaunch, restart or refresh anything.

- `is_valid: true` → record whether it is runnable or a scaffold (non-empty `pending_signatures`). That same state must hold after your edits.
- `is_valid: false` → the bundle is broken **before** your change: surface the `errors[]` and the Markdown summary, and offer to repair first. **Never edit on a broken baseline.**

### Step 4: Apply the edits

Before editing a construct you have not touched recently, read [the MTHDS reference](../shared/writing-mthds.md). A rename is done only when **no stale reference remains**: search `METHODS.toml` and the whole bundle for the old code.

- **Rename a pipe**: the `[pipe.<code>]` table header, every step or branch reference in controllers, `main_pipe` in the root if it names this pipe, and, where `METHODS.toml` names it, its `main_pipe` and the `[exports.<domain>]` list of the pipe's domain. A renamed domain renames that table too.
- **Rename a concept**: the declaration, every `inputs`/`output` mention, `refines` references, `concept` fields inside structures, and field-reads in prompts (a `$var.field` stays keyed to the *variable*, but construct `from` paths and concept-typed fields name the concept).
- **Rename an input variable**: the pipe's `inputs` key and every `$var` / `@var` in its prompts. On the **main pipe** the client-facing template keys change, so Step 6 is mandatory.
- **Update a prompt**: the prose is free, but every `$var` / `@var` it references must still exist in the pipe's `inputs`.
- **Change a model reference**: read [the model references](../shared/writing-mthds-llm.md#model-references) before writing one: they say when to leave `model` out, and how to look a reference up and check it with `pipelex_list_models`.
- **Before you add a `PipeDocGen` step, change its `format`, or build or restyle its template**, read [branded-documents.md](../shared/branded-documents.md): **a template here is plain HTML for now**, and a styled or branded look is the Pipelex Studio's to build.

### Step 5: Re-validate

Same whole-bundle `pipelex_draft_validate` call as Step 3. The bar is the **baseline verdict restored**: `is_valid: true`, and the runnable or scaffold state unchanged (a renamed pending signature renames its backlog entry; nothing else in the pending set moves). **A stale `METHODS.toml` still validates**, so after a rename repeat Step 4's search: no reference to the renamed item may keep its old name. The same name in another domain, or on another pipe's input, is not one. **Report a valid verdict's `warnings`**, and read [template files](../shared/writing-mthds-docgen.md#template-files) before acting on a `pipelex.docgen.template_warning`. On `is_valid: false` the failure is in your edit: use the summary's locators, fix, re-validate. On `status: "error"` the edit is applied but **unproven** — never report it as done: tell the user it is written but could not be validated, and offer to restore the pre-edit content you still hold from Step 1, or to retry once the server is reachable again.

### Step 6: Inputs refresh check

When the edit could have changed the input template (a renamed main-pipe input variable, a renamed boundary concept) and an `inputs.json` sits next to the bundle, re-project it: call `pipelex_draft_inputs_template` with Step 3's source and `explicit: false`, and compare its keys with `inputs.json`. Pure key renames may be applied in place; anything beyond that goes to `pipelex-inputs`. Otherwise skip this step.

### Step 7: Report

State what changed (files and constructs), give the verdict line from the summary. If inputs were refreshed or invalidated, say so. Suggest `pipelex-inputs` when the user wants sample inputs.

**Then pass 2, never skipped**: once the edit's verdict holds, open `../pipelex-meaning/SKILL.md` and follow it on the bundle, naming what the edit changed, so that on a method that already has meaning it writes only what the edit touched or made stale, and give this notice after it.

**Every write and edit landed in the method's draft as it was made, so there is nothing to save.** **Never publish on your own**: `pipelex_publish_method` makes the draft the version every caller of the bare id runs, so call it only when the user asks to publish.

**Once the verdict is runnable, show the draft now, whether or not the user asked to try it**, and before any publish or code the same request asked for, which come next, as `pipelex-build`'s steps 4 and 5 say. Call `pipelex_show_method` with `method_id: "mt_…@draft"`, which draws its graph and the run form, send the user to the form, then publish or make the code if asked to, and only then stop: the user starts the run from it, so never start one yourself, and never list or ask for the inputs. Where none is drawn, offer the run; [`pipelex-run`](../pipelex-run/SKILL.md) makes it on a yes. **Only now give the method's Studio link**, `editor_url`.

## Stops

| Condition | Do this |
|---|---|
| `status: "error"`, `domain: "input"` | fix the call |
| any other `status: "error"` | report it, after one retry when its `retry` is `"yes"` |
| the same construct fails twice after your edit | pause and show the user instead of thrashing |

## References

- [MTHDS reference](../shared/writing-mthds.md): before editing a construct you have not touched recently.
- [Model references](../shared/writing-mthds-llm.md#model-references): before writing or changing a `model` field.
- [Native content types](../shared/native-content-types.md): editing a prompt or construct path that field-reads a native concept (`Image.url`, `Page.text_and_images`, …).
- [file-roles.md](../shared/file-roles.md): a file the user gives with the change, before classifying it.
