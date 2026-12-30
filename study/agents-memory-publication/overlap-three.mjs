import { Agent, MemorySession, run, setTracingDisabled } from '@openai/agents';
import { assistantMessage, modelResponder, ScriptedModel } from '@openai/agents/testing';
setTracingDisabled(true);
function deferred(){let resolve;const promise=new Promise(r=>resolve=r);return {promise,resolve};}
const text=({content})=>typeof content==='string'?content:content.map(p=>p.text).join('');
function entries(items){return items.flatMap(item=>item.type==='compaction'?JSON.parse(item.encrypted_content):[text(item)]);}
const deadline=(promise)=>{let timer;return Promise.race([promise,new Promise((_,rej)=>timer=setTimeout(()=>rej(Error('local fixture timeout')),10000))]).finally(()=>clearTimeout(timer));};
const ids=['A','B','C'];
async function scenario(mask,order,serial){
 const session=new MemorySession();
 const starts=Object.fromEntries(ids.map(id=>[id,deferred()]));
 const releases=Object.fromEntries(ids.map(id=>[id,deferred()]));
 const seen={};
 let receiver;
 const model=new ScriptedModel(ids.map(()=>modelResponder(async({request})=>{
  const visible=entries(request.input);
  const id=visible.at(-1).slice(-1);
  if(!ids.includes(id)||seen[id])throw Error('unexpected fixture input');
  seen[id]=visible;starts[id].resolve();await releases[id].promise;
  return [...((mask&(1<<ids.indexOf(id)))?[{type:'compaction',encrypted_content:JSON.stringify(visible)}]:[]),assistantMessage('ack-'+id)];
 })));
 const agent=new Agent({name:'synthetic',model,modelSettings:{contextManagement:[{type:'compaction',compactThreshold:1000}]}});
 const promises={};
 function start(id){promises[id]=run(agent,'turn-'+id,{session});}
 if(serial){for(const id of order){start(id);await deadline(starts[id].promise);releases[id].resolve();await deadline(promises[id]);}}
 else{for(const id of ids){start(id);await deadline(starts[id].promise);}for(const id of order){releases[id].resolve();await deadline(promises[id]);}}
 const stored=entries(await session.getItems());
 const result=await run(new Agent({name:'observer',model:new ScriptedModel([modelResponder(async({request})=>{receiver=entries(request.input);return [assistantMessage('observer-ack')];})])}),'observe',{session});
 const expected=order.flatMap(id=>['turn-'+id,'ack-'+id]);
 return {mask,order,serial,seen,stored,receiver,expected,answers:await Promise.all(order.map(id=>promises[id].then(r=>r.finalOutput))),receiverAnswer:result.finalOutput};
}
const rows=[];
for(const serial of [false,true])for(let mask=0;mask<8;mask++)for(const order of ['ABC','ACB','BAC','BCA','CAB','CBA'])rows.push(await scenario(mask,[...order],serial));
console.log(JSON.stringify(rows));
