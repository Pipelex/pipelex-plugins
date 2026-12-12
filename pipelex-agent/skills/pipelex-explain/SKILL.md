---
name: pipelex-explain
description: Explain an MTHDS method in plain language — its contract, its flow, and every pipe in it. Use when the user says "what does this pipeline do?", "explain this workflow", "explain this method", "walk me through this .mthds file", "describe the flow", "how does this work?", or wants to understand an existing MTHDS method. Takes a method's catalog id (mt_…), whose draft it reads. It changes nothing in the method and leaves no file, the explanation staying in the conversation.
---

# Explain an MTHDS method

Read a method and say what it does, in plain language. Reading costs and changes nothing, so there is no confirmation to ask for. It takes:

- **A method's catalog id** (`mt_…`), the one this conversation opened or any other of the user's organization: its draft, every `.mthds` file of its tree outside `runs/`, read as one library.
- **A published version** (`mt_…@<n>`) **or a published address** (`github.com/…`): its contract alone, never its source, as [not-on-disk.md](references/not-on-disk.md) says.

## Requirements

- **`pipelex_draft_validate`** adds the verdict line, and **`pipelex_show_method`** shows a published version's or address's contract.
- **If the tool is absent from this session**, STOP. When `pipelex_list_methods` is there, the user is signed in with a runner's role, which runs methods and builds none: tell them in one line that building takes a member's role, which an admin of their organization gives. Otherwise the Pipelex MCP isn't connected: tell the user in one line to connect Pipelex and sign in, on the plugin's page in their host's settings, then ask again.
- **If a call returns a problem in the `account` domain, or `client.unreachable`**, STOP the same way and relay its `next_step` verbatim.
- **Never mix these tools with the Pipelex Code plugin's tools**, which may be signed in to another organization.
- **Give the Studio link once, the first time a method opens in this conversation**: the user can follow the method there.
- **The method's files live in its draft, not on a disk**: list, read and search them only with `pipelex_draft_list`, `pipelex_draft_read` and `pipelex_draft_search`, each taking the method's catalog id (`mt_…`) as `method_id`, and name each file by its tree path from the method's root (`main.mthds`, `inputs.json`, `templates/letter.html`). Where this skill says to read or search a file of the bundle, use them: the bundle directory is the method's root.

## Guards

- **This skill writes nothing of its own.** It saves no document and changes nothing in the bundle, not even when asked to "document" the method; it leaves no file. The explanation stays in the conversation; a user who wants it written down is told that `pipelex-design` and `pipelex-edit` own the bundle, and the rest is theirs to paste.

## Steps

### 1. Read the whole library

List the method's files and read every `.mthds` file of its tree, not the root alone, and none under `runs/`, which holds a run's artifacts. They are one method: a concept declared in one file is used in another, and a pipe's implementation often sits in another file than the `PipeSignature` that declared it. **Read them all before saying anything about any of them.**

**For a published version (`mt_…@<n>`) or a published address, read [not-on-disk.md](references/not-on-disk.md) before saying anything about it.** **Say which content you explained**: an id's draft, read with the tools above.

### 2. Resolve every signature before calling it pending

A `PipeSignature` is **pending only when no concrete pipe of the same code exists anywhere in the files you read.** A satisfied header is construction scaffolding that signature-driven design leaves behind: explain that pipe through its implementation; only an unsatisfied signature is a contract not built yet. **When `pipelex_draft_validate` answered, its `pending_signatures` is the authority**: where your reading disagrees, say so and give the tool's list, since a file was missed or a code is spelled two ways.

### 3. The verdict

One `pipelex_draft_validate` call on the method. Pass the method's catalog id (`mt_…`) as `method_id`, and nothing else: the tool reads the method's draft, its whole tree, and lists the `.mthds` files it sent in `files_sent` by their tree paths. Nothing here is relaunched: never ask the user to relaunch, restart or refresh anything. **Explain the `.mthds` files in `files_sent`, naming any you read that it leaves out.** The call adds two things to the explanation: the **verdict line** (whether it is valid, whether it is runnable, what is still pending) and, when the verdict carries a `main_pipe`, the **main pipe's typed signature**: its namespaced ref, each declared input with its concept and whether it is required, and the concept it produces. **Report a valid verdict's `warnings`**, and read [template files](../shared/writing-mthds-docgen.md#template-files) before acting on a `pipelex.docgen.template_warning`.

### 4. Open with what the method *is*

Say first whether it is **complete** or a **scaffold with a backlog**, from step 2 and the verdict when there is one. Then, in order: its **purpose**, in one sentence in the user's terms rather than the bundle's; its **inputs**, each with its concept and what it actually carries; its **output**, the concept it produces and what is in it; **the flow** (step 5); the **custom concepts** it defines, not the native ones it uses; and **the backlog**, when there is one: each unsatisfied signature, by code, with the contract it promises.

### 5. The flow: the root first, then one passage per module

**There is no graph page here**: the verdict carries no `graph_page`, so give the flow as text; `pipelex_show_method` draws the graph beside the run form when it shows the draft.

**The root file gives the contract and the top-level flow**, then **one passage per module file**, each named by its file; a one-file method gets one passage, the simple case and not a missing structure. Trace the flow from the main pipe, reading the controllers in their own terms:

| Pipe | How to read it |
|---|---|
| `PipeSequence` | follow `steps` in order; a step with `batch_over` and `batch_as` runs its pipe once per item, a dotted `batch_over` over the list at that path; a step with `from` runs no pipe and hands the value at that path, a field or the whole value renamed, to later steps under its `result` |
| `PipeBatch` | name `input_list_name` and `input_item_name`, then explain the `branch_pipe_code` pipe once |
| `PipeParallel` | list the branches and say what is combined at the end |
| `PipeCondition` | map each condition to the pipe it routes to |

Name every pipe with its type; the leaves are where the method does something: `PipeLLM` generates text or a structured output, `PipeExtract` pulls pages out of a document or image, `PipeStructure` reads a spreadsheet's rows with no model, or has one structure a text, `PipeSearch` searches the web, `PipeImgGen` generates images, `PipeTranscribe` transcribes a recording, `PipeSpeechGen` speaks a text, `PipeCompose` templates or constructs an output without a model, `PipeDocGen` prints earlier results as a PDF or an Office file without one either, and `PipeFunc` calls a Python function of the method's folder. Point out a `PipeCompose` or a `PipeDocGen` by name when you meet one: it looks like a model step and is not one, so a reader who assumes every leaf costs inference misjudges the method's cost and failure modes. For a **`PipeFunc`**, name the pipe and its `function_name`, and say: **`PipeFunc` is experimental on the hosted plane.** Its Python runs in a sandbox with no network access, and the feature is still in development, so a method that validates can still fail when it runs. A fix, if one is wanted, is `pipelex-edit`'s or `pipelex-design`'s.

Where it helps, add a compact text diagram of the execution flow, adapted to the method's shape rather than forced into a line:

```
main_sequence
  1. step_one (PipeLLM) -> intermediate_result
  2. step_two (PipeExtract) -> final_output

Inputs: input_a, input_b
Output: final_output
```

## Stops

| Condition | Do this |
|---|---|
| the user asks for the explanation in a file | explain in the conversation, say this skill writes no document, and name the skill that does |
| an id is refused | give the tool's answer: an unknown id and another organization's read alike |
| the method does not validate | explain it anyway from the source, say what the verdict was, and route a fix to `pipelex-edit` or `pipelex-design` |
| the verdict carries no `main_pipe` | say so, and which cause the tool's message points to: the method settles no entry pipe, the contract did not come back whole. Do not reconstruct a signature from the input template. |
| the user wants the method changed | route: `pipelex-edit` for a contract-preserving fix, `pipelex-design` for a structural one |

## References

- [not-on-disk.md](references/not-on-disk.md): a published version or a published address, before saying anything about it.
- [MTHDS reference](../shared/writing-mthds.md): a concept definition or a syntax question.
- [Native content types](../shared/native-content-types.md): what data flows through a pipe, such as the attributes a `Page` or an `Image` carries.
