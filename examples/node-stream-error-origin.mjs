import OpenAI from 'openai';
import {createRequire} from 'node:module';
import {readFileSync} from 'node:fs';
import {dirname,join} from 'node:path';
import {classify} from '../stream_error_policy.mjs';
const req=createRequire(import.meta.url);
const packagePath=join(dirname(req.resolve('openai')),'package.json');
const version=JSON.parse(readFileSync(packagePath)).version;
if(version!=='7.82.1')throw Error('SDK pin');
const cases=[];
const chunk={id:'fixture',object:'chat.completion.chunk',created:0,model:'fixture',choices:[{index:0,delta:{content:'fictional output'},finish_reason:null}]};
for(const t of [
 {name:'http_500',status:500,type:'server_error',prefix:false,committed:0,approved:true,effects:'none_confirmed'},
 {name:'http_429',status:429,type:'rate_limit_error',prefix:false,committed:0,approved:true,effects:'none_confirmed'},
 {name:'http_400',status:400,type:'invalid_request_error',prefix:false,committed:0,approved:true,effects:'none_confirmed'},
 {name:'sse_before_output',status:200,type:'server_error',prefix:false,committed:0,approved:true,effects:'none_confirmed'},
 {name:'sse_after_buffered_output',status:200,type:'server_error',prefix:true,committed:0,approved:true,effects:'none_confirmed'},
 {name:'sse_after_committed_output',status:200,type:'server_error',prefix:true,committed:1,approved:true,effects:'none_confirmed'},
 {name:'sse_unknown_effects',status:200,type:'server_error',prefix:false,committed:0,approved:true,effects:'unknown'},
 {name:'sse_unapproved_retry',status:200,type:'server_error',prefix:false,committed:0,approved:false,effects:'none_confirmed'},
 {name:'sse_unknown_type',status:200,type:'fictional_other',prefix:false,committed:0,approved:true,effects:'none_confirmed'},
 {name:'sse_rate_limit',status:200,type:'rate_limit_error',prefix:false,committed:0,approved:true,effects:'none_confirmed'},
 {name:'sse_named_error',status:200,type:'server_error',named:true,prefix:false,committed:0,approved:true,effects:'none_confirmed'},
]){
 let fetchCalls=0,received=0,caught=null;
 const error={message:'fictional failure',type:t.type,code:null};
 const body=t.status===200?(t.prefix?'data: '+JSON.stringify(chunk)+'\n\n':'')+
    (t.named?'event: error\n':'')+'data: '+JSON.stringify({error})+'\n\n':JSON.stringify({error});
 const client=new OpenAI({apiKey:'fixture',maxRetries:0,fetch:async()=>{fetchCalls++;return new Response(body,{status:t.status,headers:{'content-type':t.status===200?'text/event-stream':'application/json'}})}});
 try{const stream=await client.chat.completions.create({model:'fixture',messages:[{role:'user',content:'fixture'}],stream:true});for await(const c of stream){if(c.choices[0]?.delta?.content)received++;}}
 catch(e){caught=e;}
 if(!caught||fetchCalls!==1)throw Error('unexpected SDK outcome '+t.name);
 const o={http_status:t.status,error_status:caught.status??null,error_type:caught.type??null,phase:t.status===200?'stream':'http',
    received_chunks:received,committed_chunks:t.committed,replay_authorized:t.approved,effect_state:t.effects};
 cases.push({name:t.name,error_class:caught.constructor.name,fetch_calls:fetchCalls,observation:o,decision:classify(o)});
}
console.log(JSON.stringify({sdk:version,external_network_called:false,cases},null,2));
