import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { ceiling, compile } from '../core.mjs';

test('captured worker error fixture requires source class and code', () => {
  // Frozen real SDK replay output; does not require the SDK for this solver test.
  const data = JSON.parse(readFileSync(new URL('../examples/worker-error-observed.json', import.meta.url)));
  assert.equal(data.cases.length, 6);
  assert.equal(new Set(data.cases.map(x => x.handoff)).size, 1);
  for (const [fields, expected] of [
    [[], 1], [['kind'], 5], [['status'], 4], [['code'], 4], [['request_id'], 2],
    [['status','code'], 5], [['kind','code'], 6],
  ]) assert.equal(ceiling(data, fields).optimum, expected);
  const plan = compile(data);
  assert.deepEqual(plan.fixed.fields, ['code','kind']);
  assert.equal(plan.fixed.cost, 2);
  assert.equal(plan.adaptive.cost, 2);
});
