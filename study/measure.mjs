// Count exact collisions in the published L2 inputs. No inference or scoring of model answers.
import {readFileSync, writeFileSync} from "node:fs";
import {join} from "node:path";
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {audit, ceiling, compile} from "../core.mjs";

const dir = process.argv[2];
const domains = "carousel deskflow gatefold northwind pocketflow railplan retaildesk tabletop".split(" ");
const views = ["step_arms", "history_budget_2k_arms", "ledger_events_arms", "arms"];
const ranges = [1, 2, 4, 8, 16, 32, 64, Infinity];
const names = ["01","02","03-04","05-08","09-16","17-32","33-64","65+"];
const costs = Object.fromEntries(names.map(n => [n, 1]));
const key = s => createHash("sha256").update(s).digest("hex");
function read(domain, part) {
  const rows = readFileSync(join(dir, domain + "_release_" + part + ".jsonl"), "utf8").trimEnd().split("\n").map(x => JSON.parse(x));
  assert.equal(rows.length, part === "mem" ? 100 : 200);
  return rows;
}
function bands(steps) {
  // Use raw content, excluding step indices. An absent step is observable.
  const history = steps.map(s => [s.action, s.text]).reverse();
  return Object.fromEntries(ranges.map((n, i) => [names[i], key(JSON.stringify(history.slice(ranges[i-1] || 0, n)))]));
}

const results = {};
for (const view of views) {
  const cases = [];
  const pairs = {};
  for (const domain of domains) {
    const inputs = new Map();
    for (const row of read(domain, view)) {
      inputs.set(row.pair_id + row.arm, row);
    }
    assert.equal(inputs.size, 200);
    const memory = read(domain, "mem");
    let equal = 0;
    for (const trial of memory) {
      const a = inputs.get(trial.pair_id + "A"), b = inputs.get(trial.pair_id + "B");
      assert.equal(typeof a.prompt, "string");
      assert.equal(typeof b.prompt, "string");
      assert.deepEqual(a.action_set, b.action_set);
      assert.ok(!a.correct.some(x => b.correct.includes(x)));
      if (a.prompt === b.prompt) equal++;
      for (const row of [a, b]) {
        cases.push({id: domain + "/" + row.arm_id, trial: domain + "/" + row.pair_id, handoff: domain + "/" + key(row.prompt),
          facts: bands(trial.arms[row.arm]), allow: row.correct});
      }
    }
    pairs[domain] = equal;
  }
  const identical = Object.values(pairs).reduce((a, b) => a+b, 0);
  const data = {cases, costs};
  const plan = compile(data);
  const joint = ceiling(data);
  assert.equal(joint.localBound, 800 - identical);
  const fixed = plan.fixed?.fields;
  if (fixed) assert.equal(audit(data, fixed).conflicts, 0);
  if (process.argv[3]) {
    writeFileSync(join(process.argv[3], view + ".json"), JSON.stringify(plan));
  }
  const holdout = {};
  for (const domain of domains) {
    const held = r => r.id.startsWith(domain + "/");
    const learned = compile({costs, cases: cases.filter(r => !held(r))}).fixed.fields;
    const test = audit({costs, cases: cases.filter(held)}, learned);
    holdout[domain] = {learned, unresolvedGroups: test.conflicts, minimumErrors: test.total-test.bestCorrect};
  }
  results[view] = {
    identical, withinPairBound: 800 - identical, deterministicPairCeiling: joint.optimum,
    crossWitness: joint.crossWitness, additionalDrops: joint.additionalDrops, pairs,
    allRowGroups: plan.base.groups, exactRowCeiling: plan.base.bestCorrect,
    staticBands: fixed ?? null, worstAdaptiveReads: plan.adaptive?.cost ?? null,
    cannotRepair: Boolean(plan.impossible), holdout
  };
}
console.log(JSON.stringify(results, null, 2));
