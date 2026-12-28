import test from 'node:test';
import assert from 'node:assert/strict';
import {graphReceipt} from '../examples/gemini-tracker/graph-receipt.mjs';
const row=(id,status='open',dependencies=[])=>({id,status,dependencies});
const approved=[row('A','in_progress',['B','C']),row('B'),row('C')];
test('matches by identity, independent of roster and dependency order',()=>{
  assert.equal(graphReceipt(approved,[row('C'),row('A','in_progress',['C','B']),row('B')]).matched,true);
});
test('detects lost field and lost dependency despite same roster',()=>{
  const r=graphReceipt(approved,[row('A','open',['B']),row('B'),row('C')]);
  assert.equal(r.statusChanges,1);assert.equal(r.dependencyChanges,1);assert.equal(r.matched,false);
});
test('cycle-blocked downstream is distinct from closed/open dependency',()=>{
  const r=graphReceipt(approved,[row('A','closed',['B']),row('B','open',['A']),row('C','open',['A'])]);
  assert.equal(r.cycleBlockedTasks,3);assert.equal(r.closedOpenEdges,1);assert.equal(r.matched,false);
});
test('absent task and dangling edge independently recorded',()=>{
  const r=graphReceipt(approved,[row('A','in_progress',['B','C']),row('B'),row('D')]);
  assert.equal(r.missingTasks,1);assert.equal(r.extraTasks,1);assert.equal(r.missingEdges,1);
});
test('rejects malformed observations and invalid approvals',()=>{
  for(const rows of [[row('A'),row('A')],[row('A','unknown')],[row('A','open',['B','B'])],[]])
    assert.throws(()=>graphReceipt(approved,rows));
  assert.throws(()=>graphReceipt([row('A','open',['A'])],[row('A')]),/invalid approved graph/);
});
