const {createRequire}=require("node:module");
const localRequire=createRequire(__filename);
const strict=require("node:assert/strict");
async function load(name,mode){return mode==="cjs"?localRequire(name):import(name)}
async function main(){
 const {VERSION}=await import("openai/version");
 if(VERSION!=="7.82.1"||!process.versions.node.startsWith("24."))throw Error("expected pinned SDK and Node24");
 const classifier=(await import("../cancellation-identity-receipt.mjs")).observeCancellation;
 const [cjs,esm]=await Promise.all([load("openai","cjs"),load("openai","esm")]);
 const known=[cjs.OpenAI.APIUserAbortError,esm.OpenAI.APIUserAbortError];
 const output=[];
 for(const provider of ["vertex","bedrock"])for(const clientMode of ["cjs","esm"])for(const providerMode of ["cjs","esm"]){
   const Client=(await load("openai",clientMode)).OpenAI;
   const create=(await load("openai/providers/"+provider,providerMode))[provider];
   for(const scenario of ["abort_during","abort_before","provider_error","success"]){
     const ctl=new AbortController(),reason=new Error("fictional cancel");
     const token=Promise.withResolvers(),entered=Promise.withResolvers();
     let dispatch=0,credentialReads=0;
     const client=new Client({provider:create({
         baseURL:"https://provider.example.invalid/v1",region:"us-east-1",
         tokenProvider:()=>{
           credentialReads++;entered.resolve();
           if(scenario==="abort_during")return token.promise;
           if(scenario==="provider_error")throw new Error("fictional provider failure");
           return "fictional";
         }}),
         maxRetries:0,timeout:1000,fetch:async()=>{
           dispatch++;
           if(scenario!=="success")throw Error("unexpected dispatch");
           return Response.json({id:"fixture",output:[]});
         }});
     if(scenario==="abort_before")ctl.abort(reason);
     const settled=client.responses.create({model:"fixture",input:"fictional"},{signal:ctl.signal})
       .then(value=>({value}),error=>({error}));
     if(scenario==="abort_during"){
       const gate=await Promise.race([entered.promise.then(()=>"entered"),settled.then(()=>"settled")]);
       strict.equal(gate,"entered");ctl.abort(reason);
     }
     let record;
     try{
       const r=await settled;
       const cancelled=scenario.startsWith("abort");
       const local=r.error instanceof Client.APIUserAbortError;
       const assessed=classifier(r.error,{signal:ctl.signal,knownAbortClasses:known,coverageComplete:true,dispatchCount:dispatch});
       strict.equal(credentialReads,scenario==="abort_before"?0:1);
       strict.equal(dispatch,scenario==="success"?1:0);
       strict.equal(!!r.error,scenario!=="success");
       strict.equal(local,cancelled&&clientMode===providerMode);
       strict.equal(assessed.kind,cancelled?"observed_pre_dispatch_cancel":"unclassified");
       strict.equal(assessed.retry_authorized,false);
       record={provider,clientMode,providerMode,scenario,local_instanceof:local,
         cause_equal:r.error?.cause===reason,credential_reads:credentialReads,dispatch,...assessed};
       output.push(record);
     }finally{token.resolve("fictional");}
   }
 }
 const ctl=new AbortController(),reason=new Error("fixture"),e=new known[0]();
 Object.defineProperty(e,"cause",{value:reason});
 ctl.abort(reason);
 const fake=new Error("lookalike");fake.name="APIUserAbortError";fake.cause=reason;
 const wrong=new known[0]();Object.defineProperty(wrong,"cause",{value:new Error("other")});
 const getter=new known[0]();let getterCalled=false;Object.defineProperty(getter,"cause",{get(){getterCalled=true;return reason;}});
 const o={signal:ctl.signal,knownAbortClasses:known,coverageComplete:true,dispatchCount:0};
 const negatives=[
   ["name_only",fake,o,"unclassified"],["wrong_cause",wrong,o,"unclassified"],["cause_getter",getter,o,"unclassified"],
   ["signal_not_aborted",e,{...o,signal:new AbortController().signal},"unclassified"],
   ["incomplete",e,{...o,coverageComplete:false},"capture_incomplete"],["dispatch",e,{...o,dispatchCount:1},"cancel_with_dispatch_observed"]];
 const controls=negatives.map(([name,err,ctx,want])=>{const r=classifier(err,ctx);strict.equal(r.kind,want);strict.equal(r.retry_authorized,false);return {name,...r}});
 strict.equal(getterCalled,false);
 console.log(JSON.stringify({rows:output,controls},null,2));
}
main().catch(e=>{console.error(e);process.exitCode=1});
