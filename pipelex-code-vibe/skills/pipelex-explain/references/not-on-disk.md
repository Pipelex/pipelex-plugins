# A method that is not on disk

Read this when the target is a registered method's catalog id (`mt_…`) or a published address, before the first call on it. It says how each is read and what the workshop's answers mean for the explanation. The skill's guards hold throughout, and so do its steps wherever a source comes back.

The two targets part company on ownership rather than convenience. **A catalog id names the user's own organization's method**, so its source is theirs to read and the skill reads it. **A published address names somebody else's package**, and its internals ride a channel only views see, so it is described by its contract alone. Exactly one selector per call: a folder, files, an address or an id, never two.

## A catalog id: read it in full

Call `mthds_get_method` with the `method_id`, as the skill's step 1 says. The `files` it returns are explained **exactly as a bundle on disk is**, through the skill's steps 1 to 5, with the returned contents standing in for the files you would have read. The verdict of step 3 is one `mthds_validate` call naming the content that was read: `mt_…@draft` when the result's `version` is `draft`, and `mt_…@<n>` for version n. A platform that does not resolve versions yet refuses the suffix, the problem's `message` saying that a bare id reads the draft there: validate the bare id then, which reads the same stored content on that platform, and say so.

**A bare id reads the draft here and the latest published version everywhere else.** `mthds_get_method` reads a bare id's draft, which is what the next save replaces, while a validation, an inputs template or a run of the same bare id reads the latest published version, what the method's callers run. So never validate a draft's source under the bare id, and say which content the explanation is of. The result's `publish_state` says how the two stand: `draft_ahead` means callers of the bare id run version `latest_version`, which differs from what you explained, so say so and offer to explain `mt_…@<latest_version>`; `draft_unchanged` means they run what you explained; `never_published` means a bare id runs nothing yet.

Three things about the returned set are worth knowing before you describe it:

- **The read is bounded, and a bounded read is not a complete library.** When `truncated` is true, some files come back carrying their name and byte size with **no content**, so the files you hold are part of the method and not all of it; the skill's stop table says what to tell the user.
- **The stored Python comes back beside the sources.** A custom `PipeFunc`'s `function_name` is its function's import path, whose module path names the file defining it (`text_utils.capitalize` is `capitalize` in `text_utils.py`), so name that stored `.py` file beside the pipe, and say so when no returned file matches it. A `function_name` with no dot is the retired function registry's key, which a current runtime refuses: say that rather than guessing the file.
- **A method saved before the Pipelex Studio's editor existed carries no file names.** It arrives as one unnamed file; explain it as a single-file method, which is what it is.

## Without `mthds_get_method`

When the other tools answer and `mthds_get_method` does not, read the id at contract level exactly as an address is read below, with `method_id` as the selector, and say that the source was not read rather than implying there was none to read. A bare id there is the latest published version, and one never published is refused as `pipelex.catalog.not_published`, whose draft `mt_…@draft` can be read instead; say which you read. **The cause is a local workshop that predates the tool**, which `npx -y @pipelex/code-mcp@latest` refreshes; say so. The Pipelex connector's `pipelex_*` tools, when the session has them too, belong to a different server with no tool of this name, so they neither cause this nor stand in for the workshop.

## A published address: its contract

- `mthds_validate` with `method_ref` in place of `method_dir` gives the verdict and, **when the verdict carries one**, the `main_pipe` signature.
- `mthds_inputs_template` with the same selector and `explicit: true` gives the input shapes.
- Say plainly that the internals are not readable from here, so that the user knows they are getting the contract rather than a walkthrough and can ask the publisher for the bundle if they need one.

## Verdicts that leave nothing to explain

A published address has no source to fall back on, and neither has an id read at contract level, so these verdicts are said rather than filled in. An id read in full still has its source.

- **The verdict is positive but carries no `main_pipe`.** The method settles no entry pipe, the contract did not come back whole, or the workshop predates the field — the same three causes `/pipelex-integrate` names, and the one-line signature in the text summary is missing in all three. Say the verdict was positive and that it carries no signature to describe the contract with, and name which of the three the tool's own message points to.
- **The verdict is `is_valid: false`.** There is no `main_pipe` on an invalid verdict and `mthds_inputs_template` answers with `errors[]` rather than shapes, so nothing about the method is readable **from the verdict** — though for an id read in full the source still is, and an invalid stored method is worth explaining from its source with the errors beside it. Report the errors as they came back. **Do not route a remote target to `/pipelex-edit` or `/pipelex-design`**: a stored method is fixed where it is edited — `/pipelex-catalog` is what brings it to disk first — and a published address is fixed in the repository it names.
- **The id is refused rather than read.** An unknown id and a method whose stored source is empty are told apart by the problem's `code`: the first is `pipelex.catalog.not_found`, no such method visible to the API key's organization, which a method from another organization reads exactly like; the second is `method.package_invalid` at `method_id`, the row existing and holding no source yet. Give the one the tool gave, as the skill's stop table says.
