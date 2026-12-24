# Pipelex for Mistral Vibe

Build AI methods with Pipelex in Mistral Vibe, on the web and on the desktop, which shares the web's skills. The folder `pipelex/` beside this file is one skill: it gives Vibe's model what it needs to design, write, check, explain and run a method through the Pipelex MCP at `https://mcp.pipelex.com/mcp`, where the method's draft lives in your Pipelex organization. You run a method in its run form, and open it in the Pipelex Studio.

Vibe Code on the web uses the imported skill too. In the terminal, Vibe Code loads plugins rather than imported skills, and takes the Pipelex plugin's Claude package, `pipelex/` in the pipelex-plugins repository, instead.

A test account imports the copy of this folder its Pipelex contact gave it instead, which names the Pipelex MCP it was given.

## Import the skill

1. In Vibe, open **Context**, then **Skills**, then **Import**, and choose **Upload skill folder**.
2. Choose the folder `pipelex/` itself, not the folder holding this file. Vibe reads its `SKILL.md` and keeps every file beside it, then fills in the skill's name, description and instructions. Select **Create Skill** to save it.

Vibe opens the skill by itself whenever you ask for a Pipelex method, or for a web app around one, which takes a Vibe conversation whose shell can install npm packages and a Pipelex MCP that offers `pipelex_prepare_code`. Its other files are sub-skills and references the skill reads when a step names them. To go from Vibe Code on the web to a method app hosted on Mistral, follow [the install page's steps](https://github.com/Pipelex/pipelex-plugins/blob/main/docs/install.md#from-vibe-code-on-the-web-to-a-method-app-on-mistral).

To update the skill, delete it first: open its page and choose **Delete** in its menu. Then download [the latest release's zip](https://github.com/Pipelex/pipelex-plugins/releases/latest/download/pipelex-vibe-skill.zip), unzip it and import its folder `pipelex/` as above; with a test account, ask your Pipelex contact for the new copy instead. Vibe offers no update, and refuses a second import of a skill with the same name.

## Connect Pipelex

The skill holds no connection. On Vibe's Connectors page, select **Add Connector**, then the **Custom MCP Connector** tab, name it `Pipelex` and give the address `https://mcp.pipelex.com/mcp`. Then sign in, choosing your organization. Only an administrator adds a custom connector; on the Free and Pro plans, that is you. Building a method takes a member's or an admin's role in that organization; a runner's role runs methods and builds none.

## Host a method on Mistral

In Vibe Code on the web, whose shell holds the signed-in Mistral CLI, you can ask for a method to be hosted on Mistral, for example: "Deploy my customer review draft as a Mistral Workflow with a web page my team can use." Pipelex builds two projects from the version you choose, a worker that runs the method as a Mistral Workflow and a method app, the web page that starts it, and Vibe deploys both to your Mistral workspace. You can also ask for the worker alone, for the projects without a deployment, or later for an update.

- Mistral hosts nothing without pay-as-you-go or an Enterprise plan, and each plan limits how many Mistral Apps and workflow deployments you may have.
- The worker's first deployment ends unhealthy, which is expected: its keys can be set only once it exists. Vibe then gives you a short list of settings to enter in Mistral Studio, and deploys both again when you say they are in place.
- You enter every key yourself in Mistral Studio. **Never paste a key in the conversation**; the skill never asks for one.
- When the method takes or produces files, or writes long texts, Vibe also gives you the guide that explains where they are kept.

This takes a Pipelex MCP that offers `pipelex_prepare_mistral_project` and `pipelex_mistral_project_status`. Where they are missing, the skill says so and stops. It is another path than the web app around a method described above, which runs the method on Pipelex wherever that web app is hosted: here the method itself runs on Mistral.

## Share it with your team

To give the skill to your team, share it with your Vibe workspace; a workspace admin can turn it on for everyone. Each person still connects Pipelex and signs in.

## Allow the draft tools

Vibe asks for your approval before some of the Pipelex MCP's tools only, such as `pipelex_create_method` and `pipelex_draft_edit`. Writing a method calls the draft tools many times, so when Vibe asks before one of these, allow it for the conversation with **Always allow for**, set to **this chat**: `pipelex_create_method`, `pipelex_propose_method_name`, `pipelex_draft_list`, `pipelex_draft_read`, `pipelex_draft_search`, `pipelex_draft_write`, `pipelex_draft_edit`, `pipelex_draft_delete`, `pipelex_draft_validate`, `pipelex_show_flowchart`, `pipelex_draft_inputs_template` and `pipelex_list_models`. **Never allow `pipelex_publish_method` for the conversation**: publishing makes the draft the version every caller of the method's bare id runs, and the skill publishes only when you ask.

Nothing is spent by writing or checking a method. A run spends inference credit when you click Run in the run form, or when Vibe's model starts one. Vibe never asks before a run, so if you want no run, and no credit spent, say so in your request.

## Model

The skill works best with **Mistral Large 4 at high effort**.
