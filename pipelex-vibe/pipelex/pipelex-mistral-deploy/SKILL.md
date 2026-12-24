---
name: pipelex-mistral-deploy
description: Host a Pipelex method on Mistral, as a Mistral Workflow with or without a web page a team can use, or update such a deployment. Use when the user asks to deploy or host a method on Mistral, to make a Mistral Workflow or a Mistral worker from one, or to update or finish one already deployed.
---

# Host a method on Mistral

Pipelex builds two projects from one version of the method: the **worker**, which runs it as a Mistral Workflow, and the **method app**, the web page people use to start it. You download them and deploy them to the user's Mistral workspace from your shell. Keep your messages short: what was built, where it will run, and what needs the user.

## Requirements

- **If every Pipelex MCP tool is absent from this session**, STOP. The Pipelex MCP isn't connected: tell the user in one line to connect Pipelex and sign in, on Vibe's Connectors page, then ask again.
- **If a call returns a problem in the `account` domain, or `client.unreachable`**, STOP the same way and relay its `next_step` verbatim.
- **Never mix these tools with the Pipelex Code plugin's tools**, which may be signed in to another organization.
- **Give the Studio link once, never mid-build**, even if a tool asks.
- **If `pipelex_prepare_mistral_project` or `pipelex_mistral_project_status` is absent while other Pipelex MCP tools are there**, STOP. When `pipelex_create_method` is absent too, the user is signed in with a runner's role, which runs methods and builds none: tell them in one line that hosting a method on Mistral takes a member's role, which an admin of their organization gives, and that nothing was built or deployed. Otherwise tell them: "The Pipelex MCP you are connected to does not offer hosting on Mistral yet, so I cannot deploy this method there. Nothing was built or deployed, and your method is unchanged. You can still run it here or in the Pipelex Studio." **Never improvise a replacement**: write no worker, workflow or page yourself, fetch no code another way, and do not call `pipelex_prepare_code` in their place.
- **A shell that reaches the network and holds the Mistral CLI, signed in**, as Vibe Code on the web gives. Without one, call neither tool: give the user a one-line request to paste into Vibe Code on the web, naming the method's `mt_…` id, its version and what to deploy, and stop. **Never sign the CLI in with a key.**

## Guards

- **Never ask for, read or write a key**, a Mistral, Pipelex or AWS one, in the conversation, a file or a command. The user enters each one in Mistral Studio. If they paste one here, do not use it, and tell them to revoke it and create another.
- **Never generate or edit the projects' code**: deploy them as they were built. Only the changes steps 4 and 6 name are yours to make.
- **Never deploy over, rename or delete a deployment you have not confirmed is this method's**: a matching name proves nothing.
- **Never start a run to test the deployment without the user's yes**: it spends on their accounts.

## Process

### 1. Settle what is asked

| The user wants | Do |
|---|---|
| the method hosted on Mistral, with a page | build both projects and deploy them |
| a Mistral Workflow or worker with no page | the same, with `target: "worker"`, and leave out every step about the method app |
| the projects built, or only to see them | stop at the end of step 3, with nothing deployed |
| an existing deployment updated | step 6 |

**Find the method**: use the `mt_…` id the user gave or this conversation holds; otherwise call `pipelex_list_methods`, choose by name and description, and ask when several fit.

**Choose the version**: a bare id is the latest published version, `mt_…@<n>` a published one, and `mt_…@draft` the draft. **Never publish to deploy, and never take the draft unless the user chose it.** When the method was never published, or you know its draft changed since, ask which they want, unless they already said.

A change to the method itself comes first, through [`pipelex`](../SKILL.md). Never change a method, or a model it uses, to make a build or a deployment pass.

### 2. Build

Call `pipelex_prepare_mistral_project` once with `method_id`, `target` when it is the worker alone, and `workflow_name` only when the user gave a name. Then call `pipelex_mistral_project_status` with its `build_id` and `wait_seconds: 15`, again and again while `state` is `building`. Follow the answer's `guidance`.

**When `state` is `failed`, give the user the message in `error.errors[0].detail`, or the error's own when it has none.** A method that cannot be built for Mistral is refused, and asking again changes nothing: offer to change the method. Only when the error says it can be retried, prepare it once more, and stop if it fails again.

### 3. Download and check

Before deploying, tell the user the version built, the names of the worker and of the method app, the model providers in `providers`, whose keys the worker will need, and that **Mistral hosts nothing without pay-as-you-go or an Enterprise plan**.

**Follow the answer's `deploy_steps` in their order, up to the extraction and no further**: its deployment steps wait for step 4, or for step 6 in an update.

- **Pass the archive's link to the shell exactly as returned**, and never repeat it in a message: it opens the build to whoever holds it.
- **Extract nothing until the archive's SHA-256 matches `archive.sha256`.** On a mismatch, delete the file, call `pipelex_mistral_project_status` for a fresh link and download once more; stop if it differs again.
- **Extract into a new folder outside any Git repository**: inside one, the Mistral CLI leaves out the files Git ignores, which the worker needs.

For a build-only request, give the two folders and stop here.

### 4. Deploy, the worker first

Read from the Mistral CLI which organization and workspace it deploys to, and tell the user. Go on when they asked to deploy and that destination is the one they mean; ask when it is in doubt.

1. **Deploy the worker from its own folder**, with the command `deploy_steps` gives, never from the folder above.
2. **Expect the worker's first deployment to end unhealthy, with an error exit**: its keys can be bound only once the deployment exists. When it was created and is only unhealthy, keep it and go on to the method app. Stop on any other failure and say what the CLI printed.
3. **Deploy the method app from its own folder**, the same way, and keep the address it gets.
4. **Keep both folders**: the `deployment` block the CLI wrote in each `mistral.json` is how a later deployment updates the same one. Note the deployment names Mistral reported.

Two refusals have a known cause:

- **The method app's name begins the name of an existing workflow deployment.** Mistral names the method app after its folder. Propose another name to the user, rename that folder alone, change nothing inside it, and deploy it again. Leave the existing deployment alone.
- **The plan's limit on Mistral Apps or workflow deployments is reached, or the plan includes none.** Say which. The user frees a place or changes the plan in Mistral Studio; then deploy only what was refused.

### 5. Settings, then deploy again

Give the user one short checklist from `studio_settings`: each name, where it goes in Mistral Studio, and whether it is a secret, never a value that is a key. Where a setting takes the worker's deployment name, give the one Mistral reported, which may differ from the workflow's.

**When `storage_required` is true, give the user the `storage_guide_url` of the answer** and walk them through it. It explains where the method's files are kept, in Pipelex storage or in an S3 bucket of their own. Give them the method app's exact address, which a bucket's rules need. The worker and the method app must use the same storage. Never ask for a bucket's name: it is a setting like the others.

**Wait until the user says the settings are in place.** Then deploy both again from the same folders, the worker first: a setting takes effect only at the next deployment. The worker must now be healthy: if it is not, stop, say which setting its status or logs point to, and do not deploy the method app again before it is.

End with the method app's address, the workflow's name and where it is in Mistral Studio, the version deployed, and what you checked. A healthy worker does not prove that the page starts a run: say the page is untested unless a run went through it, and offer to follow the user's first one. Say too that a later change to the method reaches Mistral only when they ask you to update it.

### 6. Update a deployment

1. **Establish which deployment it is**: the two folders deployed before, their `deployment` blocks, the Mistral workspace and the method. When the folders are gone, ask the user which deployment in Mistral Studio to update. **If you cannot make the CLI target that very deployment, stop and say so rather than create a second one.**
2. Build the version the user wants as in steps 2 and 3, with the same `target` and the `workflow_name` the deployed build had, in a new folder. **The worker and the method app always come from the same build.**
3. Copy the `deployment` block of each old project's `mistral.json`, and nothing else, into the same project's new one. If the method app's folder was renamed, give the new one the same name.
4. **Settle what is new before deploying anything.** The settings already in Mistral Studio stay: compare `studio_settings`, `providers` and `storage_required` with the earlier build's, give the user only what is new as step 5 says, the storage guide included, and wait until they say it is in place. When you no longer have the earlier build's answer, ask them to check the whole list.
5. Deploy the worker from its new folder. **An updated worker must be healthy before you deploy its method app**: only a first deployment is expected to end unhealthy. If it is not healthy, stop, say which setting its status or logs point to, and leave the method app as it is, still on the earlier version. Then deploy the method app, and end as step 5 does.

## When something goes wrong

| What happened | Do this |
|---|---|
| the archive's link expired | if the checked files are already there, go on with them; otherwise call `pipelex_mistral_project_status` with the same `build_id`, which gives a fresh link |
| the build is gone, or its id is lost | prepare the same version again and compare `tree_digest` with the earlier one: when it differs, the method changed, so say so and use the new build for both projects |
| **you cannot tell whether a deployment went through** | **look at it with the CLI, or ask the user what Mistral Studio shows, before any retry**: a blind retry can create a second one |
| the worker is deployed and the method app is not | keep the worker, fix the cause, and deploy only the method app, from the same build |
| a run from the page fails | find the stage from its execution in Mistral Studio: the upload or storage, the worker's deployment name, a key's permissions, or the model. Never start another run without the user's yes |
