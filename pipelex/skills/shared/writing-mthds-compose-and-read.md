# MTHDS Language Reference: PipeCompose, and reading documents, spreadsheets and the web with PipeExtract, PipeStructure and PipeSearch

One part of the [MTHDS Language Reference](writing-mthds.md), whose index lists every part.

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
- **Exact values of a workbook that are not one table's rows**, such as given cells, several sheets or the link behind a cell: no extraction, but a `PipeFunc` that opens the file with `openpyxl`, with no model ([Opening the file of an input](writing-mthds-rules.md#opening-the-file-of-an-input)). It reads an `.xlsx` or `.xlsm` workbook, never a legacy `.xls` or an `.ods`.
- **What a conversion drops** (comments, hidden sheets, speaker notes, which side of a tracked change is current): in a workbook, a `PipeFunc` that opens the file in `openpyxl`'s default mode reads its hidden sheets and its cells' comments. For a Word document or a presentation, no route is known to read it. Extracting the original is the only one that skips the conversion, and whether it reads those parts is not established, so tell the user, and check the extracted pages on a test file before the method relies on them.

The input stays a `Document`, its description names the formats the user's files come in, and the test inputs can be the Office files themselves. **A runner the user hosts converts only when its `[runtime.document_conversion]` names a converter**, Gotenberg or `soffice`. Without one, which is its default, it refuses an Office file that a step could read only as a PDF with `input.file_type_unsupported`, before the run starts or, for a step only a condition reaches, at that step; the method then takes the PDF exported from the file (Word's *Save as PDF*, or LibreOffice's PDF export), and its test inputs are PDFs.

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
