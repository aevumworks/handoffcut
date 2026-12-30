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

test("exact joint ceiling decomposes independent domains above the old global limit",()=>{
  const data={costs:{},cases:Array.from({length:32},(_,i)=>[
    {id:'a'+i,trial:'A'+i,handoff:'domain'+i,facts:{},allow:['left']},
    {id:'b'+i,trial:'B'+i,handoff:'domain'+i,facts:{},allow:['right']}
  ]).flat()};
  const r=ceiling(data);
  assert.equal(r.optimum,32);
  assert.equal(r.additionalDrops.length,32);
  assert.equal(r.policy.length,32);
  const policy=new Map(r.policy.map(p=>[p.handoff,p.action]));
  assert.equal(data.cases.filter(c=>c.allow.includes(policy.get(c.handoff))).length,32);
  // Bridge the separate components via shared trials. The original
  // exponential bound still applies to one connected component.
  for(let i=1;i<32;i++){
    data.cases.push({id:'bridge'+i,trial:'B'+(i-1),handoff:'domain'+i,facts:{},allow:['right']});
  }
  assert.throws(()=>ceiling(data),/one component/);
});

test("component decomposition agrees with independent exhaustive trial-subset oracle",()=>{
  function oracle(rows) {
    const ids=[...new Set(rows.map(r=>r.trial))];
    let best=0;
    for(let mask=0;mask<2**ids.length;mask++){
      const kept=new Set(ids.filter((_,i)=>mask&(1<<i)));
      const buckets=new Map();
      for(const r of rows)if(kept.has(r.trial)){
        const prior=buckets.get(r.handoff);
        buckets.set(r.handoff,prior===undefined?[...r.allow]:prior.filter(a=>r.allow.includes(a)));
      }
      if([...buckets.values()].every(a=>a.length))best=Math.max(best,kept.size);
    }
    return best;
  }
  for(let scenario=0;scenario<8;scenario++){
    const domains=[];
    for(let i=0;i<12;i++){
      const rows=[];
      const add=(t,b,allow)=>rows.push({id:i+':'+rows.length,trial:i+':'+t,handoff:b,facts:{},allow});
      const triangle=[['x','y'],['y','z'],['x','z']];
      triangle.forEach((allow,t)=>{
        add(t,'triangle'+i,allow);
        add(t,'other'+i,((scenario+i+t)%3===0)?['x']:['y','z']);
        // These all agree. A global consistent bucket must NOT couple domains.
        add(t,'shared-consistent',['common']);
      });
      if((i+scenario)%2===0){
        add(3,'triangle'+i,['x']);
        add(3,'local-impossible'+i,['x']);
        add(3,'local-impossible'+i,['z']);
      }
      domains.push(rows);
    }
    const data={costs:{},cases:domains.flat()};
    const result=ceiling(data),expected=domains.reduce((n,rows)=>n+oracle(rows),0);
    assert.equal(result.optimum,expected);
    assert.equal(result.forced.length,6);
    const omitted=new Set([...result.forced.map(f=>f.trial),...result.additionalDrops]);
    const policy=new Map(result.policy.map(p=>[p.handoff,p.action]));
    const retained=new Set(data.cases.filter(r=>!omitted.has(r.trial)).map(r=>r.trial));
    assert.equal(retained.size,expected);
    for(const row of data.cases)if(retained.has(row.trial))assert.ok(row.allow.includes(policy.get(row.handoff)));
  }
});

test("full 4096-row independent pair roster remains exact",()=>{
  const cases=Array.from({length:2048},(_,i)=>[
    {id:'a'+i,trial:'A'+i,handoff:'group'+i,facts:{},allow:['left']},
    {id:'b'+i,trial:'B'+i,handoff:'group'+i,facts:{},allow:['right']}
  ]).flat();
  const result=ceiling({costs:{},cases});
  assert.equal(result.optimum,2048);
  assert.equal(result.additionalDrops.length,2048);
  assert.equal(result.policy.length,2048);
});
