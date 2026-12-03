---
name: pipelex-explain
description: Explain an MTHDS method in plain language — its contract, its flow, and every pipe in it. Use when the user says "what does this pipeline do?", "explain this workflow", "explain this method", "walk me through this .mthds file", "describe the flow", "how does this work?", or wants to understand an existing MTHDS method. Takes a bundle directory, a single file, a registered method's catalog id (mt_…) — whose stored source it reads — or a published method's address, explained at the level of its contract. It changes nothing in the method — the explanation stays in the conversation, and the one file it leaves is the flowchart page the workshop writes beside a bundle on disk.
allowed-tools:
  - Read
  - Grep
  - Glob
  - mcp__plugin_pipelex_pipelex__mthds_validate
  - mcp__plugin_pipelex_pipelex__mthds_inputs_template
  - mcp__plugin_pipelex_pipelex__mthds_get_method
---

# Explain an MTHDS method

Read a method and say what it does, in plain language. Reading costs nothing and changes nothing in the method, so there is no confirmation to ask for. It takes:

- **A bundle directory**: every `.mthds` file beneath it outside `runs/`, read as one library. A single file is the same job with one file in it.
- **A registered method's catalog id** (`mt_…`): the user's own organization's method, so its source is read and explained exactly as a bundle on disk is — the draft for a bare id or `mt_…@draft`, version n for `mt_…@<n>`.
- **A published address** (`github.com/<owner>/<repo>[/<selector>][@<tag>]`): explained at the level of its contract, through the workshop; the source stays in the repository it names. **An address with no `@<tag>` floats**: it resolves to the default branch's head, so the same question can get a different answer tomorrow. Accept it, and say so in one line.

## Requirements — the workshop is optional here

- **A bundle directory needs no tool at all**: it is explained from its source, and `mthds_validate`, when present, adds the verdict line. Never refuse to explain a local bundle because the workshop is not connected.
- **A catalog id or a published address needs the workshop**, since nothing of it is on disk. Where `mthds_get_method` is absent while the other tools answer, an id is explained at contract level, as an address is, and the explanation says which reading it is: a narrower explanation, not a stop.
- **If the workshop is absent from this session**, the Pipelex MCP server isn't connected: STOP, and tell the user in one line what [the connection reference](../shared/credentials.md#the-tool-is-absent) says for Claude Code. That stop is only for a target that lives on the platform — a bundle directory on disk is still explained from its source, with the verdict line left out.
- **If a call returns a problem in the `account` domain, or `client.unreachable`** (missing or rejected `PIPELEX_API_KEY`, unreachable API), STOP the same way and relay its `next_step` verbatim; when it is about the key, read [where the key comes from](../shared/credentials.md#where-the-key-comes-from) before saying anything more. Same scope: on a local bundle such a problem costs the verdict line and nothing else — carry on and say it was not checked.

## Guards

- **This skill writes nothing of its own.** It saves no document and changes nothing in the bundle, not even when asked to "document" the method; the one file it leaves is the workshop's method graph page (step 3). The explanation stays in the conversation; a user who wants it written down is told that `/pipelex-design` and `/pipelex-edit` own the bundle, and the rest is theirs to paste.

## Steps

### 1. Read the whole library

For a bundle, read every `.mthds` file beneath the directory, not the root alone, and none under `runs/`, which holds a run's artifacts. They are one method: a concept declared in one file is used in another, and a pipe's implementation often sits in another file than the `PipeSignature` that declared it. **Read them all before saying anything about any of them.**

**For a catalog id or a published address, read [not-on-disk.md](references/not-on-disk.md) before the first call on it.** **Say which content you explained**, the draft or version n, as the result's `version` says. An id's source comes from `mthds_get_method` with the `method_id` and **no `output_dir`**: with one, the same tool writes the sources and a link file to disk, which is `/pipelex-catalog`'s gesture and never this one's. Do not pass it, not even to a temporary directory.

### 2. Resolve every signature before calling it pending

A `PipeSignature` is **pending only when no concrete pipe of the same code exists anywhere in the files you read.** A satisfied header is construction scaffolding that signature-driven design leaves behind: explain that pipe through its implementation; only an unsatisfied signature is a contract not built yet. **When the workshop answered, its `pending_signatures` is the authority**: where your reading disagrees, say so and give the tool's list, since a file was missed or a code is spelled two ways.

### 3. The verdict, when the workshop is there

One `mthds_validate` call on the bundle directory. Pass the bundle directory as `method_dir`: the workshop sends its `.mthds` files and the templates their steps name, listed in `files_sent`. It refuses one outside **its own** working directory; relaunching the harness from a directory holding the bundle cures that. Inline `files` (the bundle's `.mthds` files outside `runs/`, root file first, as `{content, uri}`) are the fallback for a bundle with no template file; **for a templated one, stop and ask for that relaunch**. A workshop whose tools lack `method_dir`, or answer it *Provide MTHDS files*, is older: read [the reference](../shared/writing-mthds.md#template-files) first. **From a folder, explain the `.mthds` files in `files_sent`, naming any you read that it leaves out.** **A single file goes as `files` instead**, its `{path}` and then those of the templates its steps name: its folder may hold other methods. The call adds two things to the explanation: the **verdict line** (whether it is valid, whether it is runnable, what is still pending) and, when the verdict carries a `main_pipe`, the **main pipe's typed signature**: its namespaced ref, each declared input with its concept and whether it is required, and the concept it produces. Into the method's directory the workshop also writes its flowchart as `method-graph.html`, rewritten on every validation, and reports it as `graph_page`. **Report a valid verdict's `warnings`**, and read [template files](../shared/writing-mthds.md#template-files) before acting on a `pipelex.docgen.template_warning`.

Without the tool, explain from the source and **say the verdict was not checked**. Your own reading of the source is not a guess: the pipe types, the concepts and step 2's backlog are yours to state, saying whose reading it is. But do not present a validation verdict, a typed signature or a pending list as the workshop's when the workshop did not answer, and do not guess at validity. **On a target that is not on disk there is no such fallback.**

### 4. Open with what the method *is*

Say first whether it is **complete** or a **scaffold with a backlog**, from step 2 and the verdict when there is one, **and, when the verdict wrote the graph page, its path in the same opening lines, never at the end**, even in an explanation written for someone else to read. Then, in order: its **purpose**, in one sentence in the user's terms rather than the bundle's; its **inputs**, each with its concept and what it actually carries; its **output**, the concept it produces and what is in it; **the flow** (step 5); the **custom concepts** it defines, not the native ones it uses; and **the backlog**, when there is one: each unsatisfied signature, by code, with the contract it promises.

### 5. The flow: the root first, then one passage per module

**When the verdict carries `graph_page.written: true`, give the page's `path` before the text flow**, for a browser to open. Pass on a new page's note that a project under git may want to ignore it. A `graph_page.error` gets one line, and the verdict stands.

**The root file gives the contract and the top-level flow**, then **one passage per module file**, each named by its file; a one-file method gets one passage, the simple case and not a missing structure. Trace the flow from the main pipe, reading the controllers in their own terms:

| Pipe | How to read it |
|---|---|
| `PipeSequence` | follow `steps` in order; a step with `batch_over` and `batch_as` runs its pipe once per item, a dotted `batch_over` over the list at that path; a step with `from` runs no pipe and hands the value at that path, a field or the whole value renamed, to later steps under its `result` |
| `PipeBatch` | name `input_list_name` and `input_item_name`, then explain the `branch_pipe_code` pipe once |
| `PipeParallel` | list the branches and say what is combined at the end |
| `PipeCondition` | map each condition to the pipe it routes to |

Name every pipe with its type; the leaves are where the method does something: `PipeLLM` generates text or a structured output, `PipeExtract` pulls pages out of a document or image, `PipeStructure` reads a spreadsheet's rows with no model, or has one structure a text, `PipeSearch` searches the web, `PipeImgGen` generates images, `PipeTranscribe` transcribes a recording, `PipeSpeechGen` speaks a text, `PipeCompose` templates or constructs an output without a model, `PipeDocGen` prints earlier results as a PDF or an Office file without one either, and `PipeFunc` calls a Python function of the method's folder. Point out a `PipeCompose` or a `PipeDocGen` by name when you meet one: it looks like a model step and is not one, so a reader who assumes every leaf costs inference misjudges the method's cost and failure modes. For a **`PipeFunc`**, name the pipe and its `function_name`, and say: **`PipeFunc` is experimental on the hosted plane.** Its Python runs in a sandbox with no network access, and the feature is still in development, so a method that validates can still fail when it runs. A fix, if one is wanted, is `/pipelex-edit`'s or `/pipelex-design`'s.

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
| the workshop is absent, on a local bundle | explain from the source and say the verdict was not checked |
| the workshop is absent, on an id or an address | stop per the Requirements: there is nothing to read |
| `mthds_get_method` is absent while the other tools answer | explain the id at contract level, say the source was not read, and name the cause [not-on-disk.md](references/not-on-disk.md) gives |
| an id's source comes back `truncated` | name the files you could not read and say the explanation is partial. Never describe a withheld file's pipes as absent. |
| an id is refused | give the tool's answer: an unknown id (`pipelex.catalog.not_found`) and an empty stored source (`method.package_invalid`) are different answers, and an empty one is somebody's draft, not a wrong id |
| a selector call answers a no-verdict problem | report its `detail` and `next_step` verbatim; hosted address and id resolution is not live everywhere yet |
| a **local bundle** does not validate | explain it anyway from the source, say what the verdict was, and route a fix to `/pipelex-edit` or `/pipelex-design` |
| a **catalog id** does not validate | explain it from the source read above with its `errors[]` beside it, and say the fix is not on this disk |
| a published **address** does not validate | report its `errors[]` and stop: there is no source to explain, and the fix is upstream |
| the verdict carries no `main_pipe` | say so, and which cause the tool's message points to: the method settles no entry pipe, the contract did not come back whole, or the workshop predates the field. Do not reconstruct a signature from the input template. |
| the user wants the method changed, or a saved method's files on disk | route: `/pipelex-edit` for a contract-preserving fix, `/pipelex-design` for a structural one, `/pipelex-catalog` to bring a saved method to disk |

## References

- [not-on-disk.md](references/not-on-disk.md): a catalog id or a published address, before the first call on it.
- [MTHDS reference](../shared/writing-mthds.md): a concept definition or a syntax question.
- [Native content types](../shared/native-content-types.md): what data flows through a pipe, such as the attributes a `Page` or an `Image` carries.
