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
