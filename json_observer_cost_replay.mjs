import {FallbackEncoder,observeJSONRequestBody} from './node_modules/openai/internal/request-options.mjs';
import {VERSION} from 'openai/version';
import {performance} from 'node:perf_hooks';
import {createHash} from 'node:crypto';
const sha=s=>createHash('sha256').update(s).digest('hex');
const median=x=>[...x].sort((a,b)=>a-b)[Math.floor(x.length/2)];
const rows=[];
for(const count of [16,128,512]){
 const body={model:'fixture',stream:true,items:Array.from({length:count},(_,i)=>({id:i,text:'example'.repeat(100),nested:{labels:[i,i+1],status:true}}))};
 const expected=JSON.stringify(body);let invocations=0,completions=0;
 const observer={value(){invocations++;return undefined},complete(){completions++}};
 function run(observed,n){
   const dispose=observed?observeJSONRequestBody(body,observer):()=>{};
   try{
     const start=performance.now();let encoded;
     for(let i=0;i<n;i++)encoded=FallbackEncoder({headers:{},body}).body;
     const ms=performance.now()-start;
     if(encoded!==expected)throw Error('encoded bytes differ');
     return ms/n;
   }finally{dispose();}
 }
 run(false,10);run(true,10);invocations=0;completions=0;
 const samples={unobserved:[],observed:[]};
 for(let i=0;i<5;i++)for(const route of i%2?['observed','unobserved']:['unobserved','observed']){
   samples[route].push(run(route==='observed',30));
 }
 rows.push({items:count,encoded_bytes:Buffer.byteLength(expected),encoded_sha256:sha(expected),observed_calls:completions,observer_callbacks:invocations,
   median_ms:Object.fromEntries(Object.entries(samples).map(([k,v])=>[k,median(v)]))});
}
console.log(JSON.stringify({sdk:VERSION,node:process.version,rows},null,2));
