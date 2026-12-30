import { Agent, MemorySession, run, setTracingDisabled } from '@openai/agents';
import { assistantMessage, modelResponder, ScriptedModel } from '@openai/agents/testing';
setTracingDisabled(true);
function deferred(){let resolve;const promise=new Promise(r=>resolve=r);return {promise,resolve};}
const text=({content})=> typeof content==='string'?content:content.map(p=>p.text).join('');
function entries(items){return items.flatMap(item=>item.type==='compaction'?JSON.parse(item.encrypted_content):[text(item)]);}
const deadline=(promise)=>{let timer;return Promise.race([promise,new Promise((_,rej)=>timer=setTimeout(()=>rej(Error('local fixture timeout')),10000))]).finally(()=>clearTimeout(timer));};
async function scenario({compactA,compactB,order,serial}){
 const session=new MemorySession();
 let aSeen,bSeen,receiver;
 function make(id,compact,started,release,setSeen){
  const model=new ScriptedModel([modelResponder(async ({request})=>{
   const seen=entries(request.input);setSeen(seen);started.resolve();await release.promise;
   return [...(compact?[{type:'compaction',encrypted_content:JSON.stringify(seen)}]:[]),assistantMessage('ack-'+id)];
  })]);
  return new Agent({name:'synthetic-'+id,model,modelSettings:{contextManagement:[{type:'compaction',compactThreshold:1000}]}});
 }
 const sa=deferred(),sb=deferred(),ra=deferred(),rb=deferred();
 const agents={A:make('A',compactA,sa,ra,v=>aSeen=v),B:make('B',compactB,sb,rb,v=>bSeen=v)};
 const signals={A:sa,B:sb},releases={A:ra,B:rb};
 const promises={};
 function start(id){promises[id]=run(agents[id],'turn-'+id,{session});}
 if(serial){
  for(const id of order){start(id);await deadline(signals[id].promise);releases[id].resolve();await deadline(promises[id]);}
 }else{
  start('A');await deadline(sa.promise);start('B');await deadline(sb.promise);
  for(const id of order){releases[id].resolve();await deadline(promises[id]);}
 }
 const stored=entries(await session.getItems());
 const agent=new Agent({name:'receiver',model:new ScriptedModel([modelResponder(async({request})=>{receiver=entries(request.input);return [assistantMessage('receiver-done')];})])});
 const r=await run(agent,'observe',{session});
 const exact= ['turn-A','ack-A','turn-B','ack-B'].every(m=>stored.filter(x=>x===m).length===1);
 const visible=['turn-A','ack-A','turn-B','ack-B'].every(m=>receiver.filter(x=>x===m).length===1);
 return {compactA,compactB,order:order.join(''),serial,aSeen,bSeen,stored,receiver,exact,visible,answers:[(await promises.A).finalOutput,(await promises.B).finalOutput,r.finalOutput]};
}
const rows=[];
for(const serial of [false,true])for(const compactA of [false,true])for(const compactB of [false,true])for(const order of [['A','B'],['B','A']])rows.push(await scenario({compactA,compactB,order,serial}));
console.log(JSON.stringify(rows,null,2));
