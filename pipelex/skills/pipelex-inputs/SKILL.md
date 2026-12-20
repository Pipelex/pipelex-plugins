---
name: pipelex-inputs
description: Prepare a method's test inputs, the inputs.json of its draft. Use when user says "prepare inputs", "create inputs", "use my files", "generate test data", "make sample data", or wants inputs for trying a method — also when the user names one, e.g. "prepare inputs for mt_abc123".
---

# Prepare Inputs for MTHDS methods

The one entry point for a method's inputs, up to run-ready ones.

## Requirements

- **`pipelex_draft_inputs_template`** is required: never hand-derive the template from the `.mthds` source.
- **If the tool is absent from this session**, STOP. When `pipelex_list_methods` is there, the user is signed in with a runner's role, which runs methods and builds none: tell them in one line that building takes a member's role, which an admin of their organization gives. Otherwise the Pipelex MCP isn't connected: tell the user in one line to connect Pipelex and sign in, on the plugin's page in their host's settings, then ask again.
- **If a call returns a problem in the `account` domain, or `client.unreachable`**, STOP the same way and relay its `next_step` verbatim. Never silently improvise a template.
- **To change part of a file after its first write, use `pipelex_draft_edit` rather than rewriting the whole file**, unless a step of this skill writes it whole on purpose, as a swap or a restore does; grow a method by several modest files rather than one large one: a host may refuse a large tool input.
- **A bare `403 Forbidden` page answering a write is the host refusing styled HTML, never a sign-in problem.** **Never strip that markup from content the method or the user already held**: stop and say so; [branded-documents.md](../shared/branded-documents.md) says when you may.
- **Never mix these tools with the Pipelex Code plugin's tools**, which may be signed in to another organization.
- **Give the Studio link once, the first time a method opens in this conversation**: the user can follow the method there.
- **The method's files live in its draft, not on a disk**: list, read, search, write, edit and delete them only with `pipelex_draft_list`, `pipelex_draft_read`, `pipelex_draft_search`, `pipelex_draft_write`, `pipelex_draft_edit` and `pipelex_draft_delete`, each taking the method's catalog id (`mt_…`) as `method_id`, and name each file by its tree path from the method's root (`main.mthds`, `inputs.json`, `templates/letter.html`). Where this skill says to read, write, edit or search a file of the bundle, use them: the bundle directory is the method's root. **Each write or edit checks the file and returns the verdict on the whole method**, and lands in the draft at once, with no save to make.
- **`pipelex_list_methods`** and **`pipelex_list_files`** are optional: without the first, ask for a saved method's `mt_…` id.

## Mode

**Default**: automatic — name the strategy and the assumptions it rests on in one line, then carry it through to its own end, pausing only where a wrong guess would waste work. **Go interactive** when the user asks for it ("walk me through"), or when the table below lands on its no-signal row and there is somebody to ask who has not said "just do it": ask which values they have before filling anything (at the no-signal row, first whether they have values or want synthetic ones), and show the assembled set before saving it. **Either mode can turn into the other mid-run**: a question or correction makes the step interactive, a "go ahead" the rest automatic.

## Guards

- **The template is authoritative**: fill its values; never invent shapes it doesn't have.
- **A file input holds an `http(s)` URL or a `pipelex-storage://` address, never a path**: a file gets one only through the run form, or, where no form is drawn, as [`pipelex-run`](../pipelex-run/SKILL.md) says.
- **A share link to a private drive or workspace (Google Drive, OneDrive, SharePoint, Notion) is not a document**: a run fetches it without the user's sign-in, so download or export it first.

## Process

### 1. The target

**The method's draft, by its catalog id as `method_id`**: `<output_dir>` is the method's root, where `inputs.json` goes. **A published version (`mt_…@<n>`) or address**: nothing here templates it; say so in one line.

### 2. The template

Call **`pipelex_draft_inputs_template`** with one selector and **`explicit: false`**, **naming no pipe: the template is the main pipe's, the only one the run form and the Pipelex MCP run, so never offer a choice of pipe.** When the user names another pipe, say that the method runs from its main pipe, and that making another pipe the main one is a change to its contract that [`pipelex-design`](../pipelex-design/SKILL.md) makes. `status: "ok"` with `is_valid: true` returns the template in `inputs`; anything else is a stop.

### 3. The strategy

**A file or its values fill an input only when its role is a sample input**: read [file-roles.md](../shared/file-roles.md) before matching one whose role is unsettled. Then, in order:

| Signal | Strategy |
|---|---|
| Files or folders the user gives as sample inputs | **User data**, or **Mixed** if inputs remain unfilled |
| User says "test data" / "generate inputs" / "synthesize" / "fake data" / "sample data" | **Synthetic** |
| User says "template" / "schema" / "placeholder" / "what inputs does it need?" | **Template** |
| No clear signal (e.g. right after `pipelex-design`) | **Template**, then offer to populate |

- **Template**: replace each file-ish mock URL (an `https://` URL on a `.invalid` host) with `"<VARNAME-url>"`, show it, and offer synthetic values or the user's own. **A question about what the method needs is answered by showing the template, never by saving it.**
- **Synthetic**: fill each text, number and choice with made-up values shaped like the real ones. **A file input is never made up here**: nothing here makes or uploads a file, so leave it for the run form, where the user gives one, or where none is drawn for [`pipelex-run`](../pipelex-run/SKILL.md) to ask for, and say so.
- **User data**: a value the user gives fills its input as given. A file attached to this conversation reaches a run only as `pipelex-run` says: picked again in the run form, or, where no form is drawn, through the routes it names.
- **Mixed**: the user's values first, then synthetic values for what they leave empty.
- **The team's files**: read [team-files.md](../shared/team-files.md) before asking for a file, or for one named but not at hand.

### 4. Save

Fill the step 2 template in place, a composite native's fields included ([natives](../shared/native-content-types.md), [concepts](../shared/writing-mthds.md)), and save **that `inputs` object itself** as `inputs.json` at the method's root, once the user wants inputs saved, each input at the top level by its name: never the tool's whole answer, nor inside an `inputs` key. An input the signature cannot shape, such as a Dynamic one, keeps its `{concept, content}` envelope exactly as the template gives it.

**Never overwrite the values of an existing `inputs.json` unless the user asked to replace them**: it prefills the run form, so read it first, keep its value for every input the template still declares, and fill only what it lacks. A key the template no longer declares is not carried over: name it in the hand-over.

### 5. Hand over

Say what is ready, which placeholders are left, and which file inputs wait for the run. **Never start a run here**: a run spends inference credit, and the user starts it from the run form, or where none is drawn on a yes to the run `pipelex-run` makes in the conversation. **Once `inputs.json` is saved, show the draft again**, even when its form is already on screen, since a form drawn before the save is not prefilled: call `pipelex_show_method` with `method_id: "mt_…@draft"`, send the user to the form, and stop there. Where none is drawn, offer that run instead, and stop there.

## Stops

| Condition | Do this |
|---|---|
| template: `is_valid: false` | report `errors[]` and the summary; `pipelex-design` repairs the method first, then retry |
| template: `request.pipe_unspecified` | the method settles no single main pipe: say it must name one `main_pipe`, a change to its contract that `pipelex-design` makes, and save nothing. Report any other problem in the tool's words; another organization's id reads as a miss |
| `retry: "yes"` | report, and retry once |
