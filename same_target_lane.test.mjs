import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {createTargetLane} from "./same_target_lane.mjs";
test("same target serialized, distinct target progresses, rejected task does not poison",async()=>{
 const run=createTargetLane(),events=[];
 let release;
 const blocker=new Promise(resolve=>release=resolve);
 const first=run("a",async()=>{events.push("a1");await blocker;throw new Error("synthetic rejection");});
 const second=run("a",()=>{events.push("a2");return 42;});
 const other=run("b",()=>{events.push("b1");return 5;});
 await other;
 assert.deepEqual(events,["a1","b1"]);
 const rejected=assert.rejects(first,/synthetic/);
 release();await rejected;assert.equal(await second,42);
 assert.deepEqual(events,["a1","b1","a2"]);
});
test("synchronous throw does not prevent later operation",async()=>{
 const run=createTargetLane();
 const a=run("a",()=>{throw new Error("failed")});
 const b=run("a",()=>9);
 await assert.rejects(a,/failed/);
 assert.equal(await b,9);
 assert.throws(()=>run("",()=>0));
});
test("recorded actual filesystem source controls",()=>{
 const r=JSON.parse(readFileSync(new URL("./linger-checkpoint-observed.json",import.meta.url)));
 assert.equal(r.original.persisted,64);assert.equal(r.original.rejected,48);
 assert.equal(r.control.persisted,64);assert.equal(r.control.fulfilled,64);
 assert.equal(r.control.peakSubjects,2);
 assert.equal(r.original.lockCalls,r.control.lockCalls);
});
