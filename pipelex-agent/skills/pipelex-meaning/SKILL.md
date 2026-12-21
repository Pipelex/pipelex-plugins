---
name: pipelex-meaning
description: Write a MTHDS method's meaning, the second pass of authoring, over a method that already validates — input roles and descriptions, the output's parts and its verdict, units, bounds, file formats, option labels, descriptions and tones, examples, the result line, and its steps' wording and hints — so its form, its result page and its runs read well. Use right after a method first validates, which pipelex-design and pipelex-edit hand off to by default, and whenever a method has no meaning yet, or the user says "add the meaning", "label the options", "mark the verdict", "word the run's steps", "make the form read better", "add meaning to mt_abc123". Takes a method's catalog id (mt_…), whose draft it words. Never changes what the method computes.
---

# Write a method's meaning

The second pass of authoring, after `pipelex-design` or `pipelex-edit` gave a valid method. It adds what each value is, what part it plays and how a run reads. **Meaning goes into the method before any taste goes into a layout.**

## Requirements

- **`pipelex_draft_validate`** is required: this pass ends only on a verdict.
- **If the tool is absent from this session**, STOP. When `pipelex_list_methods` is there, the user is signed in with a runner's role, which runs methods and builds none: tell them in one line that building takes a member's role, which an admin of their organization gives. Otherwise the Pipelex MCP isn't connected: tell the user in one line to connect Pipelex and sign in, on the plugin's page in their host's settings, then ask again. Do not touch the bundle files without validation available.
- **If a call returns a problem in the `account` domain, or `client.unreachable`**, STOP the same way and relay its `next_step` verbatim. Never write meaning unvalidated.
- **To change part of a file after its first write, use `pipelex_draft_edit` rather than rewriting the whole file**, unless a step of this skill writes it whole on purpose, as a swap or a restore does; grow a method by several modest files rather than one large one: a host may refuse a large tool input.
- **A bare `403 Forbidden` page answering a write is the host refusing styled HTML, never a sign-in problem.** **Never strip that markup from content the method or the user already held**: stop and say so; [branded-documents.md](../shared/branded-documents.md) says when you may.
- **Never mix these tools with the Pipelex Code plugin's tools**, which may be signed in to another organization.
- **Give the Studio link once, never mid-build**, even if a tool asks.
- **The method's files live in its draft, not on a disk**: list, read, search, write, edit and delete them only with `pipelex_draft_list`, `pipelex_draft_read`, `pipelex_draft_search`, `pipelex_draft_write`, `pipelex_draft_edit` and `pipelex_draft_delete`, each taking the method's catalog id (`mt_…`) as `method_id`, and name each file by its tree path from the method's root (`main.mthds`, `inputs.json`, `templates/letter.html`). Where this skill says to read, write, edit or search a file of the bundle, use them: the bundle directory is the method's root. **Each write or edit checks the file and returns the verdict on the whole method**, and lands in the draft at once, with no save to make.

## Guards

- **Add meaning, never change what the method computes.** This pass writes `hints`, slot tables with their descriptions, contract facts, option tables over the same values, `activity` and `action`, outcome tables, `output_filename` and a manifest's `result_line`. It never adds, removes or renames a pipe, concept, field or input, nor changes a type, a `choices` value, a prompt or a step.
- **Correct the readings, never copy them**: write a pipe's `hints` or an input's `role` only where its returned reading is wrong, or as shapes.md says.
- **Keep the meaning the method already has**: write only where a site has none, and change existing meaning only when the user asks for that change or a change to the method made it stale (step 3).
- **A constraint narrows what the method accepts**: a bound, a length, a `pattern`, a `format` or `file_formats` refuses an input a caller could pass before, and on a field a model fills it fails a run whose output strays. Write one only where the user asks or the method states exactly that limit, such as a score from 1 to 5 or a quote "as a PDF", and name each in the report. `file_formats` lists every format stated and only formats the steps read, never where they are unknown or not all tokens, nor on a `PipeImgGen`'s picture, and on a concept only formats every use of it takes. `unit`, `aggregate`, `examples` and labels refuse nothing.
- **Never guess a tone from an option's words**: give one only where the option is plainly good or bad news to whoever reads this method's result, and leave the others without.
- **An example's values, numbers too, stay out of the method**: an `examples` entry is a made-up value shaped like the real ones, never one taken from a file the user gave.
- **Never create a `METHODS.toml` for a result line**: its address and version are the user's.

## Process

### 1. Read the method and its baseline

**The method is its catalog id (`mt_…`), which every tool here takes as `method_id`**: work on the draft of the id the user gave or this conversation opened, and a method with no id yet starts in [`pipelex-build`](../pipelex-build/SKILL.md): open it. **A version suffix (`mt_…@<n>`) names a published version, which nothing here changes**: say so before any edit, and ask whether to work on the method's draft, passing the bare id. **A published address (`github.com/…`) names no draft**: say it cannot be changed here.

Called by `pipelex-design` or `pipelex-edit` just after their final verdict, take that verdict as the baseline. Otherwise call `pipelex_draft_validate` on the bundle directory. Pass the method's catalog id (`mt_…`) as `method_id`, and nothing else: the tool reads the method's draft, its whole tree, and lists the `.mthds` files it sent in `files_sent` by their tree paths. Nothing here is relaunched: never ask the user to relaunch, restart or refresh anything. Record `is_valid`, `is_runnable`, the exact `pending_signatures` and the `readings`. **Never write meaning on a broken baseline**: a method that does not validate goes back to `pipelex-design` first.

Read every `.mthds` file outside `runs/`, and a `METHODS.toml` at the bundle's top if there is one, **again even when the method is already in your context**: a compaction may have changed it since. **Retain the original contents until the final verdict is restored.**

### 2. Know the keys and the shape

Read [section 12 of writing-mthds.md](../shared/writing-mthds-meaning.md#12-meaning-what-a-method-tells-people) before writing a key: the keys are closed sets, and any other is refused. Then read [shapes.md](references/shapes.md) before choosing anything: the readings, then its rules per shape and key.

### 3. Choose the meaning, site by site

**After a change to a method that already has meaning, write only what the change made stale**. A method has meaning once it carries a key of section 12 beyond pass 1's slot descriptions. Read the whole method, but write only at the sites the change touched and those it made stale elsewhere, such as a result line or an `output_filename` naming a renamed or removed field or input, the subject role once an input is added, tones and labels once a verdict's options change. The change is the one the caller names. A user's request about meaning sets its own scope, and with neither, or on a method with no meaning yet, take the full pass.

Choose for every site in scope first, and write nothing yet:

- **The main pipe's inputs**: each as a slot table with its `description`, a `role` as the guard allows, and an `intent` where one of its words fits. On a file slot, `file_formats` as the guard allows. On a slot holding a plain value, its `unit`, a made-up `examples` value, labels on its existing `choices`, and a constraint only as the guard allows.
- **The output, and every record a person reads in it**: a `part` on its title, summary, verdict, headline figures, body and evidence; option tables with a `label`, a `description` where the label alone is unclear, and a `tone` as the guard allows; a `unit` on a number whose unit is fixed, and an `aggregate` only where the column adds up or averages.
- **The steps**: an `activity` on each step a run shows and each controller that groups them, in the present tense and the user's words ("Reading the invoices"), and beside it an `action` ("Read the invoices"); a pipe's `hints` as step 5 says; labels on a `PipeCondition`'s outcomes; an `output_filename` on an operator that writes a file a person downloads.
- **The result line**: a labelled `verdict` part words it on its own. Write a `result_line` only when the line needs figures and a `METHODS.toml` is already there whose exports list its `main_pipe`.
- A concept only the method's own steps read needs nothing more than pass 1 gave it.

### 4. Ask only what changes the page

Pick a default everywhere and say what you picked. Ask the user, in one message with your default beside each question, only where the answer is ambiguous **and** changes the page, never again what the user answered or the meaning already says: which input is the subject rather than a reference or a setting, the tone of an option, the currency or unit of a number.

Once answered, **write every choice in as few calls as the files allow, never one site per call**: each write or edit checks the whole method. Edit a file once per pipe or concept, across its tables, or once whole for a short file that nearly all changes, its old text the file as read, so it fails rather than undo a change made since. Reread it only after an edit misses or reports lines its format rewrote.

### 5. Validate

Call `pipelex_draft_validate` on the whole bundle, as in step 1. **Recheck every input's `role`, since writing one can change another's**: state any now wrong and validate again. Only then add the hints the readings call for, and revalidate. The bar is the baseline restored: `is_valid: true`, the same `is_runnable` and `pending_signatures`. **Report a valid verdict's `warnings`**, and read [template files](../shared/writing-mthds-docgen.md#template-files) before acting on a `pipelex.docgen.template_warning`. On `is_valid: false`, fix from `errors[]` and validate again. **If the errors refuse meaning keys as `Extra inputs are not permitted`, or an option, outcome or slot table as `Input should be a valid string`, the platform predates MTHDS 9.2.0** (11.2.0 for `action`, pipe `hints`, `file_formats`): remove each key they name, turn each refused table back into its string form, validate again, and say what was left out. **If two focused fixes do not restore the baseline, or a call after writing still returns no verdict after its retry, restore the retained contents and report the failure.**

### 6. Report

Say briefly what each site now carries and what was left out and why: a refused key, a verdict field the output lacks, a result line waiting on a manifest.

**Unless `pipelex-design` or `pipelex-edit` invoked this pass after their own verdict** (their reports give the notice after it and show the draft), end with it, then show the draft:

**Every write and edit landed in the method's draft as it was made, so there is nothing to save.** **Never publish on your own**: `pipelex_publish_method` makes the draft the version every caller of the bare id runs, so call it only when the user asks to publish.

**Once the verdict is runnable, show the draft now, whether or not the user asked to try it**, and before any publish or code the same request asked for, which come next, as `pipelex-build`'s steps 4 and 5 say. Call `pipelex_show_method` with `method_id: "mt_…@draft"`, which draws its graph and the run form, send the user to the form, then publish or make the code if asked to, and only then stop: the user starts the run from it, so never start one yourself, and never list or ask for the inputs. Where none is drawn, offer the run; [`pipelex-run`](../pipelex-run/SKILL.md) makes it on a yes. **Only now give the method's Studio link**, `editor_url`.

## Stops

| Condition | Do this |
|---|---|
| `is_valid: false` at the baseline | write nothing: report the verdict and point to `pipelex-design` |
| `status: "error"`, `domain: "input"` | fix the call |
| any other `status: "error"` | report it, after one retry when its `retry` is `"yes"`; after a write, restore the retained contents first |
| the meaning seems to need a new field, input, pipe or type | leave that site, finish the rest, and offer `pipelex-design` in the report |

## References

- [writing-mthds.md, section 12](../shared/writing-mthds-meaning.md#12-meaning-what-a-method-tells-people): before writing a meaning key.
- [shapes.md](references/shapes.md): before choosing the meaning.
