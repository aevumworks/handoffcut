import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {ceiling} from "../core.mjs";

const sample = name => JSON.parse(readFileSync(new URL("../examples/"+name+".json",import.meta.url)));
test("a shared prompt can make separately solvable trials incompatible",()=>{
  const data = sample("pocketflow");
  const r = ceiling(data);
  assert.equal(r.localBound, 2);
  assert.equal(r.optimum, 1);
  assert.deepEqual(r.crossWitness, ["N5a89faf5B","N76cf1eb1B"]);
  assert.equal(ceiling(data,["lag1","lag6"]).optimum,1);
  assert.equal(ceiling(data,["lag7"]).optimum,2);
});
test("three overlapping trials can force a loss without a disjoint pair",()=>{
  const data = sample("formats");
  for(const c of data.cases) c.trial=c.id;
  const r=ceiling(data);
  assert.equal(r.crossWitness.length,3);
  assert.equal(r.optimum,2);
  assert.equal(data.cases.filter(c=>c.allow.includes(r.policy[0].action)).length,2);
});
test("an impossible trial must not poison otherwise achievable trials",()=>{
  const data=sample("cross");
  data.cases[0].handoff="Resume";
  const r=ceiling(data);
  assert.equal(r.forced[0].trial,"A");
  assert.equal(r.localBound,1);
  assert.equal(r.optimum,1);
  assert.equal(r.crossWitness,null);
});
test("trial membership is explicit",()=>{
  assert.throws(()=>ceiling(sample("release")), /trial/);
});
