---
name: pipelex-meaning
description: Write a MTHDS method's meaning, the second pass of authoring, over a method that already validates — input roles and descriptions, the output's parts and its verdict, units, bounds, file formats, option labels, descriptions and tones, examples, the result line, and its steps' wording and hints — so its form, its result page and its runs read well. Use right after a method first validates, which /pipelex:pipelex-design and /pipelex:pipelex-edit hand off to by default, and whenever a method has no meaning yet, or the user says "add the meaning", "label the options", "mark the verdict", "word the run's steps", "make the form read better", "add meaning to mt_abc123". Takes a bundle directory or a catalog id (mt_…). Never changes what the method computes.
---

# Write a method's meaning

The second pass of authoring, after `/pipelex:pipelex-design` or `/pipelex:pipelex-edit` gave a valid method. It reads the whole method, adds what each value is, what part it plays and how a run reads, then validates again. **Meaning goes into the method before any taste goes into a layout**: written here, a fact serves the form, the result page, the flowchart, the API and the run history at once.

## Requirements

- **`mthds_validate`** is required: this pass ends only on a verdict.
- **If the tool is absent from this session**, the Pipelex MCP server isn't connected: STOP, and tell the user in one line what [the connection reference](../shared/credentials.md#the-tool-is-absent) says for Mistral Vibe. Do not touch the bundle files without validation available.
- **If a call returns a problem in the `account` domain, or `client.unreachable`** (missing or rejected `PIPELEX_API_KEY`, unreachable API), STOP the same way and relay its `next_step` verbatim; when it is about the key, read [where the key comes from](../shared/credentials.md#where-the-key-comes-from) before saying anything more. Never write meaning unvalidated.

## Guards

- **Add meaning, never change what the method computes.** This pass writes `hints`, slot tables with their descriptions, contract facts, option tables over the same values, `activity` and `action`, outcome tables, `output_filename` and a manifest's `result_line`. It never adds, removes or renames a pipe, a concept, a field or an input, and never changes a type, a value of `choices`, a prompt or a step. A change the meaning needs beyond that, such as a verdict field the output lacks, is `/pipelex:pipelex-design`'s: say so and offer it.
- **Keep the meaning the method already has**: write only where a site has none, and change meaning already there only when the user asks for that change or a change to the method made it stale (step 3).
- **A constraint narrows what the method accepts**: a bound, a length, a `pattern`, a `format` or `file_formats` refuses an input a caller could pass before, and on a field a model fills it fails a run whose output strays. Write one only where the user asks for it or the method states exactly that limit, such as a score from 1 to 5 or a quote "as a PDF", and name each in the report. `file_formats` lists every format stated and only formats the steps read, never where they are unknown or not all tokens, nor on a `PipeImgGen`'s picture, and on a concept only formats every use of it takes. `unit`, `aggregate`, `examples` and labels refuse nothing.
- **Never guess a tone from an option's words**: give one only where the option is plainly good or bad news to the person reading this method's result, and leave the others without.
- **An example's values, numbers too, stay out of the method**: an `examples` entry is a made-up value shaped like the real ones, never one taken from a file the user gave.
- **Never create a `METHODS.toml` for a result line**: its address and version are the user's.

## Process

### 1. Read the method and its baseline

**For a catalog id (`mt_…`) or a published address**, read [the catalog-id reference](../shared/catalog-id.md) before reading any file. **When several directories are linked to the method, ask which is the work; never choose.** **Never present a linked directory as the saved method's current content.**

Called by `/pipelex:pipelex-design` or `/pipelex:pipelex-edit` just after their final verdict, take that verdict as the baseline. Otherwise call `mthds_validate` on the bundle directory. Pass the bundle directory as `method_dir`: the workshop sends its `.mthds` files and the templates their steps name, listed in `files_sent`. It refuses one outside **its own** working directory; relaunching the harness from a directory holding the bundle cures that. Inline `files` (the bundle's `.mthds` files outside `runs/`, root file first, as `{content, uri}`) are the fallback for a bundle with no template file; **for a templated one, stop and ask for that relaunch**. A workshop whose tools lack `method_dir`, or answer it *Provide MTHDS files*, is older: read [the reference](../shared/writing-mthds.md#template-files) first. Record `is_valid`, `is_runnable` and the exact `pending_signatures`. **Never write meaning on a broken baseline**: a method that does not validate goes back to `/pipelex:pipelex-design` first.

Read every `.mthds` file outside `runs/`, and a `METHODS.toml` at the bundle's top if there is one, **from disk even when the method is already in your context**: a hook's format or a compaction may have moved it since. **Retain the original contents until the final verdict is restored.**

### 2. Know the keys and the shape

Read [section 12 of writing-mthds.md](../shared/writing-mthds.md#12-meaning-what-a-method-tells-people) before writing a key: the keys are closed sets, and one it does not name is refused. Then read [shapes.md](references/shapes.md) before choosing anything: its rule of thumb per method shape and per key, with examples.

### 3. Choose the meaning, site by site

**After a change to a method that already has meaning, write only what the change made stale**. A method has meaning once it carries a key of section 12 beyond pass 1's slot descriptions. Read the whole method still, but write only at the sites the change touched and those it made stale elsewhere, such as a result line or an `output_filename` naming a renamed or removed field or input, the subject role once another input is added, tones and labels once a verdict's options change. The change is the one the caller names. A request of the user's about meaning sets its own scope, and with neither, or on a method with no meaning yet, take the full pass.

Choose for every site in scope first, and write nothing yet:

- **The main pipe's inputs**: each as a slot table with its `description`, a `role`, and an `intent` where one of its words fits. On a file slot, `file_formats` as the guard allows. On a slot holding a plain value, its `unit`, a made-up `examples` value, labels on its existing `choices`, and a constraint only as the guard allows.
- **The output, and every record a person reads in it**: a `part` on its title, summary, verdict, headline figures, body and evidence; option tables with a `label`, a `description` where the label alone is unclear, and a `tone` as the guard allows; a `unit` on a number whose unit is fixed, and an `aggregate` only where the column adds up or averages.
- **The steps**: an `activity` on each step a run shows and each controller that groups them, in the present tense and the user's words ("Reading the invoices"), and beside it an `action` ("Read the invoices"); a pipe's `hints` only where they correct how the step would be read; labels on a `PipeCondition`'s outcomes; an `output_filename` on an operator that writes a file a person downloads.
- **The result line**: a labelled `verdict` part words it on its own. Write a `result_line` only when the line needs figures and a `METHODS.toml` is already there whose exports list its `main_pipe`; a save that sends the `.mthds` files alone leaves it out of the draft, which the report then says.
- A concept only the method's own steps read needs nothing more than pass 1 gave it.

### 4. Ask only what changes the page

Pick a default everywhere and say what you picked. Ask the user, in one message with your default beside each question, only where the answer is ambiguous **and** changes the page, never again what the user already answered or the method's meaning already says: which input is the subject rather than a reference or a setting, the tone of an option, the currency or unit of a number.

Once answered, **write every choice in as few calls as the files allow, never one site per call**. Gather a file's changes, then edit it once per table, with all that table's changes, or, for a short file whose tables nearly all change, write it whole, every other line kept as it was. Read the file again before each further edit: a format may have moved it.

### 5. Validate

Call `mthds_validate` once, on the whole bundle, as in step 1. The bar is the baseline restored: `is_valid: true`, the same `is_runnable` and the same `pending_signatures`. **Report a valid verdict's `warnings`**, and read [template files](../shared/writing-mthds.md#template-files) before acting on a `pipelex.docgen.template_warning`. On `is_valid: false`, fix from `errors[]` and validate again. **If the errors refuse meaning keys as `Extra inputs are not permitted`, or an option, outcome or slot table as `Input should be a valid string`, the platform predates MTHDS 9.2.0** (11.2.0 for `action`, pipe `hints`, `file_formats`): remove each key they name, turn each refused table back into its string form, validate again, and say what was left out. **If two focused fixes do not restore the baseline, or a call after writing still returns no verdict after its retry, restore the retained contents and report the failure.**

### 6. Report

Say in a few lines what each site now carries, every default you picked, and what was left out and why: a refused key, a verdict field the output lacks, a result line waiting on a manifest.

**Unless `/pipelex:pipelex-design` or `/pipelex:pipelex-edit` invoked this pass after their own verdict** (their reports give both notices after it), end with them:

1. Search the whole project, ignored files included, for `sources.json` files carrying `"generator": "pipelex-integrate"`, which sit beside each generated tree, never beside the bundle. Keep each one whose `sources` name a `.mthds` file this change rewrote, moved or removed, or whose `templates` name a template file it changed, **or whose `bundle_dir` holds a `.mthds` file this change created** — a new file is in no `sources` map, yet the call site loads every `.mthds` file under that directory. For each, say the generated types in that directory are now stale and offer `/pipelex:pipelex-integrate` to refresh them: it regenerates in place and touches the call site only if the types no longer fit it.
2. **Save the linked method's draft.** A `pipelex-method.json` beside the root `.mthds` file links this directory to a saved method, which lacks this change. Once this skill's own final verdict has proven the change, call `mthds_save_method` with the validated `.mthds` files as `{ path }`, root first, and the link's `method_id`, and nothing else: **no `name`, no `expected_updated_at`, no `python`, no `link_dir`**, and no template file — the workshop sends the link's token itself. Report it by name and id, with what the tool says `mt_…@draft` and the bare id now run, and its words on a link it could not write. With a `template_file`, say the catalog stores no template file yet: the draft reports it missing and runs only from this directory. **Never publish here: a publish is `/pipelex:pipelex-catalog`'s, on the user's request.** Leave the save to `/pipelex:pipelex-catalog`, saying the change is not saved, when the tool is absent or refuses, a problem in the `account` domain included, when the workshop will not read the path, or when this work changed a `PipeFunc`'s Python; never retry with a token or inline. No link file means there is nothing to save to. Never write or edit `pipelex-method.json`: it is the workshop's.

## Stops

| Condition | Do this |
|---|---|
| `is_valid: false` at the baseline | write nothing: report the verdict and point to `/pipelex:pipelex-design` |
| `status: "error"`, `domain: "input"` | fix the call |
| any other `status: "error"` | report it, after one retry when its `retry` is `"yes"`; after a write, restore the retained contents first |
| the meaning seems to need a new field, input, pipe or type | leave that site, finish the rest, and offer `/pipelex:pipelex-design` in the report |

## References

These references name a skill by its bare `/pipelex-<name>`; to the user, write it `/pipelex:pipelex-<name>`, the only name Mistral Vibe resolves.

- [writing-mthds.md, section 12](../shared/writing-mthds.md#12-meaning-what-a-method-tells-people): before writing a meaning key.
- [shapes.md](references/shapes.md): before choosing the meaning.
