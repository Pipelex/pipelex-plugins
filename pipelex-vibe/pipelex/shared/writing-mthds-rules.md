# MTHDS Language Reference: PipeFunc and opening an input's file, PipeSignature, prompt shorthands, cross-domain references, formatting, common mistakes and an end-to-end example

One part of the [MTHDS Language Reference](writing-mthds.md), whose index lists every part.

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

**A flat `function_name` is the retired function registry's key**, from a method written before import paths: rewrite it as the import path of the module defining the marked function, ending in the function's own `def` name even where a `@pipe_func(name=…)` marker registered it under another, and drop that marker's argument. A runner that answers a dotted name with `not found in registry` runs a pipelex that predates import paths, so the runtime is too old, not the name wrong: say so, and never shorten the name to get past it.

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

**Validation and the runnable gate:** validation (the `pipelex_draft_validate` MCP tool) always accepts reachable signatures — each mints a mock of its declared output — so a design scaffold with pending signatures still passes. A produced verdict reports `pending_signatures` — the library-wide list of pipes still declared as contract-only signatures (empty when the method is complete). It is the design's todo list. The method is **runnable** only when the verdict reports `is_runnable: true` with an empty `pending_signatures`. Live execution of a signature always fails (`PipeSignatureNotExecutableError`), so drain the backlog before running.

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
