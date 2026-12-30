# MTHDS Language Reference: the bundle, concepts, native concepts, multiplicity and the pipe skeleton

One part of the [MTHDS Language Reference](writing-mthds.md), whose index lists every part.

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
