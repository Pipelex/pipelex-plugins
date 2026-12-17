# What a method does, and what carries the rest

Read this when a request says where its input comes from, where the result goes, when it runs or what it does in the world ("every morning", "when an email arrives", "from our Drive", "post it to Slack", "update the CRM", "reply to the customer"), and at the lab's first move. It says what a method can and cannot do, how to split a request between the method and whatever carries it, which code you may write around a method, and how to answer.

## What a method is

A method reads the values and files it is given, and the public web, and returns its results. It does not fetch from a mailbox, a drive, a chat or a business system; it does not run on a schedule or when something arrives; and it does not write back, send or act. That is by design: a method is a function of its inputs, so it can be checked against an answer key, run by any agent, platform or application, and approved by IT. Whatever calls the method brings its inputs and takes its results where they go.

## What the platform can do

Each row names the pipe that does it, whose section of the MTHDS reference is the authority. Say what a row says, in the builder's words, and nothing more.

| In the builder's terms | Pipe | What to say with it |
|---|---|---|
| Read a document or an image | `PipeExtract` | It reads a PDF, an image or a web page, and on the hosted platform a Word, Excel or PowerPoint file too. A step that needs a PDF of an Office file reads one the platform converts, which leaves out comments, hidden sheets and speaker notes and clips a cell's text where the next cell is filled. |
| Read a spreadsheet's rows | `PipeStructure` | It reads one Excel Table, a named range, the rows typed on a plain sheet or a CSV file into a list of records, one per row, with no model. A plain sheet it cannot read with certainty, such as one with a note under the rows, is refused, naming the cell to fix. |
| Read a web page | `PipeExtract` | A web page is a `Document` holding the page's URL, read with the `@default-extract-web-page` model. |
| Understand, decide, extract fields, write | `PipeLLM` | It reads text and images and produces text or structured fields that the method defines. |
| Transcribe a recording | `PipeTranscribe` | It turns a recording such as a meeting, a call or a voice note into text, and can tell the speakers apart and time each segment. A prompt never listens to a recording, so this step comes first and the next ones read the transcript: a method judges what was said, not the tone it was said in. It takes a finished file, not a live call or a microphone, and not a video. |
| Speak a text aloud | `PipeSpeechGen` | It reads a text the method wrote, such as a summary or an announcement, in one of its model's voices, as an MP3, WAV or Ogg file. The file says that its voice is generated. It clones no voice, sets no emotion, and joins no files: a text longer than its model takes is spoken as several. |
| Search the web | `PipeSearch` | It returns an answer with its sources: a title, a URL and a snippet for each. |
| Generate images | `PipeImgGen` | It makes images from a prompt. These are the dearest runs. |
| Produce a PDF, Excel, Word or PowerPoint file | `PipeDocGen` | It prints what earlier steps produced as one file, with no model, and can fill a copy of a workbook, document or deck the run supplies, adding rows to an Excel Table or a named range, or under the rows typed on a plain sheet, whose totals line moves down beneath them, or filling those rows' empty cells. A PDF laid out from those results needs only the built-in engine; a PDF from a template and an Office file need an engine the runner may lack, which validation reports before any run. |
| Run over a list | `PipeBatch` | It applies one step to every item of a list, such as every receipt or every clause. |
| Route a case by a condition | `PipeCondition` | It sends each case down the branch its condition selects. |
| Do several things at once | `PipeParallel` | It runs independent steps side by side. |
| Fill a template | `PipeCompose` | It assembles a message, a text or an HTML page from the values earlier steps produced; a file is `PipeDocGen`'s. |
| Run custom Python | `PipeFunc` | It is experimental on the hosted platform, where it runs with no network, so a first candidate does without it, unless it needs exact values from a file of its inputs, such as given cells of a workbook, which a `PipeFunc` opens and reads with no model. |

**What the table does not name, a method does not do.** A connection to the builder's own systems, memory from one run to the next, a schedule, or an action such as sending an email belongs to a carrier, below.

## The parts of a request

- **Trigger**: what starts it, whether a person, a clock, or an arrival such as an email or a file.
- **Source**: where the input lives: in hand, in a mailbox, a drive or a business system, or on the public web.
- **Transformation**: reading, judging, extracting, writing. **This part is the method.**
- **Destination**: where the result lands: in front of a person, in a system, or in a message.
- **Action**: what is done in the world with it, such as sending, filing, updating or paying.
- **Checkpoint**: who approves before an action.

## The kinds of request

The test is whether the method can be stated as "given X in hand, produce Y". If it can, there is a method, whatever surrounds it. If the only verbs left are move, copy, send, sync and notify, there is none. One request can mix kinds, so judge each part.

| Kind | The sign | What to do |
|---|---|---|
| **Fits** | The inputs are in hand (files, text, public URLs) and the output is a deliverable | Build it |
| **A method and its carriers** | A transformation with a trigger, a source, a destination or an action around it | Build the method, name the carrier, and offer to wire it with what already exists |
| **Mostly plumbing** | Moving, copying, syncing or notifying, with no judgement | Say in one sentence that an automation platform or a connector hub does this, and offer the judgement if there is one, such as naming and filing each document by what it is |
| **Agent work** | Initiative, conversation, memory, open-ended exploration | Say that the assistant the user is talking to does this, and offer a method for the procedural core if it recurs |
| **Beyond the runtime today** | Video in or out, a live conversation, retrieval over a large corpus | Name the workaround (a video's sound track exported as an audio file when what was said is what matters, the recording of the conversation once it is over, a batch over a modest pile) and name the gap |

## The carriers

A carrier fetches the inputs, starts the run and does something with the result. Nothing on the Pipelex platform runs a method on a schedule or when something arrives: that is always a carrier's job.

| Carrier | Fits when | How |
|---|---|---|
| **You, in this session, with the host's connectors** | Once or now and then, with a person present and the input in a system the host already reaches | Fetch with the connector (the host's own, such as the claude.ai connectors Claude Code loads, an MCP server, or a connector hub such as Zapier MCP or Composio), save the file to a temporary directory outside the project and give that path to `/pipelex-inputs`, which copies it in under its ignore guard; run it with `/pipelex-run`, and deliver with the connector once the user approves. Before promising a `Document` or an `Audio` input, check that the connector hands you the file and not only its text |
| **An automation platform** | Recurring and unattended, started by a clock or an arrival | n8n with the Pipelex node, between the platform's own trigger and destination nodes; Make, Zapier or any platform that can call an HTTP API, through `POST /v1/start` and the run's results. The Pipelex node takes a file from an earlier node through its Binary Inputs, in a node version that has them; on another platform, the file must sit at a URL the run can fetch |
| **A method app** | A team drops a file in a browser and reads the result | `/pipelex-scaffold` makes one from the method's contract |
| **Application code** | A product owns the data and calls the method as a function | `/pipelex-integrate` writes the typed call; the application fetches the inputs and delivers the result |
| **A scheduler** | A watch or a weekly report | Cron, CI or a platform's schedule calls the SDK; state such as last week's result goes back in as an input |

**Choosing one.** Ask only the question the request leaves open: how often it runs, who starts it, where the input lives, where the result must land, and whether a person approves before anything is sent or changed. The usual answers:

- Once, with files in hand: run it here.
- Once or now and then, with the input in a system the host reaches: you, with the host's connector.
- A team, over and over: a method app.
- Recurring and unattended: an automation platform with the method as one step, and a person approving before any action.
- Inside a product: the SDK.

## The code you write

- **Inside a method, nothing that reaches another service.** That means no network call, no credential and no client for another service, in a `PipeFunc` or anywhere else in the bundle. The hosted sandbox runs a `PipeFunc` with no network, so such a method validates and then fails, and a credential in a bundle travels wherever the bundle goes. Reading a web page is `PipeExtract`'s job and searching the web is `PipeSearch`'s.
- **Around a method, by default, glue to Pipelex's own surfaces**: the typed call site, a method app, an n8n workflow built from the platform's nodes and Pipelex's, a short script that runs the method over a folder of exported files, or the host's connectors for a one-off run.
- **A client for another service only when the user asks for one after hearing what it entails**: registering an OAuth app and its consent screen, storing and refreshing tokens, scopes, paging and rate limits, and upkeep whenever the service changes its API. Name the automation platform or connector hub that would do it without code first. If the user still wants it, it is their own code, outside the bundle, calling the method through the SDK, and read-only unless they ask for writes: a read-only client carries a test that fails when a write call appears.
- **Promise nothing that nothing runs**: no schedule, trigger, write-back or sent message unless a carrier does it. A link that needs the user's sign-in reaches a run as a sign-in page, so a file behind a private Drive, OneDrive, SharePoint or Notion link is downloaded or exported first.

## The answer

A few sentences, in this order:

1. **What you will build**: the method, as "from X to Y".
2. **What carries it**, and what the user needs for that: their n8n, their Gmail connector, a page for their team.
3. **What you will not do**, in one line with the reason.
4. **One question** when a choice is needed; otherwise go on and build.

State the limit once, as a property of the product, and neither lecture nor apologise. For "summarise my unread Gmail every morning and post the digest to Slack":

> I'll build the part Pipelex does: a method that takes a batch of emails and returns a digest ranked by what needs your answer, with the reason for each. Pipelex methods don't read mailboxes or post to Slack, on purpose: that part belongs to whatever runs the digest every morning. If you use n8n, I'll lay out the workflow: a schedule, the Gmail node, the Pipelex node and the Slack node. If you just want today's digest, I can fetch your mail with your Gmail connector and run it here. Which one?
