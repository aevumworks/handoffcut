import fs from "node:fs/promises";
import path from "node:path";
import os from "node:os";
import {readFileSync} from "node:fs";
import {randomUUID,createHash} from "node:crypto";
import {stripTypeScriptTypes} from "node:module";
import assert from "node:assert/strict";
import {createTargetLane} from "./same_target_lane.mjs";

function pinned(file,oid){
  const raw=readFileSync(file);
  assert.equal(createHash("sha1").update(`blob ${raw.length}\0`).update(raw).digest("hex"),oid);
  return raw.toString();
}
const source=pinned(process.argv[2],"4fec830ea11ec6a2d530518d3530106125e32c5c");
const util=pinned(process.argv[3],"fbbe35e969fcc7e6c0cd95f67ebfffe35bef47d8");
const strip=s=>stripTypeScriptTypes(s.replace(/^export /gm,""),{mode:"strip"});
const body=strip(util.slice(util.indexOf("export async function markMemoryChanged"),util.indexOf("export async function pathExists")));
const checkpoint=strip(source.slice(source.indexOf("export async function writeSessionlyCheckpoint"),source.indexOf("export function sessionlyCheckpointPath")));
assert(body.includes("fs.rename(temporary, target)")&&checkpoint.includes("await markMemoryChanged"));
async function replay(serial){
  const root=await fs.mkdtemp(path.join(os.tmpdir(),"checkpoint-control-"));
  const lane=createTargetLane(),busy=new Set();
  let conflicts=0,peakSubjects=0,markerAttempts=0,locks=0;
  // A deterministic conflict rule only on shared revision target; normal
  // independent checkpoint writes still execute actual filesystem operations.
  const renameWithConflict=async (from,to)=>{
    markerAttempts++;
    if(busy.has(to)){
      conflicts++;const err=new Error("synthetic same-target contention");err.code="EPERM";throw err;
    }
    busy.add(to);peakSubjects=Math.max(peakSubjects,busy.size);
    try{await new Promise(resolve=>setTimeout(resolve,20));await fs.rename(from,to);}
    finally{busy.delete(to);}
  };
  const fileOps={...fs,rename:(from,to)=>path.basename(to)==="memory.revision"?
    serial?lane(to,()=>renameWithConflict(from,to)):renameWithConflict(from,to):fs.rename(from,to)};
  const factory=new Function("fs","path","randomUUID","agentWorkspaceRoot","assertDirectoryLock",
    "sessionlyCheckpointPath",
    "const MEMORY_REVISION_FILE='memory.revision';\n"+body+"\n"+checkpoint+"\nreturn writeSessionlyCheckpoint;");
  const write=factory(fileOps,path,randomUUID,(r,id)=>path.join(r,id),()=>{locks++;},
    (r,o)=>path.join(r,o.memorySubjectKey,"checkpoints",o.recordingId+".json"));
  let persisted=0,fulfilled=0,rejected=0;
  try{
    for(let batch=0;batch<8;batch++){
      const inputs=[];
      for(const id of ["agent-a","agent-b"])for(let index=0;index<4;index++){
        let recordingId=`R-${batch}-${index}`;
        inputs.push({date:"2026-01-01",memorySubjectKey:id,roomId:"room",recordingId,
          lastMessage:{messageId:recordingId,createdAt:"2026-01-01T00:00:00Z"},sourceVersion:"demo"});
      }
      const outcomes=await Promise.allSettled(inputs.map(o=>write(root,o)));
      for(let i=0;i<inputs.length;i++){
        const o=inputs[i],out=outcomes[i],actual=JSON.parse(await fs.readFile(path.join(root,o.memorySubjectKey,"checkpoints",o.recordingId+".json"),"utf8"));
        assert.equal(actual.recordingId,o.recordingId);assert.equal(actual.lastMessage.messageId,o.recordingId);
        persisted++;
        if(out.status==="fulfilled")fulfilled++;else{assert.equal(out.reason.code,"EPERM");rejected++;}
      }
    }
    for(const id of ["agent-a","agent-b"]){
      const files=await fs.readdir(path.join(root,id));
      assert(files.includes("memory.revision"));assert(!files.some(f=>f.endsWith(".tmp")));
      const entries=await fs.readdir(path.join(root,id,"checkpoints"));
      assert.equal(entries.length,32);assert(entries.every(f=>f.endsWith(".json")));
    }
    return {serial,persisted,fulfilled,rejected,conflicts,markerAttempts,peakSubjects,lockCalls:locks};
  }finally{await fs.rm(root,{recursive:true,force:true});}
}
const original=await replay(false),control=await replay(true);
assert.equal(original.persisted,64);assert(original.rejected>0);
assert.equal(control.persisted,64);assert.equal(control.fulfilled,64);assert.equal(control.rejected,0);
assert(control.peakSubjects>=1&&control.peakSubjects<=2);
assert.equal(original.lockCalls,control.lockCalls);
console.log(JSON.stringify({original,control},null,2));
