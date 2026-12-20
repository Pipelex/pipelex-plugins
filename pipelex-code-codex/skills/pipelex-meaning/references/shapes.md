# Rules of thumb per method shape

Read this when `/pipelex-meaning` is about to choose a method's meaning, after its step 1 read the whole method. Find the shape of the method's main output below, and follow its rules; a method of several shapes takes the rules of its main output, and the shape of each record inside it for that record. Every example validates as it stands, and writes a step's hints or an input's `role` only where the reading validation returns without them is wrong for what the method means; its keys are in section 12 of the shared `writing-mthds.md`.

## The readings

The verdict's `readings` say how every consumer will read the method where its hints are silent, as the MTHDS standard's "Default Readings" page defines them: each step's `stage`, `task`, `focus` and `stakes`, each method input's `role`, each value's `standing` and the subject's `thread`. Each reading is `{ value, source }`, its source `stated` when a hint the method writes gives it, `derived` (with the standard's `rule`) when none does.

- **Correct a reading, never copy one.** Compare each reading with what the method means, by the rules below, and write a hint only where the value is wrong: a pipe's `hints` for its `stage`, `task`, `focus` or `stakes`, a slot's `role` for an input's role. A derived reading that is right stays unwritten, since a hint would freeze a reading that otherwise follows the method as it changes. A `stated` reading is meaning the method already has, kept as the guard says.
- **Where to read them.** `inputs` lists each method input with its `role`. `pipes`, keyed `domain.code`, gives each pipe's `stage`, `task`, `focus` and `stakes`, and `sites`, keyed by site path, gives them at each place the pipe runs. A key that is itself `null` in `pipes`, rather than a reading whose `value` is `null`, means the pipe's sites read it differently: a pipe hint holds at every site, so write one only where the same word is right at all of them, and otherwise leave the key unset. A `standing` and the `thread` have no hint of their own: they follow the roles and parts the method states, so read them to check those, never to write.
- **A batch.** A `PipeBatch`'s own entry in `pipes` and `sites` reads as a bare group, with no stage and focus `standard`; read as one step, the way a person sees it, it is its site's `asOneStep`, the batched pipe's readings with the batch's own hints laid over them. In a compact form, which has no `sites`, read the batched pipe's own entry in `pipes`. Correct the batched pipe, and give the batch a hint only where it should read differently from the pipe it batches.
- **Hints come last.** The meaning this pass writes changes the readings: a `part` such as `verdict`, `body` or `summary`, an `intent` such as `prose` or `rating`, and a `role` all feed them. A `verdict` part alone makes a step read as `judgment`, `decision` and `key`, and a `prose` intent or a `body` part makes it read as `writing`. So choose a pipe's hints from the readings the next validation returns, once the roles, parts and intents are written; hints chosen from the baseline would correct readings the method no longer has, or copy the ones it now has.
- **Roles come first, and are checked twice.** Choose them from the baseline's `inputs`, then compare every input's role again in the validation that follows, since an input's role depends on its position and on the roles stated on the others. With a policy declared before a contract, both `Document` inputs read by the same step, `role = "reference"` written on the policy alone turns the contract, which read as a `subject`, into a `reference`, and the method, still valid, has no subject left. State each role that has become wrong, here `subject` on the contract, and validate again before choosing any pipe's hint, since a step's readings follow the roles too.
- **Compacted readings.** A `readings-compacted` entry at the end of `diagnostics` means the readings were cut for size: `sites`, `values`, often `thread`, and each pipe's list of its sites are gone. Read each pipe's `stage`, `task`, `focus` and `stakes` from `pipes` and each input's `role` from `inputs`, which every compact form keeps, and correct them the same way, a key left `null` there as above.
- **No readings.** When the verdict carries no `readings`, because the method is too large, a note says so in the verdict's text, or the tools predate them, write each main-pipe input's `role` and the pipe hints the rules below call for by the method's intent alone: `stakes = "high"` on the costliest decision, `focus = "key"` on the step a method without a verdict exists for, a `task` where a step's work is not what its output suggests (a grade another step turns into the decision, a classifier marking its class `verdict`).
- **Partial readings.** A `readings-truncated` diagnostic says the walk stopped at a bound: the steps past it have no reading, and take hints by intent alone, as above.

## In every shape

- **The subject first.** The material the method works on is the `subject`; the yardstick it applies (a policy, a playbook, a checklist) is a `reference`, even when it is a file like the subject; a fact about this case, such as a name or an amount, is `context`; steering in the person's words is `guidance`; a choice with a sensible default (a depth, a language, a length) is a `setting`. State a `role` only on an input whose returned role is another, at the baseline or once the other roles are written.
- **The record leads with its answer.** Mark the field that names the record `title`, the answer the reader came for `verdict`, its one or two sentences `summary`, and its headline figures `metric`; the main content to read is `body`, what supports the answer `evidence`, and the rest `detail` or nothing.
- **Words for every code.** An option, an outcome or a status a person sees gets a `label`; a `description` only where the label alone does not say what it means.
- **A tone only for plain news.** `positive` and `negative` for what is plainly good or bad for this reader, `caution` for what needs their attention, and no tone otherwise: a category, a tier or a document type is neither.
- **Figures say what they count.** A `unit` where the unit is fixed by the method, `percent` where `100` is the whole; an `aggregate` only where a column of the figure adds up (`sum`) or averages (`average`) to something a person would read.
- **Steps in the person's words.** An `activity` such as "Reading the quote" on every step that reads, judges, searches or writes, and on the controllers that group them.
- **Each step titled as a task.** Beside every `activity`, an `action` in the imperative, such as "Check the quote", written in the person's words for itself rather than turned from the activity: the flowchart titles the step with it.
- **A file's formats only where they are stated.** `file_formats` refuses every other file, so a file input of the main pipe takes it on its slot table only where the person asked for those formats or the method states them: every format stated, and only formats its steps read, such as `["pdf"]` for a quote its description says comes as a PDF, `["pdf", "png", "jpeg"]` for a form it says may be scanned or photographed, `["xlsx", "csv"]` for a spreadsheet a `PipeStructure` reads, and the step's own `format` for a `PipeDocGen`'s `template_input`. A slot whose description names no format takes none, and neither does one whose formats no token holds, such as a Word document that may be a legacy `.doc`, which a conversion reads: say so in the report. A slot whose concept already lists formats takes none unless the person narrows them, and a `webpage` input stated to take web pages lists `html`, with `pdf` when a link may be a PDF. **A list on a concept holds at every site the concept types**, each input slot, structure field and output of the method, and each concept refining it, so write one there only when every use of the concept takes those formats; otherwise leave the concept open, and where one slot needs a narrower list, put it on that slot, whose list replaces its concept's. A file the method writes takes, on its output concept when the method declares one refining `Document`, the format its `PipeDocGen` prints, only when nothing else in the method uses that concept in another format: a workbook concept a `PipeDocGen` prints as `xlsx` and a `PipeStructure` also reads as a CSV input keeps no list, since `["xlsx"]` there would refuse the CSV, and the `PipeStructure`'s slot may list `["csv"]` itself. A picture a `PipeImgGen` makes takes none, since `gpt-image-2` and the nano-banana models return PNG whatever its `output_format` names, so a list would fail the run or the validation.
- **A pipe hint only where a step's reading is wrong.** Read the step's `stage`, `task`, `focus` and `stakes` in the readings, as above, and write a hint for a key whose value is not what the step is to this method, and for no other:
  - **`task`** only on a `PipeLLM` or a `PipeStructure`, the steps that may do several kinds of work: every other step reads no task and takes none. On those two, a `task` where the step's work is not the word its reading gives: a grade reached by holding one thing against another, which a later step turns into the decision, is a `comparison`, while the step that decides reads as a `decision`; a classifier's step, even when its class is marked `verdict`, a `classification`; a list put best first a `ranking`; partial results merged into one a `consolidation`; a figure worked out a `calculation`; a check that something is right a `verification`.
  - **`focus = "key"`** on the step the method exists for when it does not read as `key`, such as the writer of a generator; `focus = "minor"` on a step that calls a model but that a reader can pass over, such as a cover note. Most methods have one key step, none of them minor.
  - **`stakes = "high"`** on the one step whose mistake costs most, such as the decision to accept a quote or to pay a claim. No reading ever gives stakes, so decide it from the method: most methods carry it once or not at all.
  - **`stage`** rarely: on a step that plainly belongs to another chapter of the method than its reading names, such as a model splitting a contract into its clauses (`intake`) or one checking another step's draft (`review`).

## A review with a verdict

The method holds something to a standard and decides: an NDA against a playbook, a quote against a policy, a piece of marketing against brand guidelines.

- The output is **one record** that opens with what was reviewed (`title`), the decision (`verdict`, options toned `positive`, `caution` and `negative`, an option such as "Not reviewed" left without a tone) and what to do next (`summary`), then its headline figures, such as the amount at stake (`metric`), then the findings (`evidence`).
- Each **finding** is a record of its own: the rule it applies (`title`), its grade (`verdict`, toned), why in one sentence (`summary`), and the reviewed words it relies on (`evidence`).
- The verdict's labels word the result line on their own. With a `METHODS.toml` already there, a `result_line` adds the counts: `Negotiate · 2 rules broken`.
- **The step that decides** should read as a `decision` in the `judgment` stage and as `key`, even when it decides by holding the material against the standard, as `review_quote` below does; it takes `stakes = "high"` when a wrong verdict costs money or exposure, as accepting a quote does. A step that only grades the material against the standard, and leaves the decision to a later step, should read as a `comparison`.
- **The policy is a `reference`** even though it is a document read by the same step as the quote, the depth is a `setting` and the reviewer's focus `guidance`.
- **An output with no verdict field**, only a printed memo, cannot lead with one: offer `/pipelex-design` to return a record holding the verdict beside the document.

```toml
domain      = "purchasing"
description = "Review a supplier quote against the company's purchasing policy"
main_pipe   = "review_quote"

[concept.QuoteFinding]
description = "The quote held to one rule of the purchasing policy"

[concept.QuoteFinding.structure]
rule = { type = "text", description = "The policy rule, as the policy names it", required = true, hints = { part = "title" } }
grade = { description = "How the quote stands against the rule", required = true, hints = { part = "verdict" }, choices = [
  { value = "meets", label = "Meets", tone = "positive" },
  { value = "query", label = "Query", tone = "caution", description = "Acceptable once the supplier answers" },
  { value = "breaks", label = "Breaks", tone = "negative" },
] }
why = { type = "text", description = "Why, in one sentence", required = true, hints = { part = "summary", intent = "prose" } }
quote = { type = "text", description = "The quote's words the grade relies on, quoted exactly", hints = { part = "evidence" } }

[concept.QuoteReview]
description = "What the review of one quote comes to"

[concept.QuoteReview.structure]
supplier = { type = "text", description = "The supplier who sent the quote", required = true, hints = { part = "title" } }
verdict = { description = "Whether to accept the quote", required = true, hints = { part = "verdict" }, choices = [
  { value = "accept", label = "Accept", tone = "positive" },
  { value = "negotiate", label = "Negotiate", tone = "caution" },
  { value = "reject", label = "Reject", tone = "negative" },
] }
summary = { type = "text", description = "What the buyer should do next, in two sentences", required = true, hints = { part = "summary", intent = "prose" } }
total = { type = "number", description = "The quote's total before tax, as printed", required = true, hints = { part = "metric" } }
currency = { type = "text", description = "The currency the quote prints, as its ISO code", required = true }
findings = { type = "list", item_type = "concept", item_concept_ref = "QuoteFinding", description = "One finding per rule of the policy", required = true, hints = { part = "evidence" } }

[pipe.review_quote]
type = "PipeLLM"
description = "Hold a supplier quote to every rule of the purchasing policy and decide whether to accept it"
activity = "Checking the quote against your policy"
action = "Check the quote against your policy"
hints = { stakes = "high" }
output = "QuoteReview"
prompt = """
Review this supplier quote against the purchasing policy. The budget for this purchase is $budget euros. Review depth: $depth.

@quote

@policy

@?focus
"""

[pipe.review_quote.inputs]
quote = { concept = "Document", description = "The supplier's quote, as a PDF", file_formats = [
  "pdf",
], hints = { intent = "scan" } }
policy = { concept = "Document", description = "Your purchasing policy, with its numbered rules", hints = { role = "reference" } }
budget = { concept = "Number", description = "The budget approved for this purchase", unit = "EUR", examples = [
  12000,
] }
depth = { concept = "Text", description = "How closely to read the quote", hints = { role = "setting" }, choices = [
  { value = "quick", label = "Quick check", description = "The price, the terms and the delivery date" },
  { value = "full", label = "Full review", description = "Every rule of the policy" },
] }
focus = { concept = "Text?", description = "Anything the reviewer should look at most closely", hints = { role = "guidance", intent = "prose" } }
```

## An extraction into a table

The method reads documents and returns rows: the lines of invoices, the clauses of contracts, the readings of a meter.

- The output is **a list of records**, or one record holding one list. Each row's naming text is its `title`; an invoice, order or account number is `intent = "identifier"`; the page or the quote a value was read from is `evidence`.
- **An amount takes a `unit` only when the method fixes the currency.** When each document prints its own, the currency is a field beside the amount, and the amount has no unit. Amounts that add up take `aggregate = "sum"`, which needs that fixed currency, since amounts in different currencies never add up; quantities of different things, unit prices and identifiers take no aggregate.
- **Put no constraint on an extracted field**: the model writes what the document prints, and a bound the document breaks would fail the run.
- **The step that reads the rows is what the method exists for**, so it should read as `key`: state `focus = "key"` where its returned focus is another. Its `drafting` stage is right, since its rows are the deliverable, and so is its `extraction` task.
- The documents are the `subject`, with the `file_formats` their description states, and `intent = "scan"` when they may be scans or photographs, and `intent = "webpage"` when they are pages on the web the method reads by their address, as a `PipeExtract` over a web page does; an office file or a PDF to upload is never a `webpage`. A `result_line`, when a manifest is there, counts and totals: `37 lines · 3 documents`.

```toml
domain      = "accounts_payable"
description = "Invoice lines as a table"
main_pipe   = "read_invoice_lines"

[concept.InvoiceLine]
description = "One line of a supplier invoice"

[concept.InvoiceLine.structure]
item       = { type = "text", description = "What the line bills", required = true, hints = { part = "title" } }
invoice_no = { type = "text", description = "The invoice's number as printed", required = true, hints = { intent = "identifier" } }
quantity   = { type = "number", description = "How many units the line bills", hints = { part = "detail" } }
amount     = { type = "number", description = "The line's amount as printed, negative for a credit", required = true, hints = { part = "metric" } }
currency   = { type = "text", description = "The currency the invoice prints, as its ISO code", required = true }
vat_rate   = { type = "number", description = "The VAT rate the line is charged at, as a percentage: 20 for 20%", unit = "percent", hints = { part = "detail" } }
page       = { type = "integer", description = "The page the line is printed on", hints = { part = "evidence" } }

[pipe.read_invoice_lines]
type        = "PipeLLM"
description = "Read every line of each invoice into a row of the table"
activity    = "Reading the invoices"
action      = "Read the invoices"
hints       = { focus = "key" }
inputs      = { invoices = { concept = "Document[]", description = "The supplier's invoices, as PDFs, scanned or not", file_formats = ["pdf"], hints = { intent = "scan" } } }
output      = "InvoiceLine[]"
prompt      = "Read every line of these invoices, one row per line.\n\n@invoices"
```

## A generator

The method writes something new: a post, a letter, a summary, a picture, a printed document.

- The output's main content is its `body` (`intent = "prose"` for text), its headline or subject line its `title`, and the rest `detail`. There is no verdict, so no line is derived: a `result_line`, when a manifest is there, names what was made.
- What it writes about is the `subject`; how the person wants it is `guidance`; its length, voice or language are `setting`s: a length takes an `examples` value, and the bounds its prompt already states; a voice's existing `choices` take labels.
- The step that writes is what the method exists for, and reaches no verdict, so it should read as `key`: state `focus = "key"` where its returned focus is another.
- A file it writes takes an `output_filename` built from one of its inputs, such as the topic, so a download is named after what it is about, and its output concept, when the method declares one, the `file_formats` its `PipeDocGen` prints, only when every other use of that concept takes the same format, as the rule above says; a concept also used elsewhere stays open, and a picture takes none.

```toml
domain      = "marketing"
description = "Write a product announcement post"
main_pipe   = "write_post"

[concept.Post]
description = "A post announcing a product change"

[concept.Post.structure]
headline = { type = "text", description = "The post's first line", required = true, hints = { part = "title", intent = "label" } }
body     = { type = "text", description = "The post itself", required = true, hints = { part = "body", intent = "prose" } }
hashtags = { type = "list", item_type = "text", description = "Hashtags to add", hints = { part = "detail" } }

[pipe.write_post]
type        = "PipeLLM"
description = "Write a post announcing the change the release notes describe"
activity    = "Writing the post"
action      = "Write the post"
hints       = { focus = "key" }
output      = "Post"
prompt      = "Write a post of at most $words words (between 50 and 400), in a $voice voice, announcing what these release notes describe.\n\n@notes"

[pipe.write_post.inputs]
notes = { concept = "Text", description = "The release notes the post announces", hints = { intent = "prose" } }
words = { concept = "Number", description = "The longest the post may be, in words", minimum = 50, maximum = 400, examples = [
  150,
], hints = { role = "setting", intent = "quantity" } }
voice = { concept = "Text", description = "How the post sounds", hints = { role = "setting" }, choices = [
  { value = "plain", label = "Plain", description = "Facts first, no exclamation marks" },
  { value = "playful", label = "Playful" },
] }
```

## A classifier

The method puts each item in one of a fixed set of classes: tickets by topic, documents by type, leads by fit.

- The class is the record's `verdict`, an enumeration whose every option carries a `label`, and a `description` of what belongs in it wherever the label alone does not say. Most classes take no tone; one that is plainly bad news, such as spam or a fraud signal, may take `negative`.
- The item's name is the `title`, why it is in this class the `summary`, and the words that decided it the `evidence`.
- The step that sorts an item should read as a `classification`: state `task = "classification"` where its returned task is another.
- Over many items the output is a list, and the derived line counts the items by class (`12 Billing · 3 Bug`), so it rarely needs a `result_line`.

```toml
domain      = "support"
description = "Sort support tickets by what they are about"
main_pipe   = "sort_tickets"

[concept.TicketSorting]
description = "One support ticket, sorted"

[concept.TicketSorting.structure]
subject = { type = "text", description = "The ticket's subject, in a few words", required = true, hints = { part = "title" } }
category = { description = "What the ticket is about", required = true, hints = { part = "verdict" }, choices = [
  { value = "billing", label = "Billing", description = "Invoices, payments and refunds" },
  { value = "bug", label = "Bug", description = "Something that does not work as documented" },
  { value = "request", label = "Feature request" },
  { value = "spam", label = "Spam", tone = "negative" },
] }
reason = { type = "text", description = "Why this category, in one sentence", required = true, hints = { part = "summary" } }
cue = { type = "text", description = "The ticket's words that decided it, quoted", hints = { part = "evidence" } }

[pipe.sort_tickets]
type             = "PipeBatch"
description      = "Sort each ticket of the inbox"
activity         = "Sorting the tickets"
action           = "Sort the tickets"
inputs           = { tickets = { concept = "Text[]", description = "The support tickets to sort, as the customers wrote them", hints = { intent = "prose" } } }
output           = "TicketSorting[]"
input_list_name  = "tickets"
input_item_name  = "ticket"
branch_pipe_code = "sort_ticket"

[pipe.sort_ticket]
type        = "PipeLLM"
description = "Sort one support ticket into its category"
activity    = "Reading a ticket"
action      = "Sort a ticket"
hints       = { task = "classification" }
inputs      = { ticket = { concept = "Text", description = "One ticket, as the customer wrote it", hints = { intent = "prose" } } }
output      = "TicketSorting"
prompt      = "Sort this support ticket into its category.\n\n@ticket"
```
