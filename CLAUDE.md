# CLAUDE.md — pipelex-plugins

Pipelex plugins — **skills and hooks for working with MTHDS methods** (`.mthds` bundles) — packaged for Claude Code, Codex, and Mistral Vibe and served through the Pipelex plugins marketplace.

This is the hosted-API / MCP-era plugin generation. Unlike its predecessor `mthds-plugins`, it carries **no local-CLI dependency and none of the install/upgrade/env-check machinery**. Install is just a marketplace add.

Foundational decisions are recorded in `docs/decisions.md`. The README is the front page and follows the workspace's README standard (`docs/marketing/readmes.md` in the `Pipelex` repo): its quick start is an onboarding region, the text between the `<!-- onboarding: front-door -->` markers, which is generated from the workspace's onboarding source and never edited here. Everything a reader needs after the first run lives in `docs/`.

## Brand boundaries

The **plugins** are Pipelex's product surface: marketplace `pipelex-plugins`, the **Pipelex Code plugin** `pipelex-code`, for coding agents, with outputs `pipelex-code-claude/` (Claude), `pipelex-code-codex/` and `pipelex-code-vibe/`, and the **Pipelex plugin** `pipelex`, for every agent that reaches the hosted Pipelex MCP, with outputs `pipelex/` (Claude), `pipelex-agent/` (Agent Plugins 1.0) and `pipelex-vibe/`, the same skills laid out as one skill a host imports as a folder (Mistral Vibe on the web and on the desktop). The Pipelex Code plugin's MCP server is the local workshop, `pipelex-code-mcp`, under the server key `pipelex-code`; the Pipelex plugin's is the hosted Pipelex MCP, under the server key `pipelex` (`docs/decisions.md`, "Two plugins, two server keys"). The **language** stays MTHDS inside the docs — MTHDS is the standard; Pipelex is the tooling, product, and service. Skills are `pipelex-*`; language-reference content keeps its MTHDS vocabulary.

## Repository Structure

```
.claude-plugin/
├── plugin-base.json           # Shared plugin fields (author, repo, license)
└── marketplace.json           # Marketplace listing (marketplace: pipelex-plugins)
.codex-plugin/
└── plugin-base.json           # Shared Codex plugin manifest fields
.vibe-plugin/
└── plugin-base.json           # Shared Mistral Vibe manifest fields (Agent Plugins 1.0 $schema, author, repo, license)
.agent-plugin/
└── plugin-base.json           # Shared fields of the Pipelex plugin's Agent Plugins 1.0 manifest (pipelex-agent/plugin.json)
.agents/plugins/
└── marketplace.json           # Codex-discoverable copy of packaging/codex-marketplace.json (generated)
packaging/
├── codex-marketplace.json     # Canonical Codex marketplace packaging spec
└── claude-test-marketplace.json  # The Pipelex plugin's test marketplace, `pipelex-test`, added by its raw URL; the public marketplace lists the Pipelex plugin only once production serves the build tools
targets/
├── defaults.toml              # Shared template variable defaults (trimmed set)
├── claude.toml                # Claude Code target config (version, identity)
├── codex.toml                 # Codex target config (version, identity)
├── mistral.toml               # Mistral Vibe target config (version, identity)
└── pipelex.toml               # The Pipelex plugin: two packages and the one-skill package ([single_skill]), the Pipelex MCP's tool names, its address and dev variant, the split reference
templates/                     # SOURCE OF TRUTH — all .j2 templates live here
├── pipelex-plugin/
│   └── README.md.j2           # The Pipelex plugin's README: install, permissions, spending, models
├── pipelex-vibe/
│   └── README.md.j2           # The one-skill package's README: importing the folder into Vibe, connecting Pipelex, sharing, permissions
├── skills/
│   ├── pipelex-build/SKILL.md.j2     # The Pipelex plugin's entry skill: open or create a method by id, route to the others, try it in the run form or through pipelex-run where none is drawn, publish on request (include-only skill, rendered only where a target names it)
│   ├── pipelex-explain/SKILL.md.j2   # Read-and-explain a bundle directory or a saved method's source; a published address at contract level; strictly read-only (workshop optional)
│   ├── pipelex-explain/references/not-on-disk.md.j2  # A rendered reference (docs/build-targets.md, "Rendered references"): a catalog id or a published address, read before the first call on one, in its disk and workspace forms
│   ├── pipelex-inputs/references/synthetic.md.j2, user-data.md.j2  # Rendered references: the synthetic and user-data strategies with their worked examples, synthetic.md also the `kind: "test"` the factory's files are uploaded with, in their disk form; the workspace form reaches a file only by the address the host's upload returns
│   ├── pipelex-design/SKILL.md.j2    # Contract-first, complexity-adaptive top-down design (MCP-backed)
│   ├── pipelex-meaning/SKILL.md.j2   # The second pass: writes a validated method's meaning (roles, parts, units, bounds, file formats, option words and tones, examples, activities and actions, intent hints and a step's own hints, result line); design and edit hand off to it, never skipped (MCP-backed)
│   ├── pipelex-organize/SKILL.md.j2  # Regroup a designed bundle when its layout needs it (MCP-backed; conditional after pipelex-design)
│   ├── pipelex-edit/SKILL.md.j2      # Contract-preserving edits to an existing bundle; routes structural changes to pipelex-design (MCP-backed)
│   ├── pipelex-inputs/SKILL.md.j2    # inputs.json preparation, ending at run-ready inputs (MCP-backed)
│   ├── pipelex-run/SKILL.md.j2       # The run lifecycle: start a run, or follow one by its id (MCP-backed); its hosted form, the Pipelex plugin's, runs through the Pipelex MCP alone: the run form where drawn, else the inputs in chat, the go-ahead, the follow, the pictures and the file links
│   ├── pipelex-run/references/files-in-chat.md.j2  # A rendered reference of the hosted form alone: a link, the upload page, a ChatGPT attachment; it renders empty, and is not shipped, elsewhere
│   ├── pipelex-lab/SKILL.md.j2       # The experiment loop: frame a use case, write answer keys before the first run, then run, score, log and fix within a budget (workshop needed by the loop alone)
│   ├── pipelex-catalog/SKILL.md.j2   # The catalog: list, save a bundle directory as a method's draft, publish the draft on the user's request, pull a draft or a version back (MCP-backed)
│   ├── pipelex-synthetic-inputs/SKILL.md.j2  # File factory: render PDFs/PNGs/Office files from code; photographs through the workshop's image generation, the one MCP use and optional
│   ├── pipelex-integrate/SKILL.md.j2 # Wire a method into a TS/Python codebase: codegen write arm, exclusions, sidecar, gate, typed call site (MCP-backed)
│   ├── pipelex-scaffold/SKILL.md.j2  # Front door to a new project: the method-app family's initializer and the template's `npm run serve`, left running; or the ecosystem's initializer, committed and given its env file by the skill's scripts (no MCP dependency)
│   └── shared/                       # Two kinds: rendered per target, or include-only partials
│       ├── writing-mthds.md.j2        # The one MTHDS language reference, section 12 the meaning keys pipelex-meaning writes: design reads it before every write, edit, explain, inputs and integrate for a syntax question, and every skill passing a folder for a workshop older than the folder form (rendered per target; includes the PipeFunc warning, and validate-call's listing form as that fallback)
│       ├── native-content-types.md.j2 # Native content-type documentation (rendered per target)
│       ├── credentials.md.j2          # Connecting the workshop and where its key comes from, per harness (rendered per target; read when an MCP stop fires)
│       ├── catalog-id.md.j2           # A catalog id or a published address given to a file-based skill: the bridge include, whole (rendered per target; read by pipelex-design, pipelex-edit, pipelex-meaning and pipelex-organize)
│       ├── fit.md.j2                  # The fit check: what a method can and cannot do (the capability map) and the kinds of request, with what carries the rest included from fit-carriers.md.j2 (rendered per target; read by pipelex-lab and pipelex-design first, and by pipelex-integrate and pipelex-scaffold before a client for another service)
│       ├── framing.md.j2              # The questions that frame a need and what "Right means" means, in words that name no skill and no harness (rendered per target; read by pipelex-lab at its first move, and linkable by any skill)
│       ├── team-files.md.j2           # A file the organization already holds: `mthds_list_files`, choosing among its rows, the `pipelex-storage://` address passed as the input, and the workshop that lacks the tool (rendered per target; read by pipelex-inputs and pipelex-run before asking for a file, or for one named but not on disk)
│       ├── file-roles.md.j2           # What a file the user gives is for: the five roles (a sample input, a brief, an example output, a template, reference material), the clues strongest first, when to state the reading and when to ask, what each role asks of the method, and contrasting cases, never a table of phrases (rendered per target; read by pipelex-design before fixing a contract and at a re-entry, pipelex-edit before classifying a change that comes with a file, pipelex-inputs before matching a file whose role is unsettled, and pipelex-lab at its first move)
│       ├── methods-dir.md.j2          # An existing `methods/` directory: graded by names alone (holds methods, empty, a bundle, something else), which one a new method directory goes into, the questions, the neighbours' separator (rendered per target; read by pipelex-design, pipelex-catalog and pipelex-integrate when a `methods/` exists)
│       ├── fit-carriers.md.j2         # fit.md from the carriers on: the carriers and usual answers, the code the agent may write around a method and the answer, plus the opening's mention of the lab and the Agent work row's sentence as the macros `also_read_when` and `agent_work`; an outside target replaces this file and pins fit.md.j2 (include-only; docs/build-targets.md, "The fit reference's carriers")
│       ├── frontmatter.md.j2          # Common YAML frontmatter (include-only)
│       ├── mcp-requirements.md.j2     # The MCP-backed skills' two stops, each pointing at credentials.md, and the hosted-MCP form's connector stop (include-only)
│       ├── workspace-files.md.j2      # The workspace forms' one bullet mapping the method's files onto the file roles, `method_id` where the selector is (include-only)
│       ├── validate-call.md.j2        # How a bundle is submitted: by default its folder as `method_dir`, the workshop finding the .mthds and template files and listing them in `files_sent`, with the refusal of a folder outside its directory, the inline fallback (its `.mthds` files outside runs/, root first) a templated bundle never takes, and the pointer for a workshop older than the folder; `validate_call_tree_only` makes both fallbacks a stop for integrate, whose call site sends the folder's tree; `validate_call_folder = false` keeps the listing (runs/ excluded, named templates included, root first) for the catalog's save, which takes no folder and sends no template, and the reference's older-workshop fallback (include-only)
│       ├── validate-warnings.md.j2    # Report a valid verdict's `warnings`, reading the reference's template-files section before acting on a template check: design, edit, explain, meaning and run (include-only)
│       ├── reference-names.md.j2      # Vibe only: a reference's bare `/pipelex-<name>` is handed to the user as `/pipelex-code:pipelex-<name>` — run, design, lab and meaning, whose references route the user (include-only)
│       ├── project-root.md.j2         # Where a project starts: the project markers design, integrate and catalog share (include-only)
│       ├── methods-dir-pointer.md.j2  # The pointer to methods-dir.md where design, catalog and integrate choose a method directory's `methods/` (include-only)
│       ├── git-ignore.md.j2           # Keeping the user's data out of git before it is written: check, `.gitignore` entry, check again, tracked-path guard — inputs, lab and run (include-only)
│       ├── skill-dir.md.j2            # Codex and Vibe: defines the `<skill-dir>` placeholder a skill names its own files by; nothing on Claude (include-only)
│       ├── stale-types-notice.md.j2   # A bundle change may have outdated a generated tree, in one wording (include-only)
│       ├── publish-guard.md.j2        # The Pipelex plugin's guard never to publish on the skill's own initiative: the entry skill and the workspace saved-copy notice (include-only)
│       ├── saved-copy-notice.md.j2    # Design, edit, meaning and organize end by saving the change as the linked method's draft, never publishing; a refusal goes to `/pipelex-catalog` (include-only)
│       ├── template-not-stored.md.j2  # The sentence a save says of a templated bundle: the catalog stores no template file yet — the catalog's save and the saved-copy notice (include-only)
│       ├── catalog-id-pointer.md.j2   # The pointer design, edit, meaning and organize place at a catalog id, with the bridge's two guards (include-only)
│       ├── catalog-id-bridge.md.j2    # How a file-based skill reaches a catalog id: the linked directory, or the pull (include-only; included by shared/catalog-id.md alone)
│       ├── pipefunc-warning.md.j2     # PipeFunc is experimental on the hosted plane (include-only)
│       ├── propose-name.md.j2         # The Pipelex plugin names a method its conversation created once, with `pipelex_propose_method_name`, as soon as what it does is settled: build's opening step and design's contract (include-only)
│       ├── branded-documents.md.j2    # When a `PipeDocGen` document wears the team's brand and how (rendered per target, blank on disk so never shipped there; linked by the workspace forms of design and edit); its host-specific sections are the include-only `branded-documents-{scope,kit,logos}.md.j2`, which an outside target replaces
│       ├── branding-pointer.md.j2     # The workspace forms' branding guard: call the `branding` role's tool before a `PipeDocGen` step's layout is chosen or its template built or restyled, read the shared branded-documents.md, say so in the closing message — design and edit (include-only)
│       ├── show-draft.md.j2           # The Pipelex plugin's end of a finished build or change: show `mt_…@draft`, which draws the graph and the run form, unasked, and stop, or where no form is drawn offer the run through `pipelex-run`: design's hand-off, edit's report and a meaning pass neither invoked (include-only)
│       ├── run-form-handoff.md.j2     # The Pipelex plugin's hand-off to a drawn run form, never a run beside it: show-draft and pipelex-run's hosted form (include-only)
│       └── graph-page.md.j2           # The method graph page's path, before the text flow: explain, design's delivery and run's dry run (include-only)
├── ai.mistral.vibe/
│   └── hooks.toml.j2                # Mistral Vibe post_tool hook, the plugin's own hooks file (Vibe 3.0.4+), rendered at the same path: `bash "${PLUGIN_ROOT}"/hooks/check-mthds-vibe.sh --plugin-hook`
├── hooks/
│   ├── hooks.json.j2                # Claude PostToolUse hook config, exec form `node hooks/check-mthds.mjs`; sets the hook's timeout once
│   ├── codex-hooks.json.j2          # Codex PostToolUse hook config (plugin-bundled)
│   ├── check-mthds.mjs.j2           # Claude wrapper, Node with no shell (fail-open guard → check.mjs, stopped before the hook's timeout)
│   ├── launch-pipelex-code-mcp.mjs.j2    # Claude MCP launcher, run as `node`: promotes the plugin's key, then spawns the workshop (npx)
│   ├── check-mthds-codex.sh.j2      # Codex wrapper (apply_patch envelope → check.mjs)
│   ├── check-mthds-vibe.sh.j2       # Vibe wrapper (post_tool payload → check.mjs; exits at once without --plugin-hook, so an entry users appended earlier checks nothing twice)
│   └── assets/check.mjs             # Vendored wasm+API validation bundle (static asset, built in pipelex-sdk's js/)
└── mcp/
    └── vibe-mcp.toml.j2             # Vibe [[mcp_servers]] entry the user appends: the workshop launcher (a plugin-declared server would start outside the project)
skills/                        # SOURCE OF TRUTH for static (non-templated) skill assets — references/ and scripts/ — copied verbatim into every target, executable bits kept
├── pipelex-meaning/references/                         # shapes.md — the rule of thumb per method shape (a review with a verdict, an extraction into a table, a generator, a classifier) and for a step's action and hints and a file's formats, each shape with a complete example the unit suite runs through the hook offline, read before choosing
├── pipelex-design/references/                          # stepwise.md — signature-driven construction; re-entry.md — a structural change to an existing method; each read on its condition (the language reference it reads before every write is the shared writing-mthds.md)
├── pipelex-synthetic-inputs/                           # references/: pdf.md, png.md, office.md — runnable recipes, Python files the agent writes and runs, executed by tests/recipes; photograph.md — a photograph generated by `gpt-image-2` through the workshop, read at step 1; venv.md — how to call the venv rung's script, read when `uv --version` fails; scripts/: synth_venv.py, the venv rung, run by path with any Python and executed by tests/recipes too
├── pipelex-inputs/references/                          # published-address.md — a method_ref target; prepare-errors.md — prepare's input and method problems, keyed on their code, the size limit's terminal branch included; each read on its condition
├── pipelex-run/references/                             # by-id.md — a catalog id target, its version forms and which version ran, read at step 1; published-address.md — a method_ref target, read at step 1; failed-run.md — the failure routing, read before a failed run is routed; linked-run.md — a linked run whose method_id is unknown
├── pipelex-lab/references/                             # frame.md — what the shared framing questions' answers seed, what the files the user gives seed, a candidate's shape and the brief, read at the first move with the shared framing.md and fit.md; key.md — the answer key's format, read before a key is written; log.md — the log, the regression rule and the scorecard, read before the first entry
├── pipelex-catalog/references/                         # python.md — which .py files a PipeFunc bundle sends, read at Save step 3; link-file.md — a save whose link write failed; conflict.md — a save refused at expected_updated_at, or a restore of a pulled version; unknown-id.md — a miss or a problem at method_id, from a save, a publish or a pull, told apart by its code; each read on its condition
├── pipelex-integrate/references/                       # typescript.md, python.md — detection, call-site templates, list narrowing, what the results carry; refresh.md, harness.md, signature-fallback.md, orphans.md, gate-failures.md — the branches, each read on its condition; codegen-check.mjs, codegen_check.py — the offline gates copied into TS and python-pydantic projects
└── pipelex-scaffold/                                   # references/: initializers.md, the ecosystem initializers and the env verdict's words; uncreated-copy.md, a method-app copy `npm run create` has not run in; version-managers.md and github.md; each read on its condition; scripts/: commit-pristine.mjs and write-env-file.mjs, the initializer branch's pristine commit and env file, read-copy-git.mjs, the uncreated copy's git reading, discard-copy.mjs, which deletes a declined preview's copy, plane.mjs, which names the plane a new method app runs against for the report, and method-app.mjs, which runs the initializer and the copy's `npm run create` from a request file the agent writes, all run by path
pipelex-code-claude/           # The Pipelex Code plugin for Claude Code (generated, checked in)
pipelex-code-codex/            # The Pipelex Code plugin for Codex (generated, checked in)
pipelex-code-vibe/             # The Pipelex Code plugin for Mistral Vibe, native (generated, checked in; plugin.json at its root with the ai.mistral.vibe extension; its hook in ai.mistral.vibe/hooks.toml; linked into ~/.vibe/plugins/pipelex-code; mcp/vibe-mcp.toml appended to the user's config)
pipelex/                       # The Pipelex plugin for Claude hosts (generated, checked in; .claude-plugin/plugin.json, .mcp.json naming the Pipelex MCP)
pipelex-agent/                 # The Pipelex plugin as an Agent Plugins 1.0 package for ChatGPT (generated, checked in; plugin.json, mcp.json with the OAuth extension)
pipelex-vibe/                  # The Pipelex plugin's skills as one skill, for Mistral Vibe on the web and on the desktop (generated, checked in; pipelex/, the folder a person imports, and README.md beside it)
scripts/
├── gen_skill_docs.py          # Template renderer (multi-target)
├── check.py                   # Validation / freshness / packaging checks, the hook bundle's provenance guard included
├── outside_render.py          # Renders the skills for an outside target: a target file and templates kept in another repository
├── reference_split.py         # Splits a rendered reference by topic for a target's [split], and rewrites the links into it
├── single_skill.py            # The Pipelex target's one-skill package: reads [single_skill], lays the skills out as one, corrects their paths and checks the folder
├── package_zips.py            # `make zips`: the Pipelex plugin's claude.ai zip, ChatGPT ZIP and Vibe zip, into the ignored dist/
├── skill_links.py             # The link check both renderers hold their output to, with no dependency beyond the standard library
├── check_hook_fresh.py        # Release gate: the vendored check.mjs against npm's latest engine and a rebuild in ../pipelex-sdk/js
├── hook_bundle.py             # Reads the hook bundle's provenance banner and compares bundles below it
└── local_mcp.py               # Starts Claude Code or Codex on another pipelex-code-mcp workshop (`make claude-local-mcp` / `codex-local-mcp`)
tests/unit/                    # Unit tests for renderer + checks, and the hook's sweep over the corpus
tests/data/outside-target/     # The fixture outside target of tests/unit/test_outside_render.py, its hashes computed by the tests
tests/data/outside-target-smoke/  # The smoke outside target, its rendering committed beside it: CI runs the installed command's --check on a copy
tests/data/mthds-corpus/       # Vendored MTHDS Test Corpus (generated by the workspace's corpus sync; never edited here)
tests/recipes/                 # Opt-in: executes the synthetic-inputs recipes (`make test-recipes`)
.github/workflows/             # CI — see docs/ci.md
docs/                          # repo documentation (install per agent, skills and tools, hooks, development, build targets, CI, decisions)
Makefile  pyproject.toml  uv.lock  .python-version  README.md  CHANGELOG.md  LICENSE
```

## Build System

Multi-target build. Templates in `templates/` are rendered with variables from TOML config in `targets/`; each target produces a separate plugin output. Generated outputs are checked in. See `docs/build-targets.md` for full architecture.

Another repository renders these skills from a target file and templates of its own, kept out of this public repository, with `scripts/outside_render.py`, which the package installs as the `pipelex-plugins-render` console command, run with `uvx` at a pinned ref and carrying the upstream templates inside its wheel: every upstream file it replaces, drops or pins is declared with its hash, and it renders for the outside-only `agent-skills` platform. See `docs/build-targets.md`, "Outside targets".

### Key commands

```bash
make build           # Build all targets (claude + codex + mistral + pipelex)
make zips            # Zip the Pipelex plugin for claude.ai and ChatGPT into dist/ (VARIANT=dev for the dev Pipelex MCP)
make check-shared    # Shared checks + template freshness + lint/type checks
make check-claude    # Claude marketplace consistency checks
make check-codex     # Codex packaging consistency checks
make check           # Run all of the above
make agent-check     # Full quality gate for agents (fix imports + format + lint + check)
make test            # Run unit tests
make test-recipes    # Execute the shipped synthetic-inputs recipes (opt-in; runs uv, downloads packages)
make agent-test      # Run unit tests quietly (a summary line on success, the output on failure) — what CI runs; agents leave the whole suite to CI
make gen-skill-docs  # Build default target (claude); use TARGET=codex for others
make vendor-hook     # Rebuild check.mjs in ../pipelex-sdk/js and copy it into templates/hooks/assets/
make check-hook-fresh  # Release gate: fail when check.mjs is behind npm's tools-wasm or a rebuild in ../pipelex-sdk/js
make check-outside-smoke  # Build the package and run its pipelex-plugins-render --check on a copy of the smoke fixture (CI runs it)
make render-outside-smoke # Re-render the smoke fixture's committed output after a change to the partial it includes
make claude-local-mcp  # Start Claude Code on this checkout's skills with another workshop: MCP=<pipelex-code-mcp checkout> or MCP_VERSION=x.y.z
make codex-local-mcp   # The same for Codex, overriding only its pipelex-code server entry; neither touches a tracked file
```

### Editing workflow

1. Edit `.j2` files in `templates/` (never edit the generated `pipelex-code*/`, `pipelex/`, `pipelex-agent/` or `pipelex-vibe/` outputs directly — they're regenerated).
2. Run `make build` to regenerate all targets.
3. Run `make check` (or `make agent-check`) to validate. `make agent-check` runs before every push.
4. **In this public repository the full test suite runs in CI, not locally.** Run only the tests you are iterating on (one file, one test, a few), never `make agent-test` or `make test` as a whole; push, open the pull request as a draft, and let its CI run the suite. The draft's green CI validates the landing, and the release pull request's green CI validates a release. Recipe tests stay a focused local `make test-recipes` for whoever changes a recipe, or the path-filtered `Recipes` job. `docs/development.md`, "The build", has the rest.

**A block several skills say word for word lives in one include.** The MCP requirements' two stops, the submission convention (the file set and the `files` path form), the verdict's warnings, the project-root markers, the stale-types notice, the saved-copy notice, the catalog-id pointer and bridge, the PipeFunc warning and the ignore procedure that keeps the user's data out of git are include-only partials under `templates/skills/shared/`; a skill sets what it words differently with `{% set %}` and includes the rest. Never paste one of those blocks into a new skill — `tests/unit/test_gen_skill_docs.py::TestSharedSkillIncludes` fails when a block has more than one source. A sentence an outside target replaces gets a per-skill partial instead, `templates/skills/<skill>/parts/<name>.md.j2`, included where the sentence was; `docs/build-targets.md`, "Per-skill partials", lists them. What carries a method in `fit.md` is the one shared partial made for that, `fit-carriers.md.j2` ("The fit reference's carriers" there). The partials, their parameters and the two whitespace mechanics are in `docs/build-targets.md`.

**Every skill is written to the read-before-act rule, and fits under the compaction ceiling.** Of each sentence ask what happens if the model never reads it: a **guard** (skipping it loses something unrecoverable, sends something off the machine, spends credit, or is silently wrong) stays in `SKILL.md` once, at its step, and is registered in `tests/unit/test_skill_guards.py`; a **branch** moves to `skills/<skill>/references/` behind a pointer placed at its condition, read before acting; a **stop** is one row of the stop table; **rationale** goes to `docs/decisions.md` and ships nowhere. A procedure whose text is its correctness ships as a script under `skills/<skill>/scripts/`. `make check` fails every rendered `SKILL.md` over 13,000 characters — what Claude Code keeps of a skill after a compaction — and a link that resolves to nothing or a shipped reference, script or shared file nothing names. The shape and the checks that hold it are in `docs/build-targets.md`, "The size of a skill"; the campaign that set them is `L-260923-a9bdfe` in the workspace ledger.

CI repeats the read-only half of that loop on every pull request — `make check` and `make agent-test` — with the branch-flow guard and the release-only version and changelog gates beside them, and the merge of a release to `main` tags it `vX.Y.Z` (`release-tag.yml`), the ref an outside target pins. `docs/ci.md` says which workflow runs when, what each check means, and which of them is not reporting yet.

### Template variables (trimmed set)

Variables are defined in `targets/defaults.toml`, overridable per-target in `targets/<name>.toml`. The CLI-free posture keeps this set small:

- `marketplace_name` — `pipelex-plugins`
- `platform` — Claude / Codex / Vibe, and `agent-skills` for an outside target alone: skills and shared files, with the Codex and Vibe wording except where a template describes what a plugin carries (the workshop's connection and key in `credentials.md`, the validation hook in `writing-mthds.md`, `pipelex-edit` and `pipelex-organize`), which has an `agent-skills` branch of its own
- `harness_name` — display name of the harness
- `skill_dir` — where a skill's own files are, for a sentence that names one by path: `${CLAUDE_SKILL_DIR}` on Claude, which Claude Code substitutes; `<skill-dir>` on Codex, Vibe and an outside target, which substitute nothing, defined in one sentence by `templates/skills/shared/skill-dir.md.j2` before its first use. A verbatim copy is made by a script of the skill run by path from the user's project, `node "{{ skill_dir }}/scripts/copy-gate.mjs" <gate>`, never a read and a rewrite and never a `cp`, which PowerShell does not run as written; `pipelex-integrate`'s gate copy is its first user. See `docs/build-targets.md`, "The skill directory"
- `skill_prefix` — how a skill names another as the user types it, `{{ skill_prefix }}pipelex-design`: `/` by default, `/pipelex-code:` on Vibe, which namespaces a plugin's skills with the plugin's name, and the empty string on the Pipelex plugin, whose hosts each qualify a plugin's skills their own way and whose models open a skill by its bare name; `scripts/check.py` holds Vibe's to the manifest name. A literal compared or written into a user's project keeps the bare `/pipelex-*` spelling, and so do the static files under `skills/`, copied verbatim; on Vibe, run, design and lab, whose references route the user, include `shared/reference-names.md.j2`, which has the agent rewrite such a name for the user
- `shared_dir` — where a skill's links find the shared files, `{{ shared_dir }}/<file>`: `../shared` by default, `shared` in an outside target's `in-each-skill` layout, which copies the shared files into each skill
- `mcp_server` — a table (`[vars.mcp_server]`: `command`, `args`, `env_vars`, plus `user_config` sub-tables) describing the local workshop launcher that the Claude and Codex manifests and the Vibe `mcp/vibe-mcp.toml` entry bake; `env_vars` lists the variable *names* Codex forwards into the spawn, and `user_config` becomes the Claude manifest's `userConfig` (enable-time prompt for the API key alone, the base URL never being asked for, injected into the MCP spawn env as `PIPELEX_PLUGIN_*` — which the `launch-pipelex-code-mcp.mjs` launcher promotes to `PIPELEX_*` only when non-empty, so an unfilled option never shadows a shell-exported key — and delivered to the hook as `CLAUDE_PLUGIN_OPTION_*`)
- `files` — where a method's files live: `disk` by default, a bundle directory the harness's file tools reach; `workspace` for a host without a disk, whose method's files are reached only through its tools (the Studio's build assistant). A template branches on `{% if files == "workspace" %}`, and the renderer refuses any other value. The workspace forms cover the skills the Pipelex plugin carries, `pipelex-inputs`, `pipelex-design`, `pipelex-edit`, `pipelex-meaning`, `pipelex-organize` and `pipelex-explain` and its not-on-disk reference, `pipelex-run`'s hosted form, which the `method_id` selector alone takes, and `pipelex-synthetic-inputs`' hand-back to `pipelex-inputs`; see `docs/build-targets.md`, "Where a method's files live"
- `workspace` — a table (`[vars.workspace]`) read only in the workspace forms: `selector`, how a tool names the method, `method_dir` (`"."`, the build assistant) or `method_id` (the catalog id, the Pipelex plugin), and `run_form`, what the host calls its run form ("the Preview form" by default). The renderer refuses another selector
- `hosted` — a closed table (`[vars.hosted]`) read only in the Pipelex plugin's forms, for what one of its packages says otherwise: `models`, the recommended models with their hosts, `connect_where`, where a person connects Pipelex, `entry_skill`, the name the other skills give `pipelex-build`, and `single_skill`, true in the one-skill package, which derives the last two from `[single_skill]`; see `docs/build-targets.md`, "The one-skill package"
- `console` — the Pipelex plugin's table (`[vars.console]`): the Pipelex MCP's `url`, `https://mcp.pipelex.com/mcp` with no query, and its OAuth `authorization_server`, production in the committed packages and the dev Pipelex MCP in `[variants.dev]`; see `docs/build-targets.md`, "The Pipelex plugin"
- `claude_tool_prefix` — derived, never set: the prefix Claude Code gives the plugin's MCP tools, `mcp__plugin_<plugin>_<server>__` with every character outside `[A-Za-z0-9_-]` turned to `_`, so `mcp__plugin_pipelex-code_pipelex-code__` on the Pipelex Code plugin. A template's `allowed-tools` writes `{{ claude_tool_prefix }}{{ tools.validate }}`, never the prefix itself, and the tests read it from the generator
- `tools` — the tool vocabulary, a table (`[vars.tools]`) mapping each role to the tool name it goes by, the workshop's `mthds_*` names by default: **a template never spells a tool's name**, it writes `{{ tools.validate }}`, so a target whose server names its tools otherwise overrides the table key by key. `scripts/check.py`'s `check_tool_vocabulary` refuses a spelled `mthds_` identifier in any template and a role no template reads; a new tool gets its role in the change that first names it. The static references under `skills/` are not rendered and keep the literal names; one that must differ becomes a rendered reference, `templates/skills/<skill>/references/<name>.j2`. See `docs/build-targets.md`, "The tool vocabulary"
- `floors` — a table (`[vars.floors]`) of the minimum versions the skills state to the user: `pipelex_sdk_js`, `pipelex_sdk_py`, `pipelex_code_mcp`, `node`, `python_min`, `python_max`, `pipelex`. `pipelex-integrate` and `pipelex-scaffold` read them as `{{ floors.<key> }}`, so a bump is one edit. **`pipelex_code_mcp` is a ceiling, not a floor** — it names the last workshop release that *predates* the main-pipe signature, so bumping it means re-reading the sentence rather than renumbering it. The static references under `skills/` are copied verbatim and keep their literals; `scripts/check.py`'s `check_version_floors` holds them to the table, and **every static occurrence needs its own entry in `VERSION_FLOOR_STATIC_REFS`** — one left off the list drifts silently on the next bump, which `tests/unit/test_check.py` sweeps for. A misspelled key is the renderer's to catch: the build runs under `StrictUndefined` and fails naming the template and the attribute, rather than rendering the empty string with every gate green. **A template never spells a floor** — the check refuses a floor's literal value anywhere under `templates/`, because a hardcoded number renders right today and drifts at the next bump. Bump the table, `make build`, `make check`, and the check names what still says the old number.

Deliberately **not** carried over from `mthds-plugins`: `min_mthds_version`, `env_check`, `can_run_methods`, `session_start_hook`, and all `*_install_cmd` / `*_upgrade_cmd` variables. Reintroduce a variable only when a skill or hook actually branches on it. Don't port dead switches.

### Version management

- **Plugin version**: source of truth is `targets/claude.toml [plugin].version`; `pipelex-code-claude/.claude-plugin/plugin.json` is generated by the build. Codex/Vibe versions live in their target TOMLs.
- **Marketplace version**: `.claude-plugin/marketplace.json metadata.version` — bumped on any release.
- Versions start at **0.1.0**.

## Local development with Claude Code

To dogfood local changes instead of the published GitHub plugin, point the `pipelex-plugins` marketplace at this checkout. Removing a marketplace uninstalls its plugins and re-adding does not auto-reinstall, so the `install` step is required:

```
/plugin marketplace remove pipelex-plugins
/plugin marketplace add /absolute/path/to/pipelex-plugins
/plugin install pipelex-code@pipelex-plugins
/reload-plugins
```

The marketplace serves the `claude` target's output (`pipelex-code-claude/`). Iteration loop after editing any `.j2` template or `targets/*.toml`: `make build`, then `/reload-plugins`.

Session-only alternative that leaves global config untouched: `claude --plugin-dir /absolute/path/to/pipelex-plugins/pipelex-code-claude`.

## PostToolUse Hook — CLI-free wasm+API pipeline

Claude Code and Codex run a `PostToolUse` hook against `.mthds` files after every edit; Mistral Vibe's equivalent is `post_tool`, which Vibe 3.0.4 and later run from the plugin's own `ai.mistral.vibe/hooks.toml`, in the session's read-only copy of the plugin, the command naming `bash` because that copy has no executable bits. Nothing shells out to `plxt` or `mthds-agent`: each target ships a thin fail-open wrapper script that runs the shared vendored `check.mjs` bundle (built in the `js/` directory of `pipelex-sdk`) — local lint and format via the inlined `@pipelex/tools-wasm` engine (offline, format writes back in place), then the bundle verdict from `POST /v1/validate` through `@pipelex/sdk` when `PIPELEX_API_KEY` is set. Fail-open: on Codex and Vibe, no Node → the whole hook passes silently, while on Claude Code, whose hook command is `node` itself, the hook fails to start and the edit stands; no key / API unreachable → the local lint/format verdicts still apply and only the validate stage is skipped. Full details, failure-posture table, and the re-vendor procedure (`make vendor-hook`) in `docs/hooks.md`.

### Codex specifics (verified against Codex 0.144.4, incl. live sessions)

The Codex hook command is `"${PLUGIN_ROOT}"/hooks/check-mthds-codex.sh`, the root in double quotes because Codex substitutes it into the text its shell runs (every harness's hook command quotes its path, so a plugin root holding a space still works; `tests/unit/test_hook_commands.py` holds them to it). Its matcher is `^(apply_patch|Bash)$`, and the wrapper feeds the `apply_patch` envelope in `tool_input.command` to `check.mjs --platform=codex` (several `.mthds` files per patch; outcomes merged, any block wins). Engine facts that make this work:

- The canonical feature key is **`hooks`**, marked `Stage::Stable` and **enabled by default** (`codex_hooks` is a deprecated alias, still honored in 0.144.4; `plugin_hooks` is not an alias but an obsolete independent opt-in, removed in Codex 0.134 and formally `Stage::Removed` since 0.144).
- Native per-source **trust model** (`[hooks.state]` trusted hashes; `--dangerously-bypass-hook-trust` for automation).
- `PostToolUse` officially fires for `apply_patch` edits and MCP tool calls — which de-risks the `.mthds`-on-edit hook. A patch run through the shell is reported as `Bash`, which the matcher admits and the wrapper's pre-filter drops unless a patch header names a `.mthds` file and the payload names the patch program; but one Codex intercepts (exactly `apply_patch <<'EOF'`, or `cd <dir> && ` before it) emits no `PostToolUse` at all, verified on 0.153.4, and cannot be checked. The bundle reads a shell patch's relative paths from wherever the script's `cd` commands leave it, starting at the payload's `cwd`, checks such a file only when it holds the lines the patch added, and names a path it could not confirm in a non-blocking note, since the payload never carries the `workdir` a script may have run in. `docs/hooks.md`, "Patches run through the shell", says which forms reach the hook and why.
- Standardized block protocol (`{"decision":"block","reason":...}` or exit 2 + stderr) maps cleanly onto the Stage 3 decision model.
- Installed plugins run from a **cache copy** (`$CODEX_HOME/plugins/cache/...`), and `codex plugin marketplace upgrade` refreshes Git snapshots only — propagate local edits with `make codex-refresh` (an idempotent `codex plugin add`).

So there is nothing to enable — the bundled hook loads on its own (hooks are Stable/default-on) and only needs trusting on first run; no `[features] hooks = true` line and no `apply-config` command. See `docs/decisions.md` and `docs/hooks.md`.

## Key dependency

The plugin imports nothing and requires no install. Validation rides on the vendored `check.mjs` bundle (wasm engine + `@pipelex/sdk` → hosted API) and, for the MCP-backed skills (`pipelex-design`, `pipelex-meaning`, `pipelex-organize`, `pipelex-edit`, `pipelex-inputs`, `pipelex-run`, `pipelex-catalog`, `pipelex-integrate`), on the plugin-declared `pipelex-code` server, the `pipelex-code-mcp` workshop (tools `mthds_validate` / `mthds_inputs_template`; `mthds_models`, which `pipelex-design` and `pipelex-edit` call to list the model deck and check a model reference before writing one, as the MTHDS reference's "Model references" section says; `mthds_codegen`, whose write arm — `output_dir`, relative to the workshop's working directory — writes `pipelex-integrate`'s generated trees to disk so no artifact byte passes through the model; `mthds_prepare_inputs`, which uploads `pipelex-inputs`' file-bearing values to Pipelex storage and rewrites them to `pipelex-storage://` references so a run can reach them, recording the files `pipelex-synthetic-inputs` made as the saved method's test files with `kind: "test"`; `mthds_list_files`, which `pipelex-inputs` and `pipelex-run` call, optionally, to find a file the organization already holds before asking for one, and whose `pipelex-storage://` address a run takes as it is; plus the `mthds_run` family, which runs a method only in `pipelex-run` — `pipelex-inputs` ends by offering the run and hands it over, and `pipelex-synthetic-inputs` calls it for one thing, the image generation that makes a photograph — and `mthds_list_methods` / `mthds_save_method` / `mthds_get_method` / `mthds_publish_method`, which are `pipelex-catalog`'s: the last three are **workshop-only**, the save reads, validates and stores one bundle as the method's draft in a single call, an invalid one included, and finishes by writing the `pipelex-method.json` link that makes the next save write the same method's draft, the get brings a saved method's draft or one of its published versions to disk, and the publish makes the draft the method's next version, which callers of its bare id run, and is called only on the user's request. `pipelex-design`, `pipelex-edit`, `pipelex-meaning` and `pipelex-organize` hold `mthds_save_method` too, for the one save they end with: the linked method's draft, sending nothing from the link but its id. The save and the get refuse rather than overwrite, the publish refuses a draft that moved since it was seen, and the link file is the workshop's to write — no skill writes one. `mthds_get_method`'s **inline** arm is `pipelex-explain`'s instead, and the split is the whole of it: called with an `output_dir` it writes a pull, which is `pipelex-catalog`'s gesture, and called without one it returns the source for a skill that writes nothing — which is why a strictly read-only skill can hold this tool at all; declared in the Claude and Codex manifests, and shipped on Vibe as the `mcp/vibe-mcp.toml` entry the user appends to `~/.vibe/config.toml`). The baked declaration is the **local workshop launcher** — `npx -y @pipelex/code-mcp@latest` over stdio, from the `[vars.mcp_server]` block in `targets/defaults.toml` — never a hosted URL: the hosted Pipelex MCP is the Pipelex plugin's server, or a connector users add in their host's own UI (see `docs/install.md`, "Which app takes what", and `docs/decisions.md`). Credential delivery: on Claude the manifest's `userConfig` prompts for the API key at enable time (keychain-stored), never for the base URL, which defaults to the hosted `https://api.pipelex.com` and is overridden only by `PIPELEX_BASE_URL` in the shell or in `~/.pipelex/.env`, which the workshop reads only together with that file's key and the hook never reads, and the MCP entry runs `node` on the `launch-pipelex-code-mcp.mjs` launcher, which receives the key as `PIPELEX_PLUGIN_API_KEY` via `${user_config.*}` substitution and promotes it to `PIPELEX_API_KEY` **only when non-empty** — the canonical credential channel (required for Claude Desktop, which carries no shell env), with the non-empty guard keeping an unfilled option from shadowing a shell-exported key; injecting `PIPELEX_*` directly instead makes an empty option surface as a refused credential, a problem in the `account` domain that hard-stops every MCP-backed skill; on Codex the manifest forwards `PIPELEX_API_KEY`/`PIPELEX_BASE_URL` by name via `env_vars` because Codex whitelist-filters MCP spawn env; on Vibe the entry carries no key, because Vibe spawns stdio servers with a minimal environment that keeps `HOME`, so the workshop reads the key `npx -y @pipelex/code-mcp@latest login` saved in `~/.pipelex/.env`, its fallback on every target when the host hands it none. Dev override: `make claude-local-mcp` or `make codex-local-mcp`, never an edit of `targets/defaults.toml` (`docs/development.md`, "A local build of `pipelex-code-mcp`").

**`pipelex-synthetic-inputs` depends on none of that for code-rendered files.** Everything but a photograph is MCP-free — no tool, no key, no Pipelex service — and a photograph alone needs the workshop, whose absence stops that one file and nothing else. `pipelex-scaffold` is the other skill that declares no MCP tool: git, the method-app family's initializer and `npm run serve`, the ecosystem's initializers and its own scripts are all it uses, and it leaves a method app running and hands every other project it creates to `pipelex-integrate`. For code-rendered files, the only dependency is a Python the skill can reach: `uv` with ephemeral `--with` packages on the normal rung, and, when `uv` is absent, a venv its `scripts/synth_venv.py` creates under the user's cache directory (`$XDG_CACHE_HOME`, else `%LOCALAPPDATA%` on Windows and `~/.cache` elsewhere, then `pipelex-plugins/synth-venv`), which then runs each recipe file through it. The runner, `uv run … python` or that script, is the *only* difference between the two rungs, every command the skill gives runs in any shell, PowerShell included, and `tests/recipes` proves both by running real recipes through both rungs in `sh` or Windows PowerShell. When neither rung is reachable the skill stops with the exact missing piece and, called from `pipelex-inputs`, returns no path so that one input is left unfilled rather than aborting the flow. Keep it and `pipelex-scaffold` out of the `MCP_SKILLS` tuple in `tests/unit/test_gen_skill_docs.py`, and `pipelex-explain` and `pipelex-lab` with them — the lab frames and writes keys without the workshop and stops only before its loop. For explain, the workshop is **optional** — it adds a verdict line to a bundle on disk, reads a saved method's source in full through `mthds_get_method`'s inline arm, and is the only way to reach a catalog id or a published address at all, but its absence never stops the skill from explaining local source. A workshop older than the release that brought `mthds_get_method` answers the other tools without it, so there a catalog id falls back to contract level, which is a narrower explanation and not a stop. The tuple asserts a hard stop, which is a different contract.
