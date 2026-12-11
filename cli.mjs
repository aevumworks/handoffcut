#!/usr/bin/env node
import {readFileSync} from "node:fs";
import {audit, ceiling, compile, resume} from "./core.mjs";

const help = `HandoffCut 0.1.0
  node cli.mjs audit CASES.json [retained_field ...]
  node cli.mjs ceiling CASES.json [retained_field ...]
  node cli.mjs compile CASES.json
  node cli.mjs resume PLAN.json OBSERVATION.json
Use - in place of one input file to read stdin.
Exit 0 for success, 1 for an unresolved decision, 2 for bad input.`;
const load = path => JSON.parse(readFileSync(path === "-" ? 0 : path, "utf8").replace(/^\uFEFF/, ""));
const [cmd, path, ...args] = process.argv.slice(2);

try {
  let result;
  if (!cmd || cmd === "--help") {
    console.log(help);
  } else if (cmd === "audit" && path) {
    result = audit(load(path), args);
    if (result.conflicts) process.exitCode = 1;
  } else if (cmd === "ceiling" && path) {
    result = ceiling(load(path), args);
    if (result.optimum < result.trials) process.exitCode = 1;
  } else if (cmd === "compile" && path && !args.length) {
    result = compile(load(path));
    if (result.impossible) process.exitCode = 1;
  } else if (cmd === "resume" && path && args.length === 1) {
    const {handoff, facts} = load(args[0]);
    result = resume(load(path), handoff, facts);
    if (result.status !== "ready") process.exitCode = 1;
  } else {
    throw new Error(help);
  }
  if (result) console.log(JSON.stringify(result, null, 2));
} catch (e) {
  console.error(e.message);
  process.exitCode = 2;
}
