import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {compareTree,projectPlainGraph,projectPlainGraphWithCycles} from './json-reference-tree-receipt.mjs';

test('shared siblings retain values while actual ancestors mark cycles',()=>{
  const leaf={value:['[Circular]',null]};
  assert.deepEqual(projectPlainGraph({a:leaf,b:leaf}),{a:{value:['[Circular]',null]},b:{value:['[Circular]',null]}});
  leaf.self=leaf;
  assert.deepEqual(projectPlainGraph({a:leaf,b:leaf}),{
    a:{value:['[Circular]',null],self:'[Circular]'},
    b:{value:['[Circular]',null],self:'[Circular]'},
  });
});
test('literal marker is not the same as a lost structured value',()=>{
  assert.equal(compareTree({text:'[Circular]'},{text:'[Circular]'}).matched,true);
  assert.deepEqual(compareTree({a:{text:'[Circular]'}},{a:'[Circular]'}).differences,[{path:['a'],reason:'type'}]);
});
test('rosters distinguish missing null, array index, and new keys',()=>{
  const r=compareTree({a:null,b:[1,2]},{b:[1],c:null});
  assert.deepEqual(r.differences,[{path:['a'],reason:'missing'},{path:['b',1],reason:'missing'},{path:['c'],reason:'extra'}]);
  assert.throws(()=>projectPlainGraph(new Date(0)),TypeError);
  assert.throws(()=>projectPlainGraph(Array(8192).fill(0)),RangeError);
});
test('archived native matrix distinguishes copies and shared siblings',async()=>{
  const r=JSON.parse(await readFile(new URL('./json-reference-tree-observed.json',import.meta.url),'utf8'));
  assert.deepEqual(r.summary,{cases:100,native_matches:63,control_matches:100,native_different_paths:73});
  assert.equal(r.rows.filter(x=>x.name.startsWith('copies-')&&!x.native.matched).length,0);
  assert.equal(r.rows.find(x=>x.name==='self-cycle').native.matched,true);
  assert.equal(r.rows.find(x=>x.name==='shared-cycle-sibling').native.matched,false);
  assert.equal(r.rows.find(x=>x.name==='literal-marker').native.matched,true);
});

test('cycle ledger distinguishes true backedges from literal marker strings and shared values',()=>{
  const root={literal:'[Circular]'};
  const child={parent:root};
  root['/~']=child;
  root.copy=child;
  const r=projectPlainGraphWithCycles(root);
  assert.deepEqual(r.tree,projectPlainGraph(root));
  assert.deepEqual(r.cycles,[
    {path:['/~','parent'],ancestor:[]},
    {path:['copy','parent'],ancestor:[]},
  ]);
  assert.deepEqual(projectPlainGraphWithCycles({literal:'[Circular]'}).cycles,[]);
  const self={};self.self=self;
  assert.deepEqual(projectPlainGraphWithCycles([self,self]).cycles,[
    {path:[0,'self'],ancestor:[0]},
    {path:[1,'self'],ancestor:[1]},
  ]);
  const array=[];array.push(array);
  assert.deepEqual(projectPlainGraphWithCycles(array).cycles,[{path:[0],ancestor:[]}]);
  const empty={};empty['']=empty;
  assert.deepEqual(projectPlainGraphWithCycles(empty).cycles,[{path:[''],ancestor:[]}]);
  const shared={v:1};
  assert.deepEqual(projectPlainGraphWithCycles({'0':shared,other:[shared]}).cycles,[]);
  let graph={v:1};
  for(let i=0;i<14;i++)graph={a:graph,b:graph};
  assert.throws(()=>projectPlainGraphWithCycles(graph),RangeError);
});

test('identical projected JSON trees can refer to different ancestors',()=>{
  const toRoot={value:0,child:{value:1}};
  toRoot.child.back=toRoot;
  const toChild={value:0,child:{value:1}};
  toChild.child.back=toChild.child;
  const literal={value:0,child:{value:1,back:'[Circular]'}};
  const rootReceipt=projectPlainGraphWithCycles(toRoot);
  const childReceipt=projectPlainGraphWithCycles(toChild);
  const literalReceipt=projectPlainGraphWithCycles(literal);
  assert.deepEqual(rootReceipt.tree,childReceipt.tree);
  assert.deepEqual(rootReceipt.tree,literalReceipt.tree);
  assert.deepEqual(rootReceipt.cycles,[{path:['child','back'],ancestor:[]}]);
  assert.deepEqual(childReceipt.cycles,[{path:['child','back'],ancestor:['child']}]);
  assert.deepEqual(literalReceipt.cycles,[]);
  // Exercise the real handoff: serialize both envelopes before comparing.
  const delivered=JSON.parse(JSON.stringify(childReceipt));
  assert.equal(compareTree(rootReceipt.tree,delivered.tree).matched,true);
  assert.equal(compareTree(rootReceipt,delivered).matched,false);
  assert.equal(compareTree(rootReceipt,JSON.parse(JSON.stringify(rootReceipt))).matched,true);
});
