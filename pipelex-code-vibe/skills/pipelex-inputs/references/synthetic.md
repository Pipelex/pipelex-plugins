# The Synthetic strategy

Read this at step 3 when the strategy is Synthetic, or Mixed with inputs the user's files leave unfilled, before generating any value. It says what to generate for each input, which formats a file input accepts, what to hand the file factory and how step 5 uploads the factory's files; step 3 of the skill says how to invoke the factory on this harness, and the skill's guards hold throughout.

In interactive mode, ask first for the domain or industry context that makes the data realistic, whether to generate edge cases or happy-path data, and any specific values or constraints the user wants on a field.

## What each input needs

The light value to produce, by declared concept:

| Concept | Light value | How to make it |
|---|---|---|
| `native.Text` | bare string | realistic text matching the method's purpose: invoice-like text for a method that processes invoices, report-style content for one that analyzes reports, at the expected length (a short prompt is not a long document) |
| `native.Markdown` | bare string | text written in Markdown, with the headings, lists or tables the method's output is meant to show |
| `native.Number` | bare number | a sensible value within the range the method's context implies |
| `native.YesNo` | bare boolean | a `true` or `false` answer |
| `native.Choice`, `native.Rating` | the content dict the template gives, never a bare value | the verdict alone: a `choice` key from the options the method names, or a `level` index from 0 on its scale |
| `native.Date` | bare ISO 8601 date string | a date or time value; never an epoch number |
| `native.Image` | bare URL-or-path string | the file factory, below |
| `native.Document` | bare URL-or-path string | the file factory, below |
| `native.Audio` | bare URL-or-path string | never made here: the user's own recording (below) |
| `native.Transcript` | the content dict the template gives | a made-up conversation: `segments` in the order spoken, each with its `text`, and a `speaker` such as `Speaker 1` and times when the method reads them, and `text`, the segments' texts put end to end exactly |
| `native.TranscriptSegment` | the content dict the template gives | one stretch of such a conversation |
| `native.Page`, `native.TextAndImages`, `native.JSON` | the content dict the template gives | fill the template's fields in place |
| a custom structured concept | its fields directly | fill each field according to its type and description |

A list input (`Type[]` or `Type[N]`) arrives wrapped in a list: generate several items, usually 2 to 5 for a variable list and exactly N for a fixed one.

## A file input

When an input needs an actual file — `native.Image`, `native.Document`, a Word, Excel or PowerPoint file — the skill does not make it. The `pipelex-synthetic-inputs` skill renders PDFs, PNGs and Office files from code and installs the Python packages it needs on its own; a photograph it generates through the workshop, which spends a little credit.

**First, the formats the input accepts.** A file in none of them is refused before the step that reads it runs, so resolve them before choosing a `format`, from the method's source: a local bundle's `.mthds` files, or for a catalog id the source of the version the template came from, which `mthds_get_method` returns with no `output_dir`, writing nothing, named as `mt_…@<method_version>`, or `mt_…@draft` for the draft, since a bare id reads the draft there. **When the lists cannot be read, do not call the factory for a file input**: a published address, whose source no tool returns, a workshop without `mthds_get_method`, or a `truncated` read missing a file that matters. Leave the input unfilled, say why, and ask the user for a file of their own, or for their go on the default format, which the run refuses if the method lists others.

Start at the input's slot table in the `inputs` of the pipe step 2 resolved, the method's entry pipe or the one its `pipe_ref` names. It may list its own `file_formats`; without one, its concept's list holds: the concept's own `file_formats`, else the list of the concept it `refines`, and so on up that chain, the nearest list replacing every one above it. With no list anywhere, the input is open. **A structured input holds its files in fields, each judged at its own site**: a `concept` field's own `file_formats`, else the list of the concept it holds, along `refines` as above, and each item of a `list` field by its item concept's list; resolve each file the factory makes for such an input at its field. Every step certain to run that receives the input, or the part of it holding the file, judges the file the same way, by its own slot's list, else its concept's, so the file takes only the formats common to every list found; a list on a `[]` input holds for each of its files. **A step under a `PipeCondition` outcome judges the file only when it runs**, so its list leaves the set as it is: prefer a format it takes too when the sample's content leads to it, and say so when none fits; outcomes that disagree never leave the input without a sample. The check reads the file's bytes, never its name, so an extension changes nothing.

**Then a format the factory makes, among them.** The factory makes `pdf`, `docx`, `xlsx`, `pptx` and `png`, and a `photograph` in the format its image model returns, a PNG for `gpt-image-2`; it makes no `csv`, `txt`, `md`, `html`, `jpeg`, `webp`, `gif` or `svg`, and no recording. On an input that accepts some formats only, the `format` below is the one the table gives when the input accepts it, and otherwise an accepted format the factory makes that the steps reading the input read too, the nearest to the user's originals, else the first listed; pass the accepted formats in `constraints`. **When the factory makes none of the accepted formats, do not call it**: leave the input unfilled as when the factory returns no path, and ask the user for a file in one of them, naming each, or for one the team's files already hold. The factory reads a photograph's format from its bytes and returns no path when the input does not accept it: treat that input the same way.

Hand it one request per file:

| Field | What to pass |
|---|---|
| `format` | One the input accepts (above). For `native.Document`, `docx`, `xlsx` or `pptx` when the user's originals are `.docx`, `.xlsx` or `.pptx` files, so the test takes the route the real files take; `pdf` when they are legacy or OpenDocument files (`.doc`, `.xls`, `.ppt`, `.odt`, `.ods`, `.odp`), which the platform reads as the PDF it converts them to, so the test exercises the reader but not the conversion's losses (below); and `pdf` otherwise; `png` for `native.Image` — plus the PNG category when the method implies one (`chart`, `diagram`, `document_scan`, `screenshot`); `photograph` for a `native.Image` the method reads as a photo of a real-world scene (damage, a room, a product), a photo of a document being a `document_scan` |
| `brief` | one or two sentences in the method's own vocabulary — "an invoice from a hardware store with ten line items and a VAT total", not "a document" |
| `target` | `<tmp>/<input_variable>.<ext>`, `<tmp>` being a temporary directory made once for the preparation with `node -p "require('fs').mkdtempSync(require('path').join(require('os').tmpdir(), 'pipelex-'))"`, which prints its absolute path; a list input's items go in a directory named after it, one index each (`<tmp>/<input_variable>/1.<ext>`), so an item never takes another input's name. For a case's copies, `<output_dir>/inputs/` stands in for `<tmp>` |
| `constraints` | whatever the input's description pins: page count, pixel size, language; the formats the input accepts when it lists any, `formats: pdf, docx`; and for an `xlsx`, its layout (below) |

**The factory makes no recording, so an `Audio` input is never synthetic.** Leave it unfilled, ask the user for a recording they may share, and say that the run waits on it; never hand over a file under an audio name, nor a recording found on the web. The user may prefer a test recording spoken from a made-up script: that is a method of its own, one `PipeSpeechGen` over the script, whose run spends credit and waits for their go, as the design skill and the run skill do it. Its output then fills the input by its address, and the report says that its voice is generated: clean, read speech in one voice proves the method's logic, not its hearing of a noisy call or of several speakers. A workshop older than audio inputs refuses a method with an `Audio` input at `mthds_prepare_inputs` as `client.response_unreadable`, before anything is uploaded, even with that input unfilled: say in one line that `npx -y @pipelex/code-mcp@latest` refreshes the workshop, which takes effect once the host restarts the server and reloads its tools, and report the inputs as not run-ready.

**An input a step reads as a spreadsheet or fills as a template takes that step's format, never a `pdf`.** A `PipeStructure` reads an `.xlsx` or a CSV file, and a `PipeDocGen`'s `template_input` a file of the step's `format`, `xlsx`, `docx` or `pptx`; both refuse a PDF and a legacy or OpenDocument file with `input.file_type_unsupported`. So ask for `xlsx`, or the `template_input` step's `format`, whatever the originals are, and take neither route below. A `PipeStructure`'s input that accepts `csv` alone is one the factory cannot make: ask the user for the CSV file.

**A workbook's layout follows the steps that take it**, since a sheet holding an Excel Table is read and filled as that Table, which would leave a plain range untested. Read every step this workbook input reaches, a `PipeStructure` reading it or a `PipeDocGen` naming it as `template_input`, and pass one layout in `constraints`:

- **`layout: plain`** when a step takes it through `sheet_range`, with that `sheet_range`'s `sheet` and `header_row` as written, or `none` for one it omits, and `totals: yes` when a `PipeDocGen` appends to it (`table_fill = "append"`), so the append moves a totals line: `layout: plain, sheet: Feuil1, header_row: 3, totals: yes`.
- **`layout: table`** otherwise, with the name a `table` gives or a list the `PipeDocGen` fills by name: `layout: table, name: Expenses`. That name reaches a named range too, so pass **`layout: named, name: Expenses`** when the user's workbook, or their account of it, holds it as a defined name (Formulas > Define Name) rather than a Table; when you cannot tell, ask, or pass `table` and say so.

**A legacy or OpenDocument original can take its own route too.** Only an open input takes it, since such a file is in no format a list can name. Outside a case's copies, where `soffice` is on PATH, you may ask instead for the modern counterpart, a `docx` for a `.doc` or `.odt`, an `xlsx` for a `.xls` or `.ods`, a `pptx` for a `.ppt` or `.odp`, and turn the file it returns into the original's format in a fresh temporary directory `<dir>`, made as `<tmp>` is: `soffice --headless --convert-to odt --outdir "<dir>" <file>`, with the original's extension in place of `odt`. The test then takes the conversion route and meets its losses. Put the converted file's path into the template in place of the factory's, and never rename a file to change its format. Without `soffice`, ask for the `pdf`.

No `target` lies beside the method: its folder is sent whole on every validation, run and catalog save, and shipped in the wheel of a Python package that holds it, so a test file reaches Pipelex only as step 5's upload, never as a file of the method. A case's copies are the one exception, in a case directory outside every method: `pipelex-lab` commits a case made only of synthetic files, since no render gives back the same bytes, so the factory writes them under the case's `inputs/`, which nothing marks.

It writes the file, verifies it, and returns the path, with a caveat when the file is simulated handwriting or an AI-generated photograph. Repeat that caveat in the report, beside the file it concerns: the user decides from it what the run proves. Put that path into the template as a bare string, absolute, or for a case's copy relative to `inputs.json` (`inputs/invoice.pdf`), and step 5 uploads it later, unchanged.

A photograph is the one file it makes through the workshop, with `mthds_run`: that generation is not a run of the method, which the skill still only offers, and it waits for the user's own go on the descriptions the factory shows.

It returns no path when it cannot make the file — no `uv`, no usable Python, a photograph the workshop could not generate, or a brief it refuses — and says why. That is not a failure of the flow; the skill's stop table says what to do with that one input.

## Then

Fill the step 2 template in place and save it as `<output_dir>/inputs.json` (step 4), each generated file staying in its temporary directory. Then go on to step 5: a generated file is a local path, which a run cannot reach until it is uploaded.

## Test files

Step 5 uploads the factory's files as test files of the method, so the team's files list them with that method rather than among its members' own uploads: pass `kind: "test"` to `mthds_prepare_inputs`. A test file belongs to a saved method, which the workshop names from the target: a bare `mt_…` id, or a bundle directory that a save linked to its method through `.pipelex/method.json`.

- **A published address, or an id with a suffix (`mt_…@draft`, `mt_…@<n>`)**: leave `kind` out. An address names no saved method, and the workshop refuses a suffixed id beside `kind`, at `method_id`. The factory's files then go up as the organization's own files.
- **Mixed, with the user's own files to upload as well**: `kind` applies to every upload of a call, and the user's files are theirs, not test files. Prepare in two calls: first the inputs holding the factory's files, alone, with `kind: "test"`; then every input, without `kind`, with those inputs' prepared values in place of their paths, which the second call passes through unchanged. Write the second call's `inputs` as step 5 says, and nothing when either call fails.
- **Refused over `kind`**, as `client.argument_invalid` at `kind` or at `method_id` with `params.reason` `method_not_found`, `method_being_deleted` or `version_suffix`, or as `auth.forbidden`: no file was recorded. The first means no saved method could be named, its `params.reason` saying why: the folder is linked to none, its link cannot be read, was made against another API or is still the older `pipelex-method.json`; at `method_id`, its `params.argument` naming it, the platform no longer holds the method or is erasing it, or the id carries a suffix; the last means the user's role may not record test files, which is no problem with the key. Prepare again without `kind`, and say in one line that the factory's files went up as the organization's own and why, in the refusal's words, relaying its `message`, such as saving the method so that its folder is linked, as the user's to act on, never yours. Any other refusal at `method_id`, such as `not_a_catalog_id`, is a fault of the target that dropping `kind` does not cure: the skill's stop table routes it.
- **No `kind` in the answer**: a workshop older than test files drops the argument, uploads the files as the organization's own and echoes no `kind`. The inputs are run-ready all the same, so do not prepare again: say in one line that `npx -y @pipelex/code-mcp@latest` refreshes the workshop once the host restarts the server and reloads its tools, and that the next preparation then records test files.

When the answer carries `test_method_id`, step 5's report says the files went up as test files of that method. The report gives each generated file's temporary path, for a user who wants to open it before the run, and its name among the team's files, its file name, under which it is listed with the method.

## A worked example

A sales-chart reader expects `chart: Image` and `analysis_prompt: Text`.

1. Get the template; the method needs an image it can read as a chart, and instruction text.
2. `chart` is `native.Image`, so it goes to the factory: `format: png` with category `chart`, `brief: "a grouped bar chart of quarterly units shipped for three regions, with a legend and axis labels"`, `target: <tmp>/chart.png`, in the temporary directory made for the preparation, `<tmp>` standing for the path its command printed. It returns that path.
3. Write an analysis prompt matching the method's context.
4. Save `inputs.json`:

   ```json
   {
     "chart": "<tmp>/chart.png",
     "analysis_prompt": "Read this chart. Report the trend per region and name the strongest quarter."
   }
   ```

5. `chart` is a local path, so step 5 uploads it as a test file of the method, with `kind: "test"`, and writes the run-ready form over `inputs.json`, before the run is offered. The report names `<tmp>/chart.png` and `chart.png`, its name among the team's files.

Had the method wanted a photograph of a street scene, the factory would have generated one through the workshop, with the details the method must find written into its description, and reported its run id and cost beside the path. Had the workshop been unreachable, it would have come back with no path: `analysis_prompt` would still be filled, `inputs.json` still written, and the report would say which input is waiting on the user and why.

Had `chart`'s slot listed `file_formats = ["jpeg"]`, no format the factory makes would be accepted: it would not be called, `chart` would stay unfilled, and the report would ask the user for a JPEG chart of their own. Had two outcomes of a `PipeCondition` read `chart` instead, one listing `["png"]` and the other `["jpeg"]`, neither would narrow it: the PNG passes the run's setup, and the report would say that the outcome taking JPEG refuses it if the run reaches that outcome.
