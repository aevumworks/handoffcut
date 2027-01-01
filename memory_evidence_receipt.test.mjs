import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync,mkdtempSync,rmSync,writeFileSync} from "node:fs";
import {createHash} from "node:crypto";
import {spawnSync} from "node:child_process";
import {tmpdir} from "node:os";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {reviewMemoryEvidence,demo} from "./memory_evidence_receipt.mjs";

const root=path.dirname(fileURLToPath(import.meta.url)),fixture=path.join(root,"examples/memory-evidence-demo");
const load=name=>JSON.parse(readFileSync(path.join(fixture,name+".json")));
const sha=b=>createHash("sha256").update(b).digest("hex");
test("vendor exact source and license",()=>{
 assert.equal(sha(readFileSync(path.join(root,"examples/vendor-byteboundary/literal_preview_window.mjs"))),"8b382e5d8b0b8904f0b2e1873efc9f2aa7fb5a3b9481b60c5307411cf3b5e117");
 assert.equal(sha(readFileSync(path.join(root,"examples/vendor-byteboundary/LICENSE"))),"61a3a1e8241df9e3a926b01078072d3ddcca6897182fd685eeee4980e4655f2b");
});
test("independent known mismatch dominates missing evidence",()=>{
 const p=load("plan");
 assert.equal(reviewMemoryEvidence(p,load("matching")).status,"pass");
 assert.equal(reviewMemoryEvidence(p,load("missing")).status,"review");
 assert.equal(reviewMemoryEvidence(p,load("wrongSource")).identityMatched,false);
 assert.equal(reviewMemoryEvidence(p,load("incomplete")).status,"unavailable");
 assert.equal(reviewMemoryEvidence(p,[["intro","stale"],"top",null]).status,"review");
 assert.throws(()=>reviewMemoryEvidence({...p},load("matching")));
 assert.deepEqual(demo().cases.map(x=>x.status),["pass","review","review","review","unavailable"]);
});
test("actual file CLI: independently pinned plan, status and no source echo",()=>{
 const temp=mkdtempSync(path.join(tmpdir(),"evidence plan "));
 try{
  const raw=readFileSync(path.join(fixture,"plan.json")),pin=sha(raw),plan=path.join(temp,"plan.json");
  writeFileSync(plan,raw);
  const run=(name,p)=>spawnSync(process.execPath,[path.join(root,"memory_evidence_receipt.mjs"),plan,path.join(fixture,name+".json"),"--require-plan-sha256",p],{cwd:temp,encoding:"utf8"});
  for(const [name,status,exit] of [["matching","pass",0],["missing","review",1],["wrongSource","review",1],["incomplete","unavailable",2]]){
   const r=run(name,pin);assert.equal(r.status,exit,r.stderr);assert.equal(JSON.parse(r.stdout).status,status);
   assert(!r.stdout.includes("confirmed Friday"));
  }
  assert.equal(run("matching","0".repeat(64)).status,2);
  assert.deepEqual(readFileSync(plan),raw);
 }finally{rmSync(temp,{recursive:true,force:true});}
});
