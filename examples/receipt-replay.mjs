import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { ceiling, compile, resume } from "../core.mjs";

const read = name => JSON.parse(readFileSync(new URL(name, import.meta.url)));
const exact = read("receipt-once.json");
const weak = read("receipt-at-least.json");
const ctx = exact.cases[0].handoff;
assert.deepEqual(exact.cases.map(row => row.facts.latest), ["e2/v2","e2/v2","e2/v2","e0/v1"]);
assert.deepEqual(weak.cases.map(row => row.facts), exact.cases.map(row => row.facts));
assert.equal(ceiling(exact, ["latest"]).optimum, 3);
assert.equal(ceiling(exact, ["history"]).optimum, 4);
assert.equal(ceiling(weak).optimum, 3);
assert.equal(ceiling(weak, ["latest"]).optimum, 4);
const plan = compile(exact);
assert.deepEqual(plan.fixed.fields, ["history"]);
assert.equal(resume(plan,ctx).field,"history");
assert.equal(resume(plan,ctx,{history:"unrecorded"}).status,"unseen");
for (const row of exact.cases) {
  assert.deepEqual(resume(plan,ctx,{history:row.facts.history}).allow,row.allow);
}
const weakPlan = compile(weak);
assert.deepEqual(weakPlan.fixed.fields, ["latest"]);
assert.equal(resume(weakPlan,ctx).field,"latest");
for (const row of weak.cases) {
  assert.deepEqual(resume(weakPlan,ctx,{latest:row.facts.latest}).allow,row.allow);
}
console.log("Synthetic replay: exactly-once 3/4 with latest, 4/4 with history; at-least-once 4/4 with latest.");
