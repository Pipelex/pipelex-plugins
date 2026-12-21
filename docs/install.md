# Install the Pipelex Code plugin

The Pipelex Code plugin gives your coding agent the skills to build AI methods, run them and put them in your code, a hook that checks every method file your agent edits, and the Pipelex tools the skills call. This page installs it in **Claude Code**, **Codex** and **Mistral Vibe**, from the terminal or from the agent's desktop app, and says how to keep it up to date.

## Before you start

- **A Pipelex account.** Sign up at [app.pipelex.com](https://app.pipelex.com).
- **Node.js 24.14.1 or later**, on your `PATH`. The hook and the Pipelex tools run on it, and your agent starts the tools with `npx`; the tools' package, `@pipelex/code-mcp`, declares that minimum. Run `node --version` to check. On Windows, [Claude Code on Windows](#claude-code-on-windows) says where to get it.
- **Your Pipelex key**, saved once for every agent. Run this in a terminal:

  ```bash
  npx -y @pipelex/code-mcp@latest login
  ```

  It opens [app.pipelex.com](https://app.pipelex.com) in your browser, creates a key for your organization and saves it in `~/.pipelex/.env`, or in the `.env` of the folder `PIPELEX_HOME` names when you set it, where the Pipelex tools find it in every agent. On a machine with no browser, `npx -y @pipelex/code-mcp@latest login --paste` asks for a key you created in your console instead. If you already ran `pipelex login` with the Pipelex CLI, that key works too. In Windows PowerShell, type `npx.cmd` where these lines say `npx`, [for the reason given below](#claude-code-on-windows).

  The same key serves a method app you create and run on your machine: its initializer, `npm create @pipelex/method-app`, and its local server, `npm run dev` or `npm run serve`, read it from that file too, and never write it into the project. A production build and a deployment never read it, so give production a `PIPELEX_API_KEY` of its own.

Each agent's section below adds one optional step: handing the key to the agent itself, so that the hook also validates each method against Pipelex instead of only linting and formatting it. You can skip it and come back to it later.

## Which app takes what

The Pipelex Code plugin is for coding agents working on your disk: its tools and skills read and write the files of your project, the methods and the code that calls them. The Pipelex plugin, `pipelex`, is for every agent, chat apps included: it builds and runs a method through the Pipelex MCP, as [its section below](#the-pipelex-plugin-building-a-method-through-the-pipelex-mcp) says. What separates the two plugins is your filesystem, not whether you write code: the Pipelex plugin works through the Pipelex MCP's tools, which run in the cloud and never read or write the files on your disk. A chat app can also take the Pipelex MCP alone, which runs the methods saved in your Pipelex account. Install one of the two plugins in a given agent, never both: they carry skills of the same names, each driving its own server.

| App | Takes | Where |
|---|---|---|
| Claude Code, in the terminal, the Claude desktop app's **Code** tab, VS Code or JetBrains | The Pipelex Code plugin | [Claude Code](#claude-code) |
| Codex, in the terminal or in the ChatGPT desktop app | The Pipelex Code plugin | [Codex](#codex) |
| Mistral Vibe, in the terminal | The Pipelex Code plugin | [Mistral Vibe](#mistral-vibe) |
| Claude chat (web, desktop, mobile) and ChatGPT | The Pipelex plugin, or the Pipelex MCP alone | [The Pipelex plugin](#the-pipelex-plugin-building-a-method-through-the-pipelex-mcp), [for chat apps](#the-pipelex-mcp-for-chatbots) |
| Mistral Vibe on the web and on the desktop | The Pipelex plugin, as one skill | [Mistral Vibe on the web and on the desktop](#mistral-vibe-on-the-web-and-on-the-desktop) |

On Windows, the plugin works in Claude Code only for now, [with a few steps of its own](#claude-code-on-windows); Codex and Mistral Vibe on Windows are not covered yet.

**Claude Cowork** takes the Pipelex MCP but not the plugin yet, since the plugin's Pipelex tools do not start there: run your saved methods there through the Pipelex MCP, and build them in Claude Code. Two places take neither yet: **the Codex IDE extension**, which has no plugin support, and **Cursor**, which takes no plugin, though you can [register the Pipelex tools by hand](https://github.com/Pipelex/pipelex-code-mcp/blob/main/docs/hosts.md#cursor).

## Claude Code

Claude Code installs plugins from marketplaces, and the Pipelex Code plugin comes from the `Pipelex/pipelex-plugins` marketplace on GitHub. The terminal, the Claude desktop app's Code tab and the editor extensions share one configuration, so a plugin you install in one of them is there in the others too. You need Claude Code 2.1.139 or later; run `claude --version` to check, and `claude update` to upgrade. On Windows, read [Claude Code on Windows](#claude-code-on-windows) first.

### From the terminal

```bash
claude plugin marketplace add Pipelex/pipelex-plugins
claude plugin install pipelex-code@pipelex-plugins
```

The plugin loads in your next Claude Code session; in a session already open, run `/reload-plugins`. Type `/pipelex` to see its skills.

### From inside a Claude Code session

```
/plugin marketplace add Pipelex/pipelex-plugins
/plugin install pipelex-code@pipelex-plugins
```

Claude Code asks where to install it: choose **Install for you** to have it in every project. You can also browse instead of typing: `/plugin` opens the plugin manager, whose **Discover** tab lists the plugins of every marketplace you added. When the install finishes, Claude Code asks for a **Pipelex API key**: leave the field empty to use the key the login saved, or paste one, as described in [the key, in Claude Code](#the-key-in-claude-code).

### In the Claude desktop app

The **Code** tab of the Claude desktop app runs Claude Code, so it takes the plugin too. The easiest route is to run the terminal commands above once: the desktop app reads the same configuration, and the plugin is there in your next Code session. To install or manage it from the app, start a Code session, click **+** next to the prompt box, then **Plugins**: **Browse plugins** lists the plugins of the marketplaces you added, and **Manage plugins** turns them on and off.

The desktop app has no button for adding a marketplace to Claude Code yet, so add `Pipelex/pipelex-plugins` from the terminal first. The **Customize › Plugins** page of the Claude app is a different thing: it installs plugins for Cowork and for your claude.ai account, and the Pipelex Code plugin does not work in Cowork yet.

The desktop app finds Node.js on the `PATH` it started with. If you install Node.js while the app is open, quit it fully and open it again. It does not read your shell profile, so a key you `export` there never reaches it; give the plugin's settings the key instead, as below.

### The key, in Claude Code

The login's key, saved in [Before you start](#before-you-start), is all the Pipelex tools need. To have the hook validate your methods too, give the key to Claude Code in one of these ways:

- **The plugin's settings**, which store the key in your system keychain: run `/plugin configure pipelex-code@pipelex-plugins` in a session, or open `/plugin`, the **Installed** tab, the plugin, then **Configure options**. This is the way that works in the desktop app.
- **Your shell**: `export PIPELEX_API_KEY=plx_sk_...` in your shell profile, which reaches a Claude Code you start from a terminal. A key in the plugin's settings wins over this one.

Create a key in your console at [app.pipelex.com](https://app.pipelex.com).

### Updating, in Claude Code

Claude Code does not update plugins from other publishers' marketplaces unless you ask it to. To have the Pipelex Code plugin update on its own, open `/plugin`, go to the **Marketplaces** tab, select **pipelex-plugins** and turn on auto-update. Claude Code then checks for new versions in the background and tells you when one is ready; run `/reload-plugins` to use it at once, or it loads in your next session.

To update by hand:

```bash
claude plugin marketplace update pipelex-plugins
claude plugin update pipelex-code@pipelex-plugins
```

The new version loads in your next session, or after `/reload-plugins`. In the plugin manager, the **Marketplaces** tab's **Update marketplace** does both steps at once.

**Coming from the plugin named `pipelex`.** Versions before 0.29.0 installed this plugin as `pipelex@pipelex-plugins`. That name now belongs to the Pipelex plugin, which works through the Pipelex MCP and not on your disk, so an update would swap your coding plugin for it. Replace it once:

```bash
claude plugin marketplace update pipelex-plugins
claude plugin uninstall pipelex@pipelex-plugins
claude plugin install pipelex-code@pipelex-plugins
```

If you set the key in the old plugin's settings, set it again with `/plugin configure pipelex-code@pipelex-plugins`, since the keychain holds it under the plugin's name. In a repository that shared the plugin at project scope, run the uninstall and the install with `--scope project` and commit the `.claude/settings.json` they rewrite, where `pipelex-code@pipelex-plugins` takes the old entry's place.

### Sharing the plugin with your team

To have the plugin on in a repository for everyone who works in it, install it at project scope and commit the settings file it writes, `.claude/settings.json`:

```bash
claude plugin marketplace add Pipelex/pipelex-plugins --scope project
claude plugin install pipelex-code@pipelex-plugins --scope project
```

Each teammate still installs it once on their own machine, with the same `claude plugin install pipelex-code@pipelex-plugins --scope project`. Until they do, the **Errors** tab of `/plugin` lists the plugin as expected by the project but not installed, with that command.

### Removing it, in Claude Code

```bash
claude plugin uninstall pipelex-code@pipelex-plugins
```

To turn it off without removing it, run `claude plugin disable pipelex-code@pipelex-plugins`, or press **Space** on it in the **Installed** tab of `/plugin`. Removing the marketplace, `claude plugin marketplace remove pipelex-plugins`, also uninstalls the plugin.

### Claude Code on Windows

The plugin runs in Claude Code on Windows, in the terminal and in the Claude desktop app, with PowerShell alone. Claude Code starts the hook and the Pipelex tools with Node.js directly, with no shell, so you need neither Git Bash nor WSL.

**What you need.**

- **Node.js 24.14.1 or later**, from the installer at [nodejs.org](https://nodejs.org/). Open a new PowerShell window afterwards and run `node --version`: a window or an app already open keeps the `PATH` it started with. A Node.js installed with winget, Chocolatey, nvm-windows, Volta or Scoop works too. fnm puts `node` on the `PATH` only in a terminal whose profile runs `fnm env`, so it serves Claude Code in that terminal but not in the desktop app.
- **Claude Code 2.1.139 or later.** Its PowerShell installer, `irm https://claude.ai/install.ps1 | iex`, puts `claude.exe` in `%USERPROFILE%\.local\bin` but leaves that folder off your `Path`, so PowerShell then answers that `claude` is not recognized. These lines add the folder to your user `Path`, with no administrator rights, keep the entries already there and change nothing if it is already listed; then open a new PowerShell window and run `claude --version`:

    ```powershell
    $key = [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey('Environment'); $bin = '%USERPROFILE%\.local\bin'
    $parts = @($key.GetValue('Path', '', 'DoNotExpandEnvironmentNames') -split ';' | Where-Object { $_ })
    if ($parts -notcontains $bin -and $parts -notcontains [Environment]::ExpandEnvironmentVariables($bin)) { $key.SetValue('Path', (($parts + $bin) -join ';'), 'ExpandString') }
    [Environment]::SetEnvironmentVariable('PIPELEX_PATH_REFRESH', '1', 'User'); [Environment]::SetEnvironmentVariable('PIPELEX_PATH_REFRESH', '', 'User')
    ```
- **git**, which [Git for Windows](https://git-scm.com/download/win) provides, because Claude Code installs a plugin by cloning its marketplace.

**Install.** In PowerShell:

```powershell
claude plugin marketplace add Pipelex/pipelex-plugins
claude plugin install pipelex-code@pipelex-plugins
npx.cmd -y @pipelex/code-mcp@latest login
```

The last line is the login from [Before you start](#before-you-start), which saves your key in `%USERPROFILE%\.pipelex\.env`.

**Type `npm.cmd` and `npx.cmd` in PowerShell.** Windows PowerShell 5.1, the one Windows ships, refuses a bare `npm` or `npx` under Windows' default execution policy, answering that running scripts is disabled on this system. `npm.cmd` and `npx.cmd` run in every Windows shell, so type them for every `npm` or `npx` command, whether this page, a method app or the agent gives it, such as `npm.cmd run serve`. The bare names work in PowerShell 7, and in Windows PowerShell 5.1 after `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` where your IT department allows it. The plugin itself never needs this: it starts the tools through Node.js.

**The key.** As on macOS and Linux, a key in [the plugin's settings](#the-key-in-claude-code) lets the hook validate. In PowerShell, `$env:PIPELEX_API_KEY = "plx_sk_..."` does what `export` does in bash, for the Claude Code you start from that window.

**Check that it works.**

1. In your project, `claude mcp list` shows the plugin's server, `plugin:pipelex-code:pipelex-code`, as connected. The first start takes longer, while `npx` fetches the tools.
2. In a session, ask the agent to write this method as `hello.mthds`. Its last line is a field no pipe takes:

    ```toml
    domain = "demo"
    description = "Demo"
    main_pipe = "say_hello"

    [pipe.say_hello]
    type = "PipeLLM"
    description = "Say hello"
    output = "Text"
    prompt = "Say hello."
    not_a_field = 3
    ```

    The hook refuses the write with `MTHDS lint errors in` the file's path, naming `not_a_field`, and the agent fixes the file.
3. Ask the agent to validate `hello.mthds`. It calls the Pipelex tools and reports the verdict.

**In the Claude desktop app.** The plugin works the same way there. After installing Node.js, quit the desktop app fully and start it again, since it finds `node` on the `PATH` it started with. A `$env:` variable set in PowerShell never reaches the desktop app, so the tools use the login's key, and the hook validates only with a key in the plugin's settings.

**Git Bash is optional.** Claude Code runs the agent's own commands in Git Bash when it finds it, and in PowerShell otherwise, and every command the skills give runs as written in both. The one exception is a project made from `pipelex-starter-python`, where `pipelex-integrate` names the project's `make` targets, or from `pipelex-starter-js`, where it runs `make check`: a Windows machine without `make` cannot run those.

**Installed it on Windows before it supported Windows?** An earlier copy can keep scripts with Windows line endings, which an update does not rewrite. Remove the marketplace, which also removes the plugin, then run the install lines above again:

```powershell
claude plugin marketplace remove pipelex-plugins
```

**From a clone, for development.** The repository holds the built plugin, so a clone runs as it is, with no build step, which matters on Windows, where there is no `make`. In a session, run `/plugin marketplace add C:\path\to\pipelex-plugins`, then `/plugin install pipelex-code@pipelex-plugins` and `/reload-plugins`, after removing the published marketplace if you added it. For one session only, start `claude --plugin-dir "C:\path\to\pipelex-plugins\pipelex-code-claude"`, with the quotes, so a path holding a space stays whole. [The development page](development.md#claude-code) has the rest.

**WSL.** Inside WSL the plugin behaves as on Linux, provided Claude Code and Node.js 24.14.1 or later are both installed inside WSL: a Node.js installed on Windows does not serve it. Run the login inside WSL as well, since WSL has a home folder of its own.

## Codex

Codex installs plugins from marketplaces, and the Pipelex Code plugin comes from the `Pipelex/pipelex-plugins` marketplace on GitHub. The Codex CLI and Codex in the ChatGPT desktop app share one configuration, in `~/.codex`. You need Codex 0.141 or later; run `codex --version` to check. Codex on Windows is not covered yet: the plugin's hook is a bash script, and Codex starts the Pipelex tools as `npx`, which Windows cannot start without a shell. Use it on macOS or Linux, or inside WSL.

### From the terminal

```bash
codex plugin marketplace add Pipelex/pipelex-plugins
codex plugin add pipelex-code@pipelex-plugins
```

Then start Codex. Its first session with the plugin opens a **Hooks need review** screen, because Codex runs no hook until you trust it: choose **Review hooks** to read the Pipelex hook and trust it, or **Trust all and continue**. You can review hooks at any time with `/hooks`. Codex asks again after an update that changes the hook.

You can also install from inside a session: `/plugins` opens the plugin browser, with a tab for each marketplace. Open the **Pipelex Plugins** tab, select **pipelex-code** and install it, then start a new session, where Codex asks you to trust the hook.

### In the ChatGPT desktop app

Codex runs inside the ChatGPT desktop app, and on macOS it takes the plugin there too. The app also runs on Windows, where the plugin is not covered yet.

1. **Add the marketplace from the terminal**, since the app has no button for it: `codex plugin marketplace add Pipelex/pipelex-plugins`. This needs the [Codex CLI](https://learn.chatgpt.com/docs/cli). If you already installed the plugin from the terminal, skip to step 4: it is there in the app.
2. **Quit the ChatGPT app and open it again**, so it sees the new marketplace.
3. **Install the plugin**: open **Plugins**, choose the **Pipelex Plugins** source, open **pipelex-code** and click the plus button.
4. **Trust the hook**: start a new chat, then select **Review hooks** in the composer, or open **Settings › Hooks**, and trust the Pipelex hook.

The Codex extension for VS Code and other editors does not support plugins; use the CLI or the desktop app.

### The key, in Codex

The login's key, saved in [Before you start](#before-you-start), is all the Pipelex tools need. To have the hook validate your methods too, export the key in your shell profile:

```bash
export PIPELEX_API_KEY=plx_sk_...
```

Codex hands it to the hook and to the Pipelex tools, and it wins over the login's key. Create a key in your console at [app.pipelex.com](https://app.pipelex.com). On macOS, the desktop app reads your shell profile when it starts, so restart it after changing the key.

### Updating, in Codex

Codex runs the plugin from its own copy, taken when you install it. To update, refresh the marketplace, then install the plugin again, which replaces that copy with the new version; it is safe to run when nothing changed. Then start a new session:

```bash
codex plugin marketplace upgrade pipelex-plugins
codex plugin add pipelex-code@pipelex-plugins
```

In the `/plugins` browser, **Ctrl+U** on the **Pipelex Plugins** tab refreshes the marketplace, the first of those two lines. When a new version changes the hook, Codex asks you to trust it again.

**Coming from the plugin named `pipelex`.** Earlier versions installed the plugin as `pipelex@pipelex-plugins`, which the marketplace no longer lists. Replace it once, then start a new session, where Codex asks you to trust the hook of `pipelex-code`:

```bash
codex plugin marketplace upgrade pipelex-plugins
codex plugin remove pipelex@pipelex-plugins
codex plugin add pipelex-code@pipelex-plugins
```

### Removing it, in Codex

```bash
codex plugin remove pipelex-code@pipelex-plugins
codex plugin marketplace remove pipelex-plugins
```

In the `/plugins` browser, **Space** on the installed plugin turns it off without removing it. In the desktop app, open the plugin and select **Uninstall plugin**.

## Mistral Vibe

Mistral Vibe has no plugin marketplace, so you install the plugin from a copy of this repository: Vibe loads every plugin in its plugins folder. You need Mistral Vibe 3.0.4 or later; run `vibe --version` to check, and `vibe update` to upgrade. Vibe calls its plugin support experimental, so a Vibe update can change how plugins load.

### From the terminal

```bash
# Get the plugin and link it into Vibe's plugins folder
git clone https://github.com/Pipelex/pipelex-plugins.git ~/.local/share/pipelex-plugins
mkdir -p "${VIBE_HOME:-$HOME/.vibe}/plugins"
ln -s ~/.local/share/pipelex-plugins/pipelex-code-vibe "${VIBE_HOME:-$HOME/.vibe}/plugins/pipelex-code"

# Add the Pipelex tools to Vibe
vibe mcp add pipelex-code --transport stdio --command npx --arg=-y --arg @pipelex/code-mcp@latest --startup-timeout-sec 60
```

Then start a new Vibe session. `/plugins` lists the plugin, and its skills are named after it: `/pipelex-code:pipelex-design`, `/pipelex-code:pipelex-run` and so on. The commands on this page use Vibe's folder, `~/.vibe`, or the one `VIBE_HOME` names when you set it; read `~/.vibe` below as that folder.

Why two steps: in Vibe, the tools a plugin declares start in the plugin's own folder, where they could not reach your project's files, so the Pipelex tools go in your Vibe configuration instead, which starts them in your project. `vibe mcp add` writes that entry for you. Keep both names `pipelex-code`. The plugin's hook needs `bash`, which macOS and Linux provide; Vibe on Windows is not covered yet.

### The key, in Vibe

Vibe hands the Pipelex tools none of your shell's variables, so they use the key the login saved, in [Before you start](#before-you-start). For the same reason, a `PIPELEX_HOME` you set, or the `HTTPS_PROXY` you need behind a proxy, goes on the `vibe mcp add` command as `--env PIPELEX_HOME=<folder>` or `--env HTTPS_PROXY=<proxy>`. To have the hook validate your methods too, export the key in the shell you start Vibe from:

```bash
export PIPELEX_API_KEY=plx_sk_...
```

Create a key in your console at [app.pipelex.com](https://app.pipelex.com).

### Updating, in Vibe

Update your copy of the plugin, then start a new session:

```bash
git -C ~/.local/share/pipelex-plugins pull
```

Each Vibe session runs from its own copy of the plugin, taken when the session starts, so an update never changes a session already open. `/reload-plugins` brings the new skills into an open session, and a change to the hook takes effect in the next session.

### Vibe's desktop app and VS Code extension

Mistral Vibe also comes as a desktop app and a VS Code extension, which share the CLI's configuration. Mistral does not yet document whether they load plugins, and we have tested the Pipelex Code plugin in the Vibe CLI only. The desktop app imports skills as Vibe on the web does, which is how it takes the Pipelex plugin: see [Mistral Vibe on the web and on the desktop](#mistral-vibe-on-the-web-and-on-the-desktop).

### Removing it, in Vibe

```bash
rm "${VIBE_HOME:-$HOME/.vibe}/plugins/pipelex-code"
vibe mcp remove pipelex-code
```

You can then delete the copy in `~/.local/share/pipelex-plugins`. To turn the plugin off without removing it, add `disabled_plugins = ["pipelex-code"]` to `~/.vibe/config.toml`.

### Coming from an earlier setup

If an earlier version of this page had you set Vibe up by hand, or under the names `pipelex` and `pipelex-vibe`, clean up as follows:

- **The plugin's old names.** Up to version 0.28.5 this plugin was called `pipelex` and linked from `pipelex-vibe` as `~/.vibe/plugins/pipelex`. The folder `pipelex-vibe/` now holds another package, the Pipelex plugin as one skill for Vibe on the web, which has no plugin manifest, so after an update Vibe reports "No supported plugin manifest was found" for that old link. Replace it with the new install rather than leave it: remove the old link and the old entry, `rm "${VIBE_HOME:-$HOME/.vibe}/plugins/pipelex"` and `vibe mcp remove pipelex`. If you already have the clone in `~/.local/share/pipelex-plugins`, update it with `git -C ~/.local/share/pipelex-plugins pull` instead of cloning again, then run the `ln -s` and `vibe mcp add` commands above; otherwise run them all. The name `pipelex` now belongs to the Pipelex plugin and its server, the Pipelex MCP: to use that plugin in Vibe Code instead, follow [Mistral Vibe Code](#mistral-vibe-code) in place of those commands, whose first step replaces the old link itself, and install one plugin or the other, never both.
- **A key in the entry.** An entry holding your key in an `env` table works, but Vibe copies its configuration into its session logs, and the login keeps the key out of them; to switch, run `vibe mcp remove pipelex-code`, then the `vibe mcp add` command above.
- **An old hook entry.** Delete any `check-mthds` hook from `~/.vibe/hooks.toml` and from a project's `.vibe/hooks.toml`. The plugin ships its own hook now, and the old entry checks nothing any more, so it is only clutter.
- **An old skills path.** Remove any `skill_paths` entry naming `pipelex-vibe/skills` or `pipelex-code-vibe/skills` from your Vibe configuration: the plugin brings the skills, and that entry loads them a second time.

The plugin also ships the tools' entry as a file, `pipelex-code-vibe/mcp/vibe-mcp.toml`, for anyone who prefers to edit `~/.vibe/config.toml` by hand. Append it to the end of that file, after deleting the `mcp_servers = []` line a new configuration holds, or rewriting a list of servers written on one `mcp_servers = [...]` line as `[[mcp_servers]]` tables, because TOML cannot add the entry to a list already written on one line; delete any `pipelex-code` server already there too.

## The Pipelex MCP, for chatbots

A chat app takes the Pipelex MCP rather than the plugin. It lists the methods saved in your Pipelex account and runs them in the conversation. Add it in the app's settings by its address, which in Claude is **Add custom connector**, and sign in with your Pipelex account when asked. There is nothing to install and no key to paste.

```
https://mcp.pipelex.com/mcp
```

The sign-in is OAuth, and the app drives it, including the choice of the organization you work in. Every call runs on your signed-in session, so the methods you see and the runs you spend are your own. When a session expires, calls come back with an error telling you to reconnect and sign in again.

> **Upgrading from an `?api_key=` address.** The Pipelex MCP no longer takes an API key in its address. An entry registered with `?api_key=plx_sk_...` or an `Authorization: Bearer plx_sk_...` header no longer connects: remove it, add it again by the plain address above, and revoke the old key in your console at [app.pipelex.com](https://app.pipelex.com), since a key that sat in an address may have reached browser history and logs. ChatGPT keeps the configuration it read when the entry was added, so adding it again is the only way through there.

## The Pipelex plugin: building a method through the Pipelex MCP

The Pipelex plugin, `pipelex`, lets any agent build a method, not just run one: its skills design, write, check and explain a method's draft through the Pipelex MCP at `https://mcp.pipelex.com/mcp`, and you run the method in its run form, or in the conversation where your host draws none, such as Claude Code's terminal, and open it in the Pipelex Studio. When your agent has a shell of its own that can install npm packages, as a coding agent's cloud environment does, and the Pipelex MCP offers `pipelex_prepare_code`, you can also ask for a web app around a method: the agent runs one command that makes a TypeScript web project, which needs no Pipelex key to make and one of its own to run the method. [From Vibe Code on the web to a method app on Mistral](#from-vibe-code-on-the-web-to-a-method-app-on-mistral) follows that path to a hosted method app, step by step. Nothing is installed on your machine and there is no key to paste: you sign in to the Pipelex MCP with your Pipelex account. In a given agent, install it or the Pipelex Code plugin, never both: their skills carry the same names, and each drives its own server.

In Claude Code, from a session:

```
/plugin marketplace add Pipelex/pipelex-plugins
/plugin install pipelex@pipelex-plugins
```

Then sign in to the Pipelex MCP from `/mcp`, choosing your organization. From the terminal, the same install is `claude plugin marketplace add Pipelex/pipelex-plugins` then `claude plugin install pipelex@pipelex-plugins`. The plugin's README, [`pipelex/README.md`](../pipelex/README.md), says how to install it in claude.ai and ChatGPT, which permissions to give and which models work best; Mistral Vibe on the web and on the desktop, and Vibe Code in the terminal, have their own sections below.

### The Pipelex plugin in ChatGPT

ChatGPT takes no marketplace: a workspace admin publishes the plugin's ZIP to the workspace. Download it from [`pipelex-chatgpt-plugin.zip`](https://github.com/Pipelex/pipelex-plugins/releases/latest/download/pipelex-chatgpt-plugin.zip), a link that always gives the latest release, and publish it as it is, without unzipping it. Each person in the workspace then connects Pipelex from the plugin and signs in, choosing their organization. To update, download the ZIP again and publish the new one.

### Mistral Vibe on the web and on the desktop

Mistral Vibe on the web and its desktop app take Skills, not plugins, so the Pipelex plugin reaches them as one skill: the folder `pipelex/` inside [`pipelex-vibe/`](../pipelex-vibe/), which you download as a zip. A test account imports the copy its Pipelex contact gave it instead, which names the Pipelex MCP it was given.

1. **Download the skill and unzip it.** [`pipelex-vibe-skill.zip`](https://github.com/Pipelex/pipelex-plugins/releases/latest/download/pipelex-vibe-skill.zip) always gives the latest release. Unzip it, since Vibe takes no zip: it holds the folder `pipelex/`, which is the skill, and a README.
2. **Import the folder.** In Vibe, open **Contexte**, then **Skills**, then **Importer**, choose **Importer un dossier de skill**, and choose the folder `pipelex/` itself, not the folder it was unzipped into. Save the skill.
3. **Add the Pipelex MCP as a connector.** On Vibe's Connectors page, add Pipelex with the address the package's README names, `https://mcp.pipelex.com/mcp` for the released package, then sign in, choosing your organization. Building a method takes a member's or an admin's role there; a runner's role runs methods and builds none.
4. **Share it with your team**, if they should have it: share the skill with your Vibe workspace, and a workspace admin can turn it on for everyone. Each person still adds the connector and signs in.

**Updating.** Vibe offers no update and refuses a second import of a skill with the same name, so delete the skill first, from its page's **Gérer** menu, **Supprimer**, then download the zip again and import its folder, or, with a test account, the new copy from your Pipelex contact. What changed in each release is on the [releases page](https://github.com/Pipelex/pipelex-plugins/releases).

Which tools to allow, what a run spends and which model works best are in [`pipelex-vibe/README.md`](../pipelex-vibe/README.md).

### From Vibe Code on the web to a method app on Mistral

Vibe Code on the web can take a method all the way to a method app, the web app that runs it, hosted on Mistral, without you leaving the browser. Its agent makes the project and deploys it in its own cloud environment, where the Mistral CLI is already signed in. You enter the method app's Pipelex key yourself, in Mistral Studio.

1. **Set Vibe up and open Vibe Code.** Import the skill and add the Pipelex connector, as [the section above](#mistral-vibe-on-the-web-and-on-the-desktop) says. Then start a session in Vibe Code on the web, which is a separate place from Vibe's Work chat. The Work chat's shell refuses to install packages, so the project cannot be made there. To deploy, your Mistral organization needs [a plan that includes Apps](https://docs.mistral.ai/studio/apps): the Free plan does not, nor do Pro and Team without pay-as-you-go.
2. **Ask for the method, then for its web app.** Describe the method you want, or name one you already have. Try it in its run form, ask the agent to publish it, then ask for a web app around it. The agent runs one command, which makes the project and needs no Pipelex key. The project calls the version you published and stays on it when you publish a later one.
3. **Ask the agent to deploy the project with the Mistral CLI.** In a session with no GitHub repository, the command is `mistral deploy --from-disk`, which Mistral marks experimental: it uploads the project's folder, leaving out its `.env` files.
4. **Give the method app its Pipelex key.** In the Pipelex Studio, create an API key in the organization that holds the method. In Mistral Studio, open the deployed method app's **Secrets** tab and add the key as `PIPELEX_API_KEY`, with the type **Secret**: the form's default type, "Config", leaves the value readable afterwards. Never paste the key in the chat. When the method is not on Pipelex's production API, as can happen with a test account, also add `PIPELEX_BASE_URL` with the address of the API that holds it, which is not a secret and which the agent can give you. Without it, the method app calls the production API, where the method does not exist.
5. **Ask the agent to deploy again, then open the method app and run it.** A variable takes effect at the next deployment. Deploy from the same project, and keep the `deployment` block that the first deployment wrote in its `mistral.json`: through it, the next deployment updates the same method app instead of making a new one.

Mistral puts its own sign-in in front of the method app and opens it to the members of your Mistral workspace. Every run they start is billed to the key you gave it.

The project's template documents the deployment in full, from a GitHub repository too, in [Deploy it](https://github.com/Pipelex/pipelex-sdk/blob/main/method-apps/webapp-js/README.md#deploy-it).

### Mistral Vibe Code

This section is for Vibe Code in the terminal; on the web, Vibe Code uses [the imported skill](#mistral-vibe-on-the-web-and-on-the-desktop). Vibe Code in the terminal reads plugins in Claude's format, so it takes the Pipelex plugin's Claude package, the folder `pipelex/`. The Agent Plugins package, `pipelex-agent/`, is for ChatGPT: its server entry carries the sign-in extension ChatGPT needs, which Vibe Code refuses. Install the Pipelex plugin or [the Pipelex Code plugin](#mistral-vibe) in Vibe Code, never both.

> **Not working yet.** Today the sign-in in step 3 fails with an "Authorization server metadata issuer mismatch" error, so Vibe Code cannot use the Pipelex MCP yet: it loads the plugin's skills with no Pipelex tools behind them.

1. **Put the package in Vibe's plugins folder** as `pipelex`. An earlier setup of the Pipelex Code plugin may have left a link at that path, which now points at a folder Vibe cannot load as a plugin, so the commands below remove such a link first: `rm -f` removes a link and never what it points to, and refuses a real folder. When it says the path is a directory, an unzipped copy installed earlier sits there: delete that folder first, since otherwise the link lands inside it and Vibe keeps loading the old copy. From a clone of this repository, which holds the released package:

    ```bash
    git clone https://github.com/Pipelex/pipelex-plugins.git ~/.local/share/pipelex-plugins
    mkdir -p "${VIBE_HOME:-$HOME/.vibe}/plugins"
    rm -f "${VIBE_HOME:-$HOME/.vibe}/plugins/pipelex"
    ln -s ~/.local/share/pipelex-plugins/pipelex "${VIBE_HOME:-$HOME/.vibe}/plugins/pipelex"
    ```

    With a test account, unzip instead the `-claude` zip your Pipelex contact gave you, whose files sit at its root, into a new folder of that name, after the same `rm -f` of an old link: `unzip pipelex-<version>-claude.zip -d "${VIBE_HOME:-$HOME/.vibe}/plugins/pipelex"`. If you already have the clone, update it with `git -C ~/.local/share/pipelex-plugins pull` rather than cloning again.
2. **Remove an older `pipelex` server.** A server named `pipelex` in `~/.vibe/config.toml`, such as one an earlier setup of the Pipelex Code plugin or a Pipelex MCP added by hand left there, takes the place of the plugin's server. Remove it with `vibe mcp remove pipelex`.
3. **Sign in.** Start a Vibe Code session and type `/mcp login pipelex` there. This slash command is the only way to sign in: the `vibe mcp` command adds and removes servers only.

`/plugins` then lists the plugin, whose skills are named after it: `pipelex:pipelex-build`, `pipelex:pipelex-design` and so on. To update a clone, run `git -C ~/.local/share/pipelex-plugins pull` and start a new session; to update an unzipped copy, delete its folder and unzip the new zip. To remove the plugin, delete `~/.vibe/plugins/pipelex`.

## Good to know

### An agent with both the Pipelex Code plugin and the Pipelex MCP

Claude Code loads the connectors of your Claude account, so if you added the Pipelex MCP on claude.ai, your Claude Code sessions have it beside the plugin. That is harmless: the plugin's tools start with `mthds_` and the Pipelex MCP's with `pipelex_`, and when both are there the agent uses the plugin's for all method work, because they read your files on disk and the skills call them.

The Pipelex MCP adds nothing a coding session needs, though, so you can turn it off for coding: run `/mcp` in Claude Code and turn off the Pipelex entry, or list it under `deniedMcpServers` in a project's `.claude/settings.json`. Avoid `disableClaudeAiConnectors: true`, which also removes your other connectors, such as Gmail and Google Drive, that an agent uses to fetch a method's inputs or deliver its results.

### When a key is missing

Without a key the plugin still loads: the hook lints and formats every method edit on your machine and skips only the validation, and a skill that needs the Pipelex tools stops and tells you to run the login. The hook never blocks an edit because Pipelex is unreachable. Without Node.js it cannot check anything: in Claude Code it fails to start and reports a hook error, and the edit stands; in Codex and Mistral Vibe it passes silently. The Pipelex tools read the login's file afresh on every call, so a key you save while a session runs is used from its next call.

### Another Pipelex deployment

The plugin uses the hosted Pipelex API, `https://api.pipelex.com`, and never asks for an address. To reach another deployment, export `PIPELEX_BASE_URL` in the shell you start your agent from, which the tools and the hook both read; in Mistral Vibe, add `--env PIPELEX_BASE_URL=<api origin>` to the `vibe mcp add` command as well, since Vibe hands the tools no shell variable. Where no shell environment reaches the agent, sign in to that deployment instead, which saves its address beside the key:

```bash
PIPELEX_BASE_URL=<api origin> PIPELEX_APP_URL=<app origin> npx -y @pipelex/code-mcp@latest login
```

The saved address is used only with the saved key, so leave the plugin's key setting empty and `PIPELEX_API_KEY` unset. The hook reads neither the saved key nor the saved address, so it lints and formats there without validating.

### Running the tools from a local build

Developers working on the Pipelex tools themselves can point Claude Code or Codex at a local build of [`pipelex-code-mcp`](https://github.com/Pipelex/pipelex-code-mcp) without changing their installed plugin: see [the development page](development.md#a-local-build-of-pipelex-code-mcp).
