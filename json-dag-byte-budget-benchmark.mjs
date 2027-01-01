import {performance} from 'node:perf_hooks';
import assert from 'node:assert/strict';
import {dagJsonBudget} from './json-dag-budget.mjs';
const shared={text:'汉🌙"\n'.repeat(1024)};
const graph=Array(1000).fill(shared);
const expected=Buffer.byteLength(JSON.stringify(graph),'utf8');
const times={native:[],preflight:[],limited:[]};
for(let i=0;i<21;i++){
 const order=i%2?['native','preflight','limited']:['limited','preflight','native'];
 for(const which of order){
  const start=performance.now();
  if(which==='native')assert.equal(Buffer.byteLength(JSON.stringify(graph)),expected);
  else if(which==='preflight'){
   const r=dagJsonBudget(graph,{maxBytes:32*1024*1024});assert.equal(r.minified_utf8_bytes,expected);assert.ok(r.within_budget);
  }else{
   const r=dagJsonBudget(graph,{maxBytes:4096});assert.equal(r.minified_utf8_bytes_at_least,4097);assert.equal(r.within_budget,false);
  }
  times[which].push(performance.now()-start);
 }
}
console.log(JSON.stringify({repetitions:21,actual_minified_utf8_bytes:expected,expanded_nodes:dagJsonBudget(graph).expanded_nodes,median_ms:Object.fromEntries(Object.entries(times).map(([k,v])=>[k,v.sort((x,y)=>x-y)[10]]))},null,2));
