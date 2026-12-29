import { Agent, MemorySession, run, tool, setTracingDisabled, OpenAIChatCompletionsModel } from '@openai/agents';
import OpenAI from 'openai';
import { z } from 'zod';
import { mkdtemp, writeFile, rm } from 'node:fs/promises';
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
setTracingDisabled(true);

const receipt=fileURLToPath(new URL('../../session_approval_boundary.py',import.meta.url));
function adjacent(messages){
  const pending=new Set();
  for(const m of messages){
    if(pending.size && m.role!=='tool')return false;
    if(m.role==='tool'&&!pending.delete(m.tool_call_id))return false;
    for(const c of m.tool_calls??[]){if(pending.has(c.id))return false;pending.add(c.id);}
  }
  return pending.size===0;
}
async function inspect(root,session,label){
  const data=JSON.stringify(await session.getItems()), path=join(root,label+'.json');
  await writeFile(path,data,{flag:'wx'});
  const digest=createHash('sha256').update(data).digest('hex');
  const r=spawnSync(process.env.PYTHON??'python',['-S','-B',receipt,path,'--require-snapshot-sha256',digest],{encoding:'utf8',timeout:30000});
  if(![0,1].includes(r.status))throw new Error('review unavailable');
  const result=JSON.parse(r.stdout);
  if(result.dispatch_authorized||result.approval_authorized)throw new Error('review is not permission');
  return result.state;
}
async function scenario(mode){
  const root=await mkdtemp(join(tmpdir(),'fictional-approval-'));
  try{
    const requests=[], ledger=[];
    const client=new OpenAI({apiKey:'fictional',baseURL:'https://offline.invalid/v1',maxRetries:0,
      fetch:async(_url,init)=>{
        const body=JSON.parse(init.body), ok=adjacent(body.messages), n=requests.length+1;
        requests.push({adjacent:ok,callPresent:body.messages.some(m=>m.tool_calls?.some(c=>c.id==='call_1'))});
        if(!ok)return new Response(JSON.stringify({error:{message:'fixture adjacency violation',type:'invalid_request_error'}}),
          {status:400,headers:{'content-type':'application/json'}});
        const message=n===1?{role:'assistant',content:null,tool_calls:[{id:'call_1',type:'function',function:{name:'record_marker',arguments:'{"id":"marker"}'}}]}:
          {role:'assistant',content:'Done.'};
        return new Response(JSON.stringify({id:'resp_'+n,object:'chat.completion',created:1,model:'fictional',
          choices:[{index:0,message,finish_reason:n===1?'tool_calls':'stop'}],usage:{prompt_tokens:1,completion_tokens:1,total_tokens:2}}),
          {headers:{'content-type':'application/json'}});
      }});
    const marker=tool({name:'record_marker',description:'Append a fictional local marker.',parameters:z.object({id:z.string()}),
      needsApproval:true,execute:async({id})=>{ledger.push(id);return 'ack:'+id;}});
    const agent=new Agent({name:'fixture',model:new OpenAIChatCompletionsModel(client,'fictional'),tools:[marker]});
    const session=new MemorySession();
    const paused=await run(agent,'First fictional request.',{session});
    if(paused.interruptions.length!==1||ledger.length)throw new Error('fixture did not pause');
    const pausedBoundary=await inspect(root,session,'paused');
    let unsafeNewRequestMissingCall=null;
    if(mode==='new-run'){
      await run(agent,'Second fictional question.',{session});
      unsafeNewRequestMissingCall=!requests.at(-1).callPresent;
    }
    if(mode==='add-input')paused.state.addInput('Second fictional question.');
    paused.state.approve(paused.interruptions[0]); // scripted fixture approval only
    await run(agent,paused.state,{session});
    const resumedBoundary=await inspect(root,session,'resumed');
    let followupStatus=200;
    try{await run(agent,'Third fictional question.',{session});}
    catch(error){if(error.status!==400)throw error;followupStatus=400;}
    return {mode,pausedBoundary,resumedBoundary,unsafeNewRequestMissingCall,followupStatus,requests:requests.length,localEffects:ledger.length};
  }finally{await rm(root,{recursive:true,force:true});}
}
const rows=[];
for(const mode of ['new-run','add-input','defer'])rows.push(await scenario(mode));
const [bad,add,defer]=rows;
if(bad.pausedBoundary!=='pending'||bad.resumedBoundary!=='invalid'||bad.followupStatus!==400||bad.unsafeNewRequestMissingCall!==true||
    [add,defer].some(r=>r.pausedBoundary!=='pending'||r.resumedBoundary!=='settled'||r.followupStatus!==200)||rows.some(r=>r.localEffects!==1))
  throw new Error('unexpected approval boundary');
console.log(JSON.stringify({cases:rows.length,rows},null,2));
