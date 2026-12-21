# pipelex-plugins

The Pipelex Code plugin for Claude Code, Codex and Mistral Vibe: your agent builds AI methods, runs them, and puts them in your TypeScript or Python code or in a new webapp, with skills for each step, a hook that checks every edit, and the Pipelex tools. The repository also holds the source of the Pipelex plugin, for agents that reach the hosted Pipelex MCP.

[![License: Elastic 2.0](https://img.shields.io/badge/License-Elastic--2.0-blue.svg)](https://github.com/Pipelex/pipelex-plugins/blob/main/LICENSE)

<!-- onboarding: front-door -->
<!-- Generated from the Pipelex onboarding source; this region is replaced from https://raw.githubusercontent.com/Pipelex/.github/main/onboarding/rendered/front-door--open_source-plugin.md — do not edit it here. -->
## Quick start

Pipelex lets you build AI methods with your coding agent and run them anywhere: as an MCP for chatbots, as a webapp for people, or via API for your software.

**1. Sign up at [app.pipelex.com](https://app.pipelex.com).**

**2. Save your Pipelex key.** Run this once in a terminal, for every agent:

```bash
npx -y @pipelex/code-mcp@latest login
```

It opens [app.pipelex.com](https://app.pipelex.com) in your browser, creates a key for your organization and saves it on your machine, where the Pipelex tools find it in every agent. It needs Node.js 24.14.1 or later on your `PATH`, as the plugin does, so check with `node --version` first. In Windows PowerShell, type `npx.cmd` where this line says `npx`.

**3. Install the Pipelex Code plugin in your coding agent.** The plugin gives your agent the skills that build methods, run them and put them in your software, a hook that checks every edit, and the Pipelex tools.

<details open><summary><b>Claude Code</b></summary>

```bash
claude plugin marketplace add Pipelex/pipelex-plugins
claude plugin install pipelex-code@pipelex-plugins
```

The plugin loads in your next Claude Code session; in a session already open, run `/reload-plugins`. The skills, the hook that checks every edit and the Pipelex tools load with it. The Pipelex tools use the key the login saved. To have the hook validate your methods too, run `/plugin configure pipelex-code@pipelex-plugins` in a session and paste a key (create one in your console at [app.pipelex.com](https://app.pipelex.com)): Claude Code stores it in your system keychain and hands it to the hook and to the Pipelex tools, in place of the login's key. Requires Claude Code 2.1.139 or later. The plugin's hook and the Pipelex tools run on Node.js, so you need Node.js 24.14.1 or later on your `PATH`.

Claude Code also loads what you have added to your Claude account, so if you added the Pipelex MCP to Claude, Claude Code has it too. An agent with the plugin does not need the Pipelex MCP, and there is nothing to turn off: when both are present, the Pipelex MCP defers to the plugin's tools.

</details>

<details open><summary><b>Codex</b></summary>

```bash
codex plugin marketplace add Pipelex/pipelex-plugins
codex plugin add pipelex-code@pipelex-plugins
```

Then start Codex. Its first session with the plugin opens a **Hooks need review** screen, because Codex runs no hook until you trust it: choose **Review hooks** to read the Pipelex hook and trust it, or **Trust all and continue**. The Pipelex tools use the key the login saved. To have the hook validate your methods too, export a key in your shell profile, `export PIPELEX_API_KEY=plx_sk_...` (create one in your console at [app.pipelex.com](https://app.pipelex.com)): Codex hands it to the hook and to the Pipelex tools, in place of the login's key. Requires Codex 0.141 or later, on macOS or Linux. The plugin's hook and the Pipelex tools run on Node.js, so you need Node.js 24.14.1 or later on your `PATH`.

</details>

<details open><summary><b>Mistral Vibe</b></summary>

If you set `PIPELEX_HOME`, add `--env PIPELEX_HOME=<folder>` to the `vibe mcp add` line before you run it: Vibe hands the Pipelex tools none of your shell's variables, and a second `vibe mcp add pipelex-code` is refused.

```bash
# Get the plugin and link it into Vibe's plugins folder
git clone https://github.com/Pipelex/pipelex-plugins.git ~/.local/share/pipelex-plugins
mkdir -p "${VIBE_HOME:-$HOME/.vibe}/plugins"
ln -s ~/.local/share/pipelex-plugins/pipelex-code-vibe "${VIBE_HOME:-$HOME/.vibe}/plugins/pipelex-code"

# Add the Pipelex tools to Vibe
vibe mcp add pipelex-code --transport stdio --command npx --arg=-y --arg @pipelex/code-mcp@latest --startup-timeout-sec 60
```

Then start a new Vibe session, where `/plugins` lists the plugin. Vibe has no plugin marketplace, so it loads the plugin from your copy of its repository, and the Pipelex tools go in your Vibe configuration, which starts them in your project. The tools use the key the login saved; to have the hook validate your methods too, export the key in the shell you start Vibe from, `export PIPELEX_API_KEY=plx_sk_...` (create one in your console at [app.pipelex.com](https://app.pipelex.com)). Requires Mistral Vibe 3.0.4 or later, on macOS or Linux. The plugin's hook and the Pipelex tools run on Node.js, so you need Node.js 24.14.1 or later on your `PATH`.

</details>

**4. Ask your agent for the method you want.**

> Design a method that reads an invoice PDF and returns the supplier, the total and the line items. Then run it on `~/Downloads/invoice.pdf` and save it to my Pipelex account.

`/pipelex-design` writes the method, the hook checks it on every edit, `/pipelex-run` starts it and prints a run id you can come back to, and `/pipelex-catalog` saves it to your account, where your chatbot can run it too. Mistral Vibe names the plugin's skills after it: `/pipelex-code:pipelex-design` and so on.

**Run your methods from your chatbot.** The Pipelex MCP is a connector for your chatbot (ChatGPT, Claude): it gives it access to the Pipelex service, so it can list the methods saved in your account and run them right in the conversation. Your methods become your chatbot's tools. To build a method, use the Pipelex Code plugin in a coding agent such as Claude Code, Codex or Mistral Vibe, as in steps 2 to 4 above.

Add the Pipelex MCP in your chatbot's settings by the address below — in Claude, that is **Add custom connector** — then sign in with your Pipelex account when asked. Nothing to install and no key: the Pipelex MCP runs on your signed-in session.

```
https://mcp.pipelex.com/mcp
```

Then ask your chatbot:

> What methods do I have?
>
> Run the invoice method on https://raw.githubusercontent.com/Pipelex/pipelex-cookbook/main/assets/extract_proof_of_purchase/restaurant_invoice.pdf

You get a run id straight away, and you can ask for its status, its results or the files it produced at any time.

Give the file as a URL the Pipelex MCP can reach. In ChatGPT you can attach it to the conversation instead and ask for a run on it; Claude has no way yet to hand the Pipelex MCP a file you attached.

**The other two ways, built by your agent too.** Ask it for a webapp around the method, and `/pipelex-scaffold` creates a new app from the [method-app template](https://github.com/Pipelex/pipelex-sdk/tree/main/method-apps) and leaves it running on your machine. Ask it to call the method from your TypeScript or Python code, and `/pipelex-integrate` generates the method's types and one typed call that runs it, through the TypeScript SDK [`@pipelex/sdk`](https://www.npmjs.com/package/@pipelex/sdk) or the Python SDK [`pipelex-sdk`](https://pypi.org/project/pipelex-sdk/). Any other software runs a method via API through `POST /v1/start`, with any HTTP client.

**Next:** [what Pipelex is](https://go.pipelex.com/product) · [documentation](https://go.pipelex.com/docs) · [your console](https://app.pipelex.com) · [Discord](https://go.pipelex.com/discord)

This repository holds the source of both Pipelex plugins: the Pipelex Code plugin for coding agents, and the Pipelex plugin, which builds and runs methods through the Pipelex MCP. Its marketplace lists the Pipelex Code plugin, the one installed above. What the Pipelex Code plugin holds, the other places it runs and how to work on both are below.
<!-- /onboarding -->

## What the Pipelex Code plugin holds

### Skills

Your agent picks the skill your request calls for, and you can also name one yourself. Together they take a method from its first draft into your software: building it, preparing its inputs, running it, and calling it from your code.

#### Build a method

- **`/pipelex-design`** designs a method contract-first and writes it as `.mthds` files, directly when the method is simple and step by step when it is not.
- **`/pipelex-edit`** makes an edit that keeps a method's contract, such as a prompt, a model or a rename, and proves it with a validation before and after.
- **`/pipelex-meaning`** writes a method's meaning once it validates, its input roles, its verdict, units, option labels and tones, and its run's step wording, so its form and its results read well before anyone designs a page; design and edit hand off to it.
- **`/pipelex-organize`** regroups a method's files into a layout you can browse, without changing what the method does.
- **`/pipelex-explain`** explains a method in plain language, its contract, its flow and every pipe, and writes nothing.

#### Prepare inputs

- **`/pipelex-inputs`** prepares a method's inputs from your files or your team's, from synthetic data or from a template, ready to run.
- **`/pipelex-synthetic-inputs`** makes the test files a method needs when you have none: PDFs, images, Word, Excel and PowerPoint files rendered from code, and photographs from an image model.

#### Run and save

- **`/pipelex-run`** runs a method on the hosted Pipelex API, prints its run id at once, and follows a run to its status, its results and its files.
- **`/pipelex-catalog`** saves a method to your Pipelex account as a draft, publishes the draft as the version your code and your chatbot run when you ask it to, lists what is saved there, and pulls a saved method back to disk.
- **`/pipelex-lab`** frames a use case into candidate methods, writes each test case's answer before the first run, then runs, scores, logs and fixes the method round after round within a budget you agree.

#### Put a method in your code

- **`/pipelex-integrate`** puts a method in the TypeScript or Python code you already have: it generates the method's types and writes one typed call that runs it, through the TypeScript SDK `@pipelex/sdk` or the Python SDK `pipelex-sdk`, and refreshes the types when the method changes.
- **`/pipelex-scaffold`** starts a new project around a method when you have no code yet: a webapp from the method-app template, created in one step and left running, or any other project from its language's own initializer, which it hands to `/pipelex-integrate`.

The skills share a reference for MTHDS, the language a method is written in. [Each skill in detail, and what it needs](https://github.com/Pipelex/pipelex-plugins/blob/main/docs/skills.md).

### The hook

After every edit to a `.mthds` file, the hook lints it and formats it in place on your machine, offline, then validates the whole method on the hosted Pipelex API when a key is set. A failed check returns to your agent with the line to fix. The hook runs on Node.js, which must be on your `PATH`. [How the hook works](https://github.com/Pipelex/pipelex-plugins/blob/main/docs/hooks.md).

### The Pipelex tools

The tools the skills call to validate a method, prepare its inputs, run it, generate typed code and reach your saved methods start with your agent, which runs them through `npx`, so like the hook they need nothing installed beyond Node.js on your `PATH`. [The tools, one by one](https://github.com/Pipelex/pipelex-plugins/blob/main/docs/skills.md#the-pipelex-tools).

## Other places the Pipelex Code plugin runs

**Claude Code in the Claude desktop app's Code tab** shares the terminal's plugins, so a plugin installed with the commands above is there too. The Pipelex tools find the login's key there; for the hook's validation, set the key in the plugin's settings with `/plugin configure pipelex-code@pipelex-plugins`. **Codex in the ChatGPT desktop app**, on macOS, takes the plugin from the same marketplace, added once from the terminal, and a plugin installed with the commands above is there too. **Mistral Vibe's desktop app and VS Code extension** share the Vibe CLI's configuration, but the plugin is tested in the Vibe CLI only. [The Mistral Vibe install, in detail](https://github.com/Pipelex/pipelex-plugins/blob/main/docs/install.md#mistral-vibe).

**On Windows**, the plugin runs in Claude Code, in the terminal and in the Claude desktop app, with PowerShell alone: it needs Node.js 24.14.1 or later and no Git Bash. Codex and Mistral Vibe on Windows are not covered yet. [Claude Code on Windows](https://github.com/Pipelex/pipelex-plugins/blob/main/docs/install.md#claude-code-on-windows).

Every agent's install from the terminal and from its desktop app, updates and removal, and which Pipelex product each app takes, are in [Install the Pipelex Code plugin](https://github.com/Pipelex/pipelex-plugins/blob/main/docs/install.md).

## Configure the Pipelex Code plugin

- **API key.** `npx -y @pipelex/code-mcp@latest login` creates one in your browser and saves it in `~/.pipelex/.env`, where the Pipelex tools read it in every agent. A key you give the agent wins over it, and only such a key reaches the hook, which validates with it: in Claude Code, the plugin configuration dialog, which stores the key in your system keychain, or else `PIPELEX_API_KEY` in your environment; in Codex and Mistral Vibe, `PIPELEX_API_KEY` exported in your shell. Keys are also created in your console at [app.pipelex.com](https://app.pipelex.com). [The key, in detail](https://github.com/Pipelex/pipelex-plugins/blob/main/docs/install.md#the-key-in-claude-code).
- **Base URL.** Never asked for: the plugin uses the hosted API, `https://api.pipelex.com`. To reach another deployment, export `PIPELEX_BASE_URL` in the shell you start the agent from (in Mistral Vibe, which hands its tools no `PIPELEX_` variable, add `--env PIPELEX_BASE_URL=<api origin>` to its `vibe mcp add` command as well, the export being what the hook reads), or run the login as `PIPELEX_BASE_URL=<api origin> PIPELEX_APP_URL=<app origin> npx -y @pipelex/code-mcp@latest login`, which signs in to that deployment's app and saves its API's address beside the key in `~/.pipelex/.env`; the saved address is used only with the saved key, so leave the plugin dialog's key field empty and `PIPELEX_API_KEY` unset. [The base URL, in detail](https://github.com/Pipelex/pipelex-plugins/blob/main/docs/install.md#another-pipelex-deployment).
- **Without a key**, the hook still lints and formats every edit and skips only the validation, and the skills that need the Pipelex tools stop and say how to set one: the login. The hook never blocks an edit because Node.js is missing or the API is unreachable.
- **Privacy.** With a key set, each validation sends the edited file's method to the Pipelex API, as the tree a run would send: its `.mthds` files and every other file beside them that the MTHDS membership rule keeps, leaving out names starting with a dot, such as `.env`, a run's inputs file, and what a `.gitignore` inside the method's directory (the one holding its `METHODS.toml`, else the edited file's) or `METHODS.toml`'s `exclude` keeps out. Files that look like secrets, named like a key or credentials file or holding a private key or a provider's key, stay on your machine too, and the hook names them in a note. A `.gitignore` above that directory, such as your repository's root one, keeps nothing out, and the screen only recognizes well-known shapes, so keep keys and credentials out of a method's directory, or list them in a `.gitignore` inside it. Your test documents never join the method's tree: `/pipelex-inputs` uploads each of your files from where it lies and `/pipelex-synthetic-inputs` makes its files in a temporary directory, so the method's directory receives nothing but the `inputs.json` naming them, which the rule leaves out. Leave the key unset, in the dialog and in your environment, to keep the hook's checks on your machine.

## Documentation

- [Install the Pipelex Code plugin](https://github.com/Pipelex/pipelex-plugins/blob/main/docs/install.md): Claude Code, Codex and Mistral Vibe, from the terminal or the desktop app, with updates and removal, and which Pipelex product each app takes.
- [Install the Pipelex plugin](https://github.com/Pipelex/pipelex-plugins/blob/main/docs/install-pipelex.md): building methods in Claude, ChatGPT and Mistral Vibe, in the browser, from one zip.
- [The skills and the Pipelex tools](https://github.com/Pipelex/pipelex-plugins/blob/main/docs/skills.md): what each skill does and needs, and the tools it calls.
- [The validation hook](https://github.com/Pipelex/pipelex-plugins/blob/main/docs/hooks.md): the checks it runs, on each agent, and what it does when something is missing.
- [Develop the plugin](https://github.com/Pipelex/pipelex-plugins/blob/main/docs/development.md): the build, the checks, and running your changes in your own agent.
- [The multi-target build](https://github.com/Pipelex/pipelex-plugins/blob/main/docs/build-targets.md), [continuous integration](https://github.com/Pipelex/pipelex-plugins/blob/main/docs/ci.md) and [the decisions behind the plugin](https://github.com/Pipelex/pipelex-plugins/blob/main/docs/decisions.md).
- [The Pipelex documentation](https://docs.pipelex.com/) and [the MTHDS standard](https://mthds.ai/).

## Develop

The repository holds two plugins rendered from the same Jinja2 templates in `templates/`: the Pipelex Code plugin, `pipelex-code`, for coding agents, with one output per agent, and the Pipelex plugin, `pipelex`, for agents that reach the hosted Pipelex MCP. Edit the templates, never the generated `pipelex-code-claude/`, `pipelex-code-codex/`, `pipelex-code-vibe/`, `pipelex/`, `pipelex-agent/` or `pipelex-vibe/` trees.

```bash
make build         # render every target
make agent-check   # fix imports, format, lint, then the checks CI runs
make agent-test    # the unit tests, quiet unless one fails
```

To run your changes in Claude Code or Codex before they are released, see [the dogfood loop](https://github.com/Pipelex/pipelex-plugins/blob/main/docs/development.md#run-your-changes-in-your-agent).

## License

Both plugins in this repository, the Pipelex Code plugin and the Pipelex plugin, are licensed under the Elastic License 2.0 (ELv2), a source-available license. You may install them, use them and adapt them for your own work, your team's or your company's. What the Elastic License 2.0 rules out is offering either plugin to others as a hosted or managed service that gives them its skills. See [LICENSE](https://github.com/Pipelex/pipelex-plugins/blob/main/LICENSE) for the full terms, including notices and redistribution, and the [license page](https://docs.pipelex.com/latest/license/) for how Pipelex reads them. Two things are not under the Elastic License 2.0. Code the skills copy or write into your own project, such as the codegen check scripts and the call-site modules `pipelex-integrate` writes, is yours to use, change and publish under [MIT-0](https://spdx.org/licenses/MIT-0.html), with no conditions. The Pipelex Code plugin's validation hook, `check.mjs`, is MIT code bundled from other Pipelex packages and a fork of Taplo, and its notice ships beside it as `hooks/THIRD-PARTY-NOTICES.md`.
