#!/usr/bin/env node
import {closeSync, openSync, readFileSync, readSync} from "node:fs";
import {audit, ceiling, compile, resume} from "./core.mjs";
import {ReceiptExportError, checkReceiptExport, parseReceiptExportJson} from "./study/receipt-summary/export.mjs";

const help = `HandoffCut 0.1.0
  node cli.mjs audit CASES.json [retained_field ...]
  node cli.mjs ceiling CASES.json [retained_field ...]
  node cli.mjs compile CASES.json
  node cli.mjs resume PLAN.json OBSERVATION.json
  node cli.mjs receipt-summary RECEIVER_EXPORT.json
Use - in place of one input file to read stdin.
Exit 0 for success, 1 for an unresolved decision, 2 for bad input.
receipt-summary exits 0 for every valid verdict; inspect its JSON.`;
const load = path => JSON.parse(readFileSync(path === "-" ? 0 : path, "utf8").replace(/^\uFEFF/, ""));
const MAX_RECEIPT_BYTES = 1_500_000;
function loadReceiptExport(path) {
  const bytes = Buffer.alloc(MAX_RECEIPT_BYTES + 1);
  const fd = path === "-" ? 0 : openSync(path, "r");
  try {
    let length = 0;
    while (length < bytes.length) {
      const read = readSync(fd, bytes, length, bytes.length - length, null);
      if (read === 0) break;
      length += read;
    }
    if (length > MAX_RECEIPT_BYTES) throw new ReceiptExportError("Receipt export is limited to 1,500,000 bytes.");
    return parseReceiptExportJson(new TextDecoder("utf-8", {fatal: true}).decode(bytes.subarray(0, length)));
  } finally {
    if (path !== "-") closeSync(fd);
  }
}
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
  } else if (cmd === "receipt-summary") {
    if (!path || args.length) throw new Error("Usage: node cli.mjs receipt-summary RECEIVER_EXPORT.json");
    try {
      result = checkReceiptExport(loadReceiptExport(path));
    } catch (error) {
      // JSON/IO errors may contain input bytes or paths. Do not echo them.
      if (error instanceof ReceiptExportError) throw error;
      throw new Error("Could not read receipt export as JSON.");
    }
  } else {
    throw new Error(help);
  }
  if (result) console.log(JSON.stringify(result, null, 2));
} catch (e) {
  console.error(e.message);
  process.exitCode = 2;
}
