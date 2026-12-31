import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {compareTree,projectPlainGraph} from './json-reference-tree-receipt.mjs';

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
