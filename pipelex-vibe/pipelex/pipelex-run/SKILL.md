---
name: pipelex-run
description: Run a Pipelex method and hand over what it made — a method's draft, a published version or address, or a ready-made method — in its run form where the host draws one, and in this conversation where it does not. Use when the user says "run this method", "run the draft", "run mt_abc123", "run github.com/Pipelex/methods/documents", "which ready-made methods are there", "how is that run going", "get the results of run X", or "give me the file it made". A run spends inference credit, so this skill never starts one nobody asked for.
---

# Run a method

This skill runs a method and hands over what it made: it shows the method in the run form where the host draws one, and runs it in this conversation where none is drawn, as in a terminal such as Claude Code's or Vibe Code's. It changes nothing in a method: creating or changing one starts in [`pipelex`](../SKILL.md).

## Requirements

- **`pipelex_show_method`, `pipelex_run` and `pipelex_run_results`** are required: they show the method and its inputs, start the run and read what it made.
- **If the run tools are absent from this session**, STOP. The Pipelex MCP isn't connected: tell the user in one line to connect Pipelex and sign in, on Vibe's Connectors page, then ask again. Never improvise a run id, a status or an output.
- **If a call returns a problem in the `account` domain, or `client.unreachable`**, STOP the same way and relay its `next_step` verbatim.
- **Never mix these tools with the Pipelex Code plugin's tools**, which may be signed in to another organization.
- **Give the Studio link once, the first time a method opens in this conversation**: the user can follow the method there.
- **`pipelex_list_methods`, `pipelex_list_templates`, `pipelex_list_files`, `pipelex_upload_link`, `pipelex_run_status` and `pipelex_file_links`** are optional: never stop for one. **`pipelex_upload_attachments`** is offered on ChatGPT alone.

## Guards

- **Never start a run nobody asked for**: `pipelex_run` spends inference credit.
- **Never call `pipelex_run` while the run form may be in use**: the user's click on Run there is the approval, and a run of yours beside it would run the method twice.

## Process

### 1. What to run

- **A draft**, `mt_…@draft`: what its last write holds. A runner's role runs no draft, and the tools refuse it saying so: relay that.
- **A published version**: a bare `mt_…` is the latest published version, `mt_…@<n>` version n. A bare id never published is refused as `pipelex.catalog.not_published`: say so, and offer its draft.
- **A published address**, `github.com/<owner>/<repo>[/<selector>][@<tag>]`, as `method_ref` and alone in every call, only when the user gives it. Without a tag it floats to the default branch's head: say so in one line, recommend a tag, and go on.
- **A method named without its id**: `pipelex_list_methods` with a word of its name as `query`; choose by name and description, and ask when several fit. **When none fits, or the user wants a ready-made method**: `pipelex_list_templates`, choosing by description. A template runs by its `method_id` like a published method, in the user's organization and on its credit, and takes a member's role: a runner is refused it.

**When two targets are in hand, ask which one is meant; never pick one yourself**: a run is paid.

**A method runs from its main pipe, and from no other: never pass a `pipe_ref` to `pipelex_show_method` or `pipelex_run`, and never offer a choice of pipe.** When the user names another pipe, say that the Pipelex MCP runs the method from its main pipe, and that making another pipe the main one changes the method's contract, a change to a draft that [`pipelex-design`](../pipelex-design/SKILL.md) makes.

### 2. Show it

Call `pipelex_show_method` with the target. It runs nothing and spends nothing. **Carry the `method_id` it returns into every later call**: a bare id comes back pinned to the version shown. When it is not runnable (`is_runnable: false`), report its `errors` and run nothing: a draft goes to [`pipelex-edit`](../pipelex-edit/SKILL.md), or to [`pipelex-design`](../pipelex-design/SKILL.md) for a structural fault, and a published method is not the user's to repair here.

Then do as its result says:

- **The form is drawn**: send the user to the form, and stop there: the user starts the run from it, so never start one yourself, and never list or ask for the inputs. Values the user types in chat, and a file attached to the conversation, go into the form.
- **This host draws the form on every show**: never show the method again to get the form or its inputs. **When the user says they see no form**, point them to the method in the Pipelex Studio, which runs it too.
- **No form is drawn**: step 3.

### 3. The inputs, in chat

Fill the template the show returned (`inputs`) in place, keeping its `{concept, content}` envelopes, and ask for each value by the label of its "What to ask the user" list, never by the input's name. For a draft, `pipelex_draft_inputs_template` with its `method_id` and `explicit: false` gives the template when the show gave none, and the draft's `inputs.json`, read with `pipelex_draft_read`, holds the test inputs the form would start from: offer them.

**A file input takes an `http(s)` URL or a `pipelex-storage://` address, never a path, a `data:` URL or the file's bytes.** Before asking for a file, read [team-files.md](../shared/team-files.md), since the team may hold it already, then [files-in-chat.md](references/files-in-chat.md): a link the user gives, a file on their device through `pipelex_upload_link`'s upload page, or on ChatGPT a file attached to the conversation through `pipelex_upload_attachments`.

### 4. Ask before the paid run

Say in one line the method and which version or address, the inputs and where each file comes from, and that the run spends inference credit. **Call `pipelex_run` only on the user's go-ahead in this conversation**: a request to run it that gave every input is one; inputs gathered over several turns end on that line and a question, and the run waits for the yes. **A version other than the one the user asked for, such as the latest in place of a missing `mt_…@<n>`, runs only on a yes of its own.** **When the user asked for a pipe other than the main one, the main pipe runs only on a yes of its own**, and the line names it.

> Running version 3 of `mt_abc123` on `nda.pdf`, which you uploaded, in French. This spends inference credit. Shall I start it?

### 5. Run it

Call `pipelex_run` with the `method_id` the show returned, or the `method_ref`, and the filled template as `inputs`. **Report the run id the moment it returns**, with the version it runs (`method_version`) or, for an address, its `method_provenance`: the address, its tag and the resolved commit. Give the run's page in the Pipelex Studio when the summary names it.

A start refused before it ran spent nothing: fix what the problem names with the user, and call again. **A problem whose `retry` is `outcome_unknown` may have started the run: never start it again before reading it**, with `pipelex_run_status` on the `pipeline_run_id` the problem carries; with none, tell the user a run may have started and ask before another.

### 6. Follow it

Call `pipelex_run_results` with the run id and `wait_seconds: 15`, again each time it answers `state: "running"`, at most four calls. **Never call `pipelex_run_status` before them**: each returns the results as soon as the run ends. Still running after the fourth: tell the user so, give the run's page and its id, and offer to check later. Then go on by its `state`: step 7 on `completed`, step 8 on `failed`.

### 7. Hand over what it made

On `completed`, relay the main output, `main_stuff`, in the user's words. When it was cut (`truncated: true`), say so, and read a part past the cap with `field`, a `$`-rooted path.

- **Pictures** (`image_candidates`): a picture a tool returns never reaches you on this host, so never call `pipelex_show_images`. **When the user asks to see one**, call `pipelex_file_links` with the run id and that picture's `image_candidates` reference as `uris`, never the run id alone, which links files nobody asked for, and hand back the picture's link with its file's name, for them to open; when the result says the output is nothing but pictures, link them at once, `image_candidates` as `uris`, ten a call, since they are the result.
- **Files the run made**: say what they are and offer their download links. **Call `pipelex_file_links` only when the user asks for them**: a link lets whoever holds it download the file. Give each link with its file's name, saying that it works for about fifteen minutes and asking again mints a fresh one. A call links ten files, and `next_offset` reaches the rest. The run's page is no download link.

### 8. A failed run

Relay its `failure` as the result words it: why it failed, what to do (`next_step`), whether running it again can help (`retry`), and the support line with the run id. Then route once, by its `domain`:

- `input`: ask again for the inputs at fault; a new run waits for the go-ahead.
- `method`: on a draft, a prompt, a model or a setting goes to [`pipelex-edit`](../pipelex-edit/SKILL.md) and a structure or a contract to [`pipelex-design`](../pipelex-design/SKILL.md); a published version, a template or an address is reported, since the method is not the user's to repair here.
- `runtime`, `account` or `operator`: relay its `next_step`.

**Never run it again with altered inputs to see what happens**: that spends credit on a guess.

## Follow a run

A run id alone, with nothing shown or started:

- **"how is run X going"** → `pipelex_run_status`, once: report its state and its progress line. **A `degraded` status is the last-known one: never call the run stuck or failed from it.**
- **"get the results of run X"** → step 6, which goes on by the run's `state`.
- **"give me its files"** → `pipelex_file_links`, as step 7 says.

Report an unknown run id in the tool's own words.

## Stops

| Condition | Do this |
|---|---|
| `pipelex.catalog.not_published` on a bare id | say no version is published; a builder may run `mt_…@draft`, so ask |
| a draft, an address or a template refused for the user's role (`auth.forbidden`) | relay the problem: their role runs the organization's own published versions only |
| `mt_…@<n>` not found | one the show pinned from a bare id: show it again by the bare id, as `next_step` says. One the user named: say so and offer the latest, which step 4 asks about |

## References

- [team-files.md](../shared/team-files.md): a file the team may hold, before asking for any file.
- [files-in-chat.md](references/files-in-chat.md): a link, a file on the user's device or a ChatGPT attachment, before asking for it.
