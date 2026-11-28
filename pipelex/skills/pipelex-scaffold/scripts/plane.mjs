#!/usr/bin/env node
// The plane a new method app runs against in local development, for /pipelex-scaffold's report, read from
// where `npm run create` took its base URL and the dev server takes it again at each start, rather than from
// the project's `.env.local`, which holds no base URL after a run on the login's key.
//
// Usage: node plane.mjs
//
// It prints one word and never a value: `production` when the base URL is the hosted API's, or none was
// set, which `npm run create` then writes as the hosted API's; `other` for any other base URL. The exit
// code is presentation: always 0.
//
// The rule is `npm run create`'s and the dev server's for a copy holding no env file of its own, which is what
// the family's initializer makes (pipelex-sdk, `method-apps/webapp-js/docs/create.md`, "The login's key", from
// `@pipelex/create-method-app` 0.74.1):
//
// - a `PIPELEX_BASE_URL` the shell sets is the base URL;
// - else, when the shell exports no `PIPELEX_API_KEY`, the run took the key the Pipelex login saved, and
//   with it the `PIPELEX_BASE_URL` saved beside that key in the same file, so that a development key is
//   never sent to production;
// - else the hosted API's.
//
// The login's file is found as pipelex-sdk's `method-apps/initializers/js/lib/login.mjs` finds it: the
// `.env` of `PIPELEX_HOME`, read from the environment alone, `~` or a leading `~/` (`~\` on Windows)
// expanded against the user's home directory, a relative one refused; else `~/.pipelex/.env`. Its base URL
// counts only beside a key in the same file, an empty value being no value. Nothing it reads is printed:
// a file that cannot be read, or holds no key, leaves the hosted API's base URL, which is what
// `npm run create` would have run against had it run at all.
//
// It is Node rather than shell so that it runs the same in every shell, PowerShell 5.1 included.

import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import process from "node:process";
import util from "node:util";

const PRODUCTION = new Set(["https://api.pipelex.com", "https://api.pipelex.com/"]);
const MAX_LOGIN_FILE_BYTES = 1024 * 1024;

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

function loginBaseUrl(env) {
  try {
    const file = loginFile(env);
    if (file === null) return undefined;
    const stats = fs.statSync(file);
    if (!stats.isFile() || stats.size > MAX_LOGIN_FILE_BYTES) return undefined;
    const values = util.parseEnv(fs.readFileSync(file, "utf8").replace(/^﻿/, ""));
    if (!values.PIPELEX_API_KEY) return undefined;
    return values.PIPELEX_BASE_URL || undefined;
  } catch {
    // No home directory, no file, or one that cannot be read or parsed: no login's base URL.
    return undefined;
  }
}

const env = process.env;
let baseUrl = env.PIPELEX_BASE_URL || undefined;
if (baseUrl === undefined && !env.PIPELEX_API_KEY?.trim()) baseUrl = loginBaseUrl(env);
console.log(baseUrl === undefined || PRODUCTION.has(baseUrl) ? "production" : "other");
