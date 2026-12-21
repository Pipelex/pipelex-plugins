---
name: pipelex-organize
description: Reorganize a designed method bundle into a clear, browsable layout. Use when signature-driven construction left one .mthds file per refinement, when any existing layout needs regrouping into coherent modules (or one simple file), or when the user says "organize the bundle", "organize the method", "regroup the files", "clean up the bundle layout". Takes a method's catalog id (mt_…), whose draft it regroups. Automatically follows converged pipelex-design runs only when their construction-shaped layout needs it. Pure reorganization — never changes what the method does.
---

# Organize a designed MTHDS bundle

Regroup a designed library's `.mthds` files for **comprehension**, the way source code is spread across files: the root shows the contract and the top-level flow, and a reader descends into just the module they care about. Signature-driven construction leaves one file per refinement and satisfied `PipeSignature` headers behind. Direct designs are normally coherent already and skip this skill, unless the user asks or their layout genuinely needs regrouping; `pipelex-design` auto-invokes it after converged signature-driven construction or re-entry when the layout still reflects construction history, and an already coherent direct result does not invoke it solely for process compliance.

It is a **content-preserving transformation**: the method's semantics never change, and the validation verdict before and after must be identical.

## Requirements

- **`pipelex_draft_validate`** is required: this skill never reorganizes without proving the verdict is preserved.
- **If the tool is absent from this session**, STOP. When `pipelex_list_methods` is there, the user is signed in with a runner's role, which runs methods and builds none: tell them in one line that building takes a member's role, which an admin of their organization gives. Otherwise the Pipelex MCP isn't connected: tell the user in one line to connect Pipelex and sign in, on the plugin's page in their host's settings, then ask again. Do not touch the bundle files without validation available.
- **If a call returns a problem in the `account` domain, or `client.unreachable`**, STOP the same way and relay its `next_step` verbatim. Never reorganize unvalidated.
- **To change part of a file after its first write, use `pipelex_draft_edit` rather than rewriting the whole file**, unless a step of this skill writes it whole on purpose, as a swap or a restore does; grow a method by several modest files rather than one large one: a host may refuse a large tool input.
- **A bare `403 Forbidden` page answering a write is the host refusing styled HTML, never a sign-in problem.** **Never strip that markup from content the method or the user already held**: stop and say so; [branded-documents.md](../shared/branded-documents.md) says when you may.
- **Never mix these tools with the Pipelex Code plugin's tools**, which may be signed in to another organization.
- **Give the Studio link once, never mid-build**, even if a tool asks.
- **The method's files live in its draft, not on a disk**: list, read, search, write, edit and delete them only with `pipelex_draft_list`, `pipelex_draft_read`, `pipelex_draft_search`, `pipelex_draft_write`, `pipelex_draft_edit` and `pipelex_draft_delete`, each taking the method's catalog id (`mt_…`) as `method_id`, and name each file by its tree path from the method's root (`main.mthds`, `inputs.json`, `templates/letter.html`). Where this skill says to read, write, edit or search a file of the bundle, use them: the bundle directory is the method's root. **Each write or edit checks the file and returns the verdict on the whole method**, and lands in the draft at once, with no save to make.

## Guards

- **Change the layout, never the method.** A declaration may move to another file and be reordered, a non-root file may be renamed, a `PipeSignature` header whose code has a concrete definition anywhere in the library is dropped, per-file `domain = "..."` lines are absorbed into the files that survive, and a `PipeDocGen` step moved to another directory has its `template_file` rewritten to reach the same file, which is layout too. Nothing else changes: pipe and concept codes, the `domain`, `main_pipe`, `description`, `system_prompt`; any pipe's `inputs`/`output`, `type`, prompts, steps, branches, outcomes or other body field; any concept's `description`, `refines` or structure fields.
- **An unsatisfied signature** — a `PipeSignature` with no concrete definition, a scaffold's backlog — **is kept**, deduplicated to one header per code, never dropped.
- **Keep every original file's content until the new layout is confirmed written.**

## Process

### Step 1 — Baseline verdict

**The method is its catalog id (`mt_…`), which every tool here takes as `method_id`**: work on the draft of the id the user gave or this conversation opened, and a method with no id yet starts in [`pipelex-build`](../pipelex-build/SKILL.md): open it. **A version suffix (`mt_…@<n>`) names a published version, which nothing here changes**: say so before any edit, and ask whether to work on the method's draft, passing the bare id. **A published address (`github.com/…`) names no draft**: say it cannot be changed here.

Call `pipelex_draft_validate` on the bundle directory. Pass the method's catalog id (`mt_…`) as `method_id`, and nothing else: the tool reads the method's draft, its whole tree, and lists the `.mthds` files it sent in `files_sent` by their tree paths. Nothing here is relaunched: never ask the user to relaunch, restart or refresh anything. Read every `.mthds` file the call sent, and record the **baseline**: `is_valid`, `is_runnable`, and the exact `pending_signatures` set. `is_valid: true` proceeds, runnable or scaffold.

### Step 2 — Plan the layout, compose the files

Map the structure from the main pipe down: the subtrees, the pipes and concepts each owns, and the shared declarations. Then decide the file set by these rules, honoring any layout the user asked for (a single file, a grouping):

- **The root is `main.mthds`** unless the user says otherwise, and a root inherited under another name is renamed. It holds the bundle header (`domain`, `description`, `main_pipe`, `system_prompt`, which reach every file of the same `domain`, so a sibling declares only `domain`), the boundary concepts and the main pipe, so reading it alone tells what the method does, what goes in and out, and the top-level steps.
- **One file per module**: each top-level subtree — a controller with the sub-pipes only it wires — or functional area gets its own `<snake_case_name>.mthds`, named after the controller heading it or the area it implements, holding its pipes in flow order (controller first) and the intermediate concepts introduced for it. A non-root file starts with `domain = "<same_domain>"` only.
- **Shared declarations go up** to the root, or to a dedicated `shared.mthds` when that surface is large, never duplicated.
- **Scale the file count to the method**: a handful of pipes belongs entirely in `main.mthds`, tens of pipes need several modules, and never one file per pipe.
- **Progressive discovery is the test**: the root plus one module file holds everything relevant to one step.
- A still-pending signature sits in the module of the controller that wires it.

**A `PipeDocGen` step's template is the file its `template_file` reaches from the directory of the `.mthds` file holding the step**: record each one's tree path before composing, and never move or rename a template file. When the plan moves a step to a file in another directory, its `template_file` becomes the forward-slash path that reaches the same file from there; when only a path through `..` would, which the runner refuses, that step does not move.

State the plan in one line (`main.mthds + extract.mthds + report.mthds`) and proceed; never ask. Compose every file in memory, **copying each declaration verbatim** into its file, one declaration per concept and one entry per pipe, top-down within each file.

### Step 3 — The proof comes with the swap

`pipelex_draft_validate` reads only the files written, so nothing here proves a composition before it is written: skip to Step 4, whose confirmation, with its rollback, proves the layout.

### Step 4 — Swap the layout

**Ask the user nothing until the swap ends, proven or rolled back, and read each file again right before overwriting or deleting it**: one that changed since Step 1 stops the swap: write nothing more of the new layout, and roll back as item 4 says, leaving that file as it now stands and naming it in the report. **A write or a delete that fails mid-swap rolls back the same way.** **A file the host refuses with a bare 403 page, in the swap or the rollback, keeps its markup**: never strip it, and name in the report the layout each file now holds. **The verdict each write returns during the swap is expected to fail**, with declarations in both layouts: fix nothing from it, since only item 3's verdict counts.

1. Write every file of the new layout, keeping for each what the write's own answer says it now holds, the text sent with any change the host's formatter reports: that is what the swap wrote, and no later edit enters it. Read each back once written: one that holds anything else, beyond a final line break the formatter may add or drop without reporting it, was changed by someone else since, so stop as for a file changed since Step 1. **A new file may take the path of a `.mthds` file Step 1's call sent, never that of any other existing file**: name it otherwise.
2. Delete every `.mthds` file Step 1's call sent (`files_sent`, or the files it listed) that is not part of the new layout. **Delete no other file, and never one under a `runs/` directory; leave `inputs.json`, input files and anything else alone.**
3. **Confirm what was written**: validate the bundle once more, as in Step 1, check that every new-layout file is among those it sent, and check that every `PipeDocGen` step's `template_file` reaches, from its new file's directory, the tree path recorded for it in Step 2. A valid verdict cannot see a step that now reaches another template under the same name.
4. **If that confirmation fails, restore the original layout — never leave the directory unconfirmed.** On `status: "error"`, a verdict that differs from the baseline, a new-layout file the call did not send, or a template that differs from Step 2's, rewrite the original files, delete the new-layout files that were not in the original set, and report the failure with the layout left as it was. **Read each file again before restoring or deleting it**: it is this swap's to restore while it holds what the swap left there, which is nothing for a `.mthds` file the swap deleted, so write its Step 1 content back; for a file the swap wrote, what item 1 kept from the write's answer, a final line break aside, never the text sent nor what a later read found; and Step 1's content for one the swap had not reached yet. One that holds anything else was changed by someone else, so leave it and name it in the report for the user to settle. The swap ends either proven equivalent or fully rolled back, but for the files someone else changed meanwhile.

### Step 5 — Report

One short summary: the layout, one line per file saying what it holds, and the preserved verdict (runnable, or a valid scaffold with its pending list). No approval prompts.

**When invoked on its own rather than by `pipelex-design`** (whose delivery step carries the notice), end with it, since an identical verdict still rewrote every file:

**Every write and edit landed in the method's draft as it was made, so there is nothing to save.** **Never publish on your own**: `pipelex_publish_method` makes the draft the version every caller of the bare id runs, so call it only when the user asks to publish. **Then give the method's Studio link**, `editor_url`.

## Stops

| Condition | Do this |
|---|---|
| `is_valid: false` at the baseline | never reorganize a broken library: report the verdict and point to `pipelex-design` to fix it first |
| `status: "error"`, `domain: "input"` | fix the call |
| any other `status: "error"` | report it, after one retry when its `retry` is `"yes"` |
| the regrouping seems to need a semantic edit (a rename, a contract fix, a missing declaration) | stop and report it: that is `pipelex-design`'s work |
