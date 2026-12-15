# Multi-Target Build System

The plugin produces platform-specific outputs from one set of Jinja2 templates. Every in-repo target is an installable plugin: Claude Code and Codex install theirs from a marketplace, and Mistral Vibe loads its native plugin from a clone linked into its plugins directory.

This is the **CLI-free** plugin generation. Unlike the `mthds-plugins` predecessor, it carries no install/upgrade/env-check machinery, so the build system has none of the `env_check` / `can_run_methods` / `session_start_hook` switches, no `min_mthds_version` floor, no install-command variables, and no `bin/` self-install assets.

## How it works

```
templates/                      source of truth (all .j2 files)
├── skills/*/SKILL.md.j2        skill templates
├── skills/shared/*.md.j2       the shared references (the MTHDS language reference among them) + the include-only partials
├── hooks/*.j2                  per-platform hook wiring + `.mthds` validation scripts
├── ai.mistral.vibe/hooks.toml.j2  the Vibe plugin's own hooks file, at the path it renders to
└── mcp/vibe-mcp.toml.j2         the workshop launcher as the Vibe [[mcp_servers]] entry the user appends
       |
       v
targets/defaults.toml          common variable defaults
       |
       v
targets/<name>.toml             per-target plugin identity + variable overrides + skill filter
       |
       v
scripts/gen_skill_docs.py       renders .j2 templates with merged variables
       |
       +---> pipelex-code-claude/skills/*/SKILL.md          (claude target, output)
       +---> pipelex-code-claude/skills/shared/*.md         (claude target, output)
       +---> pipelex-code-claude/hooks/{hooks.json,check-mthds.mjs,launch-pipelex-code-mcp.mjs}  (claude target, PostToolUse hook and workshop launcher)
       +---> pipelex-code-claude/.claude-plugin/plugin.json (generated: plugin-base.json + target overrides)
       +---> pipelex-code-codex/skills/*/SKILL.md           (codex target, output)
       +---> pipelex-code-codex/hooks/codex-hooks.json      (codex target, bundled hook config)
       +---> pipelex-code-codex/.codex-plugin/plugin.json   (generated: plugin-base.json + target overrides)
       +---> pipelex-code-vibe/skills/*/SKILL.md            (Mistral Vibe target, output)
       +---> pipelex-code-vibe/plugin.json                  (Agent Plugins 1.0 manifest, from .vibe-plugin/plugin-base.json)
       +---> pipelex-code-vibe/ai.mistral.vibe/hooks.toml   (the plugin's post_tool hook, which Vibe 3.0.4+ runs)
       +---> pipelex-code-vibe/hooks/check-mthds-vibe.sh    (its wrapper)
       +---> pipelex-code-vibe/mcp/vibe-mcp.toml            (Vibe [[mcp_servers]] entry the user appends — the workshop launcher)
       +---> .agents/plugins/marketplace.json          (verbatim copy of packaging/codex-marketplace.json)
```

## Template vs output directories

**`templates/`** holds all `.j2` source files. Never edit files in `pipelex-code-claude/`, `pipelex-code-codex/`, `pipelex-code-vibe/`, `pipelex/`, `pipelex-agent/` or `pipelex-vibe/` directly — they are generated output.

**`skills/`** at the repo root (if present) holds only static per-skill assets — `references/`, read on a branch, and `scripts/`, run by path — that are copied into every target, a script's executable bit included. Most skills use it — and a reference need not be Markdown: `pipelex-integrate` ships `codegen-check.mjs` and `codegen_check.py`, the scripts the skill copies verbatim into TypeScript and Python projects, so a reference edit is followed by `make build` and, for a script, by running it — `tests/unit/test_pipelex_integrate_skill.py` executes both, and pyright type-checks the Python one against the real `pipelex-sdk`. **`pipelex-code-claude/`**, **`pipelex-code-codex/`**, **`pipelex-code-vibe/`**, **`pipelex/`**, **`pipelex-agent/`** and **`pipelex-vibe/`** are generated output directories (build artifacts checked into git).

**A reference that differs by target is rendered instead of copied** (see "Rendered references" below): its template sits at `templates/skills/<skill>/references/<name>.j2` and renders to the same `skills/<skill>/references/<name>` a static one would, beside the copied ones.

**The build owns each target's output directory.** After `make build`, a target's directory holds exactly what the build produces — the rendered skills, shared references, hook files and MCP fragment, the generated manifest, the vendored `check.mjs` and the copied `references/` and `scripts/` — and the build removes anything else, printing each file it removes: the output of a template that was renamed or retired, a whole skill directory whose template is gone, the other platform's manifest after a target changed platform, a stray file. Some files are never removed. A `.j2` template is a source written in the wrong place, perhaps somebody's work, so `--check` names it as a leaked template for its author to move under `templates/`. A file git ignores, such as the `.DS_Store` Finder leaves, never ships, so it is neither removed nor reported. A `.git`, a repository's own directory or a worktree's file naming one, is never entered or listed, so a repository made inside a target keeps its history whatever git ignores. A file placed in a target's directory by hand is therefore removed by the next build: add it under `templates/` or `skills/` instead. Because the build deletes inside that directory, it refuses a target whose `source` is not a directory of its own inside the repository, one that holds or sits inside one of the repository's own directories (`REPOSITORY_OWN_PATHS` in `scripts/gen_skill_docs.py`: `templates/`, `skills/`, `targets/`, `docs/` and the rest), or one that overlaps another target's output. A target written to the repository root (`source = "./"`, which is also what a target TOML without a `source` line gets) is the exception: the root holds every source beside the output, so the build prunes nothing there, and `--check` reports a skill whose template is gone with the cure of deleting it. Its output is the top-level directories its templates render into, one for every directory directly under `templates/` (`skills/`, `hooks/` and `mcp/`), and they count as its output in the overlap check: a target whose `source` holds or sits inside one of them is refused, since its pruning would delete the root target's files. [decisions.md](decisions.md), "The build owns its target directories, and a target's table merges into the defaults'", records why the build prunes rather than asking for each file to be deleted.

## Target configuration

### defaults.toml

Defines the variables shared by all targets. The CLI-free posture keeps this set small:

```toml
[vars]
marketplace_name = "pipelex-plugins"
platform = "claude"
harness_name = "Claude Code"
skill_dir = "${CLAUDE_SKILL_DIR}"   # "<skill-dir>" on Codex and Mistral Vibe
shared_dir = "../shared"            # "shared" in an outside target's in-each-skill layout
skill_prefix = "/"                  # "/pipelex-code:" on Mistral Vibe, "" on the Pipelex plugin
files = "disk"                      # "workspace" for a host without a disk

[vars.workspace]                    # read only where files = "workspace"
selector = "method_dir"             # "method_id" where every tool names the method by its catalog id
run_form = "the Preview form"       # what the host calls the form a user runs the method from

[vars.tools]                        # the tool vocabulary: each role's tool name
validate = "mthds_validate"
inputs_template = "mthds_inputs_template"
# … one key per tool a template names

[vars.mcp_server]
command = "npx"
args = ["-y", "@pipelex/code-mcp@latest"]
env_vars = ["PIPELEX_API_KEY", "PIPELEX_BASE_URL", "PIPELEX_HOME"]

[vars.mcp_server.user_config.api_key]
type = "string"
title = "Pipelex API key"
description = "..."
sensitive = true
```

Reintroduce a variable only when a skill or hook actually branches on it — the `[vars.mcp_server]` table arrived with MCP registration (it feeds the `mcpServers` entry of the generated Claude and Codex manifests, and the Vibe target's `mcp/vibe-mcp.toml` fragment, as the local workshop launcher; `env_vars` lists the variable names Codex forwards into the spawn, since Codex whitelist-filters MCP spawn env — see [decisions.md](decisions.md) "Dual-MCP flip". Running against another workshop edits none of it: `make claude-local-mcp` renders the Claude target with `command`/`args` overridden into the ignored `.local-mcp/`, and `make codex-local-mcp` overrides Codex's entry with `-c`, as [development.md](development.md#a-local-build-of-pipelex-code-mcp) says; a target's own `[vars.mcp_server]` merges into this table, as "Variable resolution" below says, and so does that override, which keeps the rest of it). The `user_config` sub-tables, the API key alone, become the Claude manifest's `userConfig` (enable-time prompt; sensitive values keychain-stored; the base URL is deliberately not an option, as [decisions.md](decisions.md) "The base URL is not a plugin option" says) and drive both the MCP entry's `env` block (`${user_config.*}` → `PIPELEX_*`) and the hook wrapper's `CLAUDE_PLUGIN_OPTION_*` promotion — see [decisions.md](decisions.md) "Claude credentials move to plugin userConfig". Don't port dead switches.

### Per-target files (claude.toml, codex.toml, mistral.toml)

Each target defines plugin identity and can override any default variable:

```toml
[plugin]
name = "pipelex-code"
version = "0.1.0"
description = "Build and run AI methods from your agent with Pipelex: skills that write them in MTHDS, a hook that checks every edit, and the Pipelex tools."
source = "pipelex-code-claude/"  # output directory

[vars]
# Override any default variable here.

[skills]
# Optional: build only a subset of skills. Omit for all skills.
# include = ["pipelex-explain"]
```

The target platform is selected with `[vars].platform`:

- `claude` (default): renders Claude plugin metadata, the `PostToolUse` hook (`hooks.json` + `check-mthds.mjs`) and the workshop launcher (`launch-pipelex-code-mcp.mjs`), both Node scripts Claude Code starts as `node <script>` with no shell, so they run alike on macOS, Linux and Windows.
- `codex`: renders Codex plugin metadata and the bundled hook config (`codex-hooks.json`).
- `mistral-vibe`: renders skills, the Agent Plugins 1.0 manifest `plugin.json` at the output's root with the `ai.mistral.vibe` extension, the plugin's own hooks file `ai.mistral.vibe/hooks.toml` holding the `post_tool` hook, with the `hooks/check-mthds-vibe.sh` wrapper it runs, and the workshop launcher as the `mcp/vibe-mcp.toml` entry the user appends to their configuration, with no Claude or Codex manifest and no `mcp.json`.
- `hosted-mcp`: the Pipelex plugin, `targets/pipelex.toml`, which renders two packages from one target for hosts that reach the hosted Pipelex MCP and run no command ("The Pipelex plugin" below). The build refuses no in-repo target on it, and `make check` holds it to checks of its own.
- `agent-skills`: skills and shared files alone, for an outside target ("Outside targets" below). The build refuses an in-repo target on it, and so does `make check`. Its wording is the Codex and Vibe branches', except where a template describes what a plugin carries and this platform lacks: the workshop's connection and its key (`shared/credentials.md.j2`) and the validation hook (`shared/writing-mthds.md.j2`, `pipelex-edit`'s validation guard and `pipelex-organize`'s confirmation on disk) each have an `agent-skills` branch of their own. A template that comes to describe a manifest, a hook or an MCP declaration needs one too.

What a platform emits is asked of the `Platform` enum in `scripts/gen_skill_docs.py` (`manifest_base_dirname`, `manifest_path`, `has_plugin_manifest`, `is_outside_only`, `renders_agent_package`, `ships_linked_only`), each an exhaustive `match`, and every per-platform table has an entry for every platform, so a new platform is a type error or a failed lookup where it matters rather than a silent fallback to Claude's files.

### Variable resolution

Variables are resolved in this order (last wins):

1. `defaults.toml[vars]` — shared defaults
2. `<target>.toml[vars]` — per-target overrides
3. `plugin_name` — derived automatically from `[plugin].name`

All variables are available in all `.j2` templates as `{{ variable_name }}`.

**A table merges; anything else replaces.** A target's table is laid over the defaults' table of the same name key by key, recursively, while a string, a boolean or an array the target sets replaces the default's whole (`merge_template_vars` in `scripts/gen_skill_docs.py`). So a target that sets `[vars.mcp_server] command` and `args` keeps the defaults' `env_vars` and `user_config`, and a target that sets `[vars.mcp_server.user_config.api_key] title` keeps that option's `type`, `description` and `sensitive`; a target that sets `env_vars` replaces the list rather than extending it. A target can give a key the defaults define another value, but has no way to remove it. So an override of `command` and `args`, a target's own or the one `make claude-local-mcp` renders its copy with, cannot drop the Claude manifest's `userConfig`, its launcher or the hook's credential promotion, nor the names the Codex manifest forwards, and `make check` fails a target whose generated files lost that wiring all the same, as "Checks over the generated targets" below says.

## Output directories

Each target specifies a `source` directory where its output is written. Claude/Codex targets produce complete plugin directories:

```
pipelex-code-claude/           (claude target)
├── .claude-plugin/
│   └── plugin.json           generated (inherits author/repo/license from plugin-base.json)
├── hooks/
│   ├── hooks.json            PostToolUse wiring (Write|Edit → node check-mthds.mjs, exec form, no shell)
│   ├── check-mthds.mjs       .mthds validation wrapper (Node; fail-open on a missing bundle)
│   ├── check.mjs             the vendored validation bundle, copied verbatim from templates/hooks/assets/
│   ├── THIRD-PARTY-NOTICES.md the bundle's MIT notice, copied verbatim beside it
│   └── launch-pipelex-code-mcp.mjs the workshop launcher the manifest's MCP entry spawns as `node <launcher>`
└── skills/
    ├── pipelex-explain/
    │   ├── SKILL.md           rendered with the target's variables
    │   └── references/        copied from skills/pipelex-explain/references/
    └── shared/
        ├── writing-mthds.md           rendered per target
        └── native-content-types.md    rendered per target, like every file SHARED_TEMPLATES lists
```

References under a skill's `references/` directory are **copied** (not symlinked) so each output directory is self-contained — a marketplace install that copies a single plugin subdir cannot follow symlinks to siblings of the plugin root.

Every rendered `SKILL.md` opens with YAML frontmatter that `make check` parses **strictly**, with PyYAML's `safe_load`, and whose `name` must be its directory. That is the parser Mistral Vibe uses, and Vibe drops a skill whose frontmatter fails it with nothing but a line in its log, while Codex repairs the same line and Claude Code tolerates it — so a `: ` inside an unquoted `description:` loses the skill on one harness only. Reword the value, or quote it.

### The Vibe plugin

The Mistral Vibe target is a native Vibe plugin: `pipelex-code-vibe/plugin.json` is an Agent Plugins 1.0 manifest at the plugin's root, identity from `targets/mistral.toml` and the rest from `.vibe-plugin/plugin-base.json`. A user links the clone's `pipelex-code-vibe/` into `$VIBE_HOME/plugins/pipelex-code` and adds one entry the plugin cannot carry to their Vibe configuration, which the install page has `vibe mcp add` write and which ships as `mcp/vibe-mcp.toml` for a hand edit: Vibe starts a plugin-declared server in the plugin's directory, where the workshop would refuse every file of the project, so the plugin declares none, and the entry carries no key, since the workshop reads the one its login saved. The hook ships in the plugin. `.vibe-plugin/plugin-base.json` declares the `ai.mistral.vibe` extension at `schemaVersion` 1, without which Vibe never reads a plugin's hooks file, and the template `templates/ai.mistral.vibe/hooks.toml.j2` renders `ai.mistral.vibe/hooks.toml`, which Vibe 3.0.4 and later run from the session's copy of the plugin. Its command is `bash "${PLUGIN_ROOT}"/hooks/check-mthds-vibe.sh --plugin-hook`: the shell expands the root Vibe sets, `bash` is named because that copy is rebuilt without mode bits, and the argument lets the wrapper ignore an entry an earlier release had users append to their hooks file. `make check` refuses a build that still ships that entry, `hooks/vibe-hooks.toml` ([install.md](install.md#mistral-vibe), [hooks.md](hooks.md) "The Vibe hook — loading and payload", and [decisions.md](decisions.md) "The Vibe hook ships in the plugin, and the Vibe build requires Vibe 3.0.4"). Vibe names the plugin's skills `pipelex-code:<skill>`, so the target sets `skill_prefix = "/pipelex-code:"`, the prefix a skill names another by, which `make check` holds to the manifest name.

## The Pipelex plugin

`targets/pipelex.toml` renders the **Pipelex plugin**, `pipelex`, for every agent that reaches the hosted Pipelex MCP: claude.ai, Claude Cowork and the Claude desktop app's chat, ChatGPT, and Claude Code or Mistral Vibe used the same way. Such a host runs no command and has no disk the method lives on; it reaches Pipelex through the Pipelex MCP at `https://mcp.pipelex.com/mcp`, one address with no query, whose tools hold a method's draft and which serves each signed-in user the tools of their role ([decisions.md](decisions.md), "One Pipelex MCP"). Its server key is `pipelex`, the Pipelex Code plugin's `pipelex-code`, so an agent holding both plugins tells their tools apart ("Two plugins, two server keys" there). So the target sets `platform = "hosted-mcp"`, `files = "workspace"` and `[vars.workspace] selector = "method_id"`, and maps the roles of `[vars.tools]` onto the Pipelex MCP's names: the file roles onto `pipelex_draft_list`, `pipelex_draft_read`, `pipelex_draft_search`, `pipelex_draft_write`, `pipelex_draft_edit` and `pipelex_draft_delete`, `validate` onto `pipelex_draft_validate`, `models` onto `pipelex_list_models`, and the rest onto `pipelex_*` names.

**One target, three packages.** `[plugin].source` is the Claude plugin and `[plugin].agent_source` the Agent Plugins 1.0 package, each a directory the build owns; the skills are rendered once and written into both. `[single_skill].source` is a third directory the build owns, which holds the same skills laid out as one skill ("The one-skill package" below):

- `pipelex/`: `.claude-plugin/plugin.json`, `.mcp.json` declaring the Pipelex MCP over `http`, `README.md` and `skills/`. claude.ai takes it as a zip upload, and Claude Code from the test marketplace below.
- `pipelex-agent/`: a root `plugin.json` built from `.agent-plugin/plugin-base.json`, `mcp.json` declaring the Pipelex MCP over `streamable-http` with the OAuth ChatGPT signs in through under the `com.openai` extension's `auth`, `README.md` and `skills/`. A ChatGPT workspace admin publishes it as a ZIP.
- `pipelex-vibe/`: the folder `pipelex/`, which Mistral Vibe on the web and on the desktop imports as one skill, and beside it a `README.md` saying how. It declares no server: a person adds Pipelex on Vibe's Connectors page.

The Pipelex MCP's address is `[vars.console]`: `url`, and the `authorization_server` the OAuth endpoints are read from. The committed packages name production, `https://mcp.pipelex.com/mcp`; `[variants.dev.vars.console]` names the dev Pipelex MCP, `https://mcp-dev.pipelex.com/mcp`, and a variant is rendered only in memory by `make zips VARIANT=dev`, into its zips, never committed. A variant's table holds `vars` alone, laid over the target's by the same merge, and its name, which the zips' names carry, is lower-case words joined by hyphens. A hosted-MCP target's `[plugin].source` is a directory of its own, never the repository root, which renders no manifest.

**The skills** are `[skills] include`: the entry skill `pipelex-build`, which keeps its name and opens or creates a method, creating a new one under the name the user gave it, or with no name so that it holds the Pipelex MCP's placeholder, routes to the others, tries the method in the run form and publishes on request, the workspace forms of `pipelex-design`, `pipelex-edit`, `pipelex-meaning`, `pipelex-organize`, `pipelex-explain` and `pipelex-inputs`, and the hosted form of `pipelex-run`. Skills that run a command or need a disk, `pipelex-catalog`, `pipelex-integrate`, `pipelex-scaffold`, `pipelex-lab` and `pipelex-synthetic-inputs`, are left out, and `make check` names the last four, which no hosted-MCP form could ever carry, and refuses each in the include list or in either package (`check_pipelex_plugin_skills`). `pipelex-build` is in `INCLUDE_ONLY_SKILLS`: a target with no `include` list, which renders every skill, never renders it, and neither does an outside target that does not name it. The guards that span every skill working on a draft — change part of a file with the edit tool after its first write, unless a step writes it whole on purpose, and grow a method by modest files, never mix these tools with the Pipelex Code plugin's, give the Studio link once — are not the entry skill's alone: `mcp-requirements.md.j2` states them in every skill's requirements on the `hosted-mcp` platform, with, beside the write guard, the reading of a bare `403 Forbidden` page answering a write as the host refusing styled HTML, whose markup is never stripped from content the method or the user already held (below), so a skill invoked by name has them without reading `pipelex-build`, and `pipelex-explain` and `pipelex-run`, which write nothing, take the last two. A specialist that meets a method with no id links `pipelex-build` by its relative path, `../pipelex-build/SKILL.md`, which the link check holds. A method a conversation created is named once, by `pipelex_propose_method_name`, as soon as what it does is settled: `shared/propose-name.md.j2` says so in `pipelex-build`'s opening step, for a request that already says what the method does, and in `pipelex-design`'s contract, for one that takes a question first, on the `hosted-mcp` platform alone, and the tool applies the name only while the placeholder stands.

**The run.** `pipelex-run` takes a second form under the same name where `files = "workspace"` and the selector is `method_id`, the template's `chat_form` branch, while every other target renders its disk form byte for byte as before. The hosted form runs through the Pipelex MCP alone: it chooses a draft (`mt_…@draft`), a published version (`mt_…` or `mt_…@<n>`), a published address (`method_ref`) or a ready-made method from `pipelex_list_templates`, finding one named without its id through `pipelex_list_methods`; it shows the method with `pipelex_show_method` and, where the run form is drawn, hands the run to the user's click on Run with the same sentences a finished build says (`run-form-handoff.md.j2`), never calling `pipelex_run` beside it. Where no form is drawn, as in Claude Code's terminal, which the Pipelex MCP reads as a host that draws views and which therefore passes `inputs_in_chat: true` to the show, or another terminal such as Vibe Code's, it takes the inputs in chat, a file coming as a team file, a link, the upload page of `pipelex_upload_link` or, on ChatGPT, an attachment through `pipelex_upload_attachments` (its reference `files-in-chat.md`, rendered for this form alone); it asks for the go-ahead before the paid run, follows the run with `pipelex_run_results` and `wait_seconds`, never a status call first, and hands over pictures through `pipelex_show_images` only when asked and offers generated files as `pipelex_file_links` download links, minted when the user asks. A template, another organization's public method, takes a member's role, the platform refusing it to a runner. `pipelex-build`'s try step, the hand-off where a build ends (`show-draft.md.j2`) and `pipelex-inputs` offer a run where no form is drawn, never starting one unasked, and send it on a yes to `pipelex-run` by its path, `../pipelex-run/SKILL.md`, rather than restating the run.

**Plain document templates, for now.** The edge in front of the Pipelex MCP, Alpic's, refuses a tool call whose first 8 KB carries styling markup, escaped or not, with a bare `403 Forbidden` page, so on the `hosted-mcp` platform alone the skills teach a `PipeDocGen` template free of it: `branded-documents.md.j2` replaces its sections on the brand's colours with "Plain HTML only, for now", which lists the refused markup, shows a plain fragment and explains the 403, removing the markup only from a template the skill writes or a plain version the user agreed to and stopping on content the method or the user already held, and "A styled or branded look", which sends a styled or branded request to the Pipelex Studio; the kit, logos and scope partials drop the kit's colours; `branding-pointer.md.j2` states the plain template as the guard, the branding tool's call moving into the reference; the PipeDocGen section of `writing-mthds.md.j2` points there; `pipelex-build`'s stop table answers a styled request; and `pipelex-organize`'s swap keeps a refused file's markup and reports where each file stands. Every other platform, the outside target's included, renders those templates as before. The parking is undone by deleting the `hosted-mcp` branches once the host lets styling through ([decisions.md](decisions.md), "The Pipelex plugin teaches plain document templates while its host refuses styled HTML").

**The skills name the server the Pipelex MCP**, as everything the plugin tells a user or a model does. They never call the plugin or its server after a host: a missing tool sends the user to the plugin's page in their host's settings, and `harness_name` is `this host`. The entry skill's model recommendation still names Claude and ChatGPT, whose models it recommends. What a package says otherwise is `[vars.hosted]` in `targets/defaults.toml`, read only in the Pipelex plugin's forms, each key defaulting to what the Claude and Agent Plugins packages say: `models`, the model recommendation the entry skill opens with and the README's "Models" section states, each entry a model with the host it is recommended on, if it names one; `connect_where`, where the requirements' absent-tool stop sends a person to connect Pipelex; `entry_skill`, the name the other skills give the entry skill, in the catalog-id pointer, the hand-off that shows the draft and `pipelex-run`; and `single_skill`, which has the entry skill speak of the others as its sub-skills and say that it is a folder of several files. It is a closed table: the renderer refuses a key it lacks. "Connector" is left to the host's own button, as in the README's Claude install step. Inside the repository, `[vars.console]` and the templates' comments keep the code's `console` vocabulary.

**Only linked files ship.** The platform's `ships_linked_only` reads each skill's static Markdown references into the render instead of copying them, then keeps every `SKILL.md`, every file outside `skills/`, and the files their links reach, transitively. A reference no shipped skill links, such as `credentials.md` or `pipelex-inputs`' static references, which name the workshop's tools, is not shipped. A static asset that is not Markdown, such as a script, stops the build: drop its skill from the include list.

**The language reference is split** (`[split]`). `reference` names the rendered file, `skills/shared/writing-mthds.md`, and each `[[split.parts]]` gives a part's `file`, its `topic` and the heading line it `starts` at, in the reference's order. The reference's name keeps an index, its introduction followed by one line per part linking each of its sections, and each part opens with the reference's title, its topic and a link back to the index. Every link of a shipped file into one of the reference's headings is rewritten to the part holding it, with the anchor that heading has there. The split refuses a `starts` that is not exactly one heading line of the rendered reference, parts out of order, and a part over `SPLIT_PART_MAX_CHARS` in `scripts/reference_split.py`, well under the hosts' limits on a file. Other targets keep one file.

**Packaging.** `make zips` writes `dist/pipelex-<version>-claude.zip`, the claude.ai upload with `.claude-plugin/plugin.json` at its root, `dist/pipelex-<version>-chatgpt.zip`, the ChatGPT ZIP with `plugin.json` at its root, and `dist/pipelex-<version>-vibe.zip`, whose one top folder is the skill's folder, `pipelex/`, with the package's README beside it: Vibe takes no zip, so a person unzips it and imports the folder. It writes them from the committed packages, and refuses packages the build would change. A zip holds exactly the files the build renders for its package, read from the rendering rather than from the directory, so a stray file such as a `.DS_Store` never ships. `make zips VARIANT=dev` zips the dev variant's rendering, with `-dev` in the names, and writes nothing else; in the Vibe zip only the README differs, since no skill names the server's address. The zips are deterministic: entries sorted, one timestamp, one mode. `dist/` is ignored.

**The test marketplace.** `packaging/claude-test-marketplace.json`, the marketplace `pipelex-test`, lists `pipelex` by a `git-subdir` source naming `pipelex/` on `dev`, for Claude Code to add by the file's raw URL. The public `.claude-plugin/marketplace.json` takes the Pipelex plugin only once production serves the build tools, and until then `make check` refuses it there ([decisions.md](decisions.md), "The Pipelex plugin enters the public marketplace with the production promotion"). claude.ai adds a marketplace only by repository, so a test account there takes the zip.

### The one-skill package

Mistral Vibe on the web and on the desktop take no plugin, but import a folder as one skill: `SKILL.md` must sit at the folder's root, the folder's own name is dropped, every other file is kept as an ordinary file, a nested `SKILL.md` included, up to 200 of them, text files alone and nothing in a dot-folder, and the skill editor refuses a file over 262,144 bytes. The Pipelex plugin's skills link each other and the shared files, so importing each alone would break those links and ask for one import per skill at every update. The target's `[single_skill]` table therefore renders them once more as one skill:

```toml
[single_skill]
source = "pipelex-vibe/"   # a directory of its own, which the build owns and prunes as it does the packages
name = "pipelex"           # the skill's name and its folder's, under source
entry = "pipelex-build"    # the skill that becomes the folder's root SKILL.md, one of [skills].include
description = "…"          # the root's description, at most 1,024 characters, which alone decides when a host opens the skill

[single_skill.vars.hosted]
connect_where = "on Vibe's Connectors page"
models = [{ name = "Mistral Large 4 at high effort" }]
```

`load_target_config` refuses the table on any platform but `hosted-mcp`, and refuses a key it does not have, a `source` that is not a directory of its own apart from the packages, a `name` that is not lower-case and hyphenated, an `entry` the include list does not name, and a description over 1,024 characters, holding a line break, or holding a square bracket, which Vibe's slash completion reads as markup. Any other text is safe, since the frontmatter quotes it. Its `vars` are laid over the target's by the merge the variants use, after a variant's, and may not set `hosted.entry_skill` or `hosted.single_skill`, which the package derives: the first is `name`, the second true. The build renders the skills with those variables through the same steps as the packages (static references read in, the reference split, only linked files kept), then `scripts/single_skill.py` lays them out under `<source><name>/`:

- the entry skill becomes the root `SKILL.md`, its frontmatter written from `name` and `description` as double-quoted scalars, so a value such as `yes`, one opening with a quote or `*`, or one holding `: ` reads as the string it is; a file of its own would move up beside it;
- every other skill stays a folder of its own beside it, a sub-skill, and `shared/` stays where it was, so the sub-skills remain each other's neighbours;
- every path the move changes is corrected, in a Markdown link and in inline code alike, since the entry skill's routing table names its sub-skills as code: `../pipelex-design/SKILL.md` and `../shared/…` in the root lose their `../`, and `../pipelex-build/SKILL.md` in a sub-skill becomes `../SKILL.md`. A path that resolves to no file of the rendering is left for the check to report;
- a skill of the rendering named with a slash, `/pipelex-organize`, as the static references spell it, loses the slash, since no such skill exists where the skills are one. Only the rendering's own skill names do, and only where no `/` or file extension follows, so a path such as `~/pipelex-plugins`, `/pipelex-docs` or `/pipelex-run/notes.md` keeps its slash.

The package's README, `templates/pipelex-vibe/README.md.j2`, is rendered with the same variables beside the folder and is no part of the skill: how to import the folder, connect Pipelex on Vibe's Connectors page, share the skill with a workspace, and which tools to allow, leaving the publish asking. It says the skill is tested with a copy a Pipelex contact gives, as the plugin's own README does, until production serves the build tools ([decisions.md](decisions.md), "The Pipelex plugin enters the public marketplace with the production promotion").

`check_pipelex_vibe_skill` holds the committed folder to what a host imports: `SKILL.md` at its root whose frontmatter strict YAML reads, named after the folder, with a description of at most 1,024 characters and no square bracket; beside it Markdown alone, nothing in a dot-folder, no file over 262,144 bytes and at most 200 files; every link, anchor and inline-code path to a Markdown file resolving to a file the folder ships, the root's own included, never merely to a file on disk such as one git ignores, and every file named by another; and no mention of the entry skill's own name. The link check of the other packages blanks inline code on purpose, so it would pass a broken routing table; this one reads it. The tool names, the commands and the excluded skills are held by the checks that read every package of the target, which read this one too, and the compaction ceiling holds the root and each sub-skill.

## The size of a skill

Every skill is written to one rule, the **read-before-act rule** of the size diet (box A of its design, `L-260923-a9bdfe` in the workspace ledger): of each sentence, ask what happens if the model never reads it, and what would tell it.

- A **guard** — skipping it loses something that cannot be recovered, sends something off the machine, spends credit, or leaves a result silently wrong — stays in `SKILL.md`, once, in one sentence, at the step it governs.
- A **branch** — the wrong thing done on a path the model could have recognised before taking it — goes to a reference under `skills/<skill>/references/`, and `SKILL.md` keeps the condition and a pointer to follow **before acting**, at the decision point and never only in a closing list. References are one level deep: a reference never sends the model to another.
- A **stop** — a verdict, an exit code or a refusal says so — is one row of the stop table; a recovery longer than a line goes to the branch's reference.
- **Rationale** goes to `docs/decisions.md` and ships nowhere.

A `SKILL.md` takes one shape, in this order: the frontmatter; what the skill does and what it is not, in a few lines; the requirements; the guards that span several steps; the main path as numbered steps in the imperative, each with its own guards and pointers; the stop table; and an index of references, each with the condition that sends the model there. A procedure whose text is its correctness — a shell chain, a hash, a comparison of resolved paths — ships as a script under `skills/<skill>/scripts/`, takes its values as arguments, prints one line opening with a stable verdict word, never prints a secret, and is executed by the unit suite.

These checks hold the shape:

- **The ceiling.** `make check` measures every rendered `SKILL.md` against `SKILL_CEILING_CHARS` in `scripts/check.py`, **13,000 characters**: Claude Code re-attaches an invoked skill after a compaction within 5,000 tokens, and 13,000 is that at the lowest characters-per-token ratio measured under the Claude 5 tokenizer, 2.77, less a margin (the size diet's facts, `L-260923-a9bdfe` in the workspace ledger). It fails on any skill over the ceiling on any target: it reported without failing while the size diet brought each skill under, and has failed since the diet's last phase.
- **Links, both ways.** Every relative link in a skill, a reference or a shared file must name a file in the same target — a link that climbs out of it names a file the installed plugin does not carry — and every anchor a heading of the file it points into, slugged as GitHub does, inline code keeping its text; code, fenced or inline, is an example and never a link; every shipped reference must be linked from a `SKILL.md`, every script named by its skill or one of its references (by its `/scripts/<name>` path), and every shared file by a skill or a reference.
- **The guard registry.** `tests/unit/test_skill_guards.py` lists each skill's guards by their canonical sentence and asserts, on every target, that each appears exactly once in the rendered `SKILL.md` and in no reference or shared file. A skill phase registers its guards in the change that places them.
- **Freshness.** A copied reference or script that differs from its source, bytes or executable bit, fails `--check`, and so does any file of a target that no source produces, a reference or a script among them ("Checks over the generated targets" below).
- **Commands every shell runs.** `make check` refuses a command only a POSIX shell runs, in any skill, reference or shared file a target ships ("Commands every shell runs" below).

### Commands every shell runs

A command a skill gives, to the model or through it to the user, runs in whatever shell the harness uses: bash or zsh on macOS and Linux, and on Windows PowerShell 7 or Windows PowerShell 5.1, the one Windows ships, which has neither `&&` nor `||` between commands. So each command is written once, in a form every one of those shells runs, and never as a bash line beside a PowerShell one, which would cost a skill its room under the ceiling and drift apart. Where no shared form exists, the step becomes a Node script under `skills/<skill>/scripts/`, run as `node "{{ skill_dir }}/scripts/<name>.mjs" …` (Node is already what the workshop and the hook run on), or a step the agent does with its own file and search tools: `pipelex-integrate` copies its gate with `scripts/copy-gate.mjs` instead of `mkdir -p` and `cp`, `pipelex-inputs` makes a temporary directory with `node -p "require('fs').mkdtempSync(…)"` instead of `mktemp -d`, the searches for `sources.json` and `pipelex-method.json` files are the agent's own rather than a `grep`, and a path is resolved with `node -p "fs.realpathSync(process.argv[1])" "<path>"` rather than `pwd -P` or `realpath`. A placeholder that stands for a path, such as a temporary directory `<dir>`, is quoted (`--outdir "<dir>"`), since a Windows temporary directory sits under the user's name, which may hold a space. A runtime branch on the OS inside such a script is fine; a second copy of the instructions is not.

`check_skill_posix_shell` in `scripts/check.py` holds the rule. It reads every Markdown file under each target's `skills/`, as rendered, and only its code: inline code spans, and the lines of a fence whose language is a shell's or unnamed. A fence in another language is code for another reader — an npm script's `&&`, which npm runs through cmd.exe on Windows, or TypeScript — and is left alone, as is prose. It refuses `command -v`, the POSIX escape of a quote inside single quotes, `'\''`, which PowerShell spells `''`, so that a value holding a quote reaches a script in a file it reads rather than on a command line, `mkdir -p`, `mktemp`, a `${VAR:-…}` expansion, `/tmp`, `/dev/null`, `&&`, `||`, a heredoc, `grep`, `export VAR=`, a `cp` from the skill's directory, `pwd -P`, `realpath`, `rm -r` and `rm -f`, `chmod`, and `sed`, `awk`, `which`, `touch` and `source` where they stand as a command, an environment prefix before a command (`VAR=x cmd`), and an environment variable read as `$VAR` or `${VAR}`. An environment variable is told by its upper-case name, so a method's `$variable` and a spreadsheet's `$D$4` are not one. `${CLAUDE_SKILL_DIR}`, `${CLAUDE_PLUGIN_ROOT}`, `$ARGUMENTS` and Claude Code's other substitutions are not expansions: Claude Code substitutes them before any shell runs. A construct quoted as an example rather than given as a command goes in `POSIX_SHELL_ALLOWED`, keyed on the file's path under `skills/` and the code exactly as rendered, with the reason, and an entry that no longer matches is reported. `POSIX_SHELL_PENDING_SKILLS` names the skills whose commands other items of the Windows epic are rewriting; the change that lands each item removes its skill from that table, and a pending skill that no longer gives any such command is reported, so the table cannot outlive its work. It is empty since `pipelex-scaffold`, the last skill it named, gave its method app's commands as npm scripts and its references' programs as scripts run by path, and it stays for a skill a later item has to hold back. `tests/unit/test_shell_neutral_commands.py` runs the commands themselves through every shell the machine has, PowerShell and cmd on the Windows job.

## Codex marketplace discovery

Codex resolves `codex plugin marketplace add Pipelex/pipelex-plugins` by scanning `.agents/plugins/marketplace.json` (preferred) or `.claude-plugin/marketplace.json`. The canonical Codex packaging spec is `packaging/codex-marketplace.json`; the build syncs a byte-identical copy to `.agents/plugins/marketplace.json` on every run. The freshness check fails if the copy drifts from the canonical source.

## Checks over the generated targets

`scripts/gen_skill_docs.py --target all --check`, which `make check` runs, re-renders every target without writing anything and compares each target's **whole directory** with what the build would produce. Each finding names its own cure:

- `MISSING`, `STALE`, `NOT EXECUTABLE` and, for a copied script, `MODE` are cured by `make build`.
- `ORPHAN` names a file of the target's directory that no template or source produces — under `skills/`, `hooks/`, `mcp/`, a manifest directory or anywhere else — and `make build` removes it, since the build owns the directory ("Template vs output directories" above). At the repository root, where the build prunes nothing, the finding says to delete the file instead.
- `LEAKED TEMPLATE` names a `.j2` file in a target, `mcp/` included. The build never deletes one, so the cure is to move it under `templates/`, or delete it.

A file git ignores is left out of the comparison, as it is left out of the pruning. `scripts/check.py` (`make check-shared`) adds the checks that read the generated files rather than compare them:

- **The credential wiring.** Every target must carry the wiring `[vars.mcp_server]` in `targets/defaults.toml` declares, read from the defaults and never from a target's own variables, since a target whose override lost `env_vars` or `user_config` renders files that agree with it and passes the freshness check. On Claude, the manifest's `userConfig` offers every option of `user_config`, a sensitive one still sensitive; its `pipelex-code` server spawns `node` on `launch-pipelex-code-mcp.mjs` with each option substituted into `PIPELEX_PLUGIN_<KEY>`; and both the launcher and the `check-mthds.mjs` hook wrapper promote their variable to `PIPELEX_<KEY>` only when it is non-empty. On Codex, the manifest's `pipelex-code` server forwards every `env_vars` name. On Mistral Vibe, nothing is forwarded: the `mcp/vibe-mcp.toml` entry carries no `env` table, which `make check` refuses, because the workshop reads the key its login saved.
- **The exec form on Claude.** Every command hook in the Claude target's `hooks/hooks.json`, and the manifest's `pipelex-code` server, must be started as `node` with a script under `${CLAUDE_PLUGIN_ROOT}` that the target ships as its first argument (`check_claude_exec_form`). Claude Code spawns both with no shell, and on Windows it can spawn only a real executable that way, so a shell-form hook or a script named as the command would not start there.
- **The build-error marker** (`PIPELEX_BUILD_ERROR`, see "Shared template files" below) in any text file of any target — a shared reference, a hook script, the MCP fragment and a manifest as well as a skill.
- **Leaked templates** anywhere in a target's directory, and under the root's `skills/`, `hooks/` and `mcp/`.
- **An in-repo target on an outside-only platform**, `agent-skills`, which the build refuses as well ("Outside targets" below).
- **The tool vocabulary.** No template spells a tool's name, and every role of `[vars.tools]` is read by some template (`check_tool_vocabulary`, "The tool vocabulary" below).
- **The Pipelex plugin's packages** ("The Pipelex plugin" above), in place of the credential wiring, which has no key to wire there: `check_pipelex_plugin_packages` holds each package to its host's format, the Claude manifest naming no server and `.mcp.json` declaring the Pipelex MCP's address over `http` under the server key `pipelex`, an `https` address whose path is `/mcp` and which carries no query and no fragment, the target's `[vars.console].url` included, the Agent Plugins manifest carrying the format's `$schema` and only its keys and `mcp.json` the same address over `streamable-http` with its OAuth, whose `https` endpoints, the registration endpoint included for a dynamic client, sit on the target's `[vars.console].authorization_server`, neither carrying another harness's manifest, a hook, a `bin/` or a local server, both carrying the same skills, and every `<plugin>:<skill>` name within ChatGPT's 64 characters. `check_pipelex_plugin_no_command` is stricter than the shell check: it refuses any fence in a shell's language and any code span or unnamed-fence line that invokes a shell, an interpreter or a terminal tool, in every Markdown file of both packages. `check_pipelex_plugin_tool_names` refuses any workshop tool name there and any `pipelex_*` name the Pipelex MCP does not serve, a retired one such as `pipelex_models` included; `check_pipelex_plugin_skills` refuses a skill no hosted-MCP form carries; these three read the one-skill package as well, whose own shape `check_pipelex_vibe_skill` holds ("The one-skill package" above); and `check_pipelex_plugin_test_marketplace` holds the test marketplace to the hosted-MCP targets. The rendered `SKILL.md` ceiling, the strict frontmatter and the link check apply as to every target.

One unit test reads the generated skills for a vocabulary rather than a shape: `tests/unit/test_skill_error_fields.py` fails when any file a target ships under `skills/`, a reference or a script included, names an error field nobody sends any more. Two vocabularies are retired. The first is the runtime's error report, which the MTHDS problem document replaced (`error_type`, `error_domain`, `error_category`, `user_action`, `caller_facing_message`). The second is the workshop's own error contract before it moved to the problem document: a no-verdict error's `class` (`input_domain`, `config`, `runtime`), its `retryable` flag, its `hint` and its `kind` tag (`kind: "auth"`, `kind: "role"`), a failed run's `failure_message` and `failure` report, and the platform's old codes `method_not_published` and `method_version_not_found`. The workshop now answers a call that produced no verdict with `status: "error"` and one `problem`, the caller's view of the problem document, whose `code`, `domain`, `retry`, `next_step`, `params`, structured `location`, `errors` items and `request_id` are what the skills branch on and relay; a verdict's faults ride `errors[]`, one problem item each, and its warnings are problem items too; and a failed run carries its own problem as `run_error`, or `error` on `mthds_run_status`. `validation_errors` is the one name of the old contract the workshop keeps, on `mthds_save_method` and `mthds_publish_method`, whose verdict's faults it still carries under that name as problem items, so the test lets `pipelex-catalog`, the skill that reads those two tools' verdicts, name it and refuses it everywhere else.

## Per-target skill overlays

A skill can carry **target-only content** without touching its shared `SKILL.md.j2`. Drop a `SKILL.<target>.md.j2` file next to a skill's `SKILL.md.j2` (where `<target>` is the stem of the target's `.toml`). When that target is built, the overlay is rendered with the same variables and **appended** to the skill's output; every other target stays byte-identical because the shared template is never modified.

Overlays are append-only, so they add or override behavior (a later instruction in the rendered skill wins) but cannot delete earlier content. Because overlays render in the same Jinja environment, they may use template variables and `{% include %}` shared partials.

The mechanism is implemented in `render_templates()` (`scripts/gen_skill_docs.py`, `target_name` parameter), which looks the overlay up by name through every template directory it searches, so an outside target's overlay sits in its own `templates/` rather than beside the upstream skill.

## Outside targets

Another repository can render this plugin's skills with this renderer, from a target file and templates that never enter this public repository: its own skills beside the upstream ones, overlays on upstream skills, and replacements of upstream files. [decisions.md](decisions.md), "Outside targets render this plugin's skills from private templates", records why it works this way. The renderer is `scripts/outside_render.py`, which the package installs as the `pipelex-plugins-render` console command; a consumer runs it with `uvx` at a pinned ref, as [development.md](development.md), "Rendering for an outside target", shows:

```bash
pipelex-plugins-render <target file>           # render into the target's output
pipelex-plugins-render <target file> --check   # compare the output with a fresh rendering; write nothing
```

From a checkout, `python -m scripts.outside_render` takes the same arguments.

### The upstream the render reads

The upstream is this repository's `templates/skills/`, `skills/` and `targets/`. The wheel carries the three inside its `scripts` package (`[tool.hatch.build.targets.wheel]` in `pyproject.toml`), and the render reads them there when it runs installed and beside the package when it runs from a checkout. The wheel holds what the repository's `.gitignore` did not ignore when it was built, so git is asked about the upstream only in a checkout: an installed package can sit in an environment some repository ignores, a `.venv` inside it, where git would report every upstream file ignored. What the installer adds beside the wheel's files there, the `__pycache__` it compiles for a Python file a skill ships, is left out, as git leaves it out of a checkout.

### The target file and its source root

An outside target is one TOML file. The directory holding it is the target's **source root**, laid out like this repository: its templates under `templates/skills/…` and its static assets under `skills/<skill>/references/` and `skills/<skill>/scripts/`. Its name is the file's stem, which is the `<target>` of its overlays (`SKILL.<target>.md.j2`) and the value of `plugin_name`. Paths in the file are relative to it.

```toml
[render]
output = "../skills"        # the directory the render owns, one subdirectory per skill
shared = "in-each-skill"    # or "beside", the plugin's own layout and the default

[render.replaces]           # replaced by the file of the same path under the source root
"templates/skills/shared/saved-copy-notice.md.j2" = "sha256:…"
"templates/skills/pipelex-inputs/SKILL.md.j2" = "sha256:…"

[render.drops]              # upstream static assets left out of the output
"skills/pipelex-synthetic-inputs/references/venv.md" = "sha256:…"
"skills/pipelex-synthetic-inputs/scripts/synth_venv.py" = "sha256:…"   # a fork that drops venv.md drops the script too, or names it

[render.pins]               # upstream files used as they are, whose change must still stop the render
"skills/pipelex-synthetic-inputs/references/pdf.md" = "sha256:…"

[skills]
include = ["pipelex-design", "pipelex-edit", "an-outside-skill"]   # omitted: every upstream and outside skill

[vars]
platform = "agent-skills"
harness_name = "…"
skill_dir = "<skill-dir>"
```

The target's `[vars]` are laid over `targets/defaults.toml` as an in-repo target's are, so the version floors, the workshop launcher and every other default reach the outside render, and a misspelled variable still fails it. It must set `platform = "agent-skills"`, `harness_name` and `skill_dir` itself, since the defaults are Claude Code's, and may not set `plugin_name` or `shared_dir`, which the render derives from the file's name and its layout.

The render refuses, naming the cure: a key the format does not have, such as a misspelled `[render.replace]`; a name an in-repo target already has, whose overlays it would pick up; a missing `output`, or one that holds or sits inside the source root or this repository; a `shared` value other than `beside` and `in-each-skill`; an `include` naming a skill that exists neither upstream nor under the source root, and a skill named `shared`; and a declaration that is not a path under `templates/skills/` or `skills/`, whose value is not `sha256:` and 64 hex digits, or which sits in two tables.

### What it reads and writes

One Jinja environment searches the outside `templates/` first and this repository's second, so an outside overlay or skill can `{% include %}` any upstream partial by name, and a declared replacement is found before the file it replaces. An outside skill is a `templates/skills/<name>/SKILL.md.j2` under the source root, and its static assets are copied beside it as an upstream skill's are; an outside static asset may also be added to an upstream skill, for a reference its overlay links. Files git ignores in either source are left out, the template loader's included: it reads a scratch copy of the outside templates git does not ignore, so an ignored file is never rendered, as it is never checked against the declarations.

The render writes its output directory and nothing else: `<output>/<skill>/SKILL.md` with that skill's `references/` and `scripts/`, a script keeping its executable bit, and the shared files. It writes no hooks, no manifest, no MCP fragment and no marketplace file, and never writes into this repository. It owns the output directory as the build owns an in-repo target's, so it removes what it no longer produces, never a `.j2` file, and a file git ignores only when an earlier render of the target wrote it. The marker below lists what each render wrote, so a skill the target stops rendering is removed and `--check` reports it even from an output the consumer git-ignores, in part or as a whole, while a Finder `.DS_Store` there is left alone and never reported.

Because it deletes there, it writes `.pipelex-plugins-render.toml` at the top of the output, naming the target and listing the files it wrote, and writes only into a directory that is new or empty or that carries this marker for the same target. An output holding anything else is refused with nothing written: another checkout, whose `.git/` the pruning would delete, a harness's skills directory with other skills in it, or another target's rendering. Where git ignores any of the files the render writes, an unmarked directory must hold nothing at all, an ignored file included, since there an ignored file may be somebody else's at a path the render would write. A `.git` at any depth is refused even in a marked output, since a repository made there after a render is not the render's: the pruning never enters one, and the render does not share its output with one. So is a symbolic link on the path of a file the render writes, which would carry the write to wherever it points. `--check` refuses the same directories.

### Replacing, dropping and pinning upstream files

The outside target may add anything. It may also replace any upstream template, a skill's own `SKILL.md.j2` included, and replace or drop any upstream static asset, but only what it declares, each declaration naming the file by its path in this repository and pinning it by the SHA-256 of its bytes (`shasum -a 256 <file>`). And it may pin an upstream file it uses as it is, so that a change to that file stops the render too. Before anything is rendered, the render refuses:

- an outside file at an upstream path that no table declares — the error gives the hash to declare it with, once the upstream file has been read;
- a declaration naming no upstream file, which is what an upstream rename or removal looks like from the consumer's side;
- a declaration whose hash no longer matches the upstream file, naming both hashes and the `git diff <old-ref>..<new-ref> -- <path>` that shows the upstream change;
- a declared replacement with no file under the source root, since a file left out is a drop;
- a drop of a template, which is left out by leaving its skill out or by replacing it, and a drop or a pin of a file the source root also holds, which is a replacement;
- a static file at the path of a reference upstream renders from a template ("Rendered references" below), which would ship beside the rendered one: the error names the template to replace instead, with its hash;
- an outside file the render would never read: under `templates/` but not a `.j2` under `templates/skills/`, or under `skills/` but not in a skill's `references/` or `scripts/`.

A skill whose body is mostly steps the consumer cannot take is replaced whole under its upstream name, a fork in place, so that every hand-off to it keeps working; its whole-file hash then fails the render at every upstream edit to it, which a fork wants.

### Shared files

Every link to a shared file is written `{{ shared_dir }}/<file>`. With `shared = "beside"` the render keeps `shared_dir = "../shared"`, the default, and writes the shared files once in `<output>/shared/`; with `shared = "in-each-skill"` it renders with `shared_dir = "shared"` and copies into each skill the shared files it links to. Either way only the shared files a skill or a reference links to are written, followed through the shared files' own links to each other (`writing-mthds.md` links `native-content-types.md`), so a skill uploaded alone carries everything its links name.

### The checks

Before it writes, the render runs the link check of `scripts/skill_links.py`, the one `make check` holds the in-repo targets to, over the rendering in a scratch directory: every link names a file and every anchor a heading, and every shipped reference, script and shared file is named. Its boundary is the output directory in the `beside` layout, and each skill's own directory in the `in-each-skill` layout, where a link that leaves its skill names a file the skill's uploaded copy does not carry. A broken link fails the render, which then writes nothing.

`--check` renders in memory and reports every way the output differs from it, as the in-repo freshness check does: `MISSING`, `STALE`, `MODE` for a script whose executable bit differs, `ORPHAN` for a file the render no longer produces, `LEAKED TEMPLATE` for a `.j2` file in the output, and `LINK` for a link error. It exits non-zero on any of them and never writes, which is what a consumer's CI runs.

The compaction ceiling and the strict-YAML frontmatter check are not run on an outside rendering: both are facts about Claude Code and Mistral Vibe, and the consumer's harness has its own limits. `tests/unit/test_outside_render.py` exercises every case against the fixture under `tests/data/outside-target/`, whose hashes the tests compute from the upstream files as they are. A second fixture, `tests/data/outside-target-smoke/`, declares nothing and renders one outside skill with an overlay, its rendering committed beside it: CI runs the installed command's `--check` on a copy of it, then on every upstream skill as the checkout renders it ([ci.md](ci.md)), which is how the wheel's contents are checked.

## Commands

```bash
make build                       # build all targets
make gen-skill-docs              # build default target (claude)
make gen-skill-docs TARGET=codex # build a specific target

# Validation
make check-shared            # shared repo checks + freshness + lint/type checks
make check-claude            # Claude marketplace checks
make check-codex             # Codex packaging checks
make check                   # aggregate target

# The Pipelex plugin's zips, into dist/: claude.ai, ChatGPT and Mistral Vibe
make zips               # from the committed packages, naming the production Pipelex MCP
make zips VARIANT=dev   # the dev variant, rendered in memory, naming the dev Pipelex MCP
```

The underlying script accepts:

```bash
python -m scripts.gen_skill_docs --target claude         # one target
python -m scripts.gen_skill_docs --target all         # all targets
python -m scripts.gen_skill_docs --target claude --check # freshness check
```

## Adding a new target

1. Create `targets/<name>.toml` with a `[plugin]` section (name, version, description, source). The `source` is a directory of its own inside the repository, which the build owns and prunes, so it may overlap neither the repository's own directories nor another target's output.
2. Set `[vars].platform` when the target is not Claude.
3. Add Claude targets to `.claude-plugin/marketplace.json`; add Codex targets to `packaging/codex-marketplace.json`; do not add Mistral Vibe targets to either marketplace. A hosted-MCP target goes in `packaging/claude-test-marketplace.json` alone until production serves the build tools.
4. Run `make build` — the output directory is created with rendered files and copied static assets.
5. Run `make check` — validates shared, Claude, and Codex consistency.

## Version management

All targets share the same version string in lockstep — `make check` fails on drift between `targets/*.toml`.

- **Plugin version**: `targets/claude.toml [plugin].version` is the source of truth; `pipelex-code-claude/.claude-plugin/plugin.json` is generated by the build. Codex/Vibe versions live in their own target TOMLs and must match.
- **Marketplace version**: `.claude-plugin/marketplace.json metadata.version` is bumped on any release; `make check-claude` fails if it lags behind the highest Claude target version.
- Versions start at **0.1.0**.

## Template variables

| Variable | Defined in | Used in |
|----------|-----------|---------|
| `marketplace_name` | `defaults.toml` | reserved for skills/hooks that reference the marketplace |
| `platform` | `defaults.toml` (overridden per target) | `frontmatter.md.j2` (Claude-only `allowed-tools`) |
| `harness_name` | `defaults.toml` (overridden per target) | every template that names the harness to the user or the model: skill text and shared partials, the hook wrappers, `launch-pipelex-code-mcp.mjs.j2` and `mcp/vibe-mcp.toml.j2` |
| `skill_dir` | `defaults.toml` (`${CLAUDE_SKILL_DIR}`), overridden to `<skill-dir>` in `codex.toml` and `mistral.toml` | a sentence that names one of the skill's own files by path — today `pipelex-integrate`'s `copy-gate.mjs`, which copies its gate scripts, and `pipelex-scaffold`'s Node scripts, `commit-pristine.mjs` and `write-env-file.mjs`, run with `node`. See below |
| `skill_prefix` | `defaults.toml` (`/`), overridden to `/pipelex-code:` in `mistral.toml`, which `make check` holds to the manifest's name, and to the empty string in `pipelex.toml`, whose hosts each qualify a plugin's skills their own way and whose models open a skill by its bare name | every place a skill names another as the user types it, `{{ skill_prefix }}pipelex-design`: Claude Code and Codex call a skill `/pipelex-design`, and Vibe namespaces a plugin's skills, `/pipelex-code:pipelex-design`. A literal compared or written into a user's project keeps the bare spelling, and so do the static files under `skills/`, copied verbatim; on Vibe, the skills whose references route the user carry `reference-names.md.j2`, which has the agent rewrite a bare name it hands the user, and the lines of scaffold's and integrate's references that reach the user name the skill in words instead, those two having no room for the sentence |
| `shared_dir` | `defaults.toml` (`../shared`); set to `shared` by an outside target's `in-each-skill` layout, and never by a target's own `[vars]` | every link to a shared file, `{{ shared_dir }}/<file>`, in a skill or an include-only partial. See "Outside targets" |
| `mcp_server` | `defaults.toml` (`[vars.mcp_server]` table, overridable per target, key by key) | `make_plugin_json()` — the local workshop launcher baked into the plugin-declared `pipelex-code` entry: Claude gets `type: stdio` with `command: "node"` and the `launch-pipelex-code-mcp.mjs` launcher as its argument (which promotes the `PIPELEX_PLUGIN_*` user-config values to their real `PIPELEX_*` names only when non-empty, then spawns `command`/`args`, written into the script as JSON literals by Jinja's `tojson`, so a path holding `$`, a backtick, `"` or `\` reaches the workshop as it is; on Windows it runs `npx` through npm's `npx-cli.js` beside `node.exe`, see [decisions.md](decisions.md), "The MCP launcher and the Claude Code hook run on Node"), the same launcher with no `env` block when the target declares no `user_config`, since Windows cannot spawn `npx`, a batch file, without a shell; Codex gets bare `command`/`args` plus `env_vars` (variable *names* forwarded from the user's env — Codex whitelist-filters MCP spawn env; see [decisions.md](decisions.md) "Dual-MCP flip"). Dev override: `make claude-local-mcp` renders the Claude target with `command`/`args` pointed at another workshop into a directory of that workshop's own under the ignored `.local-mcp/` (`scripts/local_mcp.py`), and `make codex-local-mcp` starts Codex with `-c` overrides of its `pipelex-code` entry, `env_vars` included, since an entry at that tier replaces the plugin's whole; neither edits a tracked file. A target's own table merges into the defaults', so `env_vars` and `user_config` stay, and `make check` fails a target that lost the credential wiring anyway. `mcp/vibe-mcp.toml.j2`, the Vibe target's one MCP template (`MCP_TEMPLATES_BY_PLATFORM`), renders the same `command`, as a one-element list, and `args` as the Vibe `[[mcp_servers]]` stdio entry the user appends, with no `env` table: Vibe forwards only a few basic shell variables, none of the `PIPELEX_` ones, and the workshop reads the key its login saved through `HOME` |
| `hosted` | `defaults.toml` (`[vars.hosted]` table, closed: `models`, `connect_where`, `entry_skill`, `single_skill`), laid over by `[single_skill.vars]` for the one-skill package, which derives the last two | the Pipelex plugin's forms alone: `pipelex-build`, `pipelex-run`, the README and the partials `mcp-requirements.md.j2`, `catalog-id-pointer.md.j2` and `show-draft.md.j2`. See "The Pipelex plugin" |
| `files` | `defaults.toml` (`disk`), set to `workspace` by a target for a host without a disk; the renderer refuses any other value | the templates that speak of where a method's files are: today `pipelex-inputs` and `pipelex-explain`'s not-on-disk reference. See "Where a method's files live" below |
| `tools` | `defaults.toml` (`[vars.tools]` table, overridable per target, key by key) | every template that names a tool, `{{ tools.<role> }}`, Claude's `allowed-tools` included. See "The tool vocabulary" below |
| `floors` | `defaults.toml` (`[vars.floors]` table) | `pipelex-integrate` and `pipelex-scaffold`, which state the minimum versions to the user. See below |
| `plugin_name` | derived from `[plugin].name`, or an outside target file's stem | available in all templates |

### The skill directory

A skill that copies one of its own files verbatim, or runs one of its scripts, names it by path, and the path of a skill's directory is known only at run time, differently on each harness (the size diet's facts, sections 2 to 5, `L-260923-a9bdfe` in the workspace ledger). Claude Code substitutes `${CLAUDE_SKILL_DIR}` in a skill body before the model reads it, so on Claude `skill_dir` is that token and the model reads a real path. Codex and Mistral Vibe substitute nothing, but each tells the model where a loaded `SKILL.md` lives — Codex in the `<skill>` message that injects the skill, Vibe as "Base directory for this skill" — so there `skill_dir` is the placeholder `<skill-dir>`, and the include-only partial `skill-dir.md.j2` defines it in one sentence, placed just before its first use. On Claude that partial renders nothing.

Two rules come with it. **A verbatim copy is made by a script of the skill, run from the user's project** (`node "{{ skill_dir }}/scripts/copy-gate.mjs" codegen-check.mjs`), never left to the model to read the file and write it back, which is how Vibe once copied `codegen-check.mjs`: identical by luck, and capped at the size its tools can carry. It was a `cp` until the skills had to run under PowerShell ("Commands every shell runs" above). **A script is run by its absolute path, from the user's project, through its interpreter** (`node "{{ skill_dir }}/scripts/x.mjs" …`), because on Codex and Vibe the model otherwise changes into the skill's directory to run it, and a script acting on a project must run where the project is.

`${CLAUDE_SKILL_DIR}` does not trip `check_skill_argument_placeholders`, which looks for the `$ARGUMENTS` and `$N` tokens Claude Code replaces with a skill's invocation arguments, and the link check finds a script named this way by its `/scripts/<name>` tail on every target. A reference named only inside a code span is not a link, so the skill's reference index links it as well.

### Version floors

`[vars.floors]` in `targets/defaults.toml` carries the minimum versions the skills state to the user: the two SDKs, the workshop, Node, the Python range `pipelex-sdk` installs into, and the `pipelex` a `python-structures` project needs. `pipelex-integrate` and `pipelex-scaffold` read them as `{{ floors.<key> }}`, so a bump is one edit instead of a hunt through prose. Each key's comment in the table says what makes it a floor — "the first release carrying X" — because a floor without that is a preference.

These are **value substitutions**, which is why they do not contradict the trimmed-variable rule this repo inherited from `mthds-plugins`: nothing branches on a floor, it is only printed. The rule that bans dead switches bans variables a skill *reads to decide what to do*.

**One floor is stated as a ceiling and is easy to misread.** `pipelex_code_mcp` is the last `@pipelex/code-mcp` that **predates** the main-pipe signature in a validate verdict, so `pipelex-integrate` says "`{{ floors.pipelex_code_mcp }}` and earlier". Bumping it therefore means the signature arrived in a *later* release than the one recorded, and the sentence naming it has to be re-read rather than renumbered.

**A misspelled key fails the build.** The renderer's Jinja environment uses `StrictUndefined`, so `{{ floors.typo }}` raises with the template and the attribute named, and `_render_or_die` turns that into a clean build failure. This reaches **every** template and every variable, not only the floors, because the hazard is the mechanism rather than one table — so a variable that may legitimately be absent must now say so, with `{% if x is defined %}` or `{{ x | default(…) }}`, instead of leaning on an undefined name being falsy. Every template rendered byte-identically when it was turned on, so nothing needed migrating; the rule is for what comes next. Under Jinja's default `Undefined` it would instead render as the empty string: a sentence shipped with a hole where the version floor belongs, looking like well-formed prose, past the build, past the freshness check, past every other test. This is the `PIPELEX_BUILD_ERROR` guard's problem in another shape — a marker cannot be used here, because the value is interpolated mid-sentence rather than selected by a branch, and strict mode is the answer that needs no marker at all.

Strict mode is also the only guard that sees **every** use site. A check over the built output asks whether a floor's value is present, which a second, correctly spelled occurrence answers yes to while the misspelled one ships empty — which any skill stating a floor in more than one sentence meets, so that is the normal case, not a corner.

**The static references keep their literals**, because `skills/*/references/` is copied verbatim into every target and never rendered. `scripts/check.py`'s `check_version_floors` is what holds them to the table, and it guards two remaining drifts:

- **A floor that reaches no generated skill at all.** Not the misspelling any more — a table entry nothing states, or a sentence reworded until the number fell out of it. Either way the table and the skills have parted, and nothing else would say so.
- **A static reference left behind by a bump.** `VERSION_FLOOR_STATIC_REFS` pins each reference sentence to a floor key with a regex capturing the number, and every occurrence is checked, not the first, since a reference may state a floor more than once.
- **A template that spells a floor instead of reading it.** No `.j2` may contain a floor's literal value: strict rendering fires on an expression that is present and misspelled, never on one somebody replaced with its own value, and the presence check above is satisfied by any other sentence that still reads the table — so a hardcoded row renders correctly today and drifts silently at the next bump. Two rows of `pipelex-integrate`'s troubleshooting table were exactly that. The check names the template and the line, and the cure is to write `{{ floors.<key> }}`.

**The anchor list is hand-kept, so the way it fails is by omission**: a floor stated in a static file that nobody adds an entry for drifts silently on the next bump, with the whole check still green. `tests/unit/test_check.py::TestVersionFloors::test_every_static_statement_of_a_floor_is_anchored` sweeps the static tree for each floor's literal and requires every occurrence to be captured by an anchor, or listed in that test as a number meaning something else — which today is `png.md`'s matplotlib `3.11`. Adding a static statement of a floor means adding its anchor in the same change.

The patterns are **anchored on the prose around the number**, never on the number alone, and that is load-bearing: a bare numeric sweep reads `png.md`'s matplotlib `3.11` as the Python floor. The cost is that rewording a pinned sentence fails the check — which is the right way round. Re-anchor the pattern in the same change that rewords the sentence; a silent pass would mean nobody is holding that sentence to anything any more.

So the bump procedure is: edit `[vars.floors]`, run `make build`, run `make check` — and the check names every static reference still saying the old number.

### The tool vocabulary

A skill names the tools it calls, and the name is the server's, not the skill's: the local workshop's tools are `mthds_validate`, `mthds_inputs_template` and the rest, while a host that reaches Pipelex through another server names them otherwise. So no template spells a tool's name. `[vars.tools]` in `targets/defaults.toml` maps each **role**, the tool's job, to the name it goes by, and a template writes `{{ tools.validate }}` where it means the workshop's `mthds_validate`, in its prose, its stop tables and Claude's `allowed-tools` (`{{ claude_tool_prefix }}{{ tools.validate }}`) alike. `claude_tool_prefix` is derived by the generator, never set by a target: Claude Code names a plugin's MCP tool `mcp__plugin_<plugin>_<server>__<tool>`, every character outside `[A-Za-z0-9_-]` turned to `_`, so the Pipelex Code plugin's tools go by `mcp__plugin_pipelex-code_pipelex-code__`, as a live Claude Code session's `/mcp` lists them, and the tests read the prefix from the generator rather than spelling it. The defaults are the workshop's names, which every in-repo target and the build assistant's outside target call, so they render exactly as they did when the names were literal. A target whose server names its tools otherwise sets its own table, which merges key by key, so it names only the roles it renames. A role the defaults do not define is refused, by both renderers, since a misspelled one would merge in unread and leave every default name in place.

`check_tool_vocabulary` in `scripts/check.py` holds the rule both ways. It refuses any identifier of the workshop's `mthds_` family spelled in a template, a name the table holds (the cure is the role it names) as well as one it does not hold yet (the cure is a new role, then the lookup), except the identifiers `TEMPLATE_TOOL_LOOKALIKES` names as something other than a tool, such as a `METHODS.toml` example's `mthds_version`. And it refuses a role no template reads, a mention inside a `{# … #}` comment not counting as a read, since a target overriding it would change nothing: a role enters the table in the change whose template first names its tool. `tests/unit/test_tool_vocabulary.py` renders every in-repo target with every tool renamed and finds no default name left in any rendered file.

The static references under `skills/` are copied rather than rendered, so the vocabulary does not reach them: they keep the workshop's names. A target that renames a tool a static reference names has that reference rendered instead ("Rendered references" below), or replaces it.

### Where a method's files live

`files` says where the method a skill works on keeps its files. `disk`, the default, is a bundle directory on the user's machine, read and written with the harness's own file tools: every in-repo target's case. `workspace` is the files of one method held by the platform and reached only through the host's tools, with no disk the method lives on: the case of the Studio's build assistant, whose method lives in its workspace, and of any host without a disk. A template branches on it with `{% if files == "workspace" %}` where the two forms differ, and the renderer refuses any other value, since a misspelled one would render the disk form with no error.

The workspace forms are the ones the build assistant kept as forks of its own until they moved here, so that it and every other host without a disk render one set:

- `pipelex-inputs` reads the template of the method open in the workspace and no other: a registered method that is not the open one is read through the `get_method` role and brought into the workspace on the user's go-ahead, a published address is said to be unreadable there, and the workspace is never templated in either's place. It makes no `Audio` input up. It has no prepare step and leaves out the disk's `inputs.prepared.json`, local paths, git ignores and the hand-offs to `pipelex-run` and `pipelex-integrate`: a file input holds the `pipelex-storage://` address the host's own upload returns, or an `http(s)` URL, and the run starts from the host's run form. It gives every file input its address at step 4 before step 5 saves `inputs.json`, the reverse of the disk form's order, and never saves a placeholder over a value an existing `inputs.json` holds: an input the run leaves without a value, a failed upload's, an `Audio` input's or any under the Template strategy, keeps its earlier value unless the user asked to replace it, and only while that value fits the input's shape in the template, since a host may keep each write of `inputs.json` as the method's example, as the Studio's build assistant does. The run is not offered on an earlier file kept because the upload of the user's new one failed, unless the user says to run on it. A registered method other than the open one is brought into the workspace only from a read that holds all of it, replacing the draft's files, as the catalog-id pointer below says. Its references `synthetic.md` and `user-data.md` are rendered from templates, whose workspace form numbers those two steps the same way, writes a file's address, a converted file's included, reads an input's formats from the method's `.mthds` files through the `file_read` role, and names no prepare, local path, workshop fallback, case's copies or spoken test recording. Its `prepare-errors.md` and `published-address.md` references are named nowhere in this form, so an outside target rendering it declares both in `[render.drops]`.
- `pipelex-explain`'s not-on-disk reference reads a bare id as the draft with no version fields in the tools' results, says a published address cannot be read, and has no fallback for a workshop without `get_method`. Its verdicts name no disk skill: an invalid stored method other than the open one is fixed in its own workspace, never sent to `pipelex-catalog`, and a positive verdict without `main_pipe` has the two causes the host's tools can give, not the workshop's three, there and in the skill's stop table. The skill's own pointer to that reference agrees with it: it names the content explained from the selector passed rather than from a `version` field. A catalog id's validation by `method_id` lists no `files_sent`, so the rule of explaining the files in `files_sent` holds for the workspace's validation alone, and for an id the files explained are those its read returned. The reference names no `truncated` field, which the host's answer does not carry: a read is partial when it names a `.mthds` file or a Python module without its content, or is cut short, and the stop table says so in the same words.
- `pipelex-synthetic-inputs`, which the build assistant renders and the Pipelex plugin does not carry, hands a file back to `pipelex-inputs` saying that the host's upload gives the address written into `inputs.json`, where the disk form names the workshop's prepare.

`pipelex-design`, `pipelex-edit`, `pipelex-meaning`, `pipelex-organize` and `pipelex-explain` have workspace forms too, written for the Pipelex plugin ("The Pipelex plugin" above) and rendered for the build assistant alike: they name the files through the file roles of `[vars.tools]` (`shared/workspace-files.md.j2`), validate the method's whole tree without a disk fallback and never ask the user to relaunch anything (`shared/validate-call.md.j2`), end with nothing to save since every write lands in the draft (`shared/saved-copy-notice.md.j2`), show no graph page or graph view, run no command, and leave out what only a disk has, such as the generated types that may be stale. A catalog id with a version suffix, `mt_…@<n>`, the open method's own included, is said to be a published version and asked about before any edit, as the disk bridge does (`shared/catalog-id-pointer.md.j2`). The language reference says a text template's write returns the verdict on the whole method, its steps included, so a template written after its step needs no second write of the `.mthds` file. `pipelex-organize` proves a new layout by its swap alone, since the workspace's validate reads only the files written: it validates no composition inline, asks the user nothing until the swap ends, and when the confirmation fails restores the `.mthds` files the swap deleted, comparing each file it wrote with what the write's own answer says the file holds, the text sent with any change the host's formatter reports, rather than with the text sent or with a later read, into which a person's edit saved meanwhile could enter: a read-back that differs from the write's answer, beyond a final line break the formatter may add or drop without reporting it, is someone else's change, which stops the swap. A version the build assistant starts from, or another method it brings into the workspace, replaces the draft's files, and the question says so. It replaces them only from a read that holds all of that method, every `.mthds` file and Python module returned whole and every other file returned or named so the host can place it, and otherwise leaves the draft untouched: a host's answer can be bounded, and a draft overwritten from a partial read could be neither kept nor rebuilt. It writes or places every file of the method before deleting the draft's `.mthds` files and modules that the method does not hold, and a write the host refuses midway, such as one past the workspace's text budget, stops it before any delete and asks the user whether to finish or to restore the draft (`shared/workspace-replace.md.j2`, which `pipelex-inputs` includes too). Before the first write it reads each draft file a write or a placement will overwrite and notes each path added; a restore rereads each path and leaves to the user one that no longer holds what its write's answer said, deletes the paths added first, so it stays within the workspace's text budget, then writes back the texts read, `inputs.json` last, since its names are checked against the method's declared inputs. A stored file that is not text cannot be read back, so the failure report names any the replacement placed over. A write or a placement counts as failed only when its answer says nothing was written or placed: with old and new files side by side a failing verdict is expected, so the replacement goes on, validates once the draft's leftovers are deleted, and settles an answer whose outcome is unknown by reading the file. The Studio's build assistant opens every landed write's answer with "Written." (or answers "Wrote inputs.json.") and every landed placement's with "Placed" or "Replaced", whatever the verdict, and ends every refusal with "Nothing was written." or "Nothing was placed.", which is what the rule reads. The `method_dir` forms' descriptions name the method open in the workspace rather than a bundle directory or a pull. When a method prints a document, design, before it chooses the `PipeDocGen` step's layout or writes its template, and edit, before it adds such a step, changes its `format` or builds or restyles its template, call the host's branding tool, the `branding` role (`get_organization_branding` by default, `pipelex_show_branding` on the Pipelex plugin), read the shared reference `branded-documents.md`, and say in the closing message when a document wears the team's brand (`shared/branding-pointer.md.j2`); the disk forms say none of it, since the workshop serves no branding tool.

`[vars.workspace]` words what differs between workspace hosts, read only where `files = "workspace"`:

- `selector`: how a tool names the method. `method_dir`, the default, passes `"."` for the workspace's whole tree, the build assistant's case; `method_id` passes the method's catalog id to every tool, the Pipelex plugin's case, where a skill also says never to publish on its own and routes a new method to `pipelex-build` by a link to its `SKILL.md`. The renderer refuses any other value.
- `run_form`: what the host calls the form a user runs the method from, "the Preview form" by default and "the run form" on the Pipelex plugin, so none of its skills names the Studio's Preview.

### Rendered references

A reference under `skills/<skill>/references/` is copied verbatim into every target, which suits a reference that says the same on every harness. One that has to differ, by its form under `files` or by the tool names of `[vars.tools]`, is a template instead: `templates/skills/<skill>/references/<name>.j2`, rendered with the target's variables to `skills/<skill>/references/<name>`, the path the copy would have had, so the skill's link to it does not change. `pipelex-explain`'s `not-on-disk.md` was the first, and `pipelex-inputs`' `synthetic.md` and `user-data.md` followed. A rendered reference whose rendering is blank is no file of the target, and neither is a shared file ("Shared template files" below): one only some forms carry wraps its whole body in their condition, such as `pipelex-run`'s `files-in-chat.md`, which its hosted form alone names, so a target outside it ships nothing its skills never link. Both renderers render one for every skill they build, the outside render included, and neither lets a file come from two sources: the build refuses a template and a static file producing the same path, and the outside render refuses an outside static file at a rendered reference's path, since the outside target replaces the template instead, declared and pinned like any replacement. The other way round, an outside template rendering a reference where a static file already lies, upstream or in the target's own `skills/`, is refused when the target renders, with the cure of dropping the upstream file or deleting its own. The build refuses before it writes or copies anything, so a refused build leaves the target's output directory as it was. A root target (`source = "./"`) has no copy step, its static files being its output, so it has no second source to refuse.

### Shared template files

`templates/skills/shared/` holds two kinds of file, told apart by the `SHARED_TEMPLATES` list in `gen_skill_docs.py`.

**Rendered standalone.** The files listed there — `writing-mthds.md`, the one MTHDS language reference, which design reads before every write and edit, explain, inputs and integrate point at for a syntax question, and `native-content-types.md` beside it; `credentials.md`, which says how to connect the workshop and where its key comes from on each harness; `catalog-id.md`, which resolves a catalog id or a published address given to a file-based skill; `fit.md`, the fit check, which says what a method can and cannot do and, through the include-only `fit-carriers.md.j2`, what carries the rest of a request; `framing.md`, which holds the questions that frame a need and what "Right means" means, in words that belong to no skill and no harness, so that any skill can link them; `team-files.md`, which finds a file the organization already holds before a skill asks for one; `file-roles.md`, which settles what a file the user gives is for, a sample input, a brief, an example output, a template or reference material, before a skill uses it; `methods-dir.md`, which grades a `methods/` directory already on disk and decides whether a new method directory goes into it; and `branded-documents.md`, which says when a document a `PipeDocGen` step prints wears the team's brand and how, linked by the workspace forms of `pipelex-design` and `pipelex-edit` and blank in the disk forms, so only a target whose host serves the branding tool ships it — are rendered per target and written to `skills/shared/`, where a skill body links to them. They are references in the size diet's sense: a skill reads one when a condition sends it there, so each is named by a pointer at that condition. A shared reference can carry an include-only partial whole — `catalog-id.md.j2` is little more than the `catalog-id-bridge.md.j2` include with a generic resume step — which is how a block needed only on a condition leaves the skills that used to carry it inline without gaining a second source. It never carries a guard alone: a skill that points at one states the guards it holds at the pointer itself. A shared reference is a template like any other, which is why the language reference lives here rather than among a skill's static references: it includes the `PipeFunc` warning partial instead of holding a copy of the sentence, and the Jinja its prose must show literally — the prompt shorthands' expansions, an `expression_template`, a `PipeDocGen` template and file name — sits inside `{% raw %}` blocks.

**Include-only partials.** Every other file there is `{% include %}`-d by the skill templates and never rendered on its own, so it ships as part of whichever skills include it and nowhere else. They exist so that a block several skills say word for word has one source: the credential sentence used to sit in five templates, and correcting it meant five edits and a test that asserted two of them were identical.

| Partial | What it carries | Parameters the including template sets |
| --- | --- | --- |
| `frontmatter.md.j2` | the YAML frontmatter fields shared by every skill (Claude's `allowed-tools`) | `skill_tools` (the harness-native tools the skill pre-approves; defaults to the writing set) |
| `mcp-requirements.md.j2` | the two stops an MCP-backed skill opens with — an absent tool, and a problem in the `account` domain or `client.unreachable`, its `next_step` relayed verbatim — each pointing at `shared/credentials.md` for what to tell the user; on the `hosted-mcp` platform, the Pipelex plugin's draft guards after them, the write guard left out where `workspace_files_read_only` is set before the include | `mcp_absent_lead` (`the tool is`, `the tools are`, `a tool is`), `mcp_absent_suffix`, `mcp_config_parenthetical`, `mcp_config_suffix`, `mcp_requirements_extra` (a bullet appended after the two stops), `mcp_absent_builds` (false where a runner's role holds the required tools too, as for `pipelex-run`: the hosted form's absent-tool stop then names no role) |
| `validate-call.md.j2` | how a local bundle is handed to the workshop, in a folder form and a listing form. The folder form, the default, passes the bundle directory as `method_dir`, which the workshop reads under its own membership rule, sending the `.mthds` files and the template files their `PipeDocGen` steps name and listing them in `files_sent`, with the workshop's refusal of a folder outside its working directory and the relaunch that cures it, the inline fallback with the files it sends, the `.mthds` files outside `runs/` with the root file first, which is one for a bundle with no template file, a templated bundle out of reach being a stop, and the pointer to the language reference's fallback for a workshop older than the folder form. The listing form is the convention the folder replaced: which files (every `.mthds` file beneath the bundle directory except `runs/`, and every template file a `PipeDocGen` step names), the path form of `files`, the root `.mthds` file first, the same refusal and inline fallback; the catalog's save uses it, and so does the language reference's fallback, which includes it whole. `pipelex-integrate` takes the folder form, since its call site sends the bundle directory as the method's tree under the same standard's lister, so `files_sent` is the set it records and its gates hash, and it replaces both fallbacks with a stop, since neither sends that tree | `validate_call_folder` (`false` for the listing form: in `pipelex-catalog`, since `mthds_save_method` takes no folder, and in `writing-mthds.md.j2`'s fallback for an older workshop); `validate_call_tree_only` (`true` in `pipelex-integrate` alone, whose folder form names no inline or older-workshop fallback and makes a bundle out of reach, or a workshop without `method_dir`, a stop); the rest apply to the listing form alone: `validate_call_templates` (`false` in `pipelex-catalog` alone, since the catalog stores no template file and the save refuses one); `validate_call_root_first` (`false` in `pipelex-catalog` alone, whose save step states the order with its own reason); `validate_call_inline` (what is said of the inline form after its shape, that it is the fallback for a bundle with no template file by default; set by `pipelex-catalog` alone, since a save sent inline is left unlinked) |
| `validate-warnings.md.j2` | that a valid verdict's `warnings` are reported, with a pointer to the language reference's "Template files" section before acting on a `pipelex.docgen.template_warning` — for design, edit, explain, meaning and run, the skills that report a verdict | none |
| `stale-types-notice.md.j2` | the notice that a bundle change may have outdated a generated tree, in one wording for every skill that changes a bundle | none |
| `saved-copy-notice.md.j2` | the closing step that saves the change as the linked method's draft, sending nothing from the link but its id and no template file, saying so through `template-not-stored.md.j2`, leaving a refusal to `/pipelex-catalog` and never publishing | none |
| `publish-guard.md.j2` | the Pipelex plugin's one guard about publishing, never on the skill's own initiative: the entry skill's guard and the workspace saved-copy notice | none |
| `template-not-stored.md.j2` | the one sentence a save says of a bundle whose steps name a template file: the catalog stores none yet, so the draft reports it missing and runs only from its directory — for the catalog's save and the saved-copy notice | none |
| `catalog-id-pointer.md.j2` | the pointer a file-based skill places where it meets a catalog id or a published address, sending the model to `shared/catalog-id.md` before any file is read, with the bridge's two guards beside it — for design, edit, meaning and organize | none |
| `workspace-replace.md.j2` | how the build assistant's (`method_dir`) form replaces the open method's draft with another method's files read through the `get_method` role: only from a read that holds all of it, the draft's files a write will overwrite read first and the paths it adds noted, each file written or placed before any of the draft's is deleted, a write or a placement counted as failed only when its answer says nothing was written or placed, and a failure stopping before any delete with the offer to restore the draft — for the catalog-id pointer and `pipelex-inputs`' step 1 | none |
| `catalog-id-bridge.md.j2` | how a file-based skill reaches a catalog id: the search over the link files, the several-hits question, the pull, and the refusal of a published address. Included by the rendered shared reference `catalog-id.md.j2` alone, which `pipelex-design`, `pipelex-edit`, `pipelex-meaning` and `pipelex-organize` point at | `catalog_id_bridge_resume` (the step the skill resumes at, interpolated mid-sentence; the shared reference sets `the skill that sent you here, just after its pointer to this file`) |
| `pipefunc-warning.md.j2` | that `PipeFunc` is experimental on the hosted plane and runs its Python in a network-blocked sandbox | none |
| `graph-page.md.j2` | the path of the method graph page `mthds_validate` writes beside a bundle validated by path, given before the text flow, with the page's first-write note and its error in one line — for explain, design's delivery and run's dry run, the three places a skill presents a method's flow | none |
| `propose-name.md.j2` | how the Pipelex plugin names a method its conversation created: once, as soon as what it does is settled and before its first file is written, with `pipelex_propose_method_name` and a short name a person would title it by, never on a method that already holds a bundle or was created under the user's own name and never twice on one method, carrying on whatever the tool answers — for `pipelex-build`'s opening step and `pipelex-design`'s contract, on the `hosted-mcp` platform alone | none |
| `branding-pointer.md.j2` | the workspace forms' branding guard, before a `PipeDocGen` step's layout is chosen or its template built or restyled, worded by the moment each skill meets it: call the `branding` role's tool, with the method's `method_id` in the `method_id` form, read the shared `branded-documents.md`, and say in the closing message when a document wears the team's brand — for design's contract step and edit's list of edits, in the workspace forms alone. On the `hosted-mcp` platform, parked on plain HTML, it says instead that a template is plain HTML and a styled look is the Pipelex Studio's, and leaves the tool's call to the reference | `branding_when` (the moment, in bold, that opens the sentence); no default |
| `branded-documents-scope.md.j2`, `branded-documents-kit.md.j2`, `branded-documents-logos.md.j2` | the host-specific sections of the shared `branded-documents.md`, its opening, the templates the team keeps in its branding kit and the kit's logos, worded upstream for the Pipelex plugin, which copies no file of the kit into the method, and which, parked on plain HTML on the `hosted-mcp` platform, uses none of the kit's colours either; files of their own so that an outside target whose host can copy one, such as the Studio's build assistant, replaces them, declared and pinned, and keeps the rest | none |
| `show-draft.md.j2` | the Pipelex plugin's last gesture after a finished build or change: once the verdict is runnable, show `mt_…@draft`, which draws the graph and the run form, whether or not the user asked to try it, point the user to the form and stop, never starting a run or asking for the inputs, and where no form is drawn, offer the run, which `pipelex-run`, linked by its path, makes on a yes — for design's hand-off, edit's report and a meaning pass neither of them invoked, in the `method_id` form alone | none |
| `run-form-handoff.md.j2` | the Pipelex plugin's hand-off to a run form once it is drawn: send the user to it and stop, never starting a run or asking for the inputs — said word for word by `show-draft.md.j2` and by `pipelex-run`'s hosted form | none |
| `reference-names.md.j2` | on Mistral Vibe alone, the sentence that has the agent hand the user a reference's bare `/pipelex-<name>` as `/pipelex-code:pipelex-<name>`, at the head of the References section of run, design, lab and meaning, whose references route the user to another skill | none |
| `project-root.md.j2` | where a project starts — the nearest directory holding one of the project markers — for design, integrate and catalog | none |
| `methods-dir-pointer.md.j2` | the pointer to `shared/methods-dir.md`, placed where a skill chooses which `methods/<name>/` a method directory goes into: design's bundle home, the catalog's pull landing and integrate's copy of an outside bundle | none |
| `git-ignore.md.j2` | how a path that holds the user's data is kept out of version control before it is written: `git check-ignore -q`, an entry in the nearest `.gitignore` relative to that file's directory, the check again, and the guard that a path git still does not ignore, which a tracked one never is, waits for the user. Included after each skill's own bold subject, by `pipelex-inputs` for the copies of the user's files, `pipelex-lab` for a case of them and `pipelex-run` for the `runs/` folder a save writes into | `git_ignore_paths` (what is checked and when, following `git check-ignore -q`), `git_ignore_entry` (the entry written); neither has a default |
| `skill-dir.md.j2` | on Codex and Vibe, the sentence defining the `<skill-dir>` placeholder as the directory of the `SKILL.md` the harness loaded; nothing on Claude, where `${CLAUDE_SKILL_DIR}` is substituted. Included just before the first sentence that uses `{{ skill_dir }}` | none |
| `fit-carriers.md.j2` | `fit.md` from "The carriers" to its end: the carriers and the usual answers, the code an agent may write around a method, and the answer with its worked example, for `fit.md.j2` alone, which also imports the macros `also_read_when` and `agent_work` from it, for its opening and its table. It is a file of its own so that an outside target can replace it ("The fit reference's carriers" below) | none |

Two mechanics matter when writing one. A partial that may be included **mid-sentence** strips its own trailing newline, with a `{#- -#}` comment on its last line; the including template supplies the line break. And a parameter is passed by setting it in the including template before the include — block form reads best for a sentence of Markdown, and the closing tag swallows its own newline so the assignment leaves no blank line in the output:

```jinja
{% set mcp_config_suffix %} Never silently skip validation.{% endset -%}
{% include "skills/shared/mcp-requirements.md.j2" %}
```

**The frontmatter partial is the one exception to the line-break rule.** Its fields open with their own line break and end without one, and every skill includes it with `{%- include %}` (and sets `skill_tools`, when it does, with `{%- set %}`), which strips the break before it. So a target with no fields to add renders the `description:` line straight into the closing `---`, and Claude's tool list runs straight into the MCP tools a skill appends; a blank line inside the block fails `TestRenderedFrontmatterShape`.

A parameter left unset falls back to the partial's own default, so a skill sets only what it says differently. `tests/unit/test_gen_skill_docs.py::TestSharedSkillIncludes` fails when a skill pastes one of these blocks instead of including it.

**A parameter with no default is left bare, because strict mode is the guard.** Under `StrictUndefined` an unset or misspelled name raises at render time and `_render_or_die` names the template and the variable, so a parameter with no default needs no marker for the absent case — and an `{% if x is defined %}` guard around one would suppress that failure rather than add to it, trading a precise build error for a marker caught later. What strict mode cannot see is a name that is **present and wrong**: a partial that selects one of several blocks by a parameter's value falls off the end of its chain on a misspelled value and drops the block entirely, so such a chain ends in an `{% else %}` that emits `PIPELEX_BUILD_ERROR`, which `scripts/check.py` refuses in any text file of any target, not only in a skill, since a shared reference, a hook script and the MCP fragment are rendered from templates too. No partial branches on a value today — `stale_types_variant` did until the size diet unified its three wordings — and the check stays for the next one. `catalog_id_bridge_resume` is interpolated rather than branched on, so it has no wrong-value case to catch.

Hook templates (`templates/hooks/`, and `templates/ai.mistral.vibe/` for Vibe's plugin hooks file, listed per platform in `HOOK_TEMPLATES_BY_PLATFORM`) are rendered per target, and so is the MCP template (`templates/mcp/`, in `MCP_TEMPLATES_BY_PLATFORM`), which only the Vibe target has, since the Claude and Codex manifests declare the workshop themselves. Claude maps `.mthds` validation to `PostToolUse` over `Write|Edit`; Codex maps it to `PostToolUse` over `apply_patch` and `Bash`, a patch run through the shell being reported as `Bash`; Mistral Vibe maps the same behavior to `post_tool` over `edit|write_file`, declared in the plugin's own `ai.mistral.vibe/hooks.toml`, which Vibe 3.0.4 and later run. See [hooks.md](hooks.md) for the validation pipeline, the CLI-free silent-pass posture, and the Codex enablement note.

### Per-skill partials

A sentence an outside target has to replace, because it names a step or a skill the consumer does not have, gets a partial of its own beside its skill's template, `templates/skills/<skill>/parts/<name>.md.j2`, included where the sentence was. The consumer then replaces that one file, declared and pinned like any replacement (see "Replacing, dropping and pinning upstream files" above), rather than forking a skill whose other steps it keeps, and an upstream edit to the rest of the skill still reaches it. A per-skill partial follows the shared partials' mechanics: it strips its own trailing newline, so the including template supplies the line break, and it receives whatever the including template has set, so a replacement can keep the parameters it needs. It is never rendered on its own, since only a skill's `SKILL.md.j2` is, and the rendering is byte-identical to the sentence it holds.

| Partial | What it carries |
| --- | --- |
| `pipelex-design/parts/bundle-home.md.j2` | step 2, where a new bundle lives |
| `pipelex-design/parts/hand-off.md.j2` | the delivery's hand-off to the skills that follow a design |
| `pipelex-edit/parts/closing-suggestions.md.j2` | the skills the report suggests next |
| `pipelex-explain/parts/not-on-disk-pointer.md.j2` | the pointer for a catalog id or a published address, with the inline read's guard |
| `pipelex-explain/parts/change-route.md.j2` | the stop-table row routing a change to the method or its files on disk |

A new one is added when a consumer's item asks for it, one sentence at a time: a partial nobody replaces is an indirection with no reader.

### The fit reference's carriers

`fit.md` holds two things a consumer treats differently: what a method can and cannot do, which is true on every harness, and what carries the rest of a request, which names the host's connectors, the skills that make an app or a typed call, and the agent in its session. So the second is an include-only shared partial, `templates/skills/shared/fit-carriers.md.j2`, which an outside target replaces while it keeps the first, the only list of a method's gaps, as upstream wrote it:

```toml
[render.replaces]
"templates/skills/shared/fit-carriers.md.j2" = "sha256:…"   # the target's carriers, usual answers, code and answer

[render.pins]
"templates/skills/shared/fit.md.j2" = "sha256:…"            # the capability map and the kinds of request, as upstream wrote them
```

The target's file sits at the same path under its source root, and the hashes are taken as "Replacing, dropping and pinning upstream files" above says. A move of the pin past a change to either file stops the render until someone has read the change.

A replacement provides three parts. `fit.md.j2` brings the two macros in with `{% from "skills/shared/fit-carriers.md.j2" import also_read_when, agent_work with context %}`, since a phrase inside a sentence or a table cell cannot include the partial's body, and each sees the target's variables as the body does. The render fails by name, `does not export the requested name 'also_read_when'` or `'agent_work'`, on a replacement without one of them:

- **The macro `also_read_when`**, with no parameters, whose text closes the opening's read condition, straight after its list of examples and before its full stop: `, and at the lab's first move` upstream, comma included. A target with no lab defines it empty, `{%- macro also_read_when() -%}{%- endmacro -%}`, and the condition ends at the list.
- **The macro `agent_work`**, with no parameters, whose text is the last cell of the kinds of request's Agent work row: what to say of work that takes initiative, conversation or memory. The row stays in `fit.md.j2` with the rest of the table, and the sentence names the assistant the user is talking to, which a target's assistant may not be, so it travels with the carriers.
- **The body**, which follows the kinds of request in the rendered file and starts at its own `## The carriers`. It strips its own trailing newline, as a shared partial does, since `fit.md.j2` supplies the file's last line break.

Framing has no such split: `framing.md` is a rendered shared file that names no harness and takes no variable, so a target's skill links it as `{{ shared_dir }}/framing.md` and uses it as it is.
