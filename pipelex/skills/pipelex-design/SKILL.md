---
name: pipelex-design
description: Design a MTHDS method bundle (.mthds files) top-down, contract-first. Use when the user says "design a method", "build a .mthds", "create a pipeline", "write a method that does X", "turn this workflow into MTHDS", or asks for a structural or contract change to an existing bundle — "add a step", "rewire this pipeline", "change what this pipe takes or produces", "refactor the flow". It works on a method's draft by its catalog id (mt_…).
---

# Design a MTHDS bundle top-down at the right depth

Design a `.mthds` method **contract-first**, directly or stepwise (step 3). A structural change to an existing method is a [re-entry](#re-entry); a contract-preserving tweak is `pipelex-edit`'s.

## Requirements

- **`pipelex_draft_validate`** and **`pipelex_draft_inputs_template`** are required: this skill never guesses at validity.
- **If the tools are absent from this session**, STOP. When `pipelex_list_methods` is there, the user is signed in with a runner's role, which runs methods and builds none: tell them in one line that building takes a member's role, which an admin of their organization gives. Otherwise the Pipelex MCP isn't connected: tell the user in one line to connect Pipelex and sign in, on the plugin's page in their host's settings, then ask again. Do not write `.mthds` files without validation available.
- **If a call returns a problem in the `account` domain, or `client.unreachable`**, STOP the same way and relay its `next_step` verbatim. Never silently skip validation.
- **To change part of a file after its first write, use `pipelex_draft_edit` rather than rewriting the whole file**, unless a step of this skill writes it whole on purpose, as a swap or a restore does; grow a method by several modest files rather than one large one: a host may refuse a large tool input.
- **A bare `403 Forbidden` page answering a write is the host refusing styled HTML, never a sign-in problem.** **Never strip that markup from content the method or the user already held**: stop and say so; [branded-documents.md](../shared/branded-documents.md) says when you may.
- **Never mix these tools with the Pipelex Code plugin's tools**, which may be signed in to another organization.
- **Give the Studio link once, never mid-build**, even if a tool asks.
- **The method's files live in its draft, not on a disk**: list, read, search, write, edit and delete them only with `pipelex_draft_list`, `pipelex_draft_read`, `pipelex_draft_search`, `pipelex_draft_write`, `pipelex_draft_edit` and `pipelex_draft_delete`, each taking the method's catalog id (`mt_…`) as `method_id`, and name each file by its tree path from the method's root (`main.mthds`, `inputs.json`, `templates/letter.html`). Where this skill says to read, write, edit or search a file of the bundle, use them: the bundle directory is the method's root. **Each write or edit checks the file and returns the verdict on the whole method**, and lands in the draft at once, with no save to make.

## Guards

- **Every claimed checkpoint or completion state comes from `pipelex_draft_validate` over all bundle files.**
- **Never write `inputs.json`.** Only a sample input, or a run on real data, goes to `pipelex-inputs`.
- **An example's values, numbers too, stay out of the method and any test input but a given sample input.**
- **This skill never runs a method**: a run needs inputs and spends inference credit.

## Process

### 1. Capture the contract

**Requirements may come as a file: read it and [file-roles.md](../shared/file-roles.md) before fixing the contract.**

**When the request also says where its input comes from, where the result goes, when it runs or what it acts on, read [fit.md](../shared/fit.md) before fixing the contract, and design only the method's part.**

**When the method prints a document, before you choose the layout of its `PipeDocGen` step or write its template**, read [branded-documents.md](../shared/branded-documents.md): **a template here is plain HTML for now**, and a styled or branded look is the Pipelex Studio's to build.

Read [writing-mthds.md](../shared/writing-mthds.md) **before writing**. For what it does not cover, write the closest in-scope equivalent and call out the deviation.

Fix the **input concept(s)**, the **output concept** and the **description**, specifying every boundary concept fully. Shape each concept from its known consumers: structured if any consumer field-reads it (`$x.field`, a construct's `from`), else simple. Declare each concept exactly once, complete, owned by the root boundary or the controller introducing it.

**Announce the captured contract in one line** (inputs → output, one-sentence semantics), before writing, without waiting. **If the design will emit a `PipeFunc`, say so in that same line**, warning, never refusing: **`PipeFunc` is experimental on the hosted plane.** Its Python runs in a sandbox with no network access, and the feature is still in development, so a method that validates can still fail when it runs. **A `PipeFunc` computes; it never calls another service or holds a credential.** It may open its input files for exact values. Discuss only genuine ambiguity, or on request.

**Name each method this conversation created, once**: as soon as what it does is settled, after the user has answered any question you asked and before its first file is written, call `pipelex_propose_method_name` with its `method_id` and a short name, in the language the user writes in, that says what it does as a person would title it ("Supplier invoice checker", not "invoice_checker" or "My method"). **Never call it on a method that already holds a bundle or was created under the user's own name, and never twice on one method**. Whatever it answers, carry on, and leave the name out of your closing message.

### 2. Resolve the bundle home before writing

**The method's root is the bundle home**: a new method's root file is `main.mthds` there, and an existing method's bundle stays where it is.

### 3. Infer the construction mode

**Never ask the user to choose the workflow.**

- **Direct** when the complete graph can be authored without placeholders or speculative contracts: the graph is one concrete operator; or one top-level controller whose children are concrete leaf operators; no child is a controller unless the whole nested graph and every contract is fixed and a direct layout is still clearly safer; every branch, iteration, mapping and intermediate owner is decided; every concept shape can be fixed from its consumers; every pipe can be concrete in the first coherent artifact. One controller is a strong fast-path signal, not a rule. Pipe count is secondary: cross-branch concept dependencies, uncertain ownership, or unresolved child contracts make even a lone controller stepwise.
- **Stepwise** otherwise, and even where direct holds, for a large graph that benefits from independently valid review checkpoints or on an explicit request for a scaffold, partial design, staged work, or a resumable intermediate result: read [stepwise.md](references/stepwise.md) before writing any file.

When borderline, take the simplest path written **completely**.

### 4. Direct construction

Design the whole graph in memory, then write `main.mthds` in the bundle home, top-down — metadata, concepts, the concrete main pipe, its leaves — with concept codes checked library-wide and explicit `inputs` and `output` on every pipe. More than one file only at a natural module boundary, never one per pipe. Include **no temporary `PipeSignature` declarations**. **If the design would need a placeholder or a guessed contract, or writing or validation exposes an unresolved structural boundary**, stop extending the draft and read [stepwise.md](references/stepwise.md) before changing any file.

### 5. Validate

Call `pipelex_draft_validate`. Pass the method's catalog id (`mt_…`) as `method_id`, and nothing else: the tool reads the method's draft, its whole tree, and lists the `.mthds` files it sent in `files_sent` by their tree paths. Nothing here is relaunched: never ask the user to relaunch, restart or refresh anything.

Branch on the **structured verdict**, never on transport: `is_valid: true` is complete with `is_runnable: true` and nothing pending, else a scaffold whose backlog is the summary's `## Pending signatures`; on `is_valid: false`, fix from `errors[]`, then re-validate. **Report a valid verdict's `warnings`**, and read [template files](../shared/writing-mthds-docgen.md#template-files) before acting on a `pipelex.docgen.template_warning`.

### 6. The runnable gate and delivery

For a completed method, validate once more and confirm **`is_valid: true`, `is_runnable: true`, and an empty `pending_signatures`**: this verdict is the runnable gate, so fix and re-validate until it passes. **A re-entry rewrites each stale `description`, the bundle's too,** then restores at least its baseline verdict instead. Then:

1. **Show the flow now**, for a new method or a structural change, never for a small edit or a scaffold with pending signatures: call `pipelex_show_flowchart` with the method's id, once per build and on its own. When its result says the user sees it, add one line, such as "Here is the flow; I am now polishing the wording and the form." If the tool is missing, the draft is a scaffold or no flowchart is drawn, give the flow as concise text instead. **Never call `pipelex_show_method` here**: it draws a Run button on an unfinished draft and tells you to stop. **This step does not end your turn**: go on with this list.
2. **Organize only when the layout needs it.** A converged stepwise construction or signature-driven re-entry normally opens `../pipelex-organize/SKILL.md` and follows it; a result already coherent in either mode skips it.
3. **Project the input schema**: `pipelex_draft_inputs_template` with the gate's source and `explicit: false`; show the compact template.
4. **Warn again for a `PipeFunc`**, naming its pipes: **`PipeFunc` is experimental on the hosted plane.** Its Python runs in a sandbox with no network access, and the feature is still in development, so a method that validates can still fail when it runs.
5. **Pass 2, never skipped**: open `../pipelex-meaning/SKILL.md` and follow it on the bundle now.
6. **Hand off to the run form**: when the user wants sample inputs, `pipelex-inputs` writes them into `inputs.json` first, which prefills the form. **Once the verdict is runnable, show the draft now, whether or not the user asked to try it**, and before any publish or code the same request asked for, which come next, as `pipelex-build`'s steps 4 and 5 say. Call `pipelex_show_method` with `method_id: "mt_…@draft"`, which draws its graph and the run form, send the user to the form, then publish or make the code if asked to, and only then stop: the user starts the run from it, so never start one yourself, and never list or ask for the inputs. Where none is drawn, offer the run; [`pipelex-run`](../pipelex-run/SKILL.md) makes it on a yes. **Only now give the method's Studio link**, `editor_url`.

**Every write and edit landed in the method's draft as it was made, so there is nothing to save.** **Never publish on your own**: `pipelex_publish_method` makes the draft the version every caller of the bare id runs, so call it only when the user asks to publish.

## Re-entry

**The method is its catalog id (`mt_…`), which every tool here takes as `method_id`**: work on the draft of the id the user gave or this conversation opened, and a method with no id yet starts in [`pipelex-build`](../pipelex-build/SKILL.md): open it. **A version suffix (`mt_…@<n>`) names a published version, which nothing here changes**: say so before any edit, and ask whether to work on the method's draft, passing the bare id. **A published address (`github.com/…`) names no draft**: say it cannot be changed here.

**The baseline, before every edit**: read every `.mthds` file outside `runs/`, validate the whole bundle, and record whether it is runnable or a scaffold, with its exact pending set. Then read [re-entry.md](references/re-entry.md) before editing any file, [writing-mthds.md](../shared/writing-mthds.md) before writing one, [file-roles.md](../shared/file-roles.md) for a given file, and [stepwise.md](references/stepwise.md) too for a signature-driven re-entry. **Never redesign on a broken baseline**: repair it first. **Retain the original contents until the final verdict is restored.** **If a post-edit call returns no verdict, or the edited region cannot be made valid after two focused fixes, restore the retained baseline contents and report the failure**; otherwise deliver as step 6 says.

## Stops

| Condition | Do this |
|---|---|
| `status: "error"`, `domain: "input"` | fix the call |
| any other `status: "error"` | report it, after one retry when its `retry` is `"yes"` |
| validation fails twice on the same construct, or the client contract looks wrong | pause and show the user |
