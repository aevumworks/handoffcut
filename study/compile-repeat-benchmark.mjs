import assert from 'node:assert/strict';import {performance} from 'node:perf_hooks';import {pathToFileURL} from 'node:url';import {resolve} from 'node:path';import {createHash} from 'node:crypto';
if(process.argv.length!==3)throw Error('usage: node study/compile-repeat-benchmark.mjs /path/to/trusted-baseline/core.mjs');
const old=await import(pathToFileURL(resolve(process.argv[2])));
const candidate=await import('../core.mjs');
const fields=Array.from({length:10},(_,i)=>'f'+i)
const workload=(n,bits,overlap=false)=>({costs:Object.fromEntries(fields.map(k=>[k,1])),cases:Array.from({length:n},(_,i)=>{
 const x=i%2**bits,a=((x.toString(2).split('1').length-1)%2?'a':'b');
 return {id:String(i),handoff:'resume',facts:Object.fromEntries(fields.map((k,j)=>[k,String((x>>j)&1)])),allow:overlap?[a,'shared-'+(Math.floor(i/2**bits)%2)]:[a]};
})});
for(const [n,bits,overlap] of [[4096,6,false],[4096,8,false],[4096,10,false],[1024,10,false],[4096,6,true]]){
 const data=workload(n,bits,overlap); const times=[[],[]];let report;
 for(let i=0;i<3;i++)for(const k of i%2?[1,0]:[0,1]){const t=performance.now(),p=(k?candidate:old).compile(data);times[k].push(performance.now()-t);const json=JSON.stringify(p);if(report!==undefined)assert.equal(json,report);else report=json;}
 const med=times.map(x=>x.sort((a,b)=>a-b)[1]); console.log(JSON.stringify({n,bits,overlap,old_ms:med[0],new_ms:med[1],speedup:med[0]/med[1],digest:createHash('sha256').update(report).digest('hex')}));
}
