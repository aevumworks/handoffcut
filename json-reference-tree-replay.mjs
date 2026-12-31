import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import {compareTree,projectPlainGraph} from './json-reference-tree-receipt.mjs';

const SOURCE='523112881e7d4800db6b57b48b6b1b757439254524fa06b2162378df5f3241d0';
const path=process.argv[2];
if(!path||createHash('sha256').update(await readFile(path)).digest('hex')!==SOURCE)
  throw new Error('pinned reviewed serializer required');
const {safeJsonStringify}=await import(pathToFileURL(resolve(path)).href);

const leaves=[()=>({value:0}),()=>({value:null}),()=>[false,'[Circular]'],()=>({nested:{v:'value'}})];
const shapes=[
  slots=>Object.fromEntries(slots.map((v,i)=>['item'+i,v])),
  slots=>[...slots],
  slots=>({rows:slots.map(v=>({result:v}))}),
];
const rows=[];
function check(name,source,expected){
  const native=compareTree(expected,JSON.parse(safeJsonStringify(source)));
  const control=compareTree(expected,projectPlainGraph(source));
  if(!control.matched)throw new Error('projection does not match independent fixture');
  rows.push({name,native,control});
}
for(let i=0;i<leaves.length;i++)for(let j=0;j<shapes.length;j++)for(let n=1;n<=4;n++){
  const make=leaves[i],shape=shapes[j];
  const shared=make();
  const expected=shape(Array.from({length:n},()=>make()));
  check(`shared-${i}-${j}-${n}`,shape(Array(n).fill(shared)),expected);
  check(`copies-${i}-${j}-${n}`,shape(Array.from({length:n},()=>make())),expected);
}
const circular={value:7};
circular.self=circular;
check('self-cycle',circular,{value:7,self:'[Circular]'});
check('shared-cycle-sibling',{a:circular,b:circular},{
  a:{value:7,self:'[Circular]'},b:{value:7,self:'[Circular]'}
});
const ancestor={label:'root',items:[]};ancestor.items.push(ancestor);
check('root-backedge',ancestor,{label:'root',items:['[Circular]']});
check('literal-marker',{note:'[Circular]'},{note:'[Circular]'});
const summary={cases:rows.length,native_matches:rows.filter(r=>r.native.matched).length,
  control_matches:rows.filter(r=>r.control.matched).length,
  native_different_paths:rows.reduce((n,r)=>n+r.native.differences.length,0)};
console.log(JSON.stringify({source_sha256:SOURCE,summary,rows},null,2));
