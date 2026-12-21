# Install the Pipelex plugin

The Pipelex plugin lets the AI you already chat with build AI methods and run them. You describe what you need, and it designs the method, writes it, checks it and shows it to you with a form to run it. It works in **Claude**, **ChatGPT** and **Mistral Vibe**, in the browser: you download one zip, add it to your app and sign in to Pipelex. There is nothing to install on your computer and no key to paste.

| App | Download | What you do |
|---|---|---|
| [Claude](#claude) | [`pipelex-claude-plugin.zip`](https://github.com/Pipelex/pipelex-plugins/releases/latest/download/pipelex-claude-plugin.zip) | Upload the zip, then connect Pipelex |
| [ChatGPT](#chatgpt) | [`pipelex-chatgpt-plugin.zip`](https://github.com/Pipelex/pipelex-plugins/releases/latest/download/pipelex-chatgpt-plugin.zip) | Upload the zip, then connect Pipelex |
| [Mistral Vibe](#mistral-vibe) | [`pipelex-vibe-skill.zip`](https://github.com/Pipelex/pipelex-plugins/releases/latest/download/pipelex-vibe-skill.zip) | Unzip it, import the folder as a skill, then add Pipelex as a connector |

Each link always gives the latest release.

If you write code and want your methods as files in your project, install the [Pipelex Code plugin](install.md) in your coding agent instead. In a given app, install one plugin or the other, never both: their skills carry the same names, and each drives its own Pipelex tools.

## Before you start

- **A Pipelex account.** Sign in at [app.pipelex.com](https://app.pipelex.com). Pipelex is in private beta: if you have no account yet, ask for one on [the waitlist](https://app.pipelex.com/en/waitlist).
- **The right role in your Pipelex organization.** A member or an admin builds and runs methods. A runner only runs them.
- **The zip as you downloaded it**, for Claude and ChatGPT: do not unzip it. Safari on a Mac unzips downloads by itself. To keep the zip, turn off **Open "safe" files after downloading** in Safari's settings, under **General**, or download it with another browser.

## Claude

These steps work at [claude.ai](https://claude.ai) and in the Claude desktop app. The plugin is saved to your Claude account, so it is then in the mobile app too.

1. **Turn on code execution.** Open [Settings › Capabilities](https://claude.ai/settings/capabilities) and turn on **Code execution and file creation**. Claude cannot use the plugin's skills without it. On a Team or Enterprise plan, an Owner turns it on for the organization.
2. **Download [`pipelex-claude-plugin.zip`](https://github.com/Pipelex/pipelex-plugins/releases/latest/download/pipelex-claude-plugin.zip).**
3. **Upload it.** Open [your plugins](https://claude.ai/customize/plugins/yours), which is **Plugins** in the sidebar, or **Customize › Plugins**. Select **Add**, then **Upload plugin**, choose the zip and select **Upload**.
4. **Connect Pipelex.** Open the plugin, find Pipelex under **Connectors** and connect it. Sign in with your Pipelex account and choose your organization.
5. **[Check that it works](#check-that-it-works)** in a new chat.

### Claude on a Team or Enterprise plan

An Owner adds the Pipelex connector for the organization first, in [Organization settings › Connectors](https://claude.ai/admin-settings/connectors), with the address `https://mcp.pipelex.com/mcp`. Each person then connects it with their own Pipelex account, as in step 4.

If **Upload plugin** is missing from your **Add** menu, your organization does not let members add their own plugins. An Owner can allow it, or add the plugin for everyone: in [Organization settings › Plugins & skills](https://claude.ai/admin-settings/skills?tab=inventory), select **Add**, then **Upload a plugin**, and then set who gets it with **Default access** in the plugin's menu.

### Claude Code gets the plugin too

A plugin on your Claude account also loads in Claude Code when you sign in there with the same account. If you use the Pipelex Code plugin in Claude Code, turn this one off there, so the two do not mix:

```bash
claude plugin disable pipelex@synced
```

It stays on in your Claude chats.

### Updating and removing, in Claude

To update, download the zip again and upload it the same way, then confirm that it replaces the plugin you have. To remove it, open the plugin, then its menu, and select **Remove**.

To get updates without downloading anything, install from our marketplace instead of the zip: select **Add**, then **Add marketplace**, enter `Pipelex/pipelex-plugins`, and add **pipelex** from it, not **pipelex-code**. Then turn on **Sync automatically** for the marketplace, or select **Check for updates** when you want the latest version. Then connect Pipelex as in step 4.

## ChatGPT

Use ChatGPT in the browser: that is where a plugin is uploaded.

1. **Download [`pipelex-chatgpt-plugin.zip`](https://github.com/Pipelex/pipelex-plugins/releases/latest/download/pipelex-chatgpt-plugin.zip).**
2. **Upload it**, in one of these two ways. Attaching the zip to a chat does not install it.
   - **For yourself:** open **Plugins** in the sidebar, select **Add ZIP file** and choose the zip.
   - **For your workspace, as an owner or an admin:** open the Admin console, select the workspace, then **Plugins**, **Add** and **Upload plugin**, and choose the zip. Then make the plugin available to the people who should have it.
3. **Install it and connect Pipelex.** Select **Install plugin** if ChatGPT shows it, then **Connect**. Sign in with your Pipelex account and choose your organization.
4. **[Check that it works](#check-that-it-works)** in a new chat. If ChatGPT says it has no Pipelex tools, add them as below.

If you see no way to upload, your account may not have the permission: in a managed workspace, it is **Upload plugins**, which an owner or an admin gives you.

### If ChatGPT has the plugin but no Pipelex tools

ChatGPT can install the plugin's skills without connecting its tools, or mark the plugin **Desktop only**. Keep the plugin, and add the Pipelex tools beside it:

1. Open **Plugins**, select the plus button, then **Add custom MCP server**.
2. Name it `Pipelex`. Under **Connection**, enter this address:

    ```
    https://mcp.pipelex.com/mcp
    ```

3. For the authentication, choose **OAuth**.
4. Read the warning and accept it, then select **Create as a plugin**.
5. Install the plugin this creates, sign in with your Pipelex account and choose your organization.

OpenAI documents custom MCP servers for ChatGPT Business, Enterprise and Edu. On another plan, the option may be missing.

### Updating and removing, in ChatGPT

ChatGPT does not update an uploaded plugin by itself. Download the zip again, open the plugin's page and select **Upload new version**. Where that option is missing, remove the plugin and upload the new zip.

ChatGPT also keeps the list of Pipelex tools it read when you connected. If a tool named in our release notes is missing, or your role in your Pipelex organization changed, remove Pipelex from ChatGPT and add it again.

## Mistral Vibe

Vibe takes the plugin in two parts: a skill, which teaches it to build methods, and a connector, which gives it the Pipelex tools. You need both. These steps are for Vibe on the web, and its desktop app shares the web's skills and connectors.

### 1. Import the skill

1. **Download [`pipelex-vibe-skill.zip`](https://github.com/Pipelex/pipelex-plugins/releases/latest/download/pipelex-vibe-skill.zip) and unzip it**, since Vibe takes a folder and not a zip. It holds a folder named `pipelex` and a README.
2. In Vibe, open **Context**, then **Skills**, then **Import**, and choose **Upload skill folder**.
3. Choose the folder `pipelex` itself, the one that holds `SKILL.md`, not the folder around it.
4. Vibe fills in the skill's form. Select **Create Skill** to save it.

### 2. Add the connector

1. Open **Connectors** in the sidebar, select **Add Connector**, then the **Custom MCP Connector** tab.
2. Name it `Pipelex`, and enter this address as the server's URL:

    ```
    https://mcp.pipelex.com/mcp
    ```

3. Select **Connect**, sign in with your Pipelex account and choose your organization.
4. In a new chat, check that Pipelex is on: select **+** in the message box, then **Tools**.

Only an administrator can add a custom connector. On the Free and Pro plans, that is you. In a team, an administrator adds it, and each person then signs in with their own Pipelex account.

Then **[check that it works](#check-that-it-works)**.

### Sharing it with your team, in Vibe

Open the skill's page and share it with your workspace. A workspace admin can turn it on for everyone. Each person still signs in to Pipelex themselves.

### Updating and removing, in Vibe

Vibe refuses a second skill with the same name, so to update, delete the old one first: open the skill's page and choose **Delete** in its menu. Then download the zip again and import its folder as above. The connector stays as it is. To remove Pipelex altogether, delete the skill and disconnect the connector.

## Check that it works

Start a new chat and ask:

> What Pipelex methods do I have?

Your app answers with the methods saved in your organization, or says that there are none yet. Either way, it is connected. Then ask for a first method:

> Build me a small Pipelex method that takes a customer review and returns its sentiment and a one-sentence summary.

It writes the method, checks it, and shows you its flowchart and a form. Fill in the form and select **Run** to try it. The reply also gives you the method's link in the Pipelex Studio. For a run on a document, add the file in the form.

The plugin works best with these models:

- **Claude:** Sonnet 5.5 or Opus 5.5, with extended thinking.
- **ChatGPT:** GPT-6.2 Sol, at medium or high reasoning.
- **Mistral Vibe:** Mistral Large 4, at high effort.

## Approvals and spending

**Approvals.** Your app may ask before it uses a Pipelex tool, and writing one method uses several of them many times. You can allow the tools that create, read, write and check a draft, and delete files in it: those whose names start with `pipelex_draft_`, and `pipelex_create_method`, `pipelex_propose_method_name`, `pipelex_show_flowchart` and `pipelex_list_models`.

- **Claude:** choose **Always allow** when it asks, or set each tool under **Tool permissions** on the connector's page.
- **ChatGPT:** it can remember your answer for the conversation.
- **Mistral Vibe:** choose **Always allow for**, set to **this chat**.

**Keep `pipelex_publish_method` asking.** Publishing makes the draft the version that runs wherever the method is called without a version number. A web app made around the method stays on the version it was made with. The plugin publishes only when you ask it to.

**Spending.** Building and checking a method spends no Pipelex credit. A run does. Your app normally leaves the run to you, in the form. Mistral Vibe never asks before a run its model starts, so if you want no run, say so in your request.

## If something does not work

| What you see | What to do |
|---|---|
| The upload is refused, or the plugin's manifest is not found | Upload the zip exactly as you downloaded it. If your browser unzipped it, see [Before you start](#before-you-start). |
| **Upload plugin** or **Add ZIP file** is missing | Your organization controls uploads: see the steps for [Claude](#claude-on-a-team-or-enterprise-plan) or [ChatGPT](#chatgpt). |
| Claude does not use the plugin's skills | Turn on **Code execution and file creation**, then start a new chat. |
| The app says it has no Pipelex tools | Connect Pipelex on the plugin's page in Claude, on the Connectors page in Vibe, or [this way in ChatGPT](#if-chatgpt-has-the-plugin-but-no-pipelex-tools). Then start a new chat. |
| The tools can run methods but not build them | Your role in the Pipelex organization is runner. Ask an admin of the organization to change it. In ChatGPT, then remove Pipelex and add it again. |
| The tools ask you to sign in again | Your session expired. Reconnect Pipelex in your app's settings. |
| You see another organization's methods | Disconnect Pipelex, connect it again and choose the right organization. |
| Vibe says that a skill with this name already exists | Delete the old skill first, then import the new one. |

## In a coding agent

Most people who write code want the [Pipelex Code plugin](install.md), which works on the files of your project. The Pipelex plugin also runs in Claude Code, where it leaves your files alone and works in your Pipelex account: see [The Pipelex plugin in Claude Code](install.md#the-pipelex-plugin-building-a-method-through-the-pipelex-mcp). From Vibe Code on the web, you can take a method all the way to [a web app hosted on Mistral](install.md#from-vibe-code-on-the-web-to-a-method-app-on-mistral). In the terminal, [Vibe Code cannot sign in to Pipelex yet](install.md#mistral-vibe-code).
