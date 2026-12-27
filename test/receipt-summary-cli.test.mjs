import assert from "node:assert/strict";
import {spawnSync} from "node:child_process";
import {fileURLToPath} from "node:url";
import test from "node:test";

const cwd = fileURLToPath(new URL("../", import.meta.url));
const run = (path, input) => spawnSync(process.execPath,
  ["cli.mjs", "receipt-summary", path], {cwd, encoding: "utf8", input});
const query = data => run("-", JSON.stringify(data));
const yes = {authority: "test-receiver", effectId: "private-demo-id", matches: true};
const no = {...yes, matches: false};

function expectVerdict(result, exactlyOnce, atLeastOnce) {
  assert.equal(result.status, 0, result.stderr);
  assert.equal(result.stderr, "");
  assert.deepEqual(JSON.parse(result.stdout), {exactlyOnce, atLeastOnce});
}

test("README example uses incomplete coverage and collapses repeated observations", () => {
  expectVerdict(run("examples/receiver-export.json"), "unknown", "yes");
  expectVerdict(query({effects: [yes, yes], complete: true}), "yes", "yes");
  expectVerdict(query({effects: [no, no], complete: false}), "no", "unknown");
});

test("equal effect IDs under distinct authorities aren't duplicates", () => {
  expectVerdict(query({effects: [yes, {...yes, authority: "other-receiver"}]}), "no", "yes");
});

test("incomplete is not evidence of absence", () => {
  expectVerdict(query({effects: [], complete: false}), "unknown", "unknown");
  expectVerdict(query({effects: [], complete: true}), "no", "no");
});

test("conflicting match claims produce no verdict, even after a decisive prefix", () => {
  for (const effects of [[yes, no], [no, yes], [yes, {...yes, effectId: "another"}, no]]) {
    const result = query({effects});
    assert.equal(result.status, 2);
    assert.equal(result.stdout, "");
    assert.equal(result.stderr, "Repeated effect identity has conflicting match claims.\n");
  }
});

test("malformed exports never print input or file paths", () => {
  for (const result of [query({effects: [], complete: "true"}), query({effects: [], complete: null}),
    query({effects: [null]}), query({effects: [{...yes, authority: "   "}]}),
    query({effects: [{...yes, matches: "true"}]}), query({effects: [], completed: true}),
    run("-", "not-json-private-demo-id"), run("missing-private-demo-id.json")]) {
    assert.equal(result.status, 2);
    assert.equal(result.stdout, "");
    assert.notEqual(result.stderr, "");
    assert.doesNotMatch(result.stderr, /private-demo-id/);
  }
});

test("raw bytes and effect record counts are bounded", () => {
  expectVerdict(query({effects: Array(4096).fill(yes), complete: true}), "yes", "yes");
  const overflowRows = query({effects: Array(4097).fill(yes)});
  assert.equal(overflowRows.status, 2);
  assert.equal(overflowRows.stdout, "");
  assert.match(overflowRows.stderr, /4,096 effect records/);
  const overflowBytes = run("-", ' '.repeat(1_500_001));
  assert.equal(overflowBytes.status, 2);
  assert.equal(overflowBytes.stdout, "");
  assert.match(overflowBytes.stderr, /1,500,000 bytes/);
});

test("raw JSON duplicate member names are unavailable, even if values agree", () => {
  const row = '"authority":"test-receiver","effectId":"private-demo-id","matches":true';
  const duplicate = [
    '{"complete":false,"complete":true,"effects":[{'+row+'}]}',
    '{"complete":true,"complete":false,"effects":[{'+row+'}]}',
    '{"complete":true,"comple\\u0074e":true,"effects":[{'+row+'}]}',
    '{"complete":true,"effects":[{'+row+',"matches":false}]}',
    '{"complete":true,"effects":[{'+row+',"matche\\u0073":true}]}',
    '{"effects":[],"effects":[{'+row+'}],"complete":true}',
    '{"effects":[{'+row+',"effectId":"other"}],"complete":true}',
    '{"effects":[{'+row+',"authority":"other"}],"complete":true}',
  ];
  for (const input of duplicate) {
    const result = run("-", input);
    assert.equal(result.status, 2);
    assert.equal(result.stdout, "");
    assert.equal(result.stderr, "Receipt JSON object contains repeated member names.\n");
  }
});

test("raw JSON name checking handles escaped strings, scoped objects, and length bounds", () => {
  const row = {authority: 'test{"x":1},[]\\\u0000', effectId: 'quoted "key" \\ 🍊', matches: true};
  expectVerdict(query({effects:[row,row],complete:true}), "yes", "yes");
  const escaped = '{"comple\\u0074e":true,"effects":[{"autho\\u0072ity":"A","effectId":"B","matches":true}]}';
  expectVerdict(run("-", escaped), "yes", "yes");
  expectVerdict(query({effects:[{authority:'x'.repeat(400_000),effectId:'y',matches:true}],complete:true}), "yes", "yes");
  const tooDeep = run("-", '{"effects":'+ '['.repeat(20) + '0' + ']'.repeat(20) + '}');
  assert.equal(tooDeep.status,2);
  assert.equal(tooDeep.stdout,"");
  assert.equal(tooDeep.stderr,"Receipt JSON nesting exceeds the supported limit.\n");
});

test("name scanner agrees with independently constructed scoped-member cases", async () => {
  const {parseReceiptExportJson} = await import("../study/receipt-summary/export.mjs");
  const names = ["a", "a,b", "a}[]", 'a"b', 'a\\b', "\u0000", "é", "e\u0301", "😀", "__proto__"];
  const encode = name => '"' + [...name].map(c=>c.length===2
    ? c.split("").map(u=>"\\u"+u.charCodeAt(0).toString(16).padStart(4,"0")).join("")
    : "\\u"+c.charCodeAt(0).toString(16).padStart(4,"0")).join("") + '"';
  for (const a of names) for (const b of names) {
    const raw = '{'+JSON.stringify(a)+':{"nested":[1,"{,\\\"}"]},'+encode(b)+':2}';
    if(a===b) assert.throws(()=>parseReceiptExportJson(raw),/repeated member names/);
    else assert.deepEqual(parseReceiptExportJson(raw),JSON.parse(raw));
    const separate='[{'+JSON.stringify(a)+':1},{'+encode(b)+':2}]';
    assert.deepEqual(parseReceiptExportJson(separate),JSON.parse(separate));
  }
});
