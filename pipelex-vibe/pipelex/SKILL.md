---
name: "pipelex"
description: "Build, change, explain, try, run and publish AI methods with Pipelex, and make web apps around them, through the Pipelex MCP's pipelex_* tools. Use whenever the user mentions Pipelex, MTHDS or a .mthds file, names a method by its catalog id (mt_…) or a github.com address, asks to build, create, design, edit, fix, explain, organize, try, run or publish a method, to turn a workflow into a method, to make a web app, a method app, a website or any code around a method, to host or deploy a method on Mistral as a Mistral Workflow, with or without a web page for a team, to build a Mistral worker from a method, or to update that deployment, to prepare its inputs, to follow a run or get its results, or asks which methods they have. Read it before calling any pipelex_* tool."
---

# Build a method with Pipelex

**Works best with Mistral Large 4 at high effort.** On another model, say once that a method may take more rounds of fixing.

A method is a set of `.mthds` files that turn inputs into results with AI steps. It lives in the user's Pipelex organization as a **draft**, named by its catalog id (`mt_…`), which nobody runs by the bare id until it is published. This file opens the work, tries the method, publishes it and gets code made around it; the sub-skills in the folders beside it write and read it.

**This skill is a folder of several files, and this file is only its entry.** Each folder beside it holds a sub-skill in its own `SKILL.md`, and `shared/` holds the MTHDS language reference they all use. Open a file when a step names it, before doing that step, and never write a `.mthds` file from memory. A link is relative to the file that holds it: a sub-skill climbs one folder with `../` to reach this file or the reference in `shared/`.

**When the user only wants to run a method, follow a run or get its results, open [`pipelex-run`](pipelex-run/SKILL.md) now and follow it rather than this file**: a run takes only the run tools, which a runner's role is offered too, so the build tools this file requires below never stop a run. A request to change a method and run it stays here: make the change first, then try its draft (`mt_…@draft`) as step 3 says.

**When the user wants a method hosted on Mistral, as a Mistral Workflow with or without a web page, the projects for it built without deploying them, or such a deployment updated, open [`pipelex-mistral-deploy`](pipelex-mistral-deploy/SKILL.md) and follow it, never step 5.** When the request also builds or changes the method, do that first, through step 3, then open it. Asking for Mistral's models, or for a web app with no word of Mistral hosting, is no such request, and neither is deploying a project step 5 already made.

## Requirements

- **The Pipelex MCP's build tools** (`pipelex_create_method`, `pipelex_draft_write`, `pipelex_draft_validate` and the rest) are required to build or change a method, or to make code around one: nothing here does either without them.
- **If the user wants a method built or changed, or, when you have a shell, code made around one, and the Pipelex MCP's build tools are absent from this session**, STOP. When `pipelex_list_methods` is there, the user is signed in with a runner's role, which runs methods and builds none: tell them in one line that building takes a member's role, which an admin of their organization gives. Otherwise the Pipelex MCP isn't connected: tell the user in one line to connect Pipelex and sign in, on Vibe's Connectors page, then ask again.
- **If a call returns a problem in the `account` domain, or `client.unreachable`**, STOP the same way and relay its `next_step` verbatim.
- **To change part of a file after its first write, use `pipelex_draft_edit` rather than rewriting the whole file**, unless a step of this skill writes it whole on purpose, as a swap or a restore does; grow a method by several modest files rather than one large one: a host may refuse a large tool input.
- **A bare `403 Forbidden` page answering a write is the host refusing styled HTML, never a sign-in problem.** **Never strip that markup from content the method or the user already held**: stop and say so; [branded-documents.md](shared/branded-documents.md) says when you may.
- **Never mix these tools with the Pipelex Code plugin's tools**, which may be signed in to another organization.
- **Give the Studio link once, never mid-build**, even if a tool asks.
- **The method's files live in its draft, not on a disk**: list, read, search, write, edit and delete them only with `pipelex_draft_list`, `pipelex_draft_read`, `pipelex_draft_search`, `pipelex_draft_write`, `pipelex_draft_edit` and `pipelex_draft_delete`, each taking the method's catalog id (`mt_…`) as `method_id`, and name each file by its tree path from the method's root (`main.mthds`, `inputs.json`, `templates/letter.html`). Where this skill says to read, write, edit or search a file of the bundle, use them: the bundle directory is the method's root. **Each write or edit checks the file and returns the verdict on the whole method**, and lands in the draft at once, with no save to make.

## Guards

- **Never publish on your own**: `pipelex_publish_method` makes the draft the version every caller of the bare id runs, so call it only when the user asks to publish.
- **Never start a run where the run form is shown**: the user's click on Run is the approval to spend inference credit, and a run of yours beside it would run the method twice.

## Process

### 1. Open the method

- **An id the user gives** (`mt_…`): work on that method's draft.
- **A method named without its id**, to show, change or run: call `pipelex_list_methods`, which lists drafts too, choose by name and description, and ask only when several fit.
- **A new method**: a request to build a method creates a new one, even when the catalog holds a similar method. Once the user wants one built, never for a question, call `pipelex_create_method` with the name the user gave it, if they gave one, and otherwise with no name, so the method holds its placeholder until it is named. It returns the method's `mt_…` id.
- **Only code around a method that exists**, such as a web app, with no change to the method: find its id as above, then go straight to step 5. When the request also changes the method, make the change first, through steps 2 and 3.

**Name each method this conversation created, once**: as soon as what it does is settled, after the user has answered any question you asked and before its first file is written, call `pipelex_propose_method_name` with its `method_id` and a short name, in the language the user writes in, that says what it does as a person would title it ("Supplier invoice checker", not "invoice_checker" or "My method"). **Never call it on a method that already holds a bundle or was created under the user's own name, and never twice on one method**. Whatever it answers, carry on, and leave the name out of your closing message.

### 2. Write it

Open the sub-skill for the work and follow it:

| The user wants | Open |
|---|---|
| a new method, or a step added, removed or rewired | `pipelex-design/SKILL.md` |
| a prompt, a model or a name changed | `pipelex-edit/SKILL.md` |
| its form, result and run's wording | `pipelex-meaning/SKILL.md` |
| its files regrouped | `pipelex-organize/SKILL.md` |
| to know what it does | `pipelex-explain/SKILL.md` |
| sample inputs to try it with | `pipelex-inputs/SKILL.md` |
| to run it, a published method or a ready-made one, or to get a run's results or files | `pipelex-run/SKILL.md` |
| to host it on Mistral, build the projects for that, or update it there | `pipelex-mistral-deploy/SKILL.md` |

Read the verdict each write returns and fix the method before going on; `pipelex_draft_validate` gives the verdict on the whole draft again when you need it. A file the user attached to this conversation is read here as text and never becomes a file of the method; it reaches a run only as step 3 says.

### 3. Try it

Every finished build or change ends here. Once the verdict is valid and runnable and the meaning pass is done, call `pipelex_show_method` with `method_id: "mt_…@draft"`, whether or not the user asked to try it: it shows the method's graph and the run form, prefilled from the draft's `inputs.json` when it holds the inputs. **Point the user to the form**; never list or ask for the inputs yourself. The user gives the files there and starts the run. **Only now give the method's Studio link**, the `editor_url` its tools returned.

This host draws the form on every show, so never show the draft again to get it. **When the user says they see no form**, point them to the method in the Pipelex Studio, which runs it too.

When the same request asked for code around the method, go on to step 5 after this show, and after the publish if it asked for one too.

### 4. Publish, when the user asks

Publish the draft the user saw: when no `pipelex_show_method` of `mt_…@draft` came after its last write, show it first, as step 3 does. Then call `pipelex_publish_method` with the method's id and the `draft_updated_at` that show returned. It answers `published`, `unchanged` or `refused` with its reason: report it as given. **A refusal as `pipelex.catalog.update_conflict` means the draft changed since that show and nothing was published: show it again, and publish only on the user's word again.** A host that asks the user to confirm this call is right to. When the same request asked for code around the method, go on to step 5.

### 5. Make code around it, when the user asks

A method to host on Mistral, or a Mistral worker to build from one, is [`pipelex-mistral-deploy`](pipelex-mistral-deploy/SKILL.md)'s, not this step's.

**A shell that cannot install npm packages or reach the network counts as no shell here.** When the user wants a web app, a method app, a website or other code around the method, and you have a shell of your own, call `pipelex_prepare_code` with the method's id. **Run the `command` it returns in your shell, exactly as given**, and **when your shell refuses the packages or the network, stop**: do only what the last paragraph of this step says. Otherwise follow the `guidance` beside it, which says what to tell the user. **On any other failure, fix what the guidance or the command's output says how to fix, run the command once more, and if it still fails, stop the same way.** On a problem from the tool, follow its `next_step`. The command makes a TypeScript web project, which you then change as the user asks; when they want another kind of code, say so before you call.

**Never publish on your own to get the code, and never prepare the draft unless the user chose it.** The bare id prepares the latest published version, without the draft's later changes, and `mt_…@draft` the draft. When the method was never published, or you know its draft changed since, ask which the user wants, unless they already said: publish first, as step 4 does, or the draft. **When you cannot tell whether the draft changed, prepare the bare id and tell the user which version the project calls**, the `method_id` the tool returned, and that any later change of the draft is left out until they publish it and you prepare the code again.

**Without a shell, or when `pipelex_prepare_code` is not among your tools**, tell the user that you cannot make the code here, name both other ways, the Pipelex Studio and, for someone who works with a coding agent on their own machine, the Pipelex Code plugin, and stop. **Never write a page, an app or a script of your own in place of the project, nor anything that takes the user's Pipelex key.**

## Stops

| Condition | Do this |
|---|---|
| a write or the creation is refused for the user's role | say their role in the organization cannot change methods, and stop |
| the same construct fails twice after your fix | show the user the verdict instead of thrashing |
| the user wants a command run on the method's files, or a file made for it, such as a Word, Excel or PowerPoint template | say nothing here runs a command on the method or makes a file for it, and that the Pipelex Studio takes a template file; code around the method is step 5's |
| the user wants a styled or branded document: colours, fonts, a page size, CSS | say a styled document cannot be built through this connector yet and that the Pipelex Studio builds one; offer the plain version |
