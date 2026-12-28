import test from "node:test";
import assert from "node:assert/strict";
import {planLongWait,waitLongMs} from "../bounded-long-wait.mjs";
const MAX=2147483647,NS=1000000n;
test("long interval splits exactly without overflow or silent fallback",()=>{
  assert.deepEqual(planLongWait(MAX+1),[MAX,1]);
  assert.deepEqual(planLongWait(2592000000),[MAX,444516353]);
  assert.deepEqual(planLongWait(0),[]);
  for(const invalid of [Infinity,NaN,-1,1.1,Number.MAX_SAFE_INTEGER])assert.throws(()=>planLongWait(invalid),RangeError);
  assert.throws(()=>planLongWait(1000,{maxChunkMs:1,maxSleeps:20}),RangeError);
});
test("observed monotonic progress, early and oversleep recalculated",async()=>{
  for(const [offsets,wanted] of [
    [[0,0],[MAX,1]], [[-100,0],[MAX,101]], [[100],[MAX]]
  ]){
    let now=0n;const requested=[];
    const r=await waitLongMs(MAX+1,{clock:()=>now,sleep:async(ms)=>{
      const index=requested.length;requested.push(ms);now+=BigInt(ms+(offsets[index]||0))*NS;
    }});
    assert.deepEqual(requested,wanted);assert.ok(BigInt(r.elapsed_ns)>=BigInt(MAX+1)*NS);
    assert.equal(r.polling_authorized,false);
  }
  let now=0n;const calls=[];
  const r=await waitLongMs(10,{maxChunkMs:4,clock:()=>now,sleep:async(ms)=>{
    calls.push(ms);now+=BigInt(ms)*NS;
  }});
  assert.deepEqual(calls,[4,4,2]);assert.equal(r.elapsed_ns,"10000000");
});
test("stagnating, regressing clocks and cancellation cannot report complete",async()=>{
  await assert.rejects(waitLongMs(3,{maxChunkMs:2,maxSleeps:3,clock:()=>0n,sleep:async()=>{}}),/budget exhausted/);
  let clock=5n;
  await assert.rejects(waitLongMs(2,{clock:()=>clock,sleep:async()=>{clock=4n;}}),/regressed/);
  const c=new AbortController();
  await assert.rejects(waitLongMs(MAX+1,{signal:c.signal,clock:()=>0n,sleep:async()=>c.abort(new Error("stop"))}),/stop/);
});
test("actual native timers preserve small deadline and cancel a long timer promptly",async()=>{
  const r=await waitLongMs(11,{maxChunkMs:4,maxSleeps:30});
  assert.ok(BigInt(r.elapsed_ns)>=11000000n);
  const c=new AbortController();
  const p=waitLongMs(MAX+1,{signal:c.signal});
  queueMicrotask(()=>c.abort());
  await assert.rejects(p,e=>e.name==="AbortError");
});
