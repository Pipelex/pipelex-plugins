# MTHDS Language Reference: images, recordings and speech: PipeImgGen, PipeTranscribe and PipeSpeechGen

One part of the [MTHDS Language Reference](writing-mthds.md), whose index lists every part.

### PipeImgGen — generate images

```toml
[pipe.generate_image]
type         = "PipeImgGen"
description  = "Generate an image from a prompt"
inputs       = { img_prompt = "Text" }
output       = "Image"
prompt       = "$img_prompt"
# model         = "$gen-image"         # optional, e.g. "$gen-image" or "@default-premium"
# aspect_ratio  = "landscape_16_9"     # optional, model-dependent (below)
# size          = "2k"                 # optional: a tier, or an exact "WIDTHxHEIGHT" instead of aspect_ratio (below)
# output_format = "jpeg"               # optional: "png", "jpeg" or "webp", model-dependent (below)
```

**Required:** `prompt` (even if it's just a passthrough like `"$img_prompt"`). Declared `inputs` are injected into the `prompt` template.

**Image-to-image:** declare an `Image` (or `Image[]`) input and reference it in the `prompt`:

```toml
inputs = { ref = "Image", instruction = "Text" }
prompt = "Apply this change to $ref: $instruction"
```

Each referenced image is injected as an `[Image N]` token (reference image), bounded by the model's `max_prompt_images`.

**Aspect ratio values** (enum names, not ratios): `square`, `landscape_4_3`, `landscape_3_2`, `landscape_16_9`, `landscape_21_9`, `portrait_3_4`, `portrait_2_3`, `portrait_9_16`, `portrait_9_21`, and the banners `landscape_4_1`, `landscape_8_1`, `portrait_1_4` and `portrait_1_8`.

Aspect-ratio support is model-dependent, and only `square` works on every model. `gpt-image-2` supports every value but the banners, and `nano-banana-2` every value but `portrait_9_21`; the banners need `nano-banana-2` or `nano-banana-2-lite`. The older `gpt-image-1`, `gpt-image-1-mini` and `gpt-image-1.5` accept only `square`, `landscape_3_2` and `portrait_2_3`. For a specific shape such as `landscape_16_9` or `portrait_9_16`, choose a model that supports it rather than assuming the default does.

**`size`** is either a tier, `"0.5k"`, `"1k"`, `"2k"` or `"4k"`, a pixel class made at the pipe's `aspect_ratio`, or an exact `"WIDTHxHEIGHT"` in pixels. Left out, the picture is in the 1K class. **An exact size never sits beside `aspect_ratio` on the same pipe**: it implies its own ratio, and validation refuses the pair. **A shape the ratios above lack, such as a 4:5 feed picture or a 1.91:1 banner, takes an exact size**, never the nearest ratio, which would make it 3:4 or 16:9:

```toml
[pipe.make_feed_picture]
type        = "PipeImgGen"
description = "Make a 4:5 feed picture at 1088x1360"
inputs      = { art_direction = "Text" }
output      = "Image"
prompt      = "$art_direction"
size        = "1088x1360"
```

- **`gpt-image-2` takes any exact size within its caps**: both edges multiples of 16 and under 3840 pixels, the long edge at most three times the short one, and between 655,360 and 8,294,400 pixels in all, so `1200x624` makes the 1.91:1 banner. Of the tiers it takes `1k` and `2k`.
- **The nano-banana models take an exact size only when it is a cell of their own grid**, such as `928x1152` for 4:5 on `nano-banana-2`, and refuse any other, naming the nearest cells. `nano-banana-2` and `nano-banana-pro` take the tiers `1k`, `2k` and `4k`; `nano-banana` and `nano-banana-2-lite` take `1k` alone.
- **`gpt-image-1`, `gpt-image-1-mini` and `gpt-image-1.5` take only `1024x1024`, `1536x1024` and `1024x1536`**, and the tier `1k`. No model takes `0.5k` yet.

A size the pipe's `model` cannot make is refused at validation; with `model` left out, the default model refuses it only when the step runs, before the picture is paid for. A larger picture costs more. **`size` is fixed per pipe**, so a method making pictures at several sizes has one `PipeImgGen` per size: a `PipeCondition` picks one from an input that names the format (`expression_template = "{{ brief.format }}"`, one outcome per format), or a `PipeParallel` makes them all.

**`output_format`** is `png`, `jpeg` or `webp`, and only `gpt-image-1`, `gpt-image-1-mini` and `gpt-image-1.5` honour it. `gpt-image-2` ignores it without a word and returns PNG, and the nano-banana models return PNG and fail the run on any other value, so a method that needs lighter JPEG or WebP pictures names one of the older GPT models, with their three fixed sizes. There is no `quality` field: quality comes with the model reference, such as the preset `$gen-image-high-quality`.

### PipeTranscribe — turn a recording into text

```toml
[pipe.transcribe_interview]
type        = "PipeTranscribe"
description = "Transcribe a recorded interview, telling the speakers apart"
inputs      = { interview = "Audio" }
output      = "Transcript"
speakers    = true
model       = "$transcribe-speakers"         # named on every step; "$transcribe-any-format" for the formats phones record (below)
# language   = "fr"                          # optional: the language spoken, a BCP 47 tag; omitted, it is detected
# vocabulary = ["Lefèvre", "Saint-Malo"]     # optional: names and terms the recording is expected to hold
```

**It is the only way a method hears a recording.** No model listens to an `Audio` through a prompt, so transcribe first, and let the next steps read the transcript, as "From a recording to a decision" shows in [Native Content Types](native-content-types.md).

**Input:** exactly one, an `Audio` or a concept refining it, neither a list nor optional. **Output:** `Transcript`, which keeps the segments with the speakers and the times the model gives, or `Text`, the words alone, or a concept refining either, and never a list. To transcribe several recordings, map the pipe with a `PipeBatch`.

- **`speakers = true`** has every segment carry a `speaker`, a label such as `Speaker 1`, and hold the words of that speaker only. It is false by default, and refused with a `Text` output, which has nowhere to put a speaker. A label means nothing from one transcript to another, so matching `Speaker 1` to a person is a later `PipeLLM`'s work.
- **`language` and `vocabulary` are written in the method**, not read from an input, and neither is a template. Leave `language` out when the recordings may be in several languages.
- **Emotion, tone and who is really speaking are not in a transcript**: a method judges what was said, not how it was said. Nothing is translated either; translating is a later `PipeLLM`'s work.

**Which recordings the step takes depends on its model.** `$transcribe-speakers`, the model Pipelex's hosted platform also uses for a step that names none, tells speakers apart, times each segment and reads WAV, MP3, FLAC, Ogg, AIFF and CAF. **A method whose recordings come from phones or browsers, in M4A, WebM, AAC or WMA, sets `model = "$transcribe-any-format"`**, which tells speakers apart too, reads every format above but CAF, and takes recordings of up to five hours. `gpt-transcribe` and `gradium-transcribe`, written only when the user asks for them, do not tell speakers apart and take at most 25 minutes. A vocabulary holds at most 1,000 entries, and on `gradium-transcribe` at most 500 single words.

- **What the model lacks is refused at validation**, as `model.capability_unsupported`: `speakers` on a model that cannot tell them apart, or a vocabulary longer than it takes.
- **The recording itself is checked when the step runs, before its model is called**, so no transcription is paid for, although the steps before it may have been: one in a format the model does not read is converted for the model where the runner has an audio converter, and refused as `input.file_type_unsupported` where it has none; one whose length is known and over what the model takes is refused as `input.too_large`, in seconds.
- **The step names its `model` unless the user said the method runs only on a deployment with a default**, as "Model references" says: the open runtime's own deck has no default transcription model, so on a runner the user hosts a step without one fails validation.

### PipeSpeechGen — speak a text

```toml
[pipe.read_summary_aloud]
type        = "PipeSpeechGen"
description = "Read a meeting summary aloud"
inputs      = { meeting_title = "Text", summary = "Text" }
output      = "Audio"
text        = "Summary of $meeting_title. $summary"
model       = "$speech-narration"            # named on every step: a preset, which names a model and its voice (below)
# voice           = "en-GB-SoniaNeural"         # optional: a voice of the model
# speed           = 0.9                         # optional: from 0.5 to 2, 1 being the voice's own pace
# output_format   = "mp3"                       # optional: "mp3", "wav" or "ogg_opus"
# output_filename = "{{ meeting_title }} - summary"  # optional (section 12g)
```

**Required:** `text`, the words to speak, a template over the inputs with the shorthands of section 7. **Output:** one `Audio` or a concept refining it, never a list: to speak each text of a list, map the pipe with a `PipeBatch`. The produced `Audio` carries the words spoken in `source_text`, which says that its voice is generated.

- **Everything the template renders is spoken, and nothing else.** It renders as plain text, with no tag around an `@variable`, and no markup in it is interpreted, so a `Markdown` value has its `#` and `**` read as they are, and SSML tags do nothing. Have the step before write for the ear, in a `Text`: plain sentences, numbers and abbreviations spelled as they should be said, no headings and no lists.
- **Only text is spoken**: a variable reaching an `Image`, a `Document` or an `Audio` is refused. Every declared input is read by `text` or by `output_filename`, and an optional input under `@?note` or a guard.
- **Emotion, style and pronunciation are not settings**, and the step does not translate: it speaks the language of its text. Translate with a `PipeLLM` before it.
- **`voice` and `speed` are fixed per pipe**, not read from an input: a method that offers two voices has one `PipeSpeechGen` per voice, and a `PipeCondition` picks one.

**The voice comes with the model.** `$speech-narration` reads English aloud and `$speech-narration-fr` reads French. For a text in another language, or in a language not known in advance, write `$speech-narration` with `voice = "en-US-AvaMultilingualNeural"`, which speaks the language of its text, as Pipelex's hosted platform does for a step that names no `model` and no `voice`. The model of both presets, which is also the hosted platform's default, takes as its `voice` `en-US-AvaMultilingualNeural`, `en-US-AndrewMultilingualNeural` or `fr-FR-VivienneMultilingualNeural`, which speak several languages, or `en-US-AvaNeural`, `en-GB-SoniaNeural`, `fr-FR-DeniseNeural`, `fr-FR-HenriNeural`, `de-DE-KatjaNeural`, `es-ES-ElviraNeural` or `it-IT-ElsaNeural`. `mai-voice-2.1` and `gradium-voices`, written only when the user asks for them, have voices of their own: a refused `voice` is answered with the ones the model has, so take it from there and never invent one. No voice is cloned from a recording.

- **A voice the model lacks is refused at validation**, as `model.capability_unsupported`, and so is an `output_format` it does not write where the runner has no audio converter. The model of the presets writes all three.
- **A text longer than the model takes is refused when the step runs, before the call**, as `pipe.prompt_too_long`: the model of the presets takes 8,000 characters, fewer at a `speed` under 1. Speak a longer text as several files, one per chapter or section, with a `PipeBatch` over a `Text[]`: no step joins audio files. A text that renders empty fails as `pipe.prompt_empty`.
- **A call that fails after it was sent is not repeated**, since it may have been billed: the step fails as `provider.outcome_unknown`.
- **The step names its `model` unless the user said the method runs only on a deployment with a default**, as a `PipeTranscribe` does: the open runtime's own deck has no default speech model either.
