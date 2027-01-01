import {performance} from 'node:perf_hooks';
import assert from 'node:assert/strict';
import {dagBudget} from './json-dag-budget.mjs';
import {projectPlainGraphWithCycles} from './json-reference-tree-receipt.mjs';
const cases=[];
for(const level of [8,12,24]){
 let root={leaf:1};for(let i=0;i<level;i++)root={left:root,right:root};
 const expected=dagBudget(root),times={preflight:[],expand:[]};
 for(let j=0;j<21;j++){
  for(const name of (j%2?['expand','preflight']:['preflight','expand'])){
   const start=performance.now();
   if(name==='preflight')assert.deepEqual(dagBudget(root),expected);
   else if(expected.within_budget)assert.equal(projectPlainGraphWithCycles(root).visited_nodes,expected.expanded_nodes);
   else assert.throws(()=>projectPlainGraphWithCycles(root),RangeError);
   times[name].push(performance.now()-start);
  }
 }
 const median=a=>a.sort((x,y)=>x-y)[Math.floor(a.length/2)];
 cases.push({level,...expected,median_ms:Object.fromEntries(Object.entries(times).map(([k,v])=>[k,median(v)]))});
}
console.log(JSON.stringify({repetitions:21,cases},null,2));
