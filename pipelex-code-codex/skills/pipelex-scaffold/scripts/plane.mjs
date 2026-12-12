#!/usr/bin/env node
// The plane a method app runs against in local development, for /pipelex-scaffold's report and its
// references/uncreated-copy.md, read from where `npm run create` took its base URL and the dev server takes it
// again at each start. It reads the project's env files and the Pipelex login's file itself so that the
// agent never reads either, and it prints one word, never a value it read.
//
// Usage: node plane.mjs <dir>
//
//   production        the base URL is the hosted API's, trailing slashes aside, as the SDK's client strips
//                     them, or none is set, which the app then runs against as the hosted API's
//   other             any other base URL
//   refused: usage    no <dir>, or more than one
// The exit code is presentation: 0 unless refused.
//
// The rule is the template's own (pipelex-sdk, `method-apps/webapp-js/scripts/lib/login.mts`,
// `devCredentials`, which `npm run create` follows too, from `@pipelex/create-method-app` 0.74.1):
//
// - a `PIPELEX_BASE_URL` the shell sets is the base URL, a blank one counting as none;
// - else the one the env files `next dev` loads from <dir> set: `.env.development.local`, `.env.local`,
//   `.env.development`, `.env`, the first file assigning the variable deciding it, a blank value counting
//   as none;
// - else, when neither the shell nor those files hold a `PIPELEX_API_KEY`, the dev server runs on the key
//   the Pipelex login saved, and with it on the `PIPELEX_BASE_URL` saved beside that key in the same file;
// - else the hosted API's.
//
// The login's file is found as pipelex-sdk's `login.mts` finds it: the `.env` of `PIPELEX_HOME`, read from
// the environment alone, `~` or a leading `~/` (`~\` on Windows) expanded against the user's home
// directory, a relative one refused; else `~/.pipelex/.env`. Its base URL counts only beside a key in the
// same file, an empty value being no value. A file that cannot be read counts as absent. The env files are
// parsed with Node's own parser, which, unlike Next's loader, expands no `$VARIABLE`: a base URL spelled
// through another variable is read as written.
//
// It is Node rather than shell so that it runs the same in every shell, PowerShell 5.1 included.

import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import process from "node:process";
import util from "node:util";

const HOSTED_API = "https://api.pipelex.com";
const MAX_FILE_BYTES = 1024 * 1024;
const DEV_ENV_FILES = [".env.development.local", ".env.local", ".env.development", ".env"];

/** A file's variables, or undefined for one that is absent or cannot be read as an env file. */
function readEnvFile(file) {
  try {
    const stats = fs.statSync(file);
    if (!stats.isFile() || stats.size > MAX_FILE_BYTES) return undefined;
    return util.parseEnv(fs.readFileSync(file, "utf8").replace(/^\uFEFF/, ""));
  } catch {
    return undefined;
  }
}

/** What the dev server's env files set, the first file assigning a variable deciding it. */
function readDevEnvFiles(dir) {
  const decided = {};
  for (const name of DEV_ENV_FILES) {
    const values = readEnvFile(path.join(dir, name));
    if (values === undefined) continue;
    for (const variable of ["PIPELEX_API_KEY", "PIPELEX_BASE_URL"]) {
      if (!(variable in decided) && values[variable] !== undefined) decided[variable] = values[variable];
    }
  }
  const nonBlank = (value) => (value?.trim() ? value : undefined);
  return { key: nonBlank(decided.PIPELEX_API_KEY), baseUrl: nonBlank(decided.PIPELEX_BASE_URL) };
}

function loginFile(env) {
  const configured = env.PIPELEX_HOME;
  let home;
  if (!configured) home = path.join(os.homedir(), ".pipelex");
  else if (configured === "~") home = os.homedir();
  else if (configured.startsWith("~/") || (path.sep === "\\" && configured.startsWith("~\\"))) {
    home = path.join(os.homedir(), configured.slice(2));
  } else if (path.isAbsolute(configured)) home = configured;
  else return null;
  return path.join(home, ".env");
}

/** The base URL saved beside the login's key, or undefined when the file holds no key or no base URL. */
function loginBaseUrl(env) {
  let file;
  try {
    file = loginFile(env);
  } catch {
    // No home directory at all.
    return undefined;
  }
  if (file === null) return undefined;
  const values = readEnvFile(file);
  if (!values?.PIPELEX_API_KEY) return undefined;
  return values.PIPELEX_BASE_URL || undefined;
}

const args = process.argv.slice(2);
if (args.length !== 1 || args[0] === "") {
  console.log("refused: usage");
  console.error("usage: node plane.mjs <dir>");
  process.exit(2);
}
const env = process.env;
const files = readDevEnvFiles(args[0]);
let baseUrl = env.PIPELEX_BASE_URL?.trim() ? env.PIPELEX_BASE_URL : files.baseUrl;
if (baseUrl === undefined && !env.PIPELEX_API_KEY?.trim() && files.key === undefined) baseUrl = loginBaseUrl(env);
console.log(baseUrl === undefined || baseUrl.replace(/\/+$/, "") === HOSTED_API ? "production" : "other");
