import { Agent, MemorySession, run, tool, Usage, setTracingDisabled } from '@openai/agents';
import { z } from 'zod';
import { mkdtemp, readFile, writeFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { fileURLToPath } from 'node:url';

setTracingDisabled(true);
const markerId=n=>`fictional-${n}`;
const call=(n,prefix='call')=>({type:'function_call',id:`fc_${prefix}_${n}`,callId:`${prefix}_${n}`,
  name:'record_marker',arguments:JSON.stringify({id:markerId(n)}),status:'completed'});
const msg={type:'message',id:'message_done',role:'assistant',status:'completed',
  content:[{type:'output_text',text:'Status recorded.'}]};
const completed=(output,n)=>({type:'response_done',response:{id:`resp_${n}`,usage:new Usage(),output}});

// A serial local custom Session, reopened before the second run. This
// fixture intentionally has no concurrency, crash recovery or remote effects.
class FileSession {
  constructor(path){this.path=path;}
  async getSessionId(){return 'fictional-session';}
  async getItems(limit){const items=JSON.parse(await readFile(this.path,'utf8'));return limit===undefined?items:items.slice(Math.max(0,items.length-limit));}
  async addItems(items){await writeFile(this.path,JSON.stringify([...(await this.getItems()),...items]));}
  async popItem(){const items=await this.getItems();const item=items.pop();await writeFile(this.path,JSON.stringify(items));return item;}
  async clearSession(){await writeFile(this.path,'[]');}
}
function pairMatches(items,effects){
  const calls=items.filter(i=>i.type==='function_call'&&i.name==='record_marker');
  const results=items.filter(i=>i.type==='function_call_result'&&i.name==='record_marker');
  return calls.length===effects.length&&results.length===effects.length&&effects.every((id,i)=>{
    const c=calls[i],r=results[i];
    return c&&r&&c.callId===r.callId&&c.status==='completed'&&r.status==='completed'&&
      c.arguments===JSON.stringify({id})&&r.output?.type==='text'&&r.output.text===`ack:${id}`;
  })&&new Set(calls.map(c=>c.callId)).size===calls.length;
}

const digest=value=>createHash('sha256').update(value,'utf8').digest('hex');
const receiptTool=fileURLToPath(new URL('../../session_effect_receipt.py',import.meta.url));
async function pinnedLedger(root,effects){
  const contract={schema:'handoffcut.session-effect.v1',session_id:'fixture-session',
    checkpoint_id:'first-run',effects:effects.map((id,i)=>({
      // The scripted receiver independently knows this fixture's call IDs.
      call_id:`call_${i+1}`,tool_name:'record_marker',
      arguments_sha256:digest(JSON.stringify({id})),result_sha256:digest(`ack:${id}`)
    }))};
  const text=JSON.stringify(contract);
  const path=join(root,'effect-contract.json');
  await writeFile(path,text,{flag:'wx'});
  return {path,pin:digest(text)};
}
async function independentReceipt(root,contract,items,label){
  const path=join(root,`capture-${label}.json`);
  await writeFile(path,JSON.stringify({session_id:'fixture-session',checkpoint_id:'first-run',
    capture_complete:true,items}),{flag:'wx'});
  const result=spawnSync(process.env.PYTHON??'python',['-S','-B',receiptTool,contract.path,path,
    '--require-contract-sha256',contract.pin],{encoding:'utf8',timeout:30000});
  if(result.status!==0&&result.status!==1)throw new Error('independent effect review unavailable');
  const report=JSON.parse(result.stdout);
  if(report.matches!==(result.status===0)||report.dispatch_authorized!==false||report.replay_authorized!==false)
    throw new Error('unexpected effect review');
  return report.matches;
}

async function scenario(backend,stopAt,requestedEffects,gate) {
  const root=await mkdtemp(join(tmpdir(),'fictional-stop-session-'));
  const path=join(root,'session.json');
  try{
    let session=backend==='memory'?new MemorySession():new FileSession(path);
    if(backend==='file')await session.clearSession();
    const stop=new AbortController();
    const ledger=[];
    let n=0;
    const scripted={
      async *getStreamedResponse(request) {
        n++;
        if(n===stopAt){stop.abort();request.signal.throwIfAborted();}
        yield completed(n<=requestedEffects?[call(n)]:[msg],n);
      }
    };
    const marker=tool({name:'record_marker',description:'Write a fictional marker to a local array.',
      parameters:z.object({id:z.string()}),execute:async ({id})=>{ledger.push(id);return `ack:${id}`;}});
    const agent=new Agent({name:'offline-fixture',model:scripted,tools:[marker]});
    const first=await run(agent,'Record requested fictional markers.',{session,stream:true,signal:stop.signal});
    await first.completed;
    if(backend==='file')session=new FileSession(path);
    const priorEffects=[...ledger];
    const contract=await pinnedLedger(root,priorEffects);
    const saved=await session.getItems();
    const savedMatches=await independentReceipt(root,contract,saved,'stored');
    if(savedMatches!==pairMatches(saved,priorEffects))throw new Error('fixture review disagreement');
    let received=null, secondCalls=0;
    // Deliberately scripted risky follow-up for the two after-effect
    // scenarios; not a prediction of what any live model would do.
    const secondModel={async *getStreamedResponse(request){
      secondCalls++;
      if(secondCalls===1){
        received=structuredClone(request.input);
        if(stopAt>1&&stopAt<=requestedEffects+1&&!received.some(i=>i.type==='function_call'&&i.name==='record_marker'))
          {yield completed([call(1,'repeat')],100);return;}
      }
      yield completed([msg],100+secondCalls);
    }};
    if(!gate||savedMatches){
      const secondAgent=new Agent({name:'viewer',model:secondModel,tools:[marker]});
      const second=await run(secondAgent,'What was recorded?',{session,stream:true});
      await second.completed;
    }
    const nextMatches=received===null?null:await independentReceipt(root,contract,received,'next');
    if(received!==null&&nextMatches!==pairMatches(received,priorEffects))throw new Error('next-request review disagreement');
    return {backend,stopAt,requestedEffects,gate,firstEffects:priorEffects.length,
      persistedPairCount:saved.filter(i=>i.type==='function_call_result').length,
      savedMatches,nextRequestMatches:nextMatches,
      followupModelCalls:secondCalls,duplicateEffects:ledger.length-new Set(ledger).size};
  }finally{await rm(root,{recursive:true,force:true});}
}

const rows=[];
for(const backend of ['memory','file'])for(const [at,count] of [[1,1],[2,1],[3,2],[99,2]])
  for(const gate of [false,true]) rows.push(await scenario(backend,at,count,gate));
const lost=rows.filter(x=>!x.savedMatches);
const rejected=lost.filter(x=>x.gate&&x.followupModelCalls===0);
const duplicates=lost.filter(x=>!x.gate&&x.duplicateEffects===1&&x.nextRequestMatches===false);
if(rows.length!==16||lost.length!==8||rejected.length!==4||duplicates.length!==4||
    rows.filter(x=>x.savedMatches).some(x=>x.nextRequestMatches!==true||x.duplicateEffects!==0))
  throw new Error('unexpected stop-session boundary');
console.log(JSON.stringify({cases:rows.length,lostCases:lost.length,blockedBeforeFollowup:rejected.length,
  scriptedDuplicateCases:duplicates.length,rows},null,2));
