# MTHDS Language Reference: the controllers: PipeSequence, PipeBatch, PipeParallel and PipeCondition

One part of the [MTHDS Language Reference](writing-mthds.md), whose index lists every part.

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
