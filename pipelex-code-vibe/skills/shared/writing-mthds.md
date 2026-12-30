# MTHDS Language Reference

The reference for the MTHDS language, with copy-pasteable examples: read it before writing or editing a `.mthds` file, and for any syntax question while reading one.

**Write and edit a `.mthds` file with your agent's file tools, never through the shell.** The plugin's hook runs after each write or edit those tools make: it lints the file, formats it in place and validates the method, and returns a failure with the line to fix. A file written or changed by a heredoc, `sed` or a script run in the shell is never checked. The format can reorder the file, so read it again before a change that matches its text.

## 1. Bundle Skeleton

```toml
domain = "snake_case_domain"          # required — namespace for all concepts and pipes
description = "What this bundle does" # optional
main_pipe = "main_pipe_code"          # optional but recommended — the bundle's entry point; a METHODS.toml's main_pipe decides for the whole method

# system_prompt = """                 # optional — default system prompt for all PipeLLM pipes
# You are a careful assistant.
# """

[concept]
# Simple concepts go here (one-liner descriptions)

# [concept.StructuredConcept]
# Structured concepts go in their own table

[pipe.main_pipe_code]
# Each pipe gets its own [pipe.<pipe_code>] table
```

**Naming rules:**
- `domain` — `snake_case`, may have dots (e.g. `legal.contracts`). Reserved first segments: `native`, `mthds`, `pipelex`.
- Concept codes — `PascalCase`, singular, no adjectives (`Invoice`, not `Invoices` or `LargeInvoice`).
- Pipe codes — `snake_case`.
- Input names — plain `snake_case`, never dotted (section 5).
- Names starting with `_bound_` are reserved: never start a step's or a branch's `result`, `batch_as` or `batch_over`, or a `PipeBatch`'s `input_item_name`, with it. Validation refuses them as `invalid_input_name`, and a binding step's `result`, which must be a plain `snake_case` name, as `binding_step_invalid`.

**A bundle split across files shares its header by domain.** Every file that declares the same `domain` is one domain at run time: the `system_prompt` written once in the root is the default of every `PipeLLM` of that domain, whichever file defines it, the root's `description` is the domain's, and a sibling file declares only `domain`. Two files giving different values keep the first loaded, with a warning, so write each once. A file with another `domain` is another domain and inherits nothing.

**Ordering convention:** main pipe (controller) first, then sub-pipes in execution order. Concepts can come before or after pipes.

## 2. Concepts

Two ways to declare a concept. Pick one per concept.

### 2a. Simple Concept (no structure)

Use the flat `[concept]` table, one line per concept:

```toml
[concept]
Topic = "A subject or theme that can be used as the basis for a joke"
Joke = "A humorous one-liner intended to make people laugh"
```

A simple concept has no fields. It's just a named type.

### 2b. Concept that Refines a Native Concept

A refining concept gets a `[concept.<Code>]` table with `refines`:

```toml
[concept.Topic]
description = "A subject or theme that can be used as the basis for a joke"
refines = "Text"
```

Refinement means substitutability: any pipe that accepts `Text` also accepts `Topic`. A concept refining `Number` may also declare the `unit` its numbers are counted in, and one refining `Document`, `Image` or `Audio` the `file_formats` its files may be (section 12).

`refines` accepts:
- bare code: `"Text"`
- domain-qualified: `"legal.ContractClause"`
- cross-package: `"acme->legal.ContractClause"`

### 2c. Structured Concept (fields)

Define fields in a `[concept.<Code>.structure]` sub-table:

```toml
[concept.Invoice]
description = "A commercial invoice"

[concept.Invoice.structure]
invoice_number = { type = "text", description = "Unique identifier", required = true }
issue_date     = { type = "date", description = "Issue date", required = true }
total_amount   = { type = "number", description = "Total amount due", required = true }
vendor_name    = "The vendor's name"   # shorthand: a REQUIRED text field
notes          = { type = "text", description = "Free-text notes" }
```

**A bare string is a required text field.** `vendor_name = "The vendor's name"` declares exactly `{ type = "text", required = true, description = "The vendor's name" }`. The shorthand carries a description and nothing else, so an optional text field, or a field needing any other key, is written as a table.

**Constraint:** `refines` and `structure` are mutually exclusive — pick one.

### 2d. Field Blueprint Reference

| Attribute | Required | Description |
|-----------|----------|-------------|
| `description` | Yes | Human-readable description of the field. |
| `type` | Conditional | Field type. Required unless `choices` is given. |
| `required` | No | Default `false`. |
| `default_value` | No | Must match `type`. Not allowed on `concept` or `list`. |
| `choices` | No | List of allowed string values (enum-like). |
| `concept_ref` | Conditional | Required when `type = "concept"`. |
| `item_type` | Conditional | Required when `type = "list"`. |
| `item_concept_ref` | Conditional | Required when `item_type = "concept"`. |
| `key_type`, `value_type` | Conditional | A `dict` field's key and value types (outside the authoring subset, below). |
| `hints` | No | Intent hints and the field's `part` (section 12). |
| `minimum`, `maximum`, `exclusive_minimum`, `exclusive_maximum`, `min_length`, `max_length`, `pattern`, `format`, `unit`, `aggregate`, `examples`, `file_formats` | No | Contract facts (section 12). |

**These keys are a closed set.** Any other key, such as `min_value`, `placeholder` or `currency`, is refused, and so is a key on a field it does not apply to.

**Supported field types** (use exactly these strings):

| Type | Default value example |
|------|----------------------|
| `"text"` | `"hello"` |
| `"integer"` | `42` |
| `"number"` | `2.5` |
| `"boolean"` | `true` |
| `"date"` | (datetime literal) |
| `"datetime"` | (datetime literal) |
| `"time"` | (time literal) |
| `"concept"` | not allowed |
| `"list"` | not allowed |

> **Outside the authoring subset:** `dict` is a valid field type, which takes `key_type` and `value_type`, so a bundle you read may carry one; never write one. Model the data as a structured concept instead.

### 2e. Concept References in Fields

```toml
[concept.Order.structure]
customer = { type = "concept", concept_ref = "Customer", description = "The buying customer" }
items    = { type = "list", item_type = "concept", item_concept_ref = "LineItem", description = "Order line items" }
tags     = { type = "list", item_type = "text", description = "Free-form tags" }
```

Rules:
- `concept_ref` only when `type = "concept"`.
- `item_concept_ref` only when `item_type = "concept"`.
- Bare codes resolve to the current bundle's domain. Use `domain.ConceptCode` for cross-domain refs.

### 2f. Choices (enum-like)

```toml
[concept.Order.structure]
status   = { choices = ["pending", "processing", "shipped", "delivered"], description = "Order status", required = true }
priority = { type = "text", choices = ["low", "medium", "high"], description = "Priority" }
score    = { type = "number", choices = ["0", "0.5", "1"], description = "Half-point score" }
```

When `choices` is set and `type` is omitted, type defaults to `text`. `choices` is only valid with `text`, `integer`, or `number`. Not valid with `boolean`, `date`, `concept`, or `list`. The field takes only the listed values, and generated Python types it as a `Literal`. An option may also be written as a table carrying a label, a description and a tone for people (section 12).

## 3. Native Concepts (always available)

Use bare or qualified (`native.Text`) — bare wins on resolution. Never redeclare a native concept code.

| Code | When to use |
|------|-------------|
| `Text` | A string. |
| `Markdown` | A text written in Markdown, which refines `Text` (`text`, the source). Declare an LLM's output `Markdown` when the text is to be read formatted, in a PDF or an HTML page: a `Text` prints its `#` and `**` as they are. A `Markdown` value goes wherever a `Text` does, never the reverse. |
| `Image` | A binary image (JPEG, PNG, ...). |
| `Document` | A document file or a web page URL, and the file a `PipeDocGen` prints. A Word, Excel or PowerPoint file is a `Document` too: on Pipelex's hosted platform, `PipeExtract` reads a `.docx`, `.xlsx` or `.pptx` as it is, and a step that needs a PDF reads one the platform converts, which leaves some of the file out. See `PipeExtract`'s section before designing over Office files. |
| `Audio` | A recording, and the speech a `PipeSpeechGen` produces. It is a file of its own kind, never accepted where a `Document` or an `Image` is expected, nor they where it is. No model listens to it through a prompt: a `PipeTranscribe` turns it into text first. Video is not supported. |
| `Transcript` | The text of a recording, in segments (`text`, `segments`, and `language` and `duration_seconds` when known), what a `PipeTranscribe` produces. |
| `TranscriptSegment` | One stretch of a `Transcript` (`text`, and `speaker`, `start_seconds` and `end_seconds` when the model gives them). |
| `Page` | A single extracted page (`text_and_images`, `page_view` — the latter only when the `PipeExtract` that produced it set `page_views = true` on a PDF, or on an Office file the hosted platform converts). |
| `Html` | HTML content. |
| `TextAndImages` | Mixed text + images. |
| `Number` | A numeric value. |
| `YesNo` | A yes/no answer (`yes_no`, and `probability` when its producer reports one). |
| `Choice` | One option picked out of a set (`choice`, the option's key, and `confidence` and `probabilities` when reported). A `PipeLLM` whose output is `Choice` writes whatever key it chooses, since no option set is declared behind it: when the options must be enforced, give a structured concept a field with `choices` (2f) instead. |
| `Rating` | A level on an ordered scale (`level`, its index from 0, and `label`, `confidence`, `probabilities` and `position` when reported). |
| `Date` | A calendar date with optional time (`date`, `time`). |
| `Time` | A time of day with an optional UTC offset (`time`). |
| `JSON` | A JSON value. |
| `SearchResult` | Web search output (`answer`, `sources`). |
| `Anything` | Any type. |
| `Dynamic` | Dynamically typed value. |
| `Composite` | Named components, usually from PipeParallel. |

> File formats like "PDF", "JPEG" or "MP3" are NOT concepts. Use `Document`, `Image` and `Audio` respectively.

**A concept of your own never takes a native's code.** `Markdown`, `Choice`, `Rating`, `Audio`, `Transcript` and `TranscriptSegment` are natives too, so a bundle declaring a concept of one of those names is refused as `native_concept_redeclaration`: use the native, or give your concept a name of its own, such as `SeverityLevel`, or `MeetingTranscript` refining `Transcript`.

Each native concept has a content class with its own attributes: an `Image` has `url`, `filename` and `caption`, a `Transcript` has `text` and `segments`, a `Page` has `text_and_images` and `page_view`. [Native Content Types](native-content-types.md) lists them all, for writing `$var.field` in a prompt or `from = "input.field"` in a construct.

## 4. Multiplicity and Presence

Applies to `inputs` values and `output`:

| Syntax | Meaning |
|--------|---------|
| `ConceptName` | Single item. |
| `ConceptName[]` | Variable-length list. |
| `ConceptName[N]` | Exactly N items. |
| `ConceptName?` | Optional single item: it may resolve as a recorded absence. |
| `ConceptName!` | Forced single input: the run fails if it is absent. Inputs only. |
| `ConceptName??` | Optional single output that also accepts failure: when the pipe fails, the run goes on with an absence that says why. Outputs only. |
| `ConceptName?[]` | A list in which a missing item keeps its place, as a **gap** that says why it is missing. |

Examples: `Text`, `Text[]`, `Image[3]`, `legal.Clause[]`, `Text?`. Nesting is forbidden — no `Text[][]` — and no other marker combines with brackets: `Text[]?`, `Text??[]` and `Text?[3]` are invalid, since a list that received nothing is empty.

### Accepting a failure

**One failed item fails the whole batch, and loses every result already paid for.** So, without being asked, **write `??` on the output of a pipe that costs money and runs once per item**: an image, the reading of a photo or a document, a search, a transcription. **Never write it where a gap makes the answer wrong**, such as a total, a count or a ranking over the items: that run must fail, even when the report could list what is missing. Tell the user which you chose.

```toml
[pipe.make_catalogue]
type        = "PipeSequence"
description = "Draw each product, then write the catalogue"
inputs      = { products = "Text[]" }
output      = "Markdown"
steps = [
    { pipe = "draw_product", batch_over = "products", batch_as = "product", result = "visuals" },
    { pipe = "write_catalogue", result = "catalogue" },
]

[pipe.draw_product]
type        = "PipeImgGen"
description = "Draw one product"
inputs      = { product = "Text" }
output      = "Image??"
prompt      = "A studio photograph of $product"

[pipe.write_catalogue]
type        = "PipeLLM"
description = "Write the catalogue, saying which visuals are missing"
inputs      = { products = "Text[]", visuals = "Image?[]" }
output      = "Markdown"
prompt      = """
Write the catalogue of these products, whose visuals follow in the same order. Say which visuals are missing, and why.

@products

@visuals
"""
```

- **`??` goes on the pipe the batch runs, never on the batch.** A pipe that gives a list, such as a `PipeExtract`, cannot carry it: batch a sequence that extracts and then gives one structure, and write `??` on that sequence.
- **The list such a batch gives is `X?[]`**, and a `PipeBatch`, a sequence or a condition giving it declares it so.
- **The pipe that writes the final answer reads `X?[]`**, to say what is missing. One that reads `X[]` gets the items that exist and never knows of the others. Whole, as `@visuals`, the list prints each gap's reason in its place. In a loop a gap is false, and a field of an item is read only under a guard: `{% if item %}{{ item.name }}{% else %}Missing: {{ item }}{% endif %}`.
- **A `PipeDocGen` and a construct's `from` cannot read `X?[]`**: say what is missing in a step before, or in a construct's `template` field.
- **A later batch over the list** skips each gap, spends nothing on it and keeps its place, when its pipe takes the item plain, as `Image`, and gives one value. A pipe that takes `Image?` runs for each gap too, and one that gives a list keeps no place. **A `PipeBatch`, a sequence or any other controller that receives the list declares it `Image?[]`**: declared `Image[]`, it gets the list without its gaps, so the later items move up, and validation does not catch it.
- **A `PipeParallel` giving a structured concept cannot hold `X?[]` in a field**: give `Composite` with `add_each_output = true`, then build the structure in later steps, which also say what is missing.
- **Make many results with a batch, not with one request** such as `Image[20]`, which keeps nothing when it fails.
- A mistake in the method still fails the run, and so does a batch whose every item failed.
- **A runner older than MTHDS 14.0.0 refuses `?[]`**: when the user cannot upgrade it, write neither marker, and say that one failed item fails the run.

## 5. Pipe Skeleton

Every pipe gets a `[pipe.<pipe_code>]` table with these base fields:

```toml
[pipe.my_pipe]
type        = "PipeLLM"         # one of the types below
description = "What it does"
inputs      = { x = "Text", y = "Document[]" }
output      = "Summary"
# activity  = "Summarizing the report"  # optional: what the step is doing, for a person watching the run (section 12)
# action    = "Summarize the report"    # optional: the step as a task, for a person reading the method (section 12)
# hints     = { task = "summarization" }  # optional: what part the step plays (section 12)
# ...plus type-specific fields
```

- `type`, `description`, `output` are required for every pipe.
- `inputs` is optional in the schema but almost always present. Keys are plain `snake_case` names, each naming one whole value; values are concept refs with optional multiplicity. Keep on a single line.
- **An input may be written as a table, to say what this pipe uses it for**: `contract = { concept = "legal.Contract", description = "The supplier's signed framework agreement" }`. `concept` takes exactly the string form's grammar, multiplicity and `?` included, and `description`, never empty, says what the slot is for here, which the concept's own description cannot; give one to each input of the main pipe. The table's other keys, `hints`, contract facts and `choices`, are the method's meaning (section 12). A platform older than MTHDS 9.2.0 refuses a slot table's `description` as `Extra inputs are not permitted`: there, write the string form.
- **An input name never holds a dot.** A key such as `"invoice.total" = "Number"` does not declare a field of `invoice`: validation refuses it as `invalid_input_name`. A pipe that needs one field of a value either declares the whole value and reads the field in its template (`invoice = "Invoice"`, read as `$invoice.total`), or declares the field's concept under a plain name (`total_amount = "Number"`) and lets the calling sequence hand the field over with a binding step (section 6, `PipeSequence`).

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

**Look a reference up before writing it**, with the `mthds_models` tool. It reads the deck, the presets, aliases and waterfalls the runner serves, by category: `llm` for a `PipeLLM`, `extract` for a `PipeExtract`, `img_gen` for a `PipeImgGen`, `search` for a `PipeSearch`, `transcription` for a `PipeTranscribe`, `speech_gen` for a `PipeSpeechGen` and `judgment` for a `PipeJudge`. A `PipeDocGen`'s document engine is only ever checked, with `doc_gen`, since the listing holds no document engines. It spends no credit.

- **A kind of behaviour**: list the pipe's category and write the preset whose name fits it, saying which one you chose.
- **A model or a reference the user typed**: check it, passing it as `reference` with the pipe's `category`, and act on the first of these that fits the answer. On `resolved`, write it, unless its match in that category has a `null` `resolves_to`: say that it reaches no model the runner can call now, so a run through it fails after validation passes, and write it only if the user still wants it. When `other_kinds` holds the same name under another sigil (`$best-gpt` exists as `@best-gpt`), write that one and say so. When `other_categories` is non-empty, the reference serves another kind of pipe: say so rather than write it on this one. On `not_found`, offer the `suggestions` and write only what the user picks.
- **A model and a setting**: the setting needs an inline table, whose model must answer `resolved`, reach a model and not be a preset. When the model the user named falls short, say so and offer the choice between the setting on an alias the deck lists and the model without the setting, written as the bullet above allows.
- **A setting but no model**: offer the category's presets, which carry settings for a kind of task, or put the setting in an inline table on an alias the deck lists. Never invent a handle.

**Validation never looks inside an inline table**: a reference there that does not resolve, or reaches no model, fails only when a run reaches the pipe, after credit is spent, so write one only once `mthds_models` answers `resolved` for a reference that is not a preset and reaches a model.

**The deck is what the runner can serve, not what the account may use**: a gateway can still refuse a listed model when a run starts, after the method validated. A listed model is no promise, and leaving `model` out stays the safest choice, but on a `PipeTranscribe` or a `PipeSpeechGen`, which name their preset as above.

**Without `mthds_models`**, on a workshop older than the release that brought it, nothing can be looked up. The same holds for one pipe when the tool refuses its category, on a workshop older than that category. Write a model or a reference the user typed only as a pipe's `model` string, where `mthds_validate` checks it, and never in an inline table, which nothing would check: a setting asked with it is left out, and you say so. When the user named no model, offer a preset this reference names, or ask which model, and never invent a reference.

### PipeSequence — execute steps in order

```toml
[pipe.process_invoice]
type        = "PipeSequence"
description = "Extract then analyze"
inputs      = { document = "Document" }
output      = "InvoiceData"
steps = [
    { pipe = "extract_text", result = "pages" },
    { pipe = "analyze_invoice", result = "invoice_data" },
]
```

**A step is a pipe step or a binding step.** A step carrying `pipe` runs a pipe; a step carrying `from` binds a value already in working memory to a new name (below). A step carries exactly one of the two: one carrying both is refused as `binding_step_invalid`.

**Pipe step:**
- `pipe` — the pipe reference: bare (`extract_text`) for a pipe of this domain, domain-qualified (`finance.extract_text`) for a pipe of another domain (section 8).
- `result` — optional: the working-memory name for this step's output, which is how a later step refers to it.
- `nb_output` or `multiple_output` — optional, never both: how many items the step's output is expected to hold (`nb_output`, an integer), or that it holds several (`multiple_output = true`).
- `batch_over` + `batch_as` — optional inline batch (see below). Must both be present or both absent.

**Steps have NO `inputs` field.** Each step automatically sees the sequence's inputs and all earlier steps' `result` values, and its pipe receives them by name: an input `x` reads the value stored as `x`. When the value is stored under another name, or the pipe needs one field of it, a binding step hands it over.

**Binding step** — hand a pipe one field of a value, or a value under the name its input declares:

```toml
[concept.Invoice]
description = "An invoice received from a supplier"

[concept.Invoice.structure]
supplier_name = { type = "text", description = "The supplier's name", required = true }
total         = { type = "number", description = "The total amount due", required = true }

[pipe.review_invoice]
type        = "PipeSequence"
description = "Say whether an invoice needs a manager's approval"
inputs      = { invoice = "Invoice" }
output      = "Text"
steps = [
    { from = "invoice.total", result = "total_amount" },
    { pipe = "assess_amount", result = "assessment" },
]

[pipe.assess_amount]
type        = "PipeLLM"
description = "Say whether an amount needs a manager's approval"
inputs      = { total_amount = "Number" }
output      = "Text"
prompt      = "Does an invoice total of $total_amount need a manager's approval? Answer in one sentence."
```

The first step binds the invoice's `total` under the plain name `total_amount`, as a `Number`, and `assess_amount` declares exactly that input, so it receives the amount and nothing else of the invoice.

- `from` — a path: its root names a value in working memory, a sequence input or an earlier step's `result`, and each following segment names a field of the value reached so far, separated by single dots. Segments are identifiers: no subscript (`lines[0]`), expression or whitespace, since anything computed is a pipe's job.
- `result` — required, a plain `snake_case` name.
- Nothing else: a binding step carries no `pipe`, `batch_over`, `batch_as`, `nb_output` or `multiple_output`. Any of them, a missing `result`, or a `from` outside the path grammar is refused as `binding_step_invalid`.
- **A bare name renames.** `{ from = "departure_board", result = "board" }` binds a copy of the whole value, with its concept and multiplicity, under the name the next pipe's input declares: this is how a sequence adapts a name between two pipes.
- **The result's concept comes from the declared structures**, before any run. A `concept` field gives its `concept_ref`; a `text` field or one declared by `choices` alone gives `Text`; `number` and `integer` give `Number`, with or without `choices`; `boolean` gives `YesNo`; `date` gives `Date`; a `list` field gives a list of its items' concept. A native concept is walked through its attributes ([Native Content Types](native-content-types.md)), so `page.page_view` is an `Image`. The step reading the result declares that concept and multiplicity, or validation refuses it.
- **Crossing a list maps and flattens.** When the path crosses a list, the rest of the path applies to every item and the result is one flat list: `pages.page_view` over `Page[]` gives `Image[]`, `order.lines.amount` gives `Number[]`. An item that holds nothing contributes nothing, nor does a gap, even one left by a failure.
- **A path the structures cannot walk is refused** as `binding_path_unresolved`: a segment naming no field, a segment after a plain field (`invoice.total.number`), and a segment into a concept with no structure, or into `Text`, `Markdown`, `Number`, `Time` or `JSON`, whose value is their one field. Bind such a value whole (`from = "note"`).
- **The value is a copy**, taken when the step runs and never an alias of the root, with every field of what the path reaches.
- **Only in a `PipeSequence`'s `steps`.** A `PipeParallel` branch is always a pipe step: a binding step in `branches` is refused as `binding_step_invalid`, so bind the value in a sequence step before the parallel.

**The absence rule.** A structure field that is not `required` and has no `default_value` may be missing from the data, and fields default to `required = false`. A binding whose path walks such a field, or whose root may be absent, binds a **maybe-absent** value: when the field holds nothing, the step records an absence, not an error. The step reading it must handle that, or the author must:

- declare the input optional and guard its read, `courier_note = "Text?"` read as `@?courier_note`, and the step runs either way; or
- keep a plain input, which skips the step when the value is missing, so the step's output may be absent in turn, and a sequence whose output that step produces declares its output optional (`output = "Text?"`).

A maybe-absent value reaching a sequence output without `?` is refused as `optional_not_handled`. A path through required fields only, from a root that is always there, binds a value that is always there, and a list result is never absent: it is shorter, or empty.

```toml
[concept.Delivery]
description = "A parcel delivery"

[concept.Delivery.structure]
address = { type = "text", description = "The delivery address", required = true }
note    = { type = "text", description = "A note the sender left for the courier" }

[pipe.brief_courier]
type        = "PipeSequence"
description = "Write the courier's briefing for a delivery"
inputs      = { delivery = "Delivery" }
output      = "Text"
steps = [
    { from = "delivery.address", result = "address" },
    { from = "delivery.note", result = "courier_note" },
    { pipe = "write_briefing", result = "briefing" },
]

[pipe.write_briefing]
type        = "PipeLLM"
description = "Write a short briefing for the courier"
inputs      = { address = "Text", courier_note = "Text?" }
output      = "Text"
prompt      = """
Write a one-paragraph briefing for a courier delivering to $address.

@?courier_note
"""
```

`note` is not required, so `courier_note` may be absent, and `write_briefing` takes it as `Text?` and guards it with `@?`. `address` is required, so its binding is always there.

**Inline batch step:**

```toml
steps = [
    { pipe = "process_item", batch_over = "items", batch_as = "item", result = "processed" },
]
```

`batch_as` (singular) MUST differ from `batch_over` (plural). `batch_over` names a list in working memory, or is a dotted path to a list held in a field (`"catalog.pages"`, `"search_result.sources"`). **A dotted `batch_over` runs as a binding step of that path followed by the batch** over the bound list, so the path follows every rule of a binding step above, and it must reach a list, through a list root or a list field along or at the end of the path: one deriving a single value is refused. Only a sequence step may carry one: on a `PipeParallel` branch a dotted `batch_over` is refused as `binding_step_invalid`, so bind the list in a sequence step before the parallel and give the branch a plain `batch_over`.

### PipeBatch — map one pipe over each item in a list

```toml
[pipe.process_all_documents]
type             = "PipeBatch"
description      = "Process each document in the list"
inputs           = { documents = "Document[]", context = "Context" }
output           = "Summary?[]"         # summarize_document gives "Summary??" (section 4)
branch_pipe_code = "summarize_document"
input_list_name  = "documents"
input_item_name  = "document"
```

**Required:** `branch_pipe_code` (the pipe applied to each item, a pipe reference like a step's `pipe`), `input_list_name` (the input holding the list, declared with `[]`, or `?[]` for a list that may have gaps, section 4), `input_item_name` (the name each item is passed to the branch pipe under).

**Constraints:**
- `input_list_name` is a plain input name, never a path into a field: `"catalog.pages"` is refused as `invalid_input_name`. To map a pipe over a list held in a field, declare the list itself (`pages = "CatalogPage[]"`, `input_list_name = "pages"`) and have the calling sequence bind the field to it (`{ from = "catalog.pages", result = "pages" }`), or run the branch pipe in a sequence step with a dotted `batch_over` instead of a `PipeBatch`.
- `input_item_name` MUST differ from `input_list_name`: name the list in the plural and the item in the singular (`documents` and `document`; for a compound name, `report_data` and `single_report_data`).
- `input_item_name` MUST NOT match any other key in `inputs`.
- For non-batched inputs (passed through to the branch), use singular types (e.g. `context = "Context"`, NOT `"Context[]"`): the branch pipe receives one item at a time, and declares singular inputs.

Items run in parallel, and the output list keeps the input order. One failed item fails the batch unless the branch pipe's output is declared `??` (section 4, "Accepting a failure").

### PipeParallel — run branches concurrently

```toml
[pipe.analyze_all_aspects]
type            = "PipeParallel"
description     = "Run sentiment and topics analyses in parallel"
inputs          = { document = "Document" }
output          = "Composite"
add_each_output = true
branches = [
    { pipe = "analyze_sentiment", result = "sentiment" },
    { pipe = "extract_topics", result = "topics" },
]
```

**Required:** `branches`, each a sub-pipe written like a sequence's pipe step: never a binding step, and with a plain `batch_over` if it batches, never a dotted one. Both are refused as `binding_step_invalid`, because a branch runs alongside the others and cannot bind: bind what the branches need in a sequence step before the parallel. The declared `output` is always the combined result and MUST be `Composite` or a structured concept whose field names match the branches' `result` names. Do not use `[]` or `[N]` on `output`. There is no `combined_output` field: the declared `output` is the combination.

Each branch runs on its own deep copy of working memory. `add_each_output = true` is optional and only exposes branch results individually in working memory.

### PipeCondition — route to a pipe based on an expression

```toml
[pipe.route_by_category]
type                       = "PipeCondition"
description                = "Route based on category"
inputs                     = { input_data = "CategorizedInput" }
output                     = "Text"
expression_template        = "{{ input_data.category }}"
default_outcome            = "process_medium"

[pipe.route_by_category.outcomes]
small  = "process_small"
medium = "process_medium"
large  = "process_large"
```

**Required:** `expression_template` (Jinja2) or `expression` (bare value) — exactly one. Plus `outcomes` and `default_outcome`.

`default_outcome`, like each value of `outcomes`, accepts a pipe reference OR the special values `"fail"` (abort) or `"continue"` (pass-through, no sub-pipe), written as a string or as a table carrying a label for people (section 12).

**`"continue"` leaves the output absent**, so a condition that can reach it, as its `default_outcome` or as an outcome, MUST declare its output optional with `?` or `??` (`output = "Text?"`). Validation rejects it otherwise. A list is never absent: a condition giving one routes that case to a pipe giving an empty list.

> **Always set `default_outcome`**, even when outcomes appear exhaustive (e.g. yes/no). Validation rejects pipes without one.

### PipeCompose — template or construct output

**Template mode** (produces text):

```toml
[pipe.compose_email]
type        = "PipeCompose"
description = "Compose an email body"
inputs      = { customer = "Customer", deal = "Deal" }
output      = "Text"
template = """
Hi $customer.name,

Following up on $deal.product_name:

@deal.details
"""
```

**Template table form:** `template` may be a table instead of a string, carrying `template` and `category`, and optionally `templating_style` and `extra_context`. That table is where a category is set, never a field of the pipe:

```toml
[pipe.render_report]
type        = "PipeCompose"
description = "Render the report as Markdown"
inputs      = { report = "Report" }
output      = "Text"

[pipe.render_report.template]
category = "markdown"
template = """
# $report.title

@report.body
"""
```

| Category | Use when | Key filters |
|----------|----------|-------------|
| `basic` | General-purpose text; a string `template` is `basic` | `format`, `tag` |
| `expression` | Simple expressions | *(none)* |
| `html` | Web content (autoescaped) | `format`, `tag`, `escape_script_tag` |
| `markdown` | Markdown output | `format`, `tag`, `escape_script_tag` |
| `mermaid` | Mermaid diagrams | *(none)* |
| `llm_prompt` | LLM prompt composition | `format`, `tag`, `with_images` |
| `img_gen_prompt` | Image generation prompts | `format`, `tag`, `with_images` |

**Construct mode** (assembles a structured concept field-by-field):

```toml
[pipe.build_invoice]
type        = "PipeCompose"
description = "Assemble an Invoice from order data"
inputs      = { order = "Order", customer = "Customer" }
output      = "Invoice"

[pipe.build_invoice.construct]
invoice_number = { template = "INV-$order.id" }
customer_name  = { from = "customer.name" }
total          = { from = "order.total" }
status         = "pending"     # literal
tags           = ["urgent"]    # literal list
```

Each construct field is one of:
- `{ from = "input.path" }` — variable reference: a whole input variable or a dotted path into it, read inside the pipe through an input it declares (this is not a sequence's binding step).
- `{ template = "..." }` — Jinja2 template string with shorthands.
- A literal value (string, number, boolean, list), assigned directly and never wrapped in `{ value = ... }`.

**Output** in construct mode MUST be a single concept (no `[]` or `[N]`).

**Copying whole inputs into native fields:** `from` is not limited to dotted paths — it can name a whole input variable. When that input is a native stuff (`Text`, `Number`, `YesNo`, `Date`, or a list of them) and the target field is native-typed (`text`, `number`, `boolean`, `date`, or a `list` of them), the composer converts the value automatically — for required and optional fields alike:

```toml
[concept.ScreeningReport]
description = "The final screening report"

[concept.ScreeningReport.structure]
match_score         = { type = "number", description = "The match score", required = true }
rejection_email     = { type = "text", description = "The rejection email, if any" }
interview_questions = { type = "list", item_type = "text", description = "Questions to ask, if any" }

[pipe.assemble_report]
type        = "PipeCompose"
description = "Assemble the screening report from previously generated pieces"
inputs      = { score = "Number", email = "Text", questions = "Text[]" }
output      = "ScreeningReport"

[pipe.assemble_report.construct]
match_score         = { from = "score" }      # whole Number stuff → required number field
rejection_email     = { from = "email" }      # whole Text stuff → optional text field
interview_questions = { from = "questions" }  # whole Text[] stuff → optional list of text
```

When the target field expects a content object (a concept-typed field), the object is kept as-is — the conversion fires only when the field expects the native type.

### PipeExtract — extract pages from a Document or Image

**It reads a PDF, an image, a web page and, on Pipelex's hosted platform, a Word, Excel or PowerPoint file.** There, under a `Document` input, the extraction is known to take a JPEG, PNG, BMP or TIFF picture. A HEIC or HEIF, WebP, GIF or SVG picture goes in as a PNG converted into a fresh temporary directory: a WebP, a GIF or a phone's HEIC picture passes run setup and then fails the run at this step, and none of the others has been shown to work.

**An Office file is read as it is, or as its PDF.** On the hosted platform, the extraction reads a `.docx`, `.xlsx` or `.pptx` as it is, and loses the text inside pictures embedded in the file and the table structure of an Excel sheet. A step reads a PDF the platform converts from the file instead when it sets `page_views = true`, since page views are drawn from a PDF and the extraction then reads that same PDF, and when the file is a legacy (`.doc`, `.xls`, `.ppt`) or OpenDocument (`.odt`, `.ods`, `.odp`) file, which the extraction does not read. A `PipeLLM` whose prompt names the file reads that PDF too, when its model reads PDFs. The run keeps the original as its input and value; only the model reads the PDF.

**A conversion keeps the printed pages, and drops what does not print.** It leaves out a Word document's comments, a workbook's hidden sheets and a presentation's speaker notes, shows a tracked change's deleted and inserted text side by side as if both were current, cuts a sheet or a chart wider than a page across several pages, and clips a cell's text where the next cell is filled, keeping only the part that shows ("The rate in this Excel file" reads "The rate in"). Everything else reaches the page, pictures included. So choose the route at the contract, and say it there when the user's files are Office documents:

- **The text of a document, and the tables of a Word or PowerPoint file**: extract it as it is, with no page views.
- **Pages to show or to send to a vision model, the text inside a file's pictures, or a sheet's table structure**: set `page_views = true`, which reads the PDF, and say what the conversion drops.
- **The rows of a spreadsheet, as records**, from an Excel Table, a named range, a plain sheet or a CSV file: no extraction, but a `PipeStructure` reading the file (below), with no model.
- **Exact values of a workbook that are not one table's rows**, such as given cells, several sheets or the link behind a cell: no extraction, but a `PipeFunc` that opens the file with `openpyxl`, with no model ([Opening the file of an input](#opening-the-file-of-an-input)). It reads an `.xlsx` or `.xlsm` workbook, never a legacy `.xls` or an `.ods`.
- **What a conversion drops** (comments, hidden sheets, speaker notes, which side of a tracked change is current): in a workbook, a `PipeFunc` that opens the file in `openpyxl`'s default mode reads its hidden sheets and its cells' comments. For a Word document or a presentation, no route is known to read it. Extracting the original is the only one that skips the conversion, and whether it reads those parts is not established, so tell the user, and check the extracted pages on a test file before the method relies on them.

The input stays a `Document`, its description names the formats the user's files come in, and the test inputs can be the Office files themselves. **A runner the user hosts converts only when its `[runtime.document_conversion]` names a converter**, Gotenberg or `soffice`. Without one, which is its default, it refuses an Office file that a step could read only as a PDF with `input.file_type_unsupported`, before the run starts or, for a step only a condition reaches, at that step; the method then takes the PDF exported from the file (Word's *Save as PDF*, or `soffice --headless --convert-to pdf` where LibreOffice is installed), and its test inputs are PDFs.

```toml
[pipe.extract_document]
type        = "PipeExtract"
description = "Extract content from a document"
inputs      = { document = "Document" }
output      = "Page[]"
# model               = "@default-text-from-pdf"  # optional
# page_views          = true                      # optional, PDFs and Office files: fills each Page's page_view
# page_views_dpi      = 150                       # optional, with page_views
# max_page_images     = 0                         # optional: 0 keeps no embedded images
# page_image_captions = true                      # optional, caption-capable models only
# render_js           = true                      # optional, web pages only
# include_raw_html    = true                      # optional, web pages only
```

**Constraints:**
- Exactly one input. Input concept SHOULD be `Document` (or refine it) or `Image`.
- Output MUST be `"Page[]"`.

**Optional fields:**

| Field | What it does |
|-------|--------------|
| `model` | Which extraction model to use, e.g. `"@default-text-from-pdf"` or `"@default-extract-web-page"`. |
| `page_views` | Renders every page of a PDF, or of an Office file the hosted platform converts to PDF (above), as an image and puts it in that `Page`'s `page_view`; a runner with no converter configured refuses an Office file. **Off by default, and `page_view` stays unset without it** — a method that shows a page, or sends one to a vision model, must set `page_views = true`. On a web page, the run fails when it reaches the render, after the extraction has been paid for. |
| `page_views_dpi` | Resolution of those renders; omitted, the runtime's `default_page_views_dpi` applies (72 unless configured otherwise). Only has an effect alongside `page_views = true`. |
| `max_page_images` | How many of the images embedded in the pages the extraction keeps: `0` keeps none, and a positive `N` caps them — per page on some models, across the whole document on others. Omitted, the model preset's own limit applies; the default models have none, so every image is kept. |
| `page_image_captions` | Requires a model that captions the images it pulls out: on any other, the run fails with a capability error. It does not switch captioning on — a caption-capable model returns its captions whether or not this is set — so it only guards a method that depends on captions against the wrong model. |
| `render_js` | Web pages only: runs the page's JavaScript before reading it. The web-page model (`@default-extract-web-page`) honours it; other models ignore it or refuse the run. |
| `include_raw_html` | Web pages only: also keeps the fetched page's raw HTML, readable as `$page.text_and_images.raw_html`. The web-page model honours it; other models ignore it or refuse the run. |

**With an `Image` input**, `page_views` and `page_image_captions` cannot be turned on, and `page_views_dpi` and `max_page_images` cannot be set at all: they describe a document's pages, and validation rejects them on an image.

**A web page is read only with `model = "@default-extract-web-page"`.** Its input is still a `Document`, the page's URL in the `url` field, and its input slot carries `intent = "webpage"` (section 12a), but the default extraction model reads files, not web pages: given a web page, it fails the run at this step with `Could not identify file type of given bytes`, after validation has passed. A URL to a PDF is a PDF, which the default reads. A PDF's slot takes no `webpage`, whether the PDF is uploaded or given by its URL.

### PipeStructure — read a spreadsheet into records

**Given a spreadsheet `Document`, it reads one table into a list of records, one per data row, and calls no model.** The file is an Excel workbook (`.xlsx`) or a CSV file, judged from its bytes, then its media type, then its name; any other format, a legacy `.xls` or an `.ods` included, is refused with `input.file_type_unsupported`.

```toml
[concept.ExpenseWorkbook]
description = "An expense workbook holding an Expenses Table"
refines     = "Document"

[concept.ExpenseRow]
description = "One row of an expense workbook"

[concept.ExpenseRow.structure]
row            = { type = "integer", description = "The row's position in the Table", required = true }
invoice_number = { type = "text", description = "The invoice number", required = true }
amount         = { type = "number", description = "The amount" }
category       = { type = "text", description = "The expense category, empty when not yet filled" }

[pipe.read_expenses]
type        = "PipeStructure"
description = "Read the rows of the expense workbook"
inputs      = { workbook = "ExpenseWorkbook" }
output      = "ExpenseRow[]"
table       = "Expenses"
row_field   = "row"
```

- **One input, single, whose concept is `Document` or refines it**, never a concept holding a `Document` in a field.
- **The output is a variable list of a flat structured concept**: `Foo[]`, never `Foo` or `Foo[N]`, whose fields are each `text`, `integer`, `number`, `boolean`, `date` or `datetime`, or carry `choices`: no `concept` or `list` field. The table decides how many records come out.
- **`model` is refused on this path.** It reads; it never infers.
- **Which rows, in a workbook.** `table` names an Excel Table (Insert > Table) or, when the workbook holds no Table of that name, a named range (Formulas > Define Name): one rectangle of cells whose first row is the header and every row under it a data row. Both are compared ignoring case. `sheet_range` reads the rows typed on a plain sheet (below). With neither, the step reads the workbook's only Table, and refuses a workbook holding several or none. `table` and `sheet_range` exclude each other, and a CSV file, which is one table, takes neither: the run is refused when it reads one.
- `row_field` names an `integer` or `number` field that receives each row's position among the data rows, counted from 1, which `table_fill = "update"`'s `match_row` finds the row by (section 6, `PipeDocGen`). No column may match it.
- **Columns are matched to fields ignoring case, spaces, dots and underscores**, so a `Unit price` column fills `unit_price`. A column matching no field is ignored; a required field matching no column, or a column matching two fields, is refused. An empty cell takes the field's default, or nothing, and a value that does not convert fails the step, naming the row and the field.

**A `PipeStructure` over a `Text` input, which asks a model to structure it, is outside the authoring subset**: a bundle you read may carry one, but write a `PipeLLM` with a structured output concept instead.

#### A range on a plain sheet

**Most workbooks people keep have no Excel Table**: a title, a header row, the rows and sometimes a total, typed straight onto a sheet. `sheet_range` reads them:

```toml
[pipe.read_expense_sheet]
type        = "PipeStructure"
description = "Read the expense rows under the sheet's title"
inputs      = { workbook = "ExpenseWorkbook" }
output      = "ExpenseRow[]"
sheet_range = { sheet = "Expenses", header_row = 3 }
row_field   = "row"
```

- `sheet` names the worksheet, compared ignoring case. Omit it when the workbook holds one worksheet, as when the users' sheets are named differently; a workbook holding several is then refused.
- `header_row` is the sheet row of the header, counted from 1. Omit it when the header is the sheet's first row holding a value, and name it when a title stands above the header, which would otherwise be read as the header. `sheet_range = {}` reads the only sheet from its first filled row.
- **A sheet holding one Excel Table is read as that Table**, and `header_row`, when given, must be its header row; a sheet holding several Tables is refused. A user who turns the range into a Table keeps the method working.

**A plain range declares nowhere where it ends, so it is found by strict rules**, and a sheet the rules cannot settle refuses the run, naming the sheet and the cell (`Expenses!A9`), never a cell's value. These are the shapes an author meets:

- **The header** holds its column headers side by side, from its first filled cell to the first empty one. A merged header cell, a second block of headers further along the row, and a header formula the workbook stores no value of are refused.
- **The data rows** run down to the first row holding no data in the columns. A formula holds data when the value the workbook stored for it is not empty. Hidden rows and columns are read like any other.
- **Nothing below, nothing beside.** Data in the columns below the range, such as a further block after a blank row or an "Approved by" note, is refused even past a blank row, so a sheet whose rows are split by intentional blank rows cannot be read: move a note out of the range's columns. A value in the column just left or right of the headers, on any row of the range, is a column with no header, refused too; values past an empty column are another part of the sheet and are left alone.
- **A totals line is not a record.** It is the first row holding, in one of the columns, a lone aggregate of that column's data rows, from the first data row through the row just above, over two rows at least: `=SUM(D4:D20)` or `=SUBTOTAL(109,D4:D20)`, or `AVERAGE`, `MIN`, `MAX`, `COUNT`, `COUNTA`, `PRODUCT` or `AGGREGATE` over the same range. A formula doing more, such as `=SUM(D4:D20)*1` or `SUMIF`, and a cumulative column such as `=SUM($D$4:D4)` filled down, are columns of the records, and a total typed as a value is a data row, which the concept's field types usually refuse. The totals line ends the data and is not counted in the positions, so a subtotal in the middle of the rows stops them there and the rows after it are refused: move it below the records.
- **Footer rows** directly after the totals line, each holding a text label beside formulas that build on the total, such as a `VAT` line `=D21*0.2` and a `Grand total` `=D21+D22`, are not read either. A row there with a typed number, or with no label, is data below the totals line, refused.
- **Pre-filled rows**, formulas filled down ahead of the rows to come that store an empty text, such as `=IF(A5="","",B5*C5)` down to row 500, are neither read nor refused, and a total may stand under them. A workbook saved by a program that calculates nothing stores no values: such rows are skipped with a warning, and a header holding such a formula is refused, both cured by opening the workbook in Excel or LibreOffice and saving it.
- **Merges.** Beyond the header, a merged range crossing the left or right edge of the columns is refused; one merged down inside the data, such as a category spanning two rows, reads as its first cell on every row it covers.
- **The sheet's filter**, when it has one, must start on the header row and cover exactly the columns.

Fixing the cell a refusal names, or turning the range into an Excel Table, makes the sheet readable: tell the user which, rather than loosening the method. The MTHDS specification's "Finding a Sheet Range" holds the complete rules. Test such a method on a workbook whose rows are plain cells, since a sheet holding a Table is read as that Table.

### PipeSearch — search the web

```toml
[pipe.search_topic]
type        = "PipeSearch"
description = "Search the web for information on a topic"
inputs      = { topic = "Text" }
output      = "SearchResult"
prompt      = "What is $topic?"
# model           = "$standard"                # optional: "$standard" or "$deep"
# from_date       = "2026-01-01"               # optional, YYYY-MM-DD
# to_date         = "2026-06-30"               # optional, YYYY-MM-DD
# include_domains = ["reuters.com", "bbc.com"] # optional: only these domains
# exclude_domains = ["example.com"]            # optional: never these domains
# max_results     = 5                          # optional: omitted, the provider's default
```

**Required:** `prompt`, a query template that takes `$variable` shorthands. **Output** MUST be `SearchResult` or a concept that refines `SearchResult`: an `answer` text and a `sources` list with title, URL, and snippet for each source.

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

### PipeDocGen — print a document file

**It calls no model.** It prints what earlier steps produced as one file, a PDF, an Excel workbook, a Word document or a PowerPoint deck, by laying its inputs out or by filling a template with them, so it spends no inference and prints the same file from the same inputs. The model work, such as writing the report or extracting an invoice's fields, is done by the steps before it. Its output is a `Document`: the stored file, whose URL ends in the file's name.

```toml
[pipe.write_report]
type        = "PipeLLM"
description = "Write site notes up as an inspection report"
inputs      = { notes = "Text" }
output      = "Markdown"
prompt      = """
Write these site notes up as an inspection report in Markdown, with a heading for each area inspected.

@notes
"""

[pipe.print_report]
type        = "PipeDocGen"
description = "Print the inspection report as a PDF"
inputs      = { report = "Markdown" }
output      = "Document"
format      = "pdf"
filename    = "inspection-report"
```

**Required:** `format`, one of `pdf`, `xlsx`, `docx` or `pptx`, which sets the file's type and suffix. **Output** MUST be `Document` or a concept refining it, and one file: no `[]` or `[N]`.

**Optional fields:**

| Field | What it does |
|-------|--------------|
| `template` | An inline HTML template, for `pdf` only (below). |
| `template_file` | A template file beside the bundle, its path relative to the `.mthds` file that names it and inside the bundle's directory: an `.html` file for `pdf`, and the `.xlsx`, `.docx` or `.pptx` file itself for the other formats. Never together with `template` or `template_input`. `pptx` requires one, or a `template_input`. |
| `template_input` | The input whose file is the office template, for `xlsx`, `docx` or `pptx`: the run supplies the file to fill (below). Never together with `template` or `template_file`. |
| `table_fill` | How a list input's records fill a Table of an office template, or a workbook's named range: `replace`, the default, `append` or `update`, the last two for `xlsx` only (below). |
| `sheet_range` | Under `append` or `update`, the range on a plain sheet a list fills instead of a Table or a named range, `{ list = "expenses" }` (below). |
| `match_on`, `match_row`, `cells` | Under `table_fill = "update"` alone: how a record finds its row, and which cells it may write (below). |
| `filename` | The file's name without its suffix, a Jinja expression over the inputs such as `"invoice-{{ invoice.invoice_number }}"`. Omitted, it is the pipe's code, or with a `template_input` the name of the input's file. |
| `model` | The document engine that prints the file. Omit it: the deck's default engine for the format, with or without a template, prints it. A reference the user asks for is checked with `doc_gen`, as "Model references" says. |

**Without a template, the step lays its inputs out itself**, for `pdf`, `xlsx` and `docx`; `pptx` has no layout of its own and always takes a `template_file` or a `template_input`. A single input is the document itself, and several inputs each get a section, in the order `inputs` declares them. In a PDF, a structure's scalar fields make a grid of labels and values, a list of a declared structure whose fields are all flat makes a table, and a nested structure makes a section; a `Text` prints as plain paragraphs and a `Markdown` formatted, with its headings, lists, tables and links; an `Image` prints as a picture with its caption, an `Audio` as its name and address, an `Html` as its text with the tags removed, and a `YesNo`, `Choice` or `Rating` as its verdict alone. **So the report an LLM writes for a document is declared `Markdown`**, as in the example: declared `Text`, it prints its `#` and `**` as they are.

**A `pdf` template is HTML**, inline in `template` or in an `.html` `template_file`, rendered as a `PipeCompose` template of the `html` category is: `$var` and `@var`, the `format` and `tag` filters, autoescaping. A fragment is wrapped in a print stylesheet with a running header and page numbers; a whole HTML document prints as written, with its own CSS page setup.

```toml
[pipe.print_invoice]
type        = "PipeDocGen"
description = "Print the invoice from an HTML template"
inputs      = { invoice = "Invoice" }
output      = "Document"
format      = "pdf"
filename    = "invoice-{{ invoice.invoice_number }}"
template    = """
<h1>Invoice $invoice.invoice_number</h1>
<p>From $invoice.vendor_name. Total due: {{ '%.2f' % invoice.total_amount }}.</p>
"""
```

- **It renders strictly.** Every field a template or a `filename` reads, `invoice.vendor_name`, or `line.amount` inside `{% for line in invoice.lines %}`, must exist on its input's concept, which validation checks, and a value missing at run time fails the step rather than printing as empty text. An optional input is read only under a guard, `{% if notes %}…{% endif %}`.
- A `Markdown` input prints formatted with no filter; Markdown held in a plain text field takes the `markdown` filter, `{{ invoice.notes | markdown }}`.
- Format a number as `{{ '%.2f' % invoice.total_amount }}`: the `format` filter is the template's own, not Jinja's.
- Unlike a prompt, a template need not read every declared input.

**An office template file is filled from the inputs as plain data**: no sigils and no filters, and a verdict is its value alone (a `YesNo` its boolean, a `Choice` its key, a `Rating` its level). Its placeholders follow its engine's conventions, which this reference does not teach, so name one only when the user supplies the file; otherwise print a format the step lays out itself.

**What a runner prints depends on its document engines.** A `pdf` laid out from its inputs prints on the built-in engine. A `pdf` from a template, and an `xlsx`, a `docx` or a `pptx`, need engines a runner may not have: a step whose engine the runner lacks is refused when the method loads, naming the engine, so `mthds_validate` reports it before any run spends credit. Tell the user, and offer the PDF laid out from the inputs rather than changing the format in silence.

A dry run composes the document for real against mock inputs, which checks the template and the file name, prints nothing and outputs a mock `Document`.

#### A file the run supplies, and filling its Table

**`template_input` fills the caller's own file**: the method takes a workbook, a Word document or a deck as an input and returns a filled copy of it. The input is declared single and required, as `Document` or a concept refining it; it is the template, not data, so the step's other inputs fill it. **The output is a new file**, named after the input's file unless `filename` says otherwise; the caller's file is never changed in place. The file must be of the step's `format`, judged from its bytes, or the run is refused with `input.file_type_unsupported`. Validation cannot see a file the run has not supplied yet, so a valid verdict carries a `pipelex.docgen.template_warning` saying the template is checked when a run supplies it: that is expected, not a finding to fix. When the run starts, a template the engine finds unfit refuses it as `pipelex.docgen.template_input_unfit`.

**`table_fill` says what a list input's records do to a Table of an office template**, `template_file` or `template_input`: `replace`, the default, writes them over the Table's rows, a null or empty list emptying it; `append`, for `xlsx` only, adds them after the rows the Table already holds, a null or empty list appending nothing, and a record's null field leaving its new cell empty, save a calculated column's formula, which it keeps; `update`, for `xlsx` only, writes each record into the one row it matches. A Table's own totals row (Table Design > Total Row) is refused under `replace` and `append`, which grow the Table, and kept under `update`. **A list input of records, a list of a structured concept, fills the Table named after it**, or the named range of that name (below), the two names compared ignoring case, spaces, dots and underscores, so the list input `expenses` fills the Table `Expenses` while one named `expense_rows` fills nothing; a list of single values, such as `Text[]`, fills no Table. Under `append` or `update`, a list input of records reaching neither a Table nor a named range of the workbook is refused, the refusal naming the list and the Tables found: in a method's own `template_file`, at validation and the dry run, as `pipelex.docgen.template_invalid`; in a workbook supplied through `template_input`, when the run starts, as `pipelex.docgen.template_input_unfit`. Rows typed on a plain sheet, with neither, are filled through `sheet_range` instead (below).

**A named range** (Formulas > Define Name), one rectangle of cells whose first row is the header, **is filled as a Table is**, under all three fills, with these differences:

- **Its definition follows the rows** a `replace` or an `append` leaves it, so `=SUM(Expenses)` covers them. An append, or a replace that grows it, also extends the formulas referring to its columns by address, as on a plain sheet (below); a replace that shrinks it rewrites none, and the template check warns of a formula referring to part of its rows.
- **A column holding a formula on every data row is a calculated column**: a null keeps its formula, a value for it fails the fill, and an update never writes it.
- **A null leaves a named range of several cells exactly as written**, whether the null matches it or a null structure holds it, under every fill.
- **Refused, naming both**: two named ranges, or a named range and a Table, sharing a cell. A workbook name holding a constant or a formula, such as `={0.1,0.2}`, that a list of records matches is refused too.

```toml
[concept.ExpenseCompletion]
description = "The category found for one expense, keyed by its invoice number"

[concept.ExpenseCompletion.structure]
invoice_number = { type = "text", description = "The invoice number, copied from the row", required = true }
category       = { type = "text", description = "The expense category found" }

[pipe.append_expenses]
type           = "PipeDocGen"
description    = "Add the extracted expenses to the caller's expense workbook"
inputs         = { workbook = "ExpenseWorkbook", expenses = "ExpenseRow[]" }
output         = "ExpenseWorkbook"
format         = "xlsx"
template_input = "workbook"
table_fill     = "append"

[pipe.complete_expenses]
type           = "PipeDocGen"
description    = "Write the categories found into the caller's expense workbook"
inputs         = { workbook = "ExpenseWorkbook", expenses = "ExpenseCompletion[]" }
output         = "ExpenseWorkbook"
format         = "xlsx"
template_input = "workbook"
table_fill     = "update"
match_on       = ["invoice_number"]
```

`ExpenseWorkbook` and `ExpenseRow` are the concepts the `PipeStructure` example declares. Under `update`:

- **A record finds its row by exactly one of two ways.** `match_on` names the fields whose columns are the Table's key; `match_row = "row"` names the field holding the row's position among the Table's data rows, an integer or number field filled by the `row_field` of the `PipeStructure` that read the Table (section 6, `PipeStructure`). **The key or the position travels unchanged, never produced by a model**: a `PipeBatch` over the rows keeps the order, and the record is assembled by a `PipeCompose` construct taking `row = { from = "expense.row" }` beside what the model found. At least one list input must carry the matching fields, or the method is refused when it loads.
- **A null leaves its cell as it was**: it means the method produced nothing for that cell, unlike `replace` and `append`, whose nulls the `table_fill` paragraph above describes.
- **`cells`** is `fill_empty`, the default, which writes only empty cells and fails the step on a non-empty cell holding a different value, or `overwrite`, for corrections. A formula cell and a calculated column are never written.
- **All or nothing**: a key twice in the Table, a record matching no row and two records matching one row fail the step before anything is written.

`match_on`, `match_row` and `cells` are refused under any other fill. **An `append` or `update` needs an engine that declares it**: one that does not is refused when the method loads, `model.capability_unsupported`, which `mthds_validate` reports; tell the user rather than changing the fill in silence.

#### Filling a range on a plain sheet

**A list fills a sheet the method names, not one named after it.** A user's sheet is as often `Sheet1` or `Feuil1` as `Expenses`, and the method cannot rename it, so with `sheet_range` the step says which list fills which range:

```toml
[pipe.append_expenses_to_sheet]
type           = "PipeDocGen"
description    = "Add the extracted expenses under the rows typed on the caller's sheet"
inputs         = { workbook = "ExpenseWorkbook", expenses = "ExpenseRow[]" }
output         = "ExpenseWorkbook"
format         = "xlsx"
template_input = "workbook"
table_fill     = "append"
sheet_range    = { list = "expenses" }
```

- **`list` is required.** It names the list of records that fills the range, by its path in the step's data, its input first, so a list a structured input holds is `report.lines`; that list fills the range and no Table or named range, and a `list` the inputs do not declare as a list of records at that path is an error of the template check. `sheet` and `header_row` are `PipeStructure`'s, and the same rules find the range: the example names no `sheet`, so it fills a workbook of one worksheet whatever its name, and a method names one only for a template it owns or a sheet the user names. So a method that reads the rows and then updates them by `match_row` gives both steps the same `sheet` and `header_row`, and the positions the read gave are the rows the update writes.
- **Only `append` and `update`.** `sheet_range` under `replace`, the default, is refused when the method loads: on a range found by rules, a wrong boundary would clear the user's rows rather than fail. It also needs `format = "xlsx"` and a `template_input` or a `template_file`; a template the method owns can hold a Table instead.
- **An append writes after the last data row, into pre-filled rows first**, each keeping its styles and formulas; the rows past them copy the format and formulas of the last pre-filled row, or of the last data row, never its values. A formula of a pre-filled row, of the last one carried down, or of a column holding a formula on every data row stays even where the records fill its column: a null keeps it, and a value for it fails the step when it runs, the template check flagging such a field only under `update`.
- **The totals line and its footer rows move down** under the appended rows, with their formulas, styles and merges. A formula covering a column's whole data, such as `=SUM(D4:D20)`, is extended to the new rows, on any sheet, in the workbook's names and in a chart's series, and a reference to the total, such as a VAT line's `=D21*0.2`, follows it. A reference to part of the rows, such as `=AVERAGE(D4:D6)`, or to a single cell is left as written, and the template check warns of it: tell the user to refer to the whole column, such as `D:D`, or to turn the range into a Table, whose structured references always follow it. With a single data row, `=SUM(C4:C4)` is extended while `=SUM(C4)` and `=SUM(B4:D4)`, which name that one record, are kept and warned about, and a running balance such as `=SUM($C$4:C6)` keeps counting from its own row. A reference built from text, through `INDIRECT` or `OFFSET`, or inside a data validation's or a conditional format's formula, is not seen.
- **An append is refused, naming the cell**, when the rows the totals would move into are not empty in the range's columns or hold a named cell or a merge (a name of several cells is no obstacle), when a merge reaches onto the totals rows from other rows, and when pre-filled rows lie below the totals line. The template check reports a named cell or a merge on the row right under the totals as an error, but one further down only as a warning saying how many appended records reach it, so a larger append fails when it runs on a template that validated.
- **A total under a single sample row is refused.** When the last data row is one of the two rows under the header and one of its cells aggregates the data rows above it, such as `=SUM(D2:D2)` or `=MAX(C$2:C2)`, the append is refused whatever else the row holds, unless that formula is the cell above's filled down: a numbering column such as `=COUNTA(B$1:B2)`, and an aggregate of the header alone, are appended under as usual. The template check reports it as an error, so a method's own `template_file` fails at validation: tell the user to add a second sample row, move the total out of the range's columns, or turn the range into a Table.
- **An update matches and writes the data rows** as it does a Table's, by `match_on` or `match_row`. The totals line, the footer rows and the pre-filled rows are never matched, written or moved, and a column holding a formula on every data row is a calculated column, never written: a field bound to it is refused.
- **A range the rules cannot settle is refused**, naming the sheet and the cell, by the rules of `PipeStructure`'s "A range on a plain sheet" above: in a method's own `template_file`, at validation and the dry run; in a workbook supplied through `template_input`, when the run starts, as `pipelex.docgen.template_input_unfit`. A sheet holding one Excel Table is filled as that Table.
- **The engine must declare `sheet_range`**: one that does not is refused when the method loads, `model.capability_unsupported`.

#### Template files

**A template file travels with the bundle**, as its `.mthds` files do: a runner that receives the bundle without it refuses the step when the method loads. **The workshop finds it**: given the bundle directory as `method_dir`, it reads the folder's `.mthds` files, looks each step's `template_file` up among the folder's files from the directory of the `.mthds` file naming it, sends what it finds beside them, keyed by that `template_file`, and lists every file it sent in `files_sent`. A template the folder does not hold, or holds only where its rule leaves it out, is not sent, and the runner reports it as not supplied; one reached through a nested repository, or held only in another letter case, is refused at `method_dir`, naming the cause.

**What belongs to the folder** is every file under it except one whose path has a segment starting with a dot, one under `__pycache__/`, `node_modules/`, a Python virtual environment or a nested repository, and one a `.gitignore` inside the folder excludes, read as git reads it; a `.gitignore` above the folder does not count. A symbolic link the rule does not exclude refuses the folder, so a file is copied into it, never linked. A `.gitignore` is how a file the method does not own is kept out: `mthds_download_artifacts` writes one holding `*` into each `runs/` it creates, so a saved run is never part of the method, and a `runs/` saved into before the workshop wrote one needs it written by hand.

**Listed in `files` instead**, a template file goes as a `{path}` item beside the `.mthds` files, never inline, keyed the same way. Before sending anything, the workshop refuses a listed template file no step names, which catches a misspelled `template_file` and the `method-graph.html` page `mthds_validate` writes beside the bundle; one a step reaches through a link out of its file's directory; and one path naming a different file beside each of two `.mthds` files.

**The limits are the workshop's and the runner's today**: a request carries at most 16 `.mthds` files of at most 1 MiB each, which a folder is held to before anything is sent, and at most 32 template files of at most 5 MiB each, its `.html` templates at most 512 KiB in all, which the runner refuses past that as too large; the hosted gateway's limit binds the total first, at about 7.4 MiB beside a small bundle.

**Write the template file before the `.mthds` file that names it.** The hook sends no template it cannot find, so the API refuses the step as not supplied and blocks the edit, and writing the template afterwards does not run the hook again. When the block came first, save the `.mthds` file again once the template exists; never edit the step to get past it.

**A workshop older than the folder form does not take `method_dir`**: its tools' schemas lack it, and a call carrying it is answered *Provide MTHDS files, a method_ref address, or a method_id.*, since such a workshop drops an argument it does not know. It is a cached release to refresh with `npx -y @pipelex/code-mcp@latest`, which takes effect once the host restarts the server and reloads its tools. Say so, and until then list the bundle's files, saying that you do. Submit every `.mthds` file beneath the bundle directory **except anything under a `runs/` directory**, and every template file a `PipeDocGen` step names. Prefer the path form `{path: <absolute path>}`, **the root `.mthds` file first**, as nothing above its directory is read. The workshop refuses a path outside **its own** working directory, where the harness launched it; relaunching the harness from a directory holding the bundle cures that. Inline `{content, uri: <path relative to the bundle dir>}` is the fallback for a bundle with no template file; **for a templated one, stop and ask for that relaunch**. Never send that workshop a `method_dir` again, least of all beside a `method_id` on a run: it drops the folder and runs the saved method instead.

**A workshop older than template files refuses one** as *Path is not a .mthds file*: the same refresh cures it. Never rewrite the step to do without its template to get past it.

**The catalog stores no template file yet**: `mthds_save_method` takes `.mthds` and `.py` files alone, so a saved method whose step names a template file does not load by its id, while its directory still validates and runs as `method_dir`. A `template_input` step names no template file: its template is a run input, so nothing travels with the bundle for it.

**A `pipelex.docgen.template_warning` in a valid verdict's `warnings`** is the template check's finding in the file a step names, a problem item located at the step's pipe (`location.pipe`) whose `params` carry `template`, the file as the step names it, and `finding`, what the check found and, when it says, where in the file, such as a field that matches no input of the step. It never changes `is_valid`, but the printed file may show it. A skill that writes the method fixes it in the template it wrote, or in the step, and validates again; a template the user supplied is theirs, so name the finding and ask before changing it. A skill that only reads or runs the method reports it with the verdict. **A `template_input` step's warning is the exception**: its `template` names the input, such as `the input 'workbook'`, and its `finding` says the template is checked when a run supplies it. Every valid verdict of such a step carries it, so no skill fixes it, asks about it or reports it as a finding; at most, say that the caller's file is checked when the run starts.

### PipeFunc — call a Python function of the method's folder

```toml
[pipe.capitalize_text]
type          = "PipeFunc"
description   = "Uppercase the input text"
inputs        = { text = "Text" }
output        = "Text"
function_name = "funcs.text_utils.capitalize"
```

The module `funcs/text_utils.py`, under the method's root, defines the function as Pipelex expects it:

```python
from pipelex.core.memory.working_memory import WorkingMemory
from pipelex.core.stuffs.text_content import TextContent
from pipelex.system.registries.func_registry import pipe_func


@pipe_func()
def capitalize(working_memory: WorkingMemory) -> TextContent:
    text = working_memory.get_stuff_as_str("text")
    return TextContent(text=text.upper())
```

This is how Pipelex marks a function as callable from a method and calls it, which the standard leaves to the runtime: the `@pipe_func()` marker, which takes no argument, on a top-level `def` or `async def` that the module defines itself, never one it imports or assigns; one parameter named `working_memory` of type `WorkingMemory`, which holds the step's inputs by name; and a return type that is a `StuffContent` matching the step's `output`, such as `TextContent`. **Never write `@pipe_func(name=…)`**: a function has no name but its import path, and the argument is refused.

Only use this when a step needs the user's own Python code, or exact values read from a file of its inputs ([below](#opening-the-file-of-an-input)). Otherwise prefer PipeCompose or PipeLLM.

**`function_name` is the function's Python import path from the root of the method's tree, never a bare function name or a registry key.** The root is the nearest directory holding a `METHODS.toml`, at or above the folder the runtime is handed, or that folder itself when there is none; for a bundle of a dependency, it is that dependency's own root. The name splits at its last dot into a module path and the function's name: `funcs.text_utils.capitalize` names the function `capitalize` of the module `funcs.text_utils`, which is the file `funcs/text_utils.py` under the root or the package `funcs/text_utils/__init__.py`, each dot of the module path read as a `/`. The path starts at the root whichever folder the `.mthds` file sits in, so a step keeps its `function_name` when its bundle file moves, unlike a `template_file`. The modules that module imports resolve from the same root (`from funcs.rates import VAT_RATE`), so a helper module can sit in a subdirectory and relative imports work. Keep the Python in the method's folder, beside its bundles, and out of what the folder leaves out, such as a directory whose name starts with a dot or a file a `.gitignore` ignores.

Validation refuses a `function_name` that breaks one of these rules:

- The name holds at least one dot. A bare name such as `capitalize` names no module and is refused as the bundle is read.
- Every dot-separated segment is a Python identifier that is not a Python keyword and that NFKC normalization leaves unchanged, so `funcs.text-utils.capitalize`, `funcs.class.capitalize` and a segment holding a ligature such as `ﬁ` or a fullwidth letter are refused.
- The module path names a module of the method's tree: the tree holds `<module path>.py` or `<module path>/__init__.py`. A tree holding both, such as `funcs/text_utils.py` beside `funcs/text_utils/__init__.py`, is refused as ambiguous.

Pipelex then reads the module's source, without running any Python, to prove that it defines the function as a top-level `def` or `async def` carrying `@pipe_func()`, and refuses the step otherwise as `pipe_func_function_refused`, located on its `function_name` and saying what is missing. The function is imported, and its signature and return type checked, when the step first runs.

**A flat `function_name` is the retired function registry's key**, from a method written before import paths: rewrite it as the import path of the module defining the marked function, ending in the function's own `def` name even where a `@pipe_func(name=…)` marker registered it under another, and drop that marker's argument. Where the pipelex CLI is installed, `pipelex fix function-names <method dir>` does both, and reports a name it cannot resolve rather than guessing. A runner that answers a dotted name with `not found in registry` runs a pipelex that predates import paths, so the runtime is too old, not the name wrong: say so, and never shorten the name to get past it.

#### Opening the file of an input

**A `Document`, an `Image` or an `Audio` reaches a function as a reference**: its `url` names the file and does not open it, and a function cannot fetch it. **`working_memory.file_path(content)` returns a `pathlib.Path` to a local copy of the file**, which `openpyxl`, `pandas` or `open()` reads. **So when a method needs exact values from a file, such as given cells of a workbook, a sheet other than the first or the link behind a cell, a `PipeFunc` opens the file and reads them with no model**: an extraction reads through a model, which can drop or misread a value, and a `PipeStructure` reads only one table's rows as records.

```toml
domain    = "budget_cells"
main_pipe = "read_budget_cells"

[concept.BudgetWorkbook]
description  = "A budget workbook"
refines      = "Document"
file_formats = ["xlsx"]

[concept.BudgetCell]
description = "One filled cell of a budget workbook, as the workbook stores it"

[concept.BudgetCell.structure]
address = { type = "text", description = "The cell's address, such as B4", required = true }
value   = { type = "text", description = "The value the workbook stores in the cell, written as text; absent for a formula whose result was never calculated" }
formula = { type = "text", description = "The cell's formula, when it holds one, or the range of a what-if data table, which stores no formula text" }
link    = { type = "text", description = "Where the cell's hyperlink points, a web address or a place in the workbook, when it has one" }

[pipe.read_budget_cells]
type          = "PipeFunc"
description   = "Read every filled cell of the budget workbook's first sheet"
inputs        = { budget = "BudgetWorkbook" }
output        = "BudgetCell[]"
function_name = "budget_cells.read_cells"
```

The module `budget_cells.py` sits at the method's root:

```python
import openpyxl
from openpyxl.worksheet.formula import ArrayFormula, DataTableFormula

from pipelex.core.memory.working_memory import WorkingMemory
from pipelex.core.stuffs.list_content import ListContent
from pipelex.system.registries.func_registry import pipe_func

from structures import budget_cells__BudgetCell


@pipe_func()
def read_cells(working_memory: WorkingMemory) -> ListContent[budget_cells__BudgetCell]:
    path = working_memory.file_path(working_memory.get_stuff_as_document("budget"))
    stored = openpyxl.load_workbook(path, data_only=True).worksheets[0]
    sheet = openpyxl.load_workbook(path).worksheets[0]
    cells = []
    for row in sheet.iter_rows():
        for cell in row:
            if cell.value is None:
                continue
            value = stored[cell.coordinate].value
            formula = cell.value if cell.data_type == "f" else None
            if isinstance(formula, ArrayFormula):
                formula = formula.text
            elif isinstance(formula, DataTableFormula):
                formula = f"data table over {formula.ref}"
            link = cell.hyperlink
            cells.append(
                budget_cells__BudgetCell(
                    address=cell.coordinate,
                    value=None if value is None else str(value),
                    formula=formula,
                    link=(link.target or link.location) if link else None,
                )
            )
    return ListContent[budget_cells__BudgetCell](items=cells)
```

- **A function returns the method's own concepts** by importing the classes Pipelex generates from them where it runs the function: `from structures import <domain>__<Concept>`, a list being `ListContent[<domain>__<Concept>]`. The method ships no `structures` module, and its Python never declares a `StructuredContent` class, which the hosted platform refuses. Never loosen the output to `Text` to get past a mismatch: fix the function.
- **Which files a function can open**: every file of the inputs the step declares in `inputs`, at any depth, such as each item of a `Document[]`, a document or an image in a field of a structured concept, or the images of a `Page`. Pass the content as it is read from the memory, such as `working_memory.file_path(claim.photo)`. A file that only an undeclared input holds is refused, so declare that input.
- **The path names a temporary copy made for this one call**, with the file's own name and extension. It is deleted when the function returns, so return what was read from it, never its path, and changing it changes nothing of the original.
- **Every file of the declared inputs is read before the function runs**, opened or not. A missing file, a URL that does not answer, a file past a limit or a file the run may not read fails the step before any of its Python runs, with an error naming the input, such as `input.too_large` at `claims[2].photo`.
- **The limits on the hosted platform**: 50 MiB for one file and 100 MiB for all the files of one call, and the function runs with 1 GiB of memory and 60 seconds. `openpyxl` and `pandas` are installed there.
- **A formula's value is what a spreadsheet program last calculated.** `data_only=True` reads that stored result, and the default mode reads the formula, which is why the example opens the workbook both ways. A workbook saved by a program that calculates nothing, `openpyxl` included, stores no result, so such a cell's value reads `None`: report it, never drop it or compute it yourself. `openpyxl` gives most formulas as text but an array formula and a what-if data table as objects, which a text field refuses, hence the example's two `isinstance` branches.
- **A large workbook needs read-only mode.** In its default mode `openpyxl` holds every cell in memory: a densely filled workbook of 20 MiB needs about 800 MiB, and one near 50 MiB runs out of memory. `openpyxl.load_workbook(path, read_only=True, data_only=True)` reads the rows one after the other, so a 49 MiB workbook of numbers stays near 170 MiB; it still holds every distinct text of the workbook in memory, and so does what the function keeps, so read only the cells the method needs and keep only what it returns. Close it with `workbook.close()`. `pandas.read_excel` also stays far below the default mode. **Read-only mode gives no links and no comments**: its cells have no `hyperlink` and no `comment`, so a function that reads them uses the default mode, which bounds the size of the workbook it can open. Reading every cell of a large workbook also takes time in any mode, against the 60 seconds.

**`PipeFunc` is experimental on the hosted plane.** Its Python runs in a sandbox with no network access, and the feature is still in development, so a method that validates can still fail when it runs.

### PipeSignature — a contract-only header (forward declaration)

A `PipeSignature` declares a pipe by its **contract only** — `description`, `inputs`, `output`, and an optional `signature_for` hint — with **no implementation**. It is the C-style *forward declaration* that top-down design relies on: commit to what a pipe takes and returns before writing how it works.

```toml
[pipe.summarize_doc]
description   = "Produce a summary of a document (contract only)."
inputs        = { doc = "Document" }
output        = "Summary"
signature_for = "PipeLLM"   # optional hint: the intended implementation type
```

**Rules:**
- **No `type` field** — a pipe entry *is* a signature because it omits `type`. Writing `type = "PipeSignature"` is invalid and gets rejected at lint time; never write it.
- **No implementation fields** — no `prompt`, `steps`, `branch_pipe_code`, `outcomes`, etc. The signature is purely the contract.
- `inputs` and `output` are declared **explicitly**, exactly as any pipe — pipes never infer `inputs` from prompt sigils. Multiplicity (`[]`, `[N]`) works as usual.
- `signature_for` records the *intended* next-level type. It is a **hint, not a binding contract** — the implementation may override it. It may **not** be `"PipeSignature"`. Omit it if unsure.

**`signature_for` → operator or controller** (the next-level decision when you expand a signature):
- **Operator (leaf)** — a single step: `PipeLLM`, `PipeExtract`, `PipeStructure` (a spreadsheet's rows), `PipeSearch`, `PipeImgGen`, `PipeTranscribe` (a recording to text), `PipeSpeechGen` (a text to speech), `PipeDocGen`, `PipeCompose`, `PipeFunc`. Replace the signature with the concrete operator; that branch is done.
- **Controller (composite)** — multiple steps, iteration, branching, or parallelism: `PipeSequence`, `PipeBatch`, `PipeParallel`, `PipeCondition`. Replace the signature with the controller, wire its sub-pipes, and forward-declare each not-yet-built sub-pipe as its own `PipeSignature`.

**Header ↔ definition contract.** A concrete pipe satisfies a signature of the same code when their `inputs`/`output` match **by concept identity** — bare↔qualified (`Brief` ≡ `thisdomain.Brief`) and native (`Text` ≡ `native.Text`) spellings are equivalent, multiplicity compared structurally. Spelling need not be byte-identical, but both sides must declare `inputs`/`output` explicitly. A definition whose contract differs from its header is a hard error.

**Validation and the runnable gate:** validation (the `mthds_validate` MCP tool) always accepts reachable signatures — each mints a mock of its declared output — so a design scaffold with pending signatures still passes. A produced verdict reports `pending_signatures` — the library-wide list of pipes still declared as contract-only signatures (empty when the method is complete). It is the design's todo list. The method is **runnable** only when the verdict reports `is_runnable: true` with an empty `pending_signatures`. Live execution of a signature always fails (`PipeSignatureNotExecutableError`), so drain the backlog before running.

## 7. Prompt Template Shorthands

Applies to: `prompt` (PipeLLM, PipeImgGen, PipeSearch), `system_prompt` (PipeLLM), `text` (PipeSpeechGen, where `@variable` adds no tag), `template` (PipeCompose, and PipeDocGen's HTML template), and `{ template = "..." }` in construct fields.

| Shorthand | Expands to | Use |
|-----------|-----------|-----|
| `$variable` | `{{ variable\|format() }}` | Inline substitution. |
| `@variable` | `{{ variable\|tag("variable") }}` | Block insertion (put on its own line). |
| `@?variable` | `{% if variable %}{{ variable\|tag("variable") }}{% endif %}` | Conditional block. |

- Dotted paths work: `$user.name`, `@doc.summary`.
- Dollar amounts (`$100`) and version-like strings (`@2.0`) are NOT matched — must start with a letter or underscore.
- Trailing dots are treated as punctuation: `$amount.` → `{{ amount|format() }}.`
- Raw Jinja2 (`{{ ... }}`, `{% ... %}`) always works alongside the shorthands.

**Validation:** every variable in a prompt MUST be a declared input (root name), and every declared input MUST be referenced in the prompt at least once.

**Structured inputs auto-expand:** `@theme` formats ALL fields of `theme`. Don't manually enumerate fields unless you need a specific one inline (`$theme.palette.primary`).

## 8. Cross-Domain References

| Item | Same domain | Another domain |
|------|-------------|----------------|
| Concept | `"Invoice"` | `"finance.Invoice"` |
| Pipe (in `steps`, `branches`, `outcomes`, `default_outcome`, `branch_pipe_code`) | `"extract_text"` | `"finance.extract_text"` |

Both forms are valid wherever a concept or a pipe is referenced: a bare reference resolves within the bundle's own domain, and a domain-qualified one within the named domain. A third form, `alias->domain.code`, reaches a domain of a dependency. A pipe's definition key, `[pipe.<pipe_code>]`, is always bare.

When the bundle stays in one domain (the common case), use bare names everywhere.

## 9. Formatting Rules

- Keep `inputs = { ... }` on a single line.
- Use double-quoted strings; triple-quoted `"""..."""` for multi-line prompts.
- Put the main pipe (controller) before its sub-pipes for top-down readability.
- Don't redeclare a native concept code.

## 10. Common Mistakes to Avoid

- ❌ `inputs` field on a `PipeSequence` step — steps see the sequence's inputs automatically.
- ❌ A dotted input name (`"invoice.total" = "Number"`) — refused as `invalid_input_name`; declare the whole value and read `$invoice.total`, or bind the field in the calling sequence under a plain name.
- ❌ A binding step in a `PipeParallel`'s `branches`, or a dotted `batch_over` on a branch — bind in a sequence step before the parallel.
- ❌ A binding step carrying `pipe`, `batch_over`, `batch_as`, `nb_output` or `multiple_output`, or lacking `result`.
- ❌ A binding over a field that is not `required`, read through a plain input by the step producing the sequence's output, with no `?` on that output — refused as `optional_not_handled`; take the input as `X?` and guard it, or declare the output optional.
- ❌ A `result`, `batch_as`, `batch_over` or `input_item_name` starting with `_bound_` — the prefix is reserved.
- ❌ Adjectives or circumstances in concept names (`LongArticle`, `CounterArgument`).
- ❌ Plural concept names (`Invoices` — use `Invoice` plus multiplicity).
- ❌ An optional field written as a bare string — the shorthand is always a required text field.
- ❌ Omitting `prompt` on `PipeImgGen` because "the input is already a prompt" — `prompt = "$img_prompt"` is still required.
- ❌ Omitting `default_outcome` on `PipeCondition` because outcomes "look exhaustive" — still required.
- ❌ A `PipeCondition` that can reach `"continue"` with an output lacking `?` or `??`.
- ❌ `PipeParallel` output that is not `Composite` or a structured concept matching branch `result` names.
- ❌ A `combined_output` field on `PipeParallel` — there is none; the declared `output` is the combination.
- ❌ A `category` field on a `PipeCompose` — it belongs in the `template` table.
- ❌ Wrapping a construct literal in `{ value = ... }` — assign it directly.
- ❌ Writing a `dict` field — outside the authoring subset.
- ❌ Writing a `PipeStructure` over a `Text` — outside the authoring subset; use `PipeLLM` with a structured output concept instead. Over a spreadsheet `Document` it is the model-free reader.
- ❌ A spreadsheet `PipeStructure` with a `model`, or an output other than a variable list `Foo[]` of a flat structured concept.
- ❌ `table` and `sheet_range` on one step, or either for a CSV file — one region, and a CSV file is one table.
- ❌ A `sheet_range` with no `header_row` on a sheet whose title stands above the header — the title is read as the header.
- ❌ Declaring a concept named `Markdown`, `Choice`, `Rating`, `Audio`, `Transcript` or any other native — refused as `native_concept_redeclaration`.
- ❌ An LLM report bound for a `PipeDocGen` declared `Text` — it prints its Markdown marks as they are; declare it `Markdown`.
- ❌ An inline `template` on an `xlsx`, `docx` or `pptx`, or `template` and `template_file` together — the inline template is HTML, for a `pdf` only.
- ❌ A `pptx` without `template_file` or `template_input` — it has no layout of its own.
- ❌ A `template_input` that is optional, a list, or not a `Document` — the template is one supplied file.
- ❌ `table_fill = "append"` or `"update"` on a `docx` or `pptx` — they fill an `xlsx` only.
- ❌ A `PipeDocGen` `sheet_range` under `replace`, the default, or without `list` — it fills a range under `append` or `update`, from the list it names.
- ❌ An `update` record whose `match_on` key or `match_row` position a model wrote — carry it from the rows read, unchanged.
- ❌ A `PipeDocGen` output with `[]` or `[N]`, or of a concept that does not refine `Document` — the step prints one file.
- ❌ An `Audio` read in the prompt or template of a `PipeLLM`, `PipeImgGen`, `PipeSearch`, `PipeJudge` or `PipeSpeechGen` — no model listens through a template; transcribe it with a `PipeTranscribe` and read the transcript.
- ❌ A `PipeLLM` whose output is an `Audio`, or a `PipeExtract` over one — speech comes from a `PipeSpeechGen`, and text from a `PipeTranscribe`.
- ❌ `speakers = true` with a `Text` output — a plain text has nowhere to put a speaker; declare the output `Transcript`.
- ❌ A list or an optional input on a `PipeTranscribe`, or `[]` on the output of a `PipeTranscribe` or a `PipeSpeechGen` — one recording gives one transcript, one text one file; map the pipe with a `PipeBatch`.
- ❌ Markdown or SSML in the `text` of a `PipeSpeechGen` — its marks are spoken or ignored; write plain sentences.
- ❌ A `PipeTranscribe` or a `PipeSpeechGen` with no `model`, unless the user said the method runs only on a deployment with a default — the open runtime has no default for either, so the step fails validation there; name the preset.
- ❌ `default_value` on `concept`- or `list`-typed fields — not allowed.
- ❌ Referencing a variable in a prompt without declaring it in `inputs` — validation will fail.
- ❌ Declaring an `input` that no prompt references — also rejected.
- ❌ Adding implementation fields (`prompt`, `steps`, …) to a `PipeSignature` — it is contract-only.
- ❌ Writing `type = "PipeSignature"` — a signature header has NO `type` field at all; omitting `type` is what makes it a signature.
- ❌ `signature_for = "PipeSignature"` — must name a real implementation type, or omit it entirely.
- ❌ A definition whose `inputs`/`output` contract differs from its header's — they must match by concept identity.
- ❌ A hopeful key such as `placeholder`, `min_value`, `currency`, `color` or `icon` on a field, a slot, an option or an outcome — the keys are closed sets (section 12).
- ❌ A contract fact or `choices` on a slot whose concept is structured, a `Document`, an `Image` or an `Audio` — the structure's fields carry them; a file slot takes `file_formats` alone.
- ❌ `file_formats = ["jpg"]`, `["doc"]` or a list wider than its concept's — the tokens are the standard's, and a list only narrows.
- ❌ `tone = "green"` or any colour — a tone is `positive`, `caution`, `negative` or `neutral`.
- ❌ `part = "title"` on a `list` field, or two fields of one structure marked `verdict`.
- ❌ An `activity` or an `action` that is a template, holds a line break, or sits on a typeless `PipeSignature`, or an `action` turned mechanically from the `activity`.
- ❌ `role`, `intent` or `part` in a pipe's `hints`, or `stage`, `task`, `focus` or `stakes` on a concept, a field or a slot.
- ❌ A `result_line` reading anything but `output`, or written in a bundle — it lives in `METHODS.toml`.

## 11. End-to-End Example

```toml
domain      = "joke_generation"
description = "Generating one-liner jokes from topics"
main_pipe   = "generate_jokes_from_topics"

[concept.Topic]
description = "A subject or theme that can be used as the basis for a joke"
refines     = "Text"

[concept.Joke]
description = "A humorous one-liner intended to make people laugh"
refines     = "Text"

[pipe.generate_jokes_from_topics]
type        = "PipeSequence"
description = "Generate 3 joke topics and create a joke for each"
output      = "Joke[]"
steps = [
    { pipe = "generate_topics", result = "topics" },
    { pipe = "batch_generate_jokes", result = "jokes" },
]

[pipe.generate_topics]
type        = "PipeLLM"
description = "Generate 3 distinct topics suitable for jokes"
output      = "Topic[3]"
prompt      = "Generate 3 distinct and varied topics for crafting one-liner jokes."

[pipe.batch_generate_jokes]
type             = "PipeBatch"
description      = "Generate a joke for each topic"
inputs           = { topics = "Topic[]" }
output           = "Joke[]"
branch_pipe_code = "generate_joke"
input_list_name  = "topics"
input_item_name  = "topic"

[pipe.generate_joke]
type        = "PipeLLM"
description = "Write a clever one-liner joke about the given topic"
inputs      = { topic = "Topic" }
output      = "Joke"
prompt      = "Write a clever one-liner joke about $topic. Be concise and witty."
```

## 12. Meaning: what a method tells people

These keys say what a value is, what part it plays, what each step does and how a run reads to the person watching it. Most are from MTHDS 9.2.0; `action`, a pipe's own `hints` and `file_formats` are from MTHDS 11.2.0. A form, a result page, a run's history, the method's flowchart and a designed layout read them, so none of them is guessed later. They change nothing a method computes. `/pipelex-code:pipelex-meaning` writes them in a second pass over a validated method and says how to choose them; this section is their syntax.

### 12a. Hints

`hints` is a flat table of strings, on a concept, a structure field or an input slot table: `hints = { role = "subject", intent = "scan" }`, and on a pipe, whose keys are its own (below). An unknown key or word is a warning, never an error.

| `intent` | Applies to | The value is |
|---|---|---|
| `prose` | text | running sentences, to write and read as text |
| `label` | text | a short name, title or heading, on one line |
| `code` | text | code or another formal text a machine reads |
| `identifier` | text | a short exact reference, copied rather than written: an order number, a SKU |
| `question` | text | a request addressed to the method in the person's own words |
| `rating` | number | a subjective score on a scale |
| `quantity` | number | a count or a measured amount |
| `photo` | image | a picture taken with a camera |
| `screenshot` | image | a capture of a screen |
| `scan` | image or document | a paper document scanned or photographed |
| `webpage` | document | a page on the web, given by its address |

A text site is a `text` field, or a field or slot whose concept is `Text`, a description-only concept or a refinement of one; a number site is an `integer` or `number` field, or a concept that is `Number` or refines it. On a list, the word applies to each item.

A `Document` input the method reads as a web page, such as the input of a `PipeExtract` over a web page, carries `intent = "webpage"`, from MTHDS 11.1.0, so a form asks for the page's address first; an office file or a PDF to upload does not, and a scanned or photographed one is a `scan`.

| `role`, on an input slot | The input is | It changes |
|---|---|---|
| `subject` | the material the method works on: the NDA, the invoices, the photos | every run |
| `context` | a fact about this case: the counterparty's name, the deal size | most runs |
| `guidance` | how the person wants the work done: "focus on liability" | sometimes |
| `reference` | the yardstick applied: a playbook, a checklist, a style guide | rarely |
| `setting` | a choice with a sensible default: the language, the depth | rarely |

Write `role` on the slot: Pipelex warns about one on a concept.

| `part`, on a structure field | The field is | Applies to |
|---|---|---|
| `title` | the words that name the record | a text field |
| `summary` | the record in one or two sentences | a text field |
| `verdict` | the answer the reader came for: a decision, a status, a score | an enumeration, a `boolean`, a number, or a `YesNo`, `Choice` or `Rating` concept |
| `metric` | a headline number that is not the verdict: a total, a count | a number field |
| `body` | the main content to read or take away | any field |
| `evidence` | what supports the verdict: quotes, citations, pages | any field |
| `detail` | anything else worth showing | any field |

`title`, `summary`, `verdict` and `metric` never go on a `list` field. One structure holds at most one `title`, one `summary` and one `verdict`.

**On a pipe**, from MTHDS 11.2.0, `hints` says what part the step plays, through four keys of its own: `stage`, `task`, `focus` and `stakes`. They go on any concrete pipe, a controller included, where they describe its whole group, and never on a typeless `PipeSignature`; `intent`, `role` and `part` never go on a pipe, nor these four on a value's site. A pipe's hints reach nothing else: not the pipes a controller runs, not its inputs, not its output.

```toml
[pipe.decide_on_nda]
type        = "PipeLLM"
description = "Weigh the clause reviews and decide whether to sign, negotiate or refuse"
hints       = { task = "decision", stakes = "high" }
inputs      = { reviews = "legal.ClauseReview[]" }
output      = "legal.NdaDecision"
prompt      = "Decide whether to sign the NDA, given these clause reviews: @reviews"
```

| `stage` | The step |
|---|---|
| `intake` | takes the material in and puts it in a workable form: reading a PDF, transcribing a recording, splitting a contract into clauses |
| `research` | brings in knowledge from outside the inputs, such as a search of the web |
| `analysis` | works out what the material says or means: profiling, comparing, measuring |
| `judgment` | reaches the answer the reader came for |
| `drafting` | writes the content of the deliverable |
| `delivery` | lays the deliverable out as a file, or hands it over |
| `review` | checks the work of another step |
| `support` | assembles what other steps need: a brief, a template, a binding |

| `task`, one word | The step |
|---|---|
| `extraction` | pulls named facts out of a material |
| `classification` | sorts something into one of given kinds |
| `scoring` | rates something on a scale |
| `comparison` | holds one thing against another: a clause against a playbook, a CV against requirements |
| `decision` | chooses what to do |
| `summarization` | says the material in fewer words |
| `writing` | writes new text for a person to read |
| `translation` | says the same in another language |
| `transformation` | reshapes data without judging it |
| `consolidation` | merges several partial results into one, resolving where they overlap or conflict |
| `planning` | lays out steps or a schedule |
| `verification` | checks that something is right |
| `ranking` | orders a list, best first |
| `calculation` | computes a number from others |
| `inspection` | looks at an image or a document and says what it shows |

| `focus` | The step |
|---|---|
| `key` | is one the method exists for, which a reader looks at first |
| `standard` | is an ordinary step, as a step with no `focus` is |
| `minor` | is one a reader can pass over |

`stakes` takes one word, `high`: the step whose error matters most, such as the decision that pays out money, so that a reader reviewing the method or a run knows where to look first. A step with no `stakes` states nothing about its cost, and no word asks for a person's approval.

### 12b. Contract facts

On a structure field, and on an input slot table whose concept holds a plain value:

| Key | Applies to | The value |
|---|---|---|
| `minimum`, `maximum` | number | is at least, at most, this number |
| `exclusive_minimum`, `exclusive_maximum` | number | is strictly above, strictly below, this number |
| `min_length`, `max_length` | text | holds at least, at most, this many characters |
| `pattern` | text | matches this regular expression, anchored with `^…$` to match the whole value |
| `format` | text | is an `email`, a `uri`, a `date-time`, a `uuid`, a `hostname`, an `ipv4` or an `ipv6` |
| `unit` | number | is counted in this unit |
| `aggregate` | number, fields only | combines across records as a `sum` or an `average` |
| `examples` | text, number, date, time | is like these: a non-empty array of values written as values, `[12000]`, `["PO-004211"]`, `[2026-07-07]` |

A text value is a `text` field, or a concept that is `Text`, a description-only concept or a refinement of one, a number an `integer` or `number` field or a concept that is `Number` or refines it, a date a `date` or `datetime` field or a `Date` concept, and a time a `time` field or a `Time` concept. A `boolean`, `list` or `dict` field, an enumeration and any other concept take none of these keys.

- The bounds, the lengths, `pattern` and `format` are **constraints**: a value that breaks one is invalid, wherever the value is checked, so on an input it refuses what a caller passes and on a field a model fills it fails the run. `unit`, `aggregate` and `examples` are **descriptions**: they never make a value invalid.
- A bound on an `integer` field is an integer. `minimum` and `exclusive_minimum` never sit together, nor do `maximum` and `exclusive_maximum`, and the range they leave holds at least one value.
- Each example satisfies every constraint of its site, and so does a `default_value`. `examples` never sits beside `choices`.
- A `unit` is a currency's ISO code in capitals (`EUR`, `USD`), `percent` (where `100` is the whole: a fraction from `0` to `1` takes no unit), or one of `mm`, `cm`, `m`, `km`, `m2`, `ml`, `l`, `g`, `kg`, `t`, `ms`, `s`, `min`, `h`, `day`, `byte`, `kB`, `MB`, `GB`. Nothing else is a unit. A concept refining `Number` may declare `unit`, which every field or slot it types inherits unless that site declares its own.
- A unit is fixed by the method. An amount whose currency changes from one document to the next takes no `unit`: the currency is a field of its own beside it.

**`file_formats`**, from MTHDS 11.2.0, is the contract fact of a file: the formats it may be, as a list of tokens.

```toml
[concept.SalesWorkbook]
description  = "The quarter's sales figures, as a spreadsheet"
refines      = "Document"
file_formats = ["xlsx", "csv"]

[pipe.review_contract.inputs]
contract = { concept = "Document", description = "The signed contract, as a PDF or a Word document", file_formats = ["pdf", "docx"], hints = { role = "subject" } }
```

| Tokens | Taken by |
|---|---|
| `pdf`, `docx`, `xlsx`, `pptx`, `csv`, `txt`, `md`, `html` | a document |
| `png`, `jpeg`, `webp`, `gif`, `svg` | an image, and a document, since a document often arrives as a picture of its pages |
| `mp3`, `wav`, `m4a`, `ogg` | a recording |

- It goes on a concept refining `Document`, `Image` or `Audio`, which its refinements inherit; on a structure field of `type = "concept"` naming such a concept; and on an input slot table holding one, where it is the only contract fact allowed. Nowhere else: not on a `list` field, whose item's concept states its formats, nor on a text, number or structured site.
- The list is non-empty and names each token once. Nothing else is a token: not `doc`, `jpg` or `mp4`.
- **A list only narrows.** A field's or a slot's list replaces its concept's for that site and may only drop formats from it, and so may a refining concept's. On a `[]` slot it applies to each file.
- **A concept's list holds wherever the concept is used**: at every input slot, field and output it types, an input of another step included. So a concept lists only formats every use of it takes; where one use takes fewer than another, the concept stays open and that use's slot lists them.
- **It refuses every other file.** A file the run reads as it starts, given as data, a local path or a stored file, is refused before the run starts, against its input's list and the list of every step certain to run that receives it; a step reached through a condition checks it when it runs. A file given by its http(s) address is not read then: it is checked on the type its fetch returns when a step first reads it, and an address a step hands a model unread is never checked. So a `webpage` input that takes any page lists `html`, or `html` and `pdf` when a link may be a PDF, or declares none.
- **A step that names the format it writes agrees with its output's list.** A `PipeDocGen`'s `format`, a `PipeImgGen`'s `output_format` and a `PipeSpeechGen`'s `output_format` (`ogg_opus` names `ogg`) must be in the effective formats of the step's output concept, and a `PipeDocGen`'s `template_input` slot, when it lists formats, must hold the step's `format`. A file a step produces is checked against its output's list when the step ends, so a `PipeImgGen` whose model ignores `output_format` (PipeImgGen, section 6) fails every run on a list without PNG: give its output concept no `file_formats`.

### 12c. Option tables

An option of `choices` is a string, its value, or a table:

```toml
verdict = { description = "What to do with the clause", required = true, hints = { part = "verdict" }, choices = [
  { value = "accept",    label = "Accept",    tone = "positive" },
  { value = "negotiate", label = "Negotiate", tone = "caution", description = "Acceptable once the wording changes" },
  { value = "refuse",    label = "Refuse",    tone = "negative" },
] }
```

`value` is required and is what a payload holds; `label`, `description` and `tone` are for people, and only `value` is validated. `tone` is one of `positive`, `caution`, `negative` and `neutral`, and an option without one reads as neutral. No two options of a list share a value or a label, and the two forms may be mixed.

### 12d. Input slot tables

A `[pipe.<name>.inputs]` table goes after every key of its pipe, `prompt` and `output` included: in TOML, a key written below it belongs to the inputs table. Beside `concept` and `description` (section 5), a slot table takes `hints`, and, only when its concept holds a plain value as 12b defines it, the contract facts and `choices`:

```toml
[pipe.review_quote.inputs]
quote  = { concept = "Document", description = "The supplier's quote, as a PDF", hints = { role = "subject", intent = "scan" } }
budget = { concept = "Number", description = "The budget approved for this purchase", unit = "EUR", hints = { role = "context" } }
depth  = { concept = "Text", description = "How closely to read the quote", hints = { role = "setting" }, choices = [
  { value = "quick", label = "Quick check", description = "The price, the terms and the delivery date" },
  { value = "full",  label = "Full review", description = "Every rule of the policy" },
] }
```

- On a slot whose concept is structured, a `Document`, an `Image`, an `Audio`, a `YesNo` or any other concept without a plain value, a contract fact or `choices` is refused: the structure's fields carry them. A file slot takes `file_formats` alone (12b).
- `choices` goes on a text slot only, and beside it no length, `pattern`, `format` or `examples`. `aggregate` never goes on a slot.
- On a list slot (`Text[]`), the facts apply to each item. No other key exists, and `output` is always a string.

### 12e. Activity and action

`activity` is the present-tense phrase a person following a run sees for a step, in place of its `description`, which is written for builders: `activity = "Reading the NDA"`. `action`, from MTHDS 11.2.0, is the same step as a task, in the imperative, which a person reading the method sees, as the title of its step in the flowchart: `action = "Read the NDA"`. Both are plain text, never a template, hold no line break and no final full stop, and are not empty. A typeless `PipeSignature` takes neither. Each is written for itself, never turned from the other's words: a flowchart titles a step by its `action`, else its `activity`, else its `description`, and a run shows its `activity`, else its `action`. A run shows the steps that call a model, read a file or search (`PipeLLM`, `PipeStructure`, `PipeImgGen`, `PipeTranscribe`, `PipeSpeechGen`, `PipeExtract`, `PipeSearch`, `PipeJudge`), a `PipeDocGen`, a `PipeFunc` that produces a file, and its controllers as groups; it hides a `PipeCompose`, another `PipeFunc` and a binding step, so an activity on one of them is never shown.

### 12f. Outcome tables

A `PipeCondition`'s outcome, `default_outcome` included, may be a table carrying its `pipe` beside a choice option's words:

```toml
default_outcome = { pipe = "standard_check", label = "Standard check" }

[pipe.route_by_risk.outcomes]
high = { pipe = "detailed_check", label = "Detailed check", description = "A lawyer-grade review of every clause", tone = "caution" }
low  = "standard_check"
```

`pipe` is required and takes what the string form takes, `"fail"` and `"continue"` included. No two outcomes of one condition share a label.

### 12g. The name of a produced file

An operator whose output is an `Image`, a `Document` or an `Audio` may name the file with `output_filename`, a Jinja2 template over its own inputs, such as `output_filename = "cover-{{ topic }}"`; the runtime adds the extension. A controller takes none, an optional input it reads is guarded with `{% if %}`, and a `PipeDocGen` takes either `output_filename` or its own `filename`, never both.

### 12h. The result line and example inputs

Two meaning keys live in the method's `METHODS.toml` manifest rather than in a bundle, both under `[package]` and both requiring its `main_pipe`, which a domain of the manifest's exports must list:

```toml
[package]
name          = "quote_review"
address       = "github.com/acme/quote-review"
version       = "0.1.0"
description   = "Review a supplier quote against the purchasing policy"
mthds_version = ">=9.2.0"
main_pipe     = "review_quote"
result_line   = "{{ output.verdict | capitalize }} · {{ output.findings | selectattr('grade', 'equalto', 'breaks') | list | length }} rules broken"

[exports.purchasing]
pipes = ["review_quote"]
```

- **`result_line`** words a finished run in one line, for a run history, a notification or a link's preview. It is a Jinja2 template whose one free variable is `output`, the main pipe's output, an object for a single value and an array for a list; the `$` and `@` shorthands mean nothing in it, and it keeps to `if`, `for`, `set` and common filters such as `length`, `selectattr`, `sum`, `round` and `join`. A manifest whose `main_pipe` no `[exports.<domain>]` lists is invalid: a run that names no pipe is refused, and its `result_line` is never used.
- **Without one, the line is derived** from the output's enumeration field marked `part = "verdict"`: the chosen option's label for one record (`Negotiate`), or the records counted by option for a list, or for a record holding one list of such records (`3 Accept · 3 Negotiate`).
- **`examples`** lists files of the method's folder, each holding one complete set of inputs for the main pipe, every value a stuff in the run's wire form (`{ concept, content }`, never a bare value), which every surface can offer as a try. A file named `inputs.json` is never one, and an example holds made-up data, never a real person's.
