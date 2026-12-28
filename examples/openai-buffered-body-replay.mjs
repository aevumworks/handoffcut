// Actual SDK, native Response text reader, independent fixed body; no network.
import OpenAI from "openai";
import {VERSION} from "openai/version";
if(VERSION!=="7.82.1")throw new Error("SDK version mismatch");
import {createHash} from "node:crypto";
import {reviewBufferedBody} from "../buffered-body-receipt.mjs";
const hash=text=>createHash("sha256").update(text,"utf8").digest("hex");
const expected=JSON.stringify({id:"resp_fixture",object:"response",created_at:1,model:"fixture",
  status:"completed",output:[],parallel_tool_calls:false,tool_choice:"none",tools:[]});

async function trial(kind){
  const original=new AbortController(),replacement=new AbortController();
  const started=Promise.withResolvers(),finished=Promise.withResolvers();
  let actualSignal,send,requests=0,reader=null,digest=null;
  const client=new OpenAI({apiKey:"fixture",baseURL:"https://fixture.invalid/v1/",maxRetries:0,timeout:2000,
    fetch:async (_,{signal})=>{
      requests++;actualSignal=signal;
      const stream=new ReadableStream({start(c){
        if(signal)signal.addEventListener("abort",()=>c.error(signal.reason),{once:true});
        send=()=>{c.enqueue(new TextEncoder().encode(expected));c.close();};
      }});
      const r=new Response(stream,{headers:{"content-type":"application/json"}});
      const read=r.text.bind(r);
      r.text=async()=>{
        started.resolve();
        try{const text=await read();reader="complete";digest=hash(text);return text;}
        catch(error){reader="failed";throw error;}
        finally{finished.resolve();}
      };
      return r;
    }});
  const options={signal:original.signal};
  if(kind==="stale_original"||kind==="actual_replacement")options.fetchOptions={signal:replacement.signal};
  const pending=Promise.resolve(client.responses.create({model:"fixture",input:"offline",stream:false},options))
    .then(value=>({sdk:"returned",exact:value.id==="resp_fixture"}),_=>({sdk:"rejected",exact:false}));
  await started.promise;
  if(kind==="stale_original"||kind==="ordinary_abort")original.abort(new Error("fixture cancellation"));
  if(kind==="actual_replacement")replacement.abort(new Error("fixture replacement cancellation"));
  await new Promise(setImmediate);
  if(!actualSignal?.aborted)send();
  const outcome=await pending;await finished.promise;
  const verdict=reviewBufferedBody(hash(expected),{reader,digest,transportAborted:!!actualSignal?.aborted,sdk:outcome.sdk});
  if(requests!==1)throw new Error("unexpected request count");
  return {case:kind,requests,...verdict,sdk_expected_id:outcome.exact};
}

const cases=[];
for(const name of ["normal","stale_original","ordinary_abort","actual_replacement"])cases.push(await trial(name));
const expectedStates=["body-and-sdk-match","body-matches-sdk-rejected","reader-failed","reader-failed"];
if(cases.some((x,i)=>x.settlement!==expectedStates[i]||x.sdk_expected_id!==(i===0)))throw new Error("unexpected native observation");
console.log(JSON.stringify({sdk:VERSION,cases},null,2));
