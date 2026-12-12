---
name: pipelex-lab
description: Experiment with an MTHDS method the way a lab would — frame a use case into candidate methods, write the answer key of each test case before its first run, agree a budget, then run, score every run against its key and log it, fixing the method round after round until it meets the pass bar or a stop. Use when the user says "what could I build with Pipelex", "help me try Pipelex on our invoices", "help me pick where to start", "test this method", "set up test cases", "write an answer key", "check it against the answer key", "score this run", "is it getting better", "iterate until it passes", or wants to know whether a method is good enough. Also use it first when the user wants a piece of work automated, such as "automate this", "every morning, summarise", "when an email arrives", "connect Pipelex to Gmail, Drive or Notion". It keeps the brief, the keys and the log under lab/. A run spends inference credit, so the loop starts only on the user's go on a budget.
---

# Experiment with a method

This skill owns the loop around a method: [frame](#1-frame-the-use-case) a use case, [set up](#2-set-up-the-experiment) test cases whose right answers are written down before anything runs, and [run the loop](#3-run-the-loop) of run, score, log and fix within a budget. It writes the brief, the keys and the log. The method is designed by `/pipelex-code:pipelex-design`, the inputs are prepared by `/pipelex-code:pipelex-inputs` with files made by `/pipelex-code:pipelex-synthetic-inputs`, each run is started by `/pipelex-code:pipelex-run`, and each fix is made by `/pipelex-code:pipelex-edit` or `/pipelex-code:pipelex-design`. Mistral Vibe has no cross-skill invocation, so wherever this skill hands a step to another, open that skill's `SKILL.md` beside this one and follow it.

Start where the project stands: when `lab/<method>/` exists, read it and take up the move it has reached. A log already there is continued, never restarted, and **a series it leaves without a scorecard is closed with one first: the loop runs again only on a new go.**

## Requirements

The loop needs the workshop: `/pipelex-code:pipelex-run` starts and follows each run, and this skill reads each result with **`mthds_run_results`**, and with `mthds_run_status` and `mthds_download_artifacts`.

- **If those tools are absent from this session**, the Pipelex workshop isn't connected: STOP, and tell the user in one line what [the connection reference](../shared/credentials.md#the-tool-is-absent) says for Mistral Vibe. That stop comes at the loop: framing and setting up need no tool, so frame and set up, then stop before the loop.
- **If a call returns a problem in the `account` domain, or `client.unreachable`** (missing or rejected `PIPELEX_API_KEY`, unreachable API), STOP the same way and relay its `next_step` verbatim; when it is about the key, read [where the key comes from](../shared/credentials.md#where-the-key-comes-from) before saying anything more.

## The lab directory

The lab's subject is a bundle directory, and its lab is `<project>/lab/<method>/`: `<project>` is the nearest directory holding a `package.json`, a `pyproject.toml`, a `setup.py` or a `requirements.txt` at or above the working directory, or else the working directory, or the bundle's parent when the working directory is the bundle or inside it; `<method>` is the bundle directory's name.

```
lab/<method>/
  brief.md         the framing: the candidates, the choice, what right means
  cases/<case>/    inputs.json, its files under inputs/, and key.md
  log.md           one entry per run, newest last
```

**Never put the lab inside the bundle directory**: the catalog saves that directory and a Python package ships it, and a case's files can stand in for confidential documents. **The loop runs the directory, never an `mt_…` id or an address**: a fix lands in the files, and a run of the method's id sees it only once it is saved, and its bare id only once that draft is published, a publish the loop never makes. For a saved method, work in the directory linked to it, or one `/pipelex-code:pipelex-catalog` pulls.

## Guards

- **A key is written and shown before the first run of its case, and never adjusted to fit an output.** It changes only when the user says so, and the reason goes in the log.
- **The turn that writes the keys ends on them, with no run.** The user reads every key before any credit is spent, even when the request already asked for the runs and named a budget: that request came before any key existed, so it cannot approve one. The runs start in a later turn, on the user's go.
- **Every run is logged**, failed and unfinished ones included: each one spent credit, whatever the Pipelex Studio or the workshop kept of it.
- **A failing line is checked against the case's inputs before the method is touched**: open the file and confirm that it shows the fact the key expects.

## 1. Frame the use case

Read [framing.md](../shared/framing.md) and [frame.md](references/frame.md) before asking anything: they hold the questions to ask, what right means, the shape of a candidate, and the brief. Read [fit.md](../shared/fit.md) with them, before any candidate: it says what a method can and cannot do, and what carries the rest. **State no capability that fit.md does not state**: a method designed around one the platform lacks fails at its first run, after credit is spent. **A candidate is the method's part of the request: name what carries the rest, and never promise a schedule, a connector or a write-back that no carrier provides.** When the user gives a file, read it and [file-roles.md](../shared/file-roles.md) before framing: an example output seeds the brief's Right means, and one given with its input seeds a case and its key, as frame.md says.

For a use case with no method yet, propose two or three candidates, and recommend the one whose output can be checked against a key and whose inputs can be made safely. Once the user picks, write `lab/<method>/brief.md` with what "right" means for the chosen method, which seeds its keys, `<method>` being the `domain` you give `/pipelex-code:pipelex-design` in the project language's casing. Hand the brief to `/pipelex-code:pipelex-design`, and if the directory it makes is named otherwise, rename `lab/<method>/` to match. The setup follows once the method validates.

A method that already exists and has no brief gets the short form frame.md gives, with no candidates, before the setup.

## 2. Set up the experiment

Read [key.md](references/key.md) before writing a key.

1. **Cases.** At least two: one the method should pass cleanly, and one with traps it must not fall into. Name each in kebab-case.
2. **Inputs.** The user's own files, or files from `/pipelex-code:pipelex-synthetic-inputs` with facts planted in them; copy the facts it planted into the key. Give `/pipelex-code:pipelex-inputs` each case's directory, `cases/<case>/`, as its `<output_dir>`, and **ask it for the case's copies**: its files under `inputs/`, named by `inputs.json` there, and the run-ready values in `inputs.prepared.json`, so that the case runs from any clone and no case writes over another. **Ask it to stop at run-ready, with no run offer**: the case has no key yet, and a yes to that offer would run it. A case made only of synthetic files is committed with the lab, since its files cannot be rendered again byte for byte. **A case of the user's own files stays out of version control**: in a git repository, `git check-ignore -q` `lab/<method>/cases/<case>/` itself, never a file in it, before anything is copied into it. For a path not ignored, add `lab/<method>/cases/<case>/` to the nearest `.gitignore`, relative to that file's directory, say so, and check again: **git never ignores a tracked path, so one still not ignored is not written until the user says so.**
3. **Keys.** One `key.md` per case, in the format key.md gives.
4. **Budget.** A ceiling in dollars for the loop, proposed from a round's estimated cost (every case run once) times the rounds the fixes may need. Before any round has run, a round's estimate is the brief's rough cost of one run times the cases. The platform caps nothing, so say that the budget is checked against estimates, before each run.
5. **The go.** **Show every key, the budget and a round's estimated cost, then end the turn there**, as the guard above says: the user's go on them is the only go the loop gets, and a notice written between two tool calls can land where the user never sees it. A key the user corrects now is corrected before anything runs. A request that already asked for the runs, or already named a budget, is not that go: the budget it named is the one proposed.

## 3. Run the loop

Read [log.md](references/log.md) before the first entry: it holds the entry format, the regression rule, how a round is scored and the scorecard. The go opens a series in the log, with its budget. Then, round after round, until a stop:

1. **Run every case once** through `/pipelex-code:pipelex-run`'s Start a run, naming `cases/<case>/` as the directory of its inputs. The go is the consent that skill needs.
2. **Read each whole output** from the `main_stuff.json` that `/pipelex-code:pipelex-run` saved for the run, or with `mthds_run_results`, by its run id, when nothing was saved, and look at any file a key line is about beside it. **A line whose field was cut (`truncated: true`) or whose file was not seen is unscored, never passed.**
3. **Score every Must and Must not line** as pass, fail or partial, quoting the field and the value you relied on. A reading an Also acceptable line allows passes the line it names; planted facts serve the diagnosis and are not scored.
4. **Log each run** as log.md says: its id, its case, its cost, its duration, its score and the regressions.
5. **Diagnose**, the inputs first, as the guard above says, then the method: which pipe produced the wrong value, and why.
6. **Make one fix**: the change that addresses the most failing lines without touching the contract, through `/pipelex-code:pipelex-edit` when it keeps the method's structure and through `/pipelex-code:pipelex-design` when it changes it. Log it, with what pass 2 rewrote, as the next round's "Changed" line before that round runs.

**The loop stops, and ends the turn on the scorecard**, when:

1. every case meets its pass bar;
2. **the next run would take the series' total past the budget**, its estimate being the highest cost its case has had in the series, or before that its share of the round's estimate: never start a run the budget does not cover;
3. a failing line traces to the inputs, because the inputs and the keys were part of the go, and changing either one changes the experiment;
4. there is no fix in sight, or the only one would change a key, the inputs, or what the main pipe takes or produces;
5. **a round passes fewer key lines than the best round so far, or two rounds in a row pass no more than it**: name the fix it followed, and leave keeping or undoing that fix to the user;
6. a run fails for a reason that is not the method's, ending `TIMED_OUT`, `CANCELLED` or `TERMINATED`, or with a failure that names a provider, a quota or the platform rather than a pipe; or a run is left unfinished;
7. the user interrupts.

A new go opens a new series, with its own budget.

**A run of a case that the lab did not start**, handed over by `/pipelex-code:pipelex-run`, is read, scored and logged as steps 2 to 4 say, in an entry outside any round: read [log.md](references/log.md) first. It needs no go, since it has already run, and it starts no run and makes no fix.

## Stops

| Condition | Do this |
|---|---|
| The bundle has a `PipeFunc` over a `.py` of its own | no run of the directory carries that Python, and the loop runs only the directory: stop before the go and say so; `/pipelex-code:pipelex-catalog` saves it with its Python, outside the lab |
| `/pipelex-code:pipelex-inputs` leaves one of a case's inputs unfilled | the case cannot run: ask for the file, or leave the case out of the go with the user's say-so |
| `/pipelex-code:pipelex-run` stops waiting on a run that is still `RUNNING` | log the run as unfinished with its run id, which `/pipelex-code:pipelex-run` can follow later, and stop the loop |

## References

These references name a skill by its bare `/pipelex-<name>`; to the user, write it `/pipelex-code:pipelex-<name>`, the only name Mistral Vibe resolves.

- [framing.md](../shared/framing.md): at the first move, before asking anything.
- [frame.md](references/frame.md): at the first move, with framing.md.
- [fit.md](../shared/fit.md): at the first move, with those two.
- [file-roles.md](../shared/file-roles.md): at the first move, when the user gives a file.
- [key.md](references/key.md): at the second move, before writing a key.
- [log.md](references/log.md): at the third move, before the first entry, and when a stop writes the scorecard.
