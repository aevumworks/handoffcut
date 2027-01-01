import {test} from 'node:test';
import assert from 'node:assert/strict';
import {dagJsonBudget} from './json-dag-budget.mjs';
test('native JSON UTF8 bytes match escapes, lone surrogates, numbers, and Unicode keys',()=>{
 const samples=[null,true,false,-0,1.25,1e-7,1e21,Number.MAX_VALUE,'','a"\\\n\t\x00\x1f','汉字','𠀀🌙','\ud800','\udc00','é\u0301'];
 for(const v of samples)for(const g of [v,[v,v],{'键"\n':v,'𠀀':v}]){
  const n=Buffer.byteLength(JSON.stringify(g),'utf8');
  const exact=dagJsonBudget(g,{maxBytes:n});assert.equal(exact.minified_utf8_bytes,n);assert.ok(exact.within_budget);
  if(n>1){const tooSmall=dagJsonBudget(g,{maxBytes:n-1});assert.equal(tooSmall.minified_utf8_bytes,null);assert.equal(tooSmall.minified_utf8_bytes_at_least,n);assert.equal(tooSmall.within_budget,false);}
 }
});
test('500 seeded plain DAGs have exactly the actual native serialization length',()=>{
 let seed=391;const next=n=>(seed=(Math.imul(seed,1664525)+1013904223)>>>0)%n;
 for(let i=0;i<500;i++){
  const pool=[null,5,-0,'𠀀','"\n','\ud800',true,'é'];
  for(let j=0;j<9;j++){
   const a=pool[next(pool.length)],b=pool[next(pool.length)];
   pool.push(next(3)?[a,b]:{'输入':a,'b"':b});
  }
  const g=pool.at(-1),actual=Buffer.byteLength(JSON.stringify(g));
  const r=dagJsonBudget(g);
  assert.equal(r.minified_utf8_bytes,actual);
  assert.equal(r.within_budget,true);
 }
});
test('byte limits saturate independently of node count without building expanded text',()=>{
 const shared={text:'汉'.repeat(1024)};
 const root=Array(1000).fill(shared);
 const r=dagJsonBudget(root,{maxBytes:4096});
 assert.equal(r.expanded_nodes,2001);assert.equal(r.minified_utf8_bytes,null);
 assert.equal(r.minified_utf8_bytes_at_least,4097);assert.equal(r.within_budget,false);
 const custom={a:1};Object.defineProperty(custom,'toJSON',{value:()=>({a:2})});
 assert.throws(()=>dagJsonBudget(custom),/custom serialization/);
});
