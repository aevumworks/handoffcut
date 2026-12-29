import OpenAI from "openai";
import {VERSION} from "openai/version";
if(VERSION!=="7.82.1"||!process.versions.node.startsWith("24."))throw Error("expected installed SDK");
const native=globalThis.setTimeout;
const endpoints={file:(c,o)=>c.vectorStores.files.poll("vs-fixture","file-fixture",o),batch:(c,o)=>c.vectorStores.fileBatches.poll("vs-fixture","batch-fixture",o)};
const scenarios=[["increasing",[10,40,90],undefined],["decreasing",[90,40,10],undefined],["constant",[40,40,40],undefined],["explicit",[10,40,90],25]];
async function trial(kind,name,hints,opt){
  const waits=[],requests=[],c=new OpenAI({apiKey:"fictional",baseURL:"https://example.invalid/v1",maxRetries:0,fetch:async(_url,init)=>{
    const i=requests.length; if(i>=4||init.method!=="GET")throw Error("unexpected request");
    requests.push(new Headers(init.headers).get("x-stainless-custom-poll-interval"));
    return new Response(JSON.stringify({id:"fixture",status:i<3?"in_progress":"completed"}),{status:200,headers:{"content-type":"application/json","openai-poll-after-ms":String(hints[i%3])}});
  }});
  globalThis.setTimeout=function(fn,delay,...args){
    const handle=native(fn,delay,...args);
    if(new Error().stack.includes("sleepUntilAborted"))waits.push({requested:delay,native:handle._idleTimeout});
    return handle;
  };
  try{
    const r=await endpoints[kind](c,{pollIntervalMs:opt,signal:new AbortController().signal});
    if(r.status!=="completed"||requests.length!==4||waits.length!==3)throw Error(JSON.stringify({status:r.status,requests,waits}));
  }finally{globalThis.setTimeout=native;}
  return {kind,name,hints,explicit:opt??null,requests,waits};
}
const out=[];
for(const kind of Object.keys(endpoints))for(const [name,hints,opt] of scenarios)out.push(await trial(kind,name,hints,opt));
console.log(JSON.stringify(out,null,2));
