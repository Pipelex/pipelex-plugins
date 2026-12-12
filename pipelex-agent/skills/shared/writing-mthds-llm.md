# MTHDS Language Reference: PipeLLM and model references

One part of the [MTHDS Language Reference](writing-mthds.md), whose index lists every part.

## 6. Pipe Type Reference

### PipeLLM — generate text or structured output via an LLM

```toml
[pipe.summarize]
type        = "PipeLLM"
description = "Summarize a document"
inputs      = { document = "Document" }
output      = "Summary"
prompt      = """
Summarize the following document:

@document
"""
# system_prompt = "You are a careful summarizer."   # optional, overrides bundle-level
# model = "$writing-factual"                        # optional
```

**Type-specific fields:** `prompt` (almost always required), `system_prompt` (optional), `model` (optional).

**Multi-output:** `output = "Idea[3]"` (exactly 3), `output = "Idea[]"` (variable).

**Vision:** put an `Image` in `inputs` and reference it as `$image` or `@image` in the prompt.

**No hearing:** a prompt or a system prompt reading an `Audio`, on its own or inside a structure, is refused as `method.schema_violation`, here and in every other pipe whose template a model reads. Transcribe it with a `PipeTranscribe` and read the transcript. A text field of the recording, such as `$recording.title`, is fine. A `PipeLLM` produces no `Audio` either: a `PipeSpeechGen` does.

### Model references

Every pipe with a `model` field (`PipeLLM`, `PipeExtract`, `PipeSearch`, `PipeImgGen`, `PipeTranscribe`, `PipeSpeechGen`, `PipeJudge`, `PipeDocGen`) takes a reference of one of four kinds, told apart by its sigil:

| Kind | Sigil | Example | What it names |
|---|---|---|---|
| Preset | `$` | `$writing-factual` | a model with the settings suited to a kind of task; the kind to prefer |
| Alias | `@` | `@default-text-from-pdf` | a stable name the deployment points at one model |
| Waterfall | `~` | `~<name>` | fallback models, tried in order |
| Handle | none | `<handle>` | one model, by its own name |

On a `PipeLLM`, `model` may instead be an inline table of settings, whose `temperature` is required: `model = { model = "@default-general", temperature = 0.2 }`. The table's own `model` is an alias, a waterfall or a handle, never a preset. A `PipeSpeechGen` takes a table too, with `voice` and `speed` beside its `model`, all optional but `model`, and the pipe's own `voice` and `speed` override them; a `PipeTranscribe`'s table holds no setting but its `model`, so write a string there.

**Omit `model` unless the user asks for a model, a setting such as a temperature, or a kind of behaviour such as factual writing, or the step is a `PipeTranscribe` or a `PipeSpeechGen`**: the default is one the user's account can run, while a reference nobody asked for pins a model the account's gateway may refuse, which validation cannot see, so every run fails.

**A pipe whose input the default model cannot read names the model that can**, whether or not the user asked: a `PipeExtract` over a web page sets `model = "@default-extract-web-page"`, and a `PipeTranscribe` over recordings made on phones or in browsers sets `model = "$transcribe-any-format"`, as their sections say. Validation cannot see this one either, since it never knows what a `Document` or an `Audio` will hold.

**A `PipeTranscribe` and a `PipeSpeechGen` name their model preset, whether or not the user asked**, because no default is promised for either kind: the open runtime's own deck has none, so on a runner the user hosts a step that names no `model` fails validation ("The step names no speech_gen model, and the deployment names no default for that kind."), while the presets run unchanged on Pipelex's hosted platform. Write `$transcribe-speakers` for recordings in WAV, MP3, FLAC, Ogg, AIFF or CAF, `$transcribe-any-format` for recordings made on phones or in browsers, `$speech-narration` for an English text and `$speech-narration-fr` for a French one, as their sections say. Leave the `model` out only when the user said the method runs only on a deployment they named that has a default for that kind, such as Pipelex's hosted platform; a method the user will validate or run on their own machine, or whose runner nobody named, gets the preset.

**Look a reference up before writing it**, with the `pipelex_list_models` tool. It reads the deck, the presets, aliases and waterfalls the runner serves, by category: `llm` for a `PipeLLM`, `extract` for a `PipeExtract`, `img_gen` for a `PipeImgGen`, `search` for a `PipeSearch`, `transcription` for a `PipeTranscribe`, `speech_gen` for a `PipeSpeechGen` and `judgment` for a `PipeJudge`. A `PipeDocGen`'s document engine is only ever checked, with `doc_gen`, since the listing holds no document engines. It spends no credit.

- **A kind of behaviour**: list the pipe's category and write the preset whose name fits it, saying which one you chose.
- **A model or a reference the user typed**: check it, passing it as `reference` with the pipe's `category`, and act on the first of these that fits the answer. On `resolved`, write it, unless its match in that category has a `null` `resolves_to`: say that it reaches no model the runner can call now, so a run through it fails after validation passes, and write it only if the user still wants it. When `other_kinds` holds the same name under another sigil (`$best-gpt` exists as `@best-gpt`), write that one and say so. When `other_categories` is non-empty, the reference serves another kind of pipe: say so rather than write it on this one. On `not_found`, offer the `suggestions` and write only what the user picks.
- **A model and a setting**: the setting needs an inline table, whose model must answer `resolved`, reach a model and not be a preset. When the model the user named falls short, say so and offer the choice between the setting on an alias the deck lists and the model without the setting, written as the bullet above allows.
- **A setting but no model**: offer the category's presets, which carry settings for a kind of task, or put the setting in an inline table on an alias the deck lists. Never invent a handle.

**Validation never looks inside an inline table**: a reference there that does not resolve, or reaches no model, fails only when a run reaches the pipe, after credit is spent, so write one only once `pipelex_list_models` answers `resolved` for a reference that is not a preset and reaches a model.

**The deck is what the runner can serve, not what the account may use**: a gateway can still refuse a listed model when a run starts, after the method validated. A listed model is no promise, and leaving `model` out stays the safest choice, but on a `PipeTranscribe` or a `PipeSpeechGen`, which name their preset as above.

**Without `pipelex_list_models`**, nothing can be looked up, and the same holds for one pipe when the tool refuses its category. Write a model or a reference the user typed only as a pipe's `model` string, where `pipelex_draft_validate` checks it, and never in an inline table, which nothing would check: a setting asked with it is left out, and you say so. When the user named no model, offer a preset this reference names, or ask which model, and never invent a reference.
