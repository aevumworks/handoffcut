import OpenAI from "openai";
import {VERSION} from "openai/version";
if(VERSION!=="7.82.1"||!process.versions.node.startsWith("24."))throw Error("expected pinned SDK and Node 24");
import {observePollInterval} from "../poll-interval-receipt.mjs";
const MAX=2147483647;
const real=globalThis.setTimeout;
const endpoints={
  run:(c,o)=>c.beta.threads.runs.poll("run-fixture",{thread_id:"thread-fixture"},o),
  file:(c,o)=>c.vectorStores.files.poll("vs-fixture","file-fixture",o),
  batch:(c,o)=>c.vectorStores.fileBatches.poll("vs-fixture","batch-fixture",o)
};
function repr(v){return v===undefined?null:String(v)}
async function trial(endpoint,name,interval,hint,guard){
  const controller=new AbortController(),timers=[],headers=[];
  let calls=0,terminal;
  const c=new OpenAI({apiKey:"fictional",baseURL:"https://example.invalid/v1",maxRetries:0,fetch:async(_url,init)=>{
    calls++;
    headers.push(new Headers(init.headers).get("x-stainless-custom-poll-interval"));
    const status=calls===1?(endpoint==="run"?"queued":"in_progress"):"completed";
    return new Response(JSON.stringify({id:"fixture",status}),{status:200,headers:{"content-type":"application/json",...(hint===undefined?{}:{"openai-poll-after-ms":String(hint)})}});
  }});
  const effective=guard&&interval>MAX?undefined:interval;
  globalThis.setTimeout=function(fn,delay,...args){
    const handle=real(fn,delay,...args);
    // Record only the actual SDK abortable polling timer, not request timeout.
    if(new Error().stack.includes("sleepUntilAborted")){
      timers.push({requested:repr(delay),native_ms:handle._idleTimeout});
      if(delay===MAX||delay===5000)queueMicrotask(()=>controller.abort("fictional cut"));
    }
    return handle;
  };
  try{
    const r=await endpoints[endpoint](c,{pollIntervalMs:effective,signal:controller.signal});
    terminal=r.status;
  }catch(e){if(e instanceof OpenAI.APIUserAbortError)terminal="aborted";else throw e;}
  finally{globalThis.setTimeout=real;}
  return {endpoint,name,guard,headers,timers,calls,terminal};
}
const cases=[["infinity",Infinity,7],["max_plus_one",MAX+1,7],["monthly",2592000000,7],["max",MAX,7],["zero",0,7],["nan",NaN,7],["overflow_no_hint",Infinity,undefined]];
const rows=[];
for(const endpoint of Object.keys(endpoints))for(const [name,v,hint] of cases)for(const guard of [false,true]){
  const row=await trial(endpoint,name,v,hint,guard);
  if(row.timers.length!==1)throw Error(JSON.stringify(row));
  const overflow=v>MAX;
  const receipt=observePollInterval({...row.timers[0],forwarded:row.headers[0]});
  const expectedTimer=guard&&overflow?(hint??5000):v===MAX?MAX:overflow||v===0?1:hint;
  const expectedHeader=guard&&overflow?null:String(v);
  const expectedAbort=expectedTimer===MAX||expectedTimer===5000;
  if(row.timers[0].native_ms!==expectedTimer||row.headers.some(h=>h!==expectedHeader)||
      row.calls!==(expectedAbort?1:2)||row.terminal!==(expectedAbort?"aborted":"completed")||
      receipt.overflow_to_minimum!==(!guard&&overflow)||receipt.polling_authorized)
    throw Error(JSON.stringify(row));
  rows.push({...row,receipt});
}
console.log(JSON.stringify({public_helper_calls:rows.length,mock_requests:rows.reduce((n,r)=>n+r.calls,0),rows},null,2));
