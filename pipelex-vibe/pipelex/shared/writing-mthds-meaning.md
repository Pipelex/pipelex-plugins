# MTHDS Language Reference: meaning: what a method tells people

One part of the [MTHDS Language Reference](writing-mthds.md), whose index lists every part.

## 12. Meaning: what a method tells people

These keys say what a value is, what part it plays, what each step does and how a run reads to the person watching it. Most are from MTHDS 9.2.0; `action`, a pipe's own `hints` and `file_formats` are from MTHDS 11.2.0. A form, a result page, a run's history, the method's flowchart and a designed layout read them, so none of them is guessed later. They change nothing a method computes. `pipelex-meaning` writes them in a second pass over a validated method and says how to choose them; this section is their syntax.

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
