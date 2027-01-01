import {test} from 'node:test';
import assert from 'node:assert/strict';
import {dagBudget} from './json-dag-budget.mjs';
import {projectPlainGraphWithCycles} from './json-reference-tree-receipt.mjs';
test('small shared DAGs agree with actual independent expansion counts',()=>{
 let seed=117;const next=n=>(seed=(Math.imul(seed,1664525)+1013904223)>>>0)%n;
 for(let round=0;round<500;round++){
  const pool=[null,3,'memo',true];
  for(let i=0;i<10;i++){
   const a=pool[next(pool.length)],b=pool[next(pool.length)];
   pool.push(next(2)?[a,b]:{alpha:a,beta:b});
  }
  const root=pool.at(-1);
  const approved=projectPlainGraphWithCycles(root);
  const r=dagBudget(root);
  assert.equal(r.expanded_nodes,approved.visited_nodes);
  assert.equal(r.within_budget,true);
 }
});
test('exponential sharing stops at a count bound without expanding values',()=>{
 let root={leaf:1};for(let i=0;i<24;i++)root={left:root,right:root};
 const r=dagBudget(root);
 assert.deepEqual(r,{within_budget:false,expanded_nodes:null,expanded_nodes_at_least:8193,max_depth:25,unique_objects:25,unique_edges:49});
 assert.throws(()=>projectPlainGraphWithCycles(root),RangeError);
 const tiny=dagBudget({a:1,b:2},{limit:3});assert.equal(tiny.expanded_nodes,3);assert.equal(tiny.within_budget,true);
 assert.equal(dagBudget({a:[1]},{maxDepth:1}).within_budget,false);
});
test('actual cycles, sparse arrays and accessors are unavailable',()=>{
 const x={};x.self=x;assert.throws(()=>dagBudget(x),/acyclic/);
 assert.throws(()=>dagBudget([,1]),/dense/);
 let reads=0; const obj={get value(){reads++;return 3;}};
 assert.throws(()=>dagBudget(obj),/descriptors/);assert.equal(reads,0);
});
