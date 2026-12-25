import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { ceiling, compile } from '../core.mjs';

test('captured Java SDK fixture requires both namespace and choice ownership', () => {
  // This is a frozen output of the published-SDK replay, not execution of Java in Node.
  const data = JSON.parse(readFileSync(new URL('../examples/java-metadata-handoff-observed.json', import.meta.url)));
  assert.equal(data.cases.length, 4);
  assert.equal(new Set(data.cases.map(x => x.handoff)).size, 1);
  for (const [fields, expected] of [
    [[], 1], [['unordered_values'], 1], [['choice0_tag'], 2],
    [['namespace'], 2], [['choice0_tag','namespace'], 4],
  ]) {
    assert.equal(ceiling(data,fields).optimum,expected);
  }
  const plan=compile(data);
  assert.deepEqual(plan.fixed.fields, ['choice0_tag','namespace']);
  assert.equal(plan.fixed.cost,2);
  assert.equal(plan.adaptive.cost,2);
});
