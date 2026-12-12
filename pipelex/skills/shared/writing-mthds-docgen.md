# MTHDS Language Reference: PipeDocGen and template files

One part of the [MTHDS Language Reference](writing-mthds.md), whose index lists every part.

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

**A `pdf` template is HTML**, inline in `template` or in an `.html` `template_file`, rendered as a `PipeCompose` template of the `html` category is: `$var` and `@var`, the `format` and `tag` filters, autoescaping. A fragment is wrapped in a print stylesheet with a running header and page numbers; a whole HTML document prints as written, with its own CSS page setup. **On this host a template is a plain fragment for now**: the host refuses styled HTML, so read [branded-documents.md](branded-documents.md) for the markup it refuses before you write one.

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

**What a runner prints depends on its document engines.** A `pdf` laid out from its inputs prints on the built-in engine. A `pdf` from a template, and an `xlsx`, a `docx` or a `pptx`, need engines a runner may not have: a step whose engine the runner lacks is refused when the method loads, naming the engine, so `pipelex_draft_validate` reports it before any run spends credit. Tell the user, and offer the PDF laid out from the inputs rather than changing the format in silence.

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

`match_on`, `match_row` and `cells` are refused under any other fill. **An `append` or `update` needs an engine that declares it**: one that does not is refused when the method loads, `model.capability_unsupported`, which `pipelex_draft_validate` reports; tell the user rather than changing the fill in silence.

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

**A template file is a file of the method's tree**, at its step's `template_file` joined to the directory of the step's `.mthds` file, the `template_file` itself for a bundle at the root. Every tool here judges the whole tree, so the template goes with the method, the draft keeps it, and the method runs by its id. **Write the template file before the `.mthds` file that names it**: every write here returns the verdict on the whole method with the written file in place, so the `.mthds` file's write fails on a step whose template is not there yet. A template written afterwards gets that verdict too, its steps included, so read it there; the `.mthds` file is never written again for it. An `.html` or other text template is written with `pipelex_draft_write`. **No Word, Excel or PowerPoint template is made here**: a step printing one needs its file, which the user adds to the method in the Pipelex Studio. A `template_input` step names no template file: its template is a run input.

**A `pipelex.docgen.template_warning` in a valid verdict's `warnings`** is the template check's finding in the file a step names, a problem item located at the step's pipe (`location.pipe`) whose `params` carry `template`, the file as the step names it, and `finding`, what the check found and, when it says, where in the file, such as a field that matches no input of the step. It never changes `is_valid`, but the printed file may show it. A skill that writes the method fixes it in the template it wrote, or in the step, and validates again; a template the user supplied is theirs, so name the finding and ask before changing it. A skill that only reads or runs the method reports it with the verdict. **A `template_input` step's warning is the exception**: its `template` names the input, such as `the input 'workbook'`, and its `finding` says the template is checked when a run supplies it. Every valid verdict of such a step carries it, so no skill fixes it, asks about it or reports it as a finding; at most, say that the caller's file is checked when the run starts.
