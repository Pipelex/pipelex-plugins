#!/usr/bin/env node
// Deletes the copy of the method app a dry run left, once the user declined the real run and said yes to
// its removal: /pipelex-scaffold's references/uncreated-copy.md runs it, and only on that yes.
//
// Usage: node discard-copy.mjs <dir>
//
// It deletes only what the family's initializer made and nothing of the user's, so it first proves that
// <dir> is exactly that:
//   - <dir> is the root of its own repository, whose `.git` is a directory in it, not a file pointing at a
//     repository elsewhere;
//   - that repository holds one commit, on every ref and in every reflog, the stash included, so that work
//     amended into it or reset away refuses too, and its subject is the pristine commit's as the initializer
//     writes it, `Start from Pipelex/pipelex-sdk/method-apps/webapp-js …`;
//   - the work tree holds nothing beside that commit but what the dry run itself wrote: the installed
//     `node_modules/`, husky's `.husky/_/`, and `package-lock.json`, which `npm install` may rewrite. Any
//     other change, untracked file or ignored file refuses, an `.env.local` the user wrote included.
// It prints one line, the verdict:
//   removed: <dir>        <dir> and everything in it, its repository included, are gone
//   emptied: <dir>        <dir> is the directory the script ran in, or holds it, so its entries are gone and
//                         the directory stays, empty, as it was before the initializer wrote into it
//   refused: <reason>     nothing was deleted, and <reason> is one of usage, no-git, no-directory,
//                         git-failed (git could not read <dir>, with git's message on stderr), not-root
//                         (<dir> is not the root of a repository of its own), not-pristine (its history is
//                         not the pristine commit alone; what it holds on stderr) or changed (the work tree
//                         holds something the dry run did not write; git's status lines on stderr) or
//                         working-directory (the directory the script ran in lies inside <dir> without
//                         being <dir>, and deleting it would stop the removal part way on Windows)
//   failed: remove        the deletion stopped part way, with the system's message on stderr: what is left
//                         of <dir> stays, and the user removes it
// The exit code is presentation: 0 on removed or emptied.
//
// It is Node rather than shell so that it runs the same on macOS, Linux and Windows, where `rm -rf` is no
// PowerShell command and git leaves its objects read-only, which Node's recursive removal handles.

import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

// The pristine commit's subject as the family's initializer writes it (`pristineMessage` in pipelex-sdk's
// `method-apps/initializers/js/lib/git.mjs`). A copy from before the template moved into pipelex-sdk is not
// a preview this session made, so its older subject is not accepted.
const PRISTINE_SUBJECT = /^Start from Pipelex\/pipelex-sdk\/method-apps\/webapp-js /;
// What a dry run writes beside the pristine commit, as `git status --porcelain --ignored` prints it: the
// dependencies `npm install` installed, the hooks directory the template's husky writes, and a lock file
// that `npm install` re-synced.
const LEFT_BY_THE_DRY_RUN = new Set(["!! node_modules/", "!! .husky/_/", " M package-lock.json"]);

class Stop extends Error {
  constructor(verdict, detail = "") {
    super(verdict);
    this.verdict = verdict;
    this.detail = detail;
  }
}

function refuse(reason, detail = "") {
  throw new Stop(`refused: ${reason}`, detail);
}

// git's environment: this process's without any PIPELEX_* variable, which git never needs, and without the
// variables that point git at a repository other than the one it finds from <dir>, as read-copy-git.mjs
// drops them. Windows reads a variable's name in any case.
const GIT_REDIRECTS = ["GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_COMMON_DIR", "GIT_NAMESPACE", "GIT_PREFIX"];
const GIT_ENV = Object.fromEntries(
  Object.entries(process.env).filter(([name]) => !name.toUpperCase().startsWith("PIPELEX_") && !GIT_REDIRECTS.includes(name.toUpperCase())),
);

// git with its arguments as an array and no shell, its output without trailing line breaks.
function git(args, extraEnv = {}) {
  const env = { ...GIT_ENV, ...extraEnv };
  const result = spawnSync("git", args, { encoding: "utf8", env, maxBuffer: 64 * 1024 * 1024, windowsHide: true });
  const stdout = (result.stdout ?? "").replace(/[\r\n]+$/, "");
  const stderr = (result.stderr ?? "").replace(/[\r\n]+$/, "");
  const message = [stdout, stderr, result.error?.message ?? ""].filter(Boolean).join("\n");
  return { ok: result.status === 0, out: stdout, message };
}

// <dir> where it physically is, symlinks resolved, or null when no directory stands there.
function physicalDirectory(given) {
  try {
    const resolved = fs.realpathSync.native(path.resolve(given));
    return fs.statSync(resolved).isDirectory() ? resolved : null;
  } catch {
    return null;
  }
}

function isDirectory(at) {
  try {
    return fs.lstatSync(at).isDirectory();
  } catch {
    return false;
  }
}

// Whether `inner` is `outer` or lies below it, both physical paths.
function within(outer, inner) {
  const relative = path.relative(outer, inner);
  return relative === "" || (!relative.startsWith("..") && !path.isAbsolute(relative));
}

function discardCopy(args) {
  if (args.length !== 1 || args[0] === "") {
    refuse("usage", "usage: node discard-copy.mjs <dir>");
  }
  if (!git(["--version"]).ok) {
    refuse("no-git");
  }
  const dir = physicalDirectory(args[0]);
  if (dir === null) {
    refuse("no-directory", `no directory at ${args[0]}`);
  }

  // `--show-prefix` prints nothing at a work tree's root and inside a `.git` directory alike, so the
  // second question tells them apart; a `.git` file is a linked worktree or a submodule, whose repository
  // lives elsewhere and is no copy the initializer made. git's message is read in the C locale, so that
  // "not a git repository" is the same words in every language git speaks.
  const prefix = git(["-C", dir, "rev-parse", "--show-prefix"], { LC_ALL: "C", LANGUAGE: "C" });
  if (!prefix.ok) {
    refuse(/not a git repository/i.test(prefix.message) ? "not-root" : "git-failed", prefix.message);
  }
  if (prefix.out !== "" || git(["-C", dir, "rev-parse", "--is-inside-git-dir"]).out !== "false" || !isDirectory(path.join(dir, ".git"))) {
    refuse("not-root", `${dir} is not the root of a repository of its own`);
  }

  // The initializer makes its repository with `git init` and one `git commit`, so a preview's reflogs hold
  // the pristine commit alone; `--reflog` counts a commit an amend or a reset left behind.
  const commits = git(["-C", dir, "rev-list", "--all", "--reflog", "--count"]);
  const subject = git(["-C", dir, "log", "-1", "--format=%s", "HEAD"]);
  if (!commits.ok || commits.out !== "1" || !subject.ok || !PRISTINE_SUBJECT.test(subject.out)) {
    const history = git(["-C", dir, "log", "--all", "--reflog", "--format=%h %s", "-n", "5"]);
    refuse("not-pristine", history.ok && history.out !== "" ? history.out : `${dir} has no pristine commit`);
  }

  const status = git(["-C", dir, "status", "--porcelain=v1", "--ignored=traditional", "--untracked-files=normal"]);
  if (!status.ok) {
    refuse("git-failed", status.message);
  }
  const changed = status.out.split(/\r?\n/).filter((line) => line !== "" && !LEFT_BY_THE_DRY_RUN.has(line));
  if (changed.length > 0) {
    refuse("changed", changed.join("\n"));
  }

  // Windows refuses to delete a process's working directory, and a shell standing in a deleted directory
  // misbehaves elsewhere, so a copy made "here" is emptied and kept, and a working directory below <dir>,
  // which the removal would reach part way through, refuses before anything is deleted.
  const here = physicalDirectory(process.cwd());
  const atHere = here !== null && path.relative(dir, here) === "";
  if (here !== null && !atHere && within(dir, here)) {
    refuse("working-directory", `the working directory ${here} is inside ${dir}: run this from ${dir} or from outside it`);
  }
  const options = { recursive: true, force: true, maxRetries: 3 };
  try {
    if (atHere) {
      for (const entry of fs.readdirSync(dir)) {
        fs.rmSync(path.join(dir, entry), options);
      }
      return `emptied: ${dir}`;
    }
    fs.rmSync(dir, options);
  } catch (error) {
    throw new Stop("failed: remove", String(error?.message ?? error));
  }
  return `removed: ${dir}`;
}

// A failure nothing above expected still ends on a verdict and never on a stack trace, which the reference
// cannot key on.
try {
  process.stdout.write(`${discardCopy(process.argv.slice(2))}\n`);
} catch (error) {
  const stop = error instanceof Stop ? error : new Stop("refused: git-failed", String(error?.message ?? error));
  process.stdout.write(`${stop.verdict}\n`);
  if (stop.detail) {
    process.stderr.write(`${stop.detail}\n`);
  }
  process.exitCode = 1;
}
