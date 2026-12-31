import {createHash} from 'node:crypto';
import {readFile,writeFile,mkdtemp,rm} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {resolve,join} from 'node:path';
import {tmpdir} from 'node:os';
import {spawnSync} from 'node:child_process';
const SOURCE='523112881e7d4800db6b57b48b6b1b757439254524fa06b2162378df5f3241d0';
const sha=s=>createHash('sha256').update(s).digest('hex');
const path=process.argv[2];
if(!path||sha(await readFile(path))!==SOURCE)throw new Error('reviewed source required');
const {safeJsonStringify}=await import(pathToFileURL(resolve(path)).href);
const shared={v:1};const repeated=[null,false];
const cycle={v:1};cycle.self=cycle;
const cases=[
  ['shared-object',{a:{v:1},b:{v:1}},safeJsonStringify({a:shared,b:shared}),1],
  ['shared-array',{a:[null,false],b:[null,false]},safeJsonStringify({a:repeated,b:repeated}),1],
  ['distinct',{a:{v:1},b:{v:1}},safeJsonStringify({a:{v:1},b:{v:1}}),0],
  ['true-cycle',{v:1,self:'[Circular]'},safeJsonStringify(cycle),0],
  ['shared-cycle',{a:{v:1,self:'[Circular]'},b:{v:1,self:'[Circular]'}},safeJsonStringify({a:cycle,b:cycle}),1],
  ['literal-marker',{v:'[Circular]'},safeJsonStringify({v:'[Circular]'}),0],
  ['literal-large-integer','{"v":9007199254740993}',JSON.stringify(JSON.parse('{"v":9007199254740993}')),1],
  ['explicit-decimal-representation','{"v":1.000}','{"v":1}',0],
  ['missing-null',{a:null},'{}',1],
  ['duplicate-member',{a:1},'{"a":1,"a":2}',2],
  ['stale-pin',{a:1},'{"a":1}',2],
];
const root=await mkdtemp(join(tmpdir(),'json-tree-trial-'));
const a=join(root,'approved plan.json'),b=join(root,'observed values.json');
const rows=[];
try{
 for(const [name,expected,observed,want] of cases){
   const raw=typeof expected==='string'?expected:JSON.stringify(expected);
   await writeFile(a,raw);await writeFile(b,observed);
   const pin=name==='stale-pin'?'0'.repeat(64):sha(raw);
   const run=spawnSync(process.env.PYTHON||'python',['-S','-B',resolve('json_value_tree_file_review.py'),a,b,'--require-approved-sha256',pin],{encoding:'utf8',timeout:15000});
   if(run.status!==want||await readFile(a,'utf8')!==raw||await readFile(b,'utf8')!==observed)
     throw new Error('verdict or source mismatch: '+name);
   const report=want<2?JSON.parse(run.stdout):null;
   rows.push({name,exit:want,differences:report?.differences??null});
 }
}finally{await rm(root,{recursive:true,force:true});}
console.log(JSON.stringify({source_sha256:SOURCE,rows},null,2));
