// Actual upstream TrackerService; only diagnostics imports replaced.
// Deterministic barriers precede native saveTask, preserving actual disk writes.
import assert from 'node:assert/strict';
import { mkdtemp, rm, readFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { graphReceipt } from './graph-receipt.mjs';

const {TrackerService, TaskStatus, TaskType} = await import(pathToFileURL(process.argv[2]));
const open = TaskStatus.OPEN, progress = TaskStatus.IN_PROGRESS, closed = TaskStatus.CLOSED;
const results={};
function deferred(){let resolve;const promise=new Promise(r=>{resolve=r;});return {resolve,promise};}
function orderedWrites(first,second){
  const a=first.saveTask.bind(first), b=second.saveTask.bind(second);
  const both=deferred(), done=deferred();let arrived=0;
  async function barrier(){if(++arrived===2)both.resolve();await both.promise;}
  first.saveTask=async task=>{await barrier();try{return await a(task);}finally{done.resolve();}};
  second.saveTask=async task=>{await barrier();await done.promise;return b(task);};
}
function serialize(){
  let tail=Promise.resolve();
  return operation=>{
    const result=tail.then(operation);
    tail=result.catch(()=>{});
    return result;
  };
}
for(const kind of ['lost-field','cycle','close-dependency'])for(const mode of ['parallel','serialized']) {
  const summary={attempts:20,fulfilled:0,rejected:0,receiverMatches:0,dependencyChanges:0,statusChanges:0,
    cycleBlockedTasks:0,closedOpenEdges:0};
  for(let i=0;i<20;i++){
    const dir=await mkdtemp(join(tmpdir(),'gemini-tracker-fixture-'));
    try {
      const a=new TrackerService(dir), b=new TrackerService(dir);
      const base={title:'fictional task',description:'demo',type:TaskType.TASK,status:open,dependencies:[]};
      const x=await a.createTask(base), y=await a.createTask(base);
      const expected=[{...x},{...y}];
      let first,second;
      if(kind==='lost-field'){
        expected[0]={...x,status:progress,dependencies:[y.id]};
        first=()=>a.updateTask(x.id,{status:progress});
        second=()=>b.updateTask(x.id,{dependencies:[y.id]});
      }else if(kind==='cycle'){
        expected[0]={...x,dependencies:[y.id]};
        first=()=>a.updateTask(x.id,{dependencies:[y.id]});
        second=()=>b.updateTask(y.id,{dependencies:[x.id]});
      }else{
        // Dependency insertion before close is the approved order. The close
        // should reject while dependency remains open.
        expected[0]={...x,dependencies:[y.id]};
        first=()=>a.updateTask(x.id,{dependencies:[y.id]});
        second=()=>b.updateTask(x.id,{status:closed});
      }
      let operations;
      if(mode==='parallel'){
        orderedWrites(a,b);
        operations=[first(),second()];
      }else{
        const run=serialize();
        operations=[run(first),run(second)];
      }
      // Isolated process timeout is enforced by the caller/CI.
      const acknowledgements=await Promise.allSettled(operations);
      summary.fulfilled+=acknowledgements.filter(r=>r.status==='fulfilled').length;
      summary.rejected+=acknowledgements.filter(r=>r.status==='rejected').length;
      // Independent receiver: raw files, not the returned updatedTask objects.
      const actual=await Promise.all([x.id,y.id].map(async id=>JSON.parse(await readFile(join(dir,id+'.json'),'utf8'))));
      const receipt=graphReceipt(expected,actual);
      summary.receiverMatches+=Number(receipt.matched);
      for(const field of ['dependencyChanges','statusChanges','cycleBlockedTasks','closedOpenEdges']) summary[field]+=receipt[field];
    }finally{await rm(dir,{recursive:true,force:true});}
  }
  results[kind+'-'+mode]=summary;
}
for(const kind of ['lost-field','cycle','close-dependency']){
  assert.equal(results[kind+'-parallel'].fulfilled,40);
  assert.equal(results[kind+'-parallel'].receiverMatches,0);
  assert.equal(results[kind+'-serialized'].receiverMatches,20);
  assert.equal(results[kind+'-serialized'].rejected,kind==='lost-field'?0:20);
}
assert.equal(results['cycle-parallel'].cycleBlockedTasks,40);
assert.equal(results['lost-field-parallel'].statusChanges,20);
assert.equal(results['close-dependency-parallel'].dependencyChanges,20);
console.log(JSON.stringify(results,null,2));
