import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {compile} from "../core.mjs";

const release = JSON.parse(readFileSync(new URL("./release.json", import.meta.url), "utf8"));

// Change only what the handoff retains. The encoder never sees the allowed actions.
function compare(name, secondField) {
  const cases = release.cases.map(row => {
    const {task} = row.facts;
    const key = secondField(task);
    return {...row, handoff: `task=${task}, ${key}=${row.facts[key]}`};
  });
  const {base, fixed} = compile({...release, cases});
  console.log(`\n${name} | ceiling ${base.bestCorrect}/${base.total} | ${base.conflicts} conflicting groups`);
  if (base.witness) {
    const rows = cases.filter(row => base.witness.includes(row.id));
    const [missing] = fixed.fields;
    console.log(`  Same handoff: ${rows[0].handoff}`);
    for (const row of rows) {
      console.log(`  ${row.id} hid ${missing}=${row.facts[missing]} -> ${row.allow.join(" or ")}`);
    }
  }
  return base;
}

console.log("Eight fixed release cases, two fields per handoff. No model is run.");
console.log("The ceiling counts how many cases a deterministic reader could get right at best.");
const before = compare("Before: task + receipt", () => "receipt");
const after = compare("After:  task + review", () => "review");
assert.equal(before.bestCorrect, after.bestCorrect);
console.log("\nThe ceiling stayed flat. Review is now clear, but export lost its receipt.");

const repair = compare("Fix: keep task plus the relevant status (receipt or review)",
  task => task === "export" ? "receipt" : "review");
assert.equal(repair.conflicts, 0);
console.log("Every handoff now admits a common action on these eight cases.");
