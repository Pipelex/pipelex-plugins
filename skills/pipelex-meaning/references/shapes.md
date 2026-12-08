# Rules of thumb per method shape

Read this when `/pipelex-meaning` is about to choose a method's meaning, after its step 1 read the whole method. Find the shape of the method's main output below, and follow its rules; a method of several shapes takes the rules of its main output, and the shape of each record inside it for that record. Every example validates as it stands; its keys are in section 12 of the shared `writing-mthds.md`.

## In every shape

- **The subject first.** The material the method works on is the `subject`; the yardstick it applies (a policy, a playbook, a checklist) is a `reference`; a fact about this case, such as a name or an amount, is `context`; steering in the person's words is `guidance`; a choice with a sensible default (a depth, a language, a length) is a `setting`.
- **The record leads with its answer.** Mark the field that names the record `title`, the answer the reader came for `verdict`, its one or two sentences `summary`, and its headline figures `metric`; the main content to read is `body`, what supports the answer `evidence`, and the rest `detail` or nothing.
- **Words for every code.** An option, an outcome or a status a person sees gets a `label`; a `description` only where the label alone does not say what it means.
- **A tone only for plain news.** `positive` and `negative` for what is plainly good or bad for this reader, `caution` for what needs their attention, and no tone otherwise: a category, a tier or a document type is neither.
- **Figures say what they count.** A `unit` where the unit is fixed by the method, `percent` where `100` is the whole; an `aggregate` only where a column of the figure adds up (`sum`) or averages (`average`) to something a person would read.
- **Steps in the person's words.** An `activity` such as "Reading the quote" on every step that reads, judges, searches or writes, and on the controllers that group them.

## A review with a verdict

The method holds something to a standard and decides: an NDA against a playbook, a quote against a policy, a piece of marketing against brand guidelines.

- The output is **one record** that opens with what was reviewed (`title`), the decision (`verdict`, options toned `positive`, `caution` and `negative`, an option such as "Not reviewed" left without a tone) and what to do next (`summary`), then its headline figures, such as the amount at stake (`metric`), then the findings (`evidence`).
- Each **finding** is a record of its own: the rule it applies (`title`), its grade (`verdict`, toned), why in one sentence (`summary`), and the reviewed words it relies on (`evidence`).
- The verdict's labels word the result line on their own. With a `METHODS.toml` already there, a `result_line` adds the counts: `Negotiate · 2 rules broken`.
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
output = "QuoteReview"
prompt = """
Review this supplier quote against the purchasing policy. The budget for this purchase is $budget euros. Review depth: $depth.

@quote

@policy

@?focus
"""

[pipe.review_quote.inputs]
quote = { concept = "Document", description = "The supplier's quote, as a PDF", hints = { role = "subject", intent = "scan" } }
policy = { concept = "Document", description = "Your purchasing policy, with its numbered rules", hints = { role = "reference" } }
budget = { concept = "Number", description = "The budget approved for this purchase", unit = "EUR", examples = [
  12000,
], hints = { role = "context" } }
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
- The documents are the `subject`, with `intent = "scan"` when they may be scans or photographs, and `intent = "webpage"` when they are pages on the web the method reads by their address, as a `PipeExtract` over a web page does; an office file or a PDF to upload is never a `webpage`. A `result_line`, when a manifest is there, counts and totals: `37 lines · 3 documents`.

```toml
domain      = "accounts_payable"
description = "Invoice lines as a table"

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
```

## A generator

The method writes something new: a post, a letter, a summary, a picture, a printed document.

- The output's main content is its `body` (`intent = "prose"` for text), its headline or subject line its `title`, and the rest `detail`. There is no verdict, so no line is derived: a `result_line`, when a manifest is there, names what was made.
- What it writes about is the `subject`; how the person wants it is `guidance`; its length, voice or language are `setting`s: a length takes an `examples` value, and the bounds its prompt already states; a voice's existing `choices` take labels.
- A file it writes takes an `output_filename` built from one of its inputs, such as the topic, so a download is named after what it is about.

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
output      = "Post"
prompt      = "Write a post of at most $words words (between 50 and 400), in a $voice voice, announcing what these release notes describe.\n\n@notes"

[pipe.write_post.inputs]
notes = { concept = "Text", description = "The release notes the post announces", hints = { role = "subject", intent = "prose" } }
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
inputs           = { tickets = { concept = "Text[]", description = "The support tickets to sort, as the customers wrote them", hints = { role = "subject", intent = "prose" } } }
output           = "TicketSorting[]"
input_list_name  = "tickets"
input_item_name  = "ticket"
branch_pipe_code = "sort_ticket"

[pipe.sort_ticket]
type        = "PipeLLM"
description = "Sort one support ticket into its category"
activity    = "Reading a ticket"
inputs      = { ticket = { concept = "Text", description = "One ticket, as the customer wrote it", hints = { role = "subject", intent = "prose" } } }
output      = "TicketSorting"
prompt      = "Sort this support ticket into its category.\n\n@ticket"
```
