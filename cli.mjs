#!/usr/bin/env node
import {closeSync, openSync, readFileSync, readSync} from "node:fs";
import {createHash} from "node:crypto";
import {deliveryGate} from "./delivery-gate.mjs";
import {wireChatText} from "./wire-chat-text.mjs";
import {streamSettlementGate} from "./stream-settlement-gate.mjs";
import {audit, ceiling, compile, resume} from "./core.mjs";
import {ReceiptExportError, checkReceiptExport, parseReceiptExportJson} from "./study/receipt-summary/export.mjs";

const help = `HandoffCut 0.1.0
  node cli.mjs audit CASES.json [retained_field ...]
  node cli.mjs ceiling CASES.json [retained_field ...]
  node cli.mjs compile CASES.json
  node cli.mjs resume PLAN.json OBSERVATION.json
  node cli.mjs receipt-summary RECEIVER_EXPORT.json
  node cli.mjs delivery-gate APPROVED.json RECEIVER_EXPORT.json [--require-contract-sha256 HEX]
  node cli.mjs stream-settlement-gate APPROVED.json STREAM.json RECEIVER_EXPORT.json [--require-contract-sha256 HEX]
  node cli.mjs wire-chat-text WIRE.sse EXPECTED_CHOICES
Use - in place of one input file to read stdin.
Exit 0 for success, 1 for an unresolved decision, 2 for bad input.
receipt-summary exits 0 for every valid verdict; inspect its JSON.
delivery-gate exits 0 only for exactlyOnce=yes, 1 otherwise, 2 if evidence is unavailable.
stream-settlement-gate exits 0 only for matched stream projection and exact receiver settlement.`;
const load = path => JSON.parse(readFileSync(path === "-" ? 0 : path, "utf8").replace(/^\uFEFF/, ""));
const MAX_RECEIPT_BYTES = 1_500_000;
function readReceiptBytes(path) {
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
    return bytes.subarray(0,length);
  } finally {
    if (path !== "-") closeSync(fd);
  }
}
const parseBytes=bytes=>parseReceiptExportJson(new TextDecoder("utf-8",{fatal:true}).decode(bytes));
const loadReceiptExport=path=>parseBytes(readReceiptBytes(path));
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
  } else if (cmd === "delivery-gate") {
    if (!path || ![1,3].includes(args.length) || (path==="-" && args[0]==="-") ||
        (args.length===3 && (args[1]!=="--require-contract-sha256" || !/^[a-f0-9]{64}$/.test(args[2])))) {
      throw new ReceiptExportError("Usage: delivery-gate APPROVED.json RECEIVER_EXPORT.json [--require-contract-sha256 HEX]");
    }
    try {
      const raw=readReceiptBytes(path), digest=createHash("sha256").update(raw).digest("hex");
      if(args.length===3 && digest!==args[2])throw new ReceiptExportError("Approved contract SHA-256 mismatch.");
      result={...deliveryGate(parseBytes(raw),loadReceiptExport(args[0])),contractSha256:digest};
      if(result.exactlyOnce!=="yes")process.exitCode=1;
    } catch(error){
      if(error instanceof ReceiptExportError)throw error;
      throw new ReceiptExportError("Could not read delivery evidence.");
    }
  } else if (cmd === "stream-settlement-gate") {
    if(!path||![2,4].includes(args.length)||[path,...args.slice(0,2)].filter(p=>p==="-").length>1||
       (args.length===4&&(args[2]!=="--require-contract-sha256"||!/^[a-f0-9]{64}$/.test(args[3])))){
      throw new ReceiptExportError("Usage: stream-settlement-gate APPROVED.json STREAM.json RECEIVER_EXPORT.json [--require-contract-sha256 HEX]");
    }
    try {
      const raw=readReceiptBytes(path),digest=createHash("sha256").update(raw).digest("hex");
      if(args.length===4&&digest!==args[3])throw new ReceiptExportError("Approved contract SHA-256 mismatch.");
      result={...streamSettlementGate(parseBytes(raw),loadReceiptExport(args[0]),loadReceiptExport(args[1])),contractSha256:digest};
      if(!result.matched)process.exitCode=1;
    } catch(error){
      // Do not echo parser, I/O, or application projection errors containing source data.
      if(error instanceof ReceiptExportError)throw error;
      throw new ReceiptExportError("Could not read stream settlement evidence.");
    }
  } else if (cmd === "wire-chat-text") {
    if(!path||args.length!==1||!/^([1-9][0-9]{0,2})$/.test(args[0]))throw new ReceiptExportError("Usage: wire-chat-text WIRE.sse EXPECTED_CHOICES");
    try {result=wireChatText(readReceiptBytes(path),Number(args[0]));}
    catch(error){if(error instanceof ReceiptExportError)throw error;throw new ReceiptExportError("Could not evaluate wire text evidence.");}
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
