import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { audit, compile, resume } from "../core.mjs";

function example(name) {
  return JSON.parse(readFileSync(new URL(`../examples/${name}.json`, import.meta.url), "utf8"));
}

test("a conflict can require three cases even when every pair agrees", () => {
  const data = example("formats");
  for (const omitted of data.cases) {
    const pair = data.cases.filter(row => row !== omitted);
    assert.equal(audit({ ...data, cases: pair }).conflicts, 0);
  }
  const report = audit(data);
  assert.equal(report.conflicts, 1);
  assert.equal(report.bestCorrect, 2);
  assert.deepEqual(report.witness.toSorted(), ["W1", "W2", "W3"]);
  assert.equal(compile(data).fixed.cost, 1);
});

test("changing the cost of an ID switches the optimum between one field and two", () => {
  const cases = ["00", "01", "10", "11"].map(id => ({
    id, handoff: "Check parity", facts: { id, a: id[0], b: id[1] },
    allow: [id[0] === id[1] ? "even" : "odd"],
  }));
  for (const [price, expected, fields] of [[4, 3, ["a", "b"]], [2, 2, ["id"]]]) {
    const plan = compile({ costs: { a: 1, b: 2, id: price }, cases });
    assert.deepEqual(plan.fixed.fields.toSorted(), fields);
    assert.equal(plan.fixed.cost, expected);
    assert.equal(plan.adaptive.cost, expected);
  }
});

test("contradictory complete records return a witness and no policy", () => {
  const data = example("missing");
  const plan = compile(data);
  assert.deepEqual(plan.impossible.toSorted(), ["P1", "P2"]);
  assert.ok(!("fixed" in plan) && !("adaptive" in plan));
  const { handoff, facts } = data.cases[0];
  assert.deepEqual(resume(plan, handoff, facts), { status: "inconsistent", witness: plan.impossible });
});

test("resume follows only the relevant branch of a saved plan", () => {
  const data = example("release");
  const plan = JSON.parse(JSON.stringify(compile(data)));
  const { handoff, facts } = example("seen");
  assert.equal(plan.fixed.cost, 3);
  assert.equal(plan.adaptive.cost, 2);
  assert.equal(resume(plan, handoff).field, "task");
  assert.equal(resume(plan, handoff, { task: "review" }).field, "review");
  assert.equal(resume(plan, handoff, { task: "export" }).field, "receipt");
  assert.deepEqual(resume(plan, handoff, facts), { status: "ready", allow: ["use_file"] });
  assert.deepEqual(resume(plan, handoff, { task: "review", review: "pending" }),
    { status: "ready", allow: ["wait"] });
  assert.deepEqual(resume(plan, handoff, { task: "export", receipt: "unrecorded" }),
    { status: "unseen", field: "receipt" });
  assert.deepEqual(resume(plan, "Other task"), { status: "unseen", handoff: "Other task" });
});

test("different handoffs can resolve without any fields", () => {
  const data = { costs: {}, cases: [
    { id: "1", handoff: "plan", facts: {}, allow: ["read", "outline"] },
    { id: "2", handoff: "plan", facts: {}, allow: ["read", "list"] },
    { id: "3", handoff: "write", facts: {}, allow: ["draft"] },
  ] };
  const plan = compile(data);
  assert.equal(plan.fixed.cost, 0);
  assert.equal(plan.adaptive.cost, 0);
  assert.deepEqual(resume(plan, "plan"), { status: "ready", allow: ["read"] });
});

// Compare rows directly so the oracle needs no serialized grouping keys.
function partition(rows, fields) {
  const groups = [];
  for (const row of rows) {
    const match = groups.find(([first]) => first.handoff === row.handoff &&
      fields.every(key => first.facts[key] === row.facts[key]));
    if (match) match.push(row);
    else groups.push([row]);
  }
  return groups;
}

function agree(rows) {
  return rows[0].allow.some(action => rows.every(row => row.allow.includes(action)));
}

function checkWitness(cases, ids, context) {
  const rows = cases.filter(row => ids.includes(row.id));
  assert.equal(rows.length, ids.length, context);
  assert.equal(partition(rows, []).length, 1, context);
  assert.ok(!agree(rows), context);
  for (const omitted of rows) {
    assert.ok(agree(rows.filter(row => row !== omitted)), context);
  }
  return rows;
}

// Exhaust every possible next question on every branch, with no pruning.
function treeCost(rows, fields, costs) {
  if (agree(rows)) return 0;
  return Math.min(...fields.map(field => {
    const rest = fields.filter(key => key !== field);
    const groups = partition(rows, [field]);
    return costs[field] + Math.max(...groups.map(group => treeCost(group, rest, costs)));
  }));
}

test("small seeded inputs match exhaustive subset and tree search", () => {
  let seed = 0x5eed;
  function pick(n) {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return Math.floor(seed * n / 2 ** 32);
  }
  for (let trial = 0; trial < 120; trial++) {
    const fields = ["a", "b", "c", "d"].slice(0, 1 + pick(4));
    const costs = Object.fromEntries(fields.map(key => [key, 1 + pick(6)]));
    const cases = Array.from({ length: 2 + pick(8) }, (_, i) => {
      const mask = 1 + pick(7);
      return {
        id: String(i), handoff: String(pick(2)),
        facts: Object.fromEntries(fields.map(key => [key, String(pick(2))])),
        allow: ["A", "B", "C"].filter((_, j) => mask & (1 << j)),
      };
    });
    const plan = compile({ costs, cases });
    const context = `trial ${trial}`;
    const subsets = fields.reduce((sets, key) => sets.concat(sets.map(s => [...s, key])), [[]]);
    const cost = keys => keys.reduce((sum, k) => sum + costs[k], 0);
    const valid = keys => partition(cases, keys).every(agree);
    const minimum = Math.min(...subsets.filter(valid).map(cost));
    assert.equal(Boolean(plan.impossible), minimum === Infinity, context);
    if (plan.impossible) {
      const rows = checkWitness(cases, plan.impossible, context);
      assert.equal(partition(rows, fields).length, 1, context);
      continue;
    }

    assert.ok(valid(plan.fixed.fields), context);
    assert.equal(cost(plan.fixed.fields), minimum, context);
    assert.equal(plan.fixed.cost, minimum, context);
    const witnesses = plan.fixed.witnesses.map(ids => checkWitness(cases, ids, context));
    for (const keys of subsets.filter(s => cost(s) < minimum)) {
      assert.ok(witnesses.some(rows => partition(rows, keys).length === 1), context);
    }
    const roots = partition(cases, []);
    assert.equal(plan.adaptive.cost, Math.max(...roots.map(g => treeCost(g, fields, costs))), context);
    for (const row of cases) {
      const result = resume(plan, row.handoff, row.facts);
      assert.equal(result.status, "ready", context);
      assert.ok(result.allow.length && result.allow.every(a => row.allow.includes(a)), context);
    }
  }
});

test("duplicate complete observations preserve fixed witnesses and adaptive tree", () => {
  const fields=["a","b","c"], costs={a:1,b:2,c:3};
  let seed=0x13bc;
  const random=n=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)%n);
  for(let i=0;i<128;i++){
    const cases=Array.from({length:2+random(12)},(_,j)=>{
      const mask=1+random(7);
      return {id:String(j),handoff:String(random(3)),
        facts:Object.fromEntries(fields.map(k=>[k,String(random(3))])),
        allow:["A","B","C"].filter((_,a)=>mask&(1<<a))};
    });
    const original=compile({costs,cases});
    const repeated=cases.flatMap(r=>[r,{...r,id:r.id+"(repeat)",allow:r.allow.toReversed()},
      {...r,id:r.id+"(repeat2)"}]);
    const actual=compile({costs,cases:repeated});
    assert.equal(actual.base.total,3*original.base.total);
    assert.equal(actual.base.bestCorrect,3*original.base.bestCorrect);
    assert.equal(actual.base.groups,original.base.groups);
    assert.equal(actual.base.conflicts,original.base.conflicts);
    assert.deepEqual(actual.base.witness,original.base.witness);
    if(original.impossible)assert.deepEqual(actual.impossible,original.impossible);
    else{
      assert.deepEqual(actual.fixed, original.fixed);
      assert.deepEqual(actual.adaptive,original.adaptive);
    }
  }
});

test("adaptive coalescing intersects different allowed sets, not a selected representative", ()=>{
  const data={costs:{x:2,y:1},cases:[
    {id:"first",handoff:"r",facts:{x:"0",y:"0"},allow:["A","B"]},
    {id:"second",handoff:"r",facts:{x:"1",y:"0"},allow:["A","C"]},
    {id:"third",handoff:"r",facts:{x:"0",y:"0"},allow:["B","C"]},
    {id:"fourth",handoff:"r",facts:{x:"1",y:"0"},allow:["A","B"]},
  ]};
  const plan=compile(data);
  assert.equal(plan.base.total,4);
  assert.equal(plan.fixed.cost,2);
  assert.equal(plan.adaptive.cost,2);
  assert.deepEqual(resume(plan,"r",{x:"0"}),{status:"ready",allow:["B"]});
  assert.deepEqual(resume(plan,"r",{x:"1"}),{status:"ready",allow:["A"]});
  const full=data.cases.concat({...data.cases[0],id:"incompatible",allow:["C"]});
  assert.ok(compile({...data,cases:full}).impossible);
});
