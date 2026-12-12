# Pipelex

Build AI methods with Pipelex from your agent. This plugin gives the agent's own model the skills to design, write, check and explain a method, and connects it to the Pipelex MCP at `https://mcp.pipelex.com/mcp`, where the method's draft lives in your Pipelex organization. You run a method in its run form, or in the conversation where your host draws none, and open it in the Pipelex Studio.

It is not the Pipelex Code plugin, `pipelex-code`, which works on methods in a project on your disk through a local workshop.

## Install it

- **claude.ai**: under Customize, then Plugins, add the marketplace `Pipelex/pipelex-plugins` and install `pipelex` from it. **Code execution must be on** (Settings, Capabilities, "Code execution and file creation"; on Team and Enterprise an Owner enables it first), since the model reads the plugin's skills in its own environment. Then open the plugin's Connectors, connect Pipelex and sign in, choosing your organization.
- **ChatGPT**: a workspace admin publishes the plugin's ZIP to the workspace. Each person then connects Pipelex from the plugin and signs in.
- **Claude Code**: in a session, run `/plugin marketplace add Pipelex/pipelex-plugins`, then `/plugin install pipelex@pipelex-plugins`, then sign in to the Pipelex MCP from `/mcp`, choosing your organization. Install this plugin or the Pipelex Code plugin, `pipelex-code`, **never both**. The two carry skills of the same names that drive different Pipelex servers, which may be signed in to different organizations.
- **Mistral Vibe Code**: install the Agent Plugins package, then sign in with `/mcp login`.

## Skills

- `pipelex-build` opens or creates a method, sends the work to the skills below, tries the method and publishes it when you ask.
- `pipelex-design` designs a method and writes its files; `pipelex-edit` changes a prompt, a model or a name; `pipelex-meaning` writes what the method tells people; `pipelex-organize` regroups its files.
- `pipelex-explain` says what a method does; `pipelex-inputs` writes its test inputs.
- `pipelex-run` runs a draft, a published method or a ready-made one, in its run form or in the conversation where no form is drawn, asks before the paid run, and hands over the result, its pictures and its files.

## Allow the draft tools

Writing a method calls the Pipelex MCP's draft tools many times, so allow them always, or have your admin do it: `pipelex_create_method`, `pipelex_propose_method_name`, `pipelex_draft_list`, `pipelex_draft_read`, `pipelex_draft_search`, `pipelex_draft_write`, `pipelex_draft_edit`, `pipelex_draft_delete`, `pipelex_draft_validate`, `pipelex_draft_inputs_template` and `pipelex_list_models`. **Leave `pipelex_publish_method` asking**: publishing makes the draft the version every caller of the method runs, and the plugin's skills publish only when you ask.

Nothing is spent by writing or checking a method. A run spends inference credit when you click Run in the run form, or when you ask the agent to start one where no form is shown.

## Models

The plugin works best with **Sonnet 5.5 or Opus 5.5 with extended thinking** on Claude, and **GPT-6.2 Sol at medium or high reasoning** on ChatGPT.
