import assert from "node:assert/strict";
import test from "node:test";
import { classify, merge, summarize } from "../study/receipt-summary/summary.mjs";

const effects = [
  {authority:"thread",effectId:"0",matches:true},
  {authority:"other-thread-authority",effectId:"0",matches:true},
  {authority:"thread",effectId:"1",matches:true},
  {authority:"thread",effectId:"2",matches:true},
  {authority:"parent",effectId:"0",matches:false},
  {authority:"parent",effectId:"1",matches:false}
];
const size = 1 << effects.length;
const rows = mask => effects.filter((_,i) => mask & (1<<i));
const states = Array.from({length:size},(_,mask) => summarize(rows(mask)));
function truth(mask) {
  const ledger=rows(mask);
  return {
    exactlyOnce:ledger.length===1 && ledger[0].matches ? "yes" : "no",
    atLeastOnce:ledger.some(row=>row.matches) ? "yes" : "no"
  };
}
test("summary matches independent ledger truth across 64 sets and 4,096 unions", () => {
  for (let a=0;a<size;a++) {
    assert.deepEqual(classify(states[a],{complete:true}),truth(a));
    for (let b=0;b<size;b++) {
      assert.deepEqual(merge(states[a],states[b]),states[a|b]);
    }
  }
});
test("partial verdict matches all possible completions of each observed subset", () => {
  for (let a=0;a<size;a++) {
    const expected=Object.fromEntries(["exactlyOnce","atLeastOnce"].map(key=>{
      const results=new Set(Array.from({length:size},(_,b) => truth(a|b)[key]));
      return [key,results.size===1 ? [...results][0] : "unknown"];
    }));
    assert.deepEqual(classify(states[a]),expected);
  }
});
test("replay is idempotent but equal IDs from different authorities are not",()=>{
  assert.equal(classify(summarize([effects[0], effects[0]]),{complete:true}).exactlyOnce,"yes");
  assert.equal(classify(summarize(effects.slice(0,2)),{complete:true}).exactlyOnce,"no");
  assert.throws(()=>summarize([{authority:"thread",matches:true}]),TypeError);
});
