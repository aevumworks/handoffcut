/** Reproduce exact joint ceilings on invented review tasks; no model or network. */
import assert from 'node:assert/strict';
import {mkdtempSync,readFileSync,writeFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';

const cli=fileURLToPath(new URL('../cli.mjs',import.meta.url));
const fixture=n=>({costs:{evidence:1},cases:Array.from({length:n},(_,i)=>[
  {id:'present-'+i,trial:'review-present-'+i,handoff:'Review package '+i,
   facts:{evidence:'present'},allow:['accept']},
  {id:'absent-'+i,trial:'review-absent-'+i,handoff:'Review package '+i,
   facts:{evidence:'absent'},allow:['request evidence']}
]).flat()});
const key=(row,retain)=>JSON.stringify([row.handoff,...(retain?[row.facts.evidence]:[])]);
const dir=mkdtempSync(join(tmpdir(),'handoff-独立 domains-'));
try {
  const rows=[];
  for(const n of [32,2048]){
    const data=fixture(n);
    const path=join(dir,'review cases.json'),raw=JSON.stringify(data);
    writeFileSync(path,raw);
    for(const retain of [false,true]){
      const result=spawnSync(process.execPath,[cli,'ceiling',path,...(retain?['evidence']:[])],
        {encoding:'utf8',maxBuffer:8*1024*1024,timeout:30000});
      assert.equal(result.status,retain?0:1,result.stderr);
      assert.equal(readFileSync(path,'utf8'),raw);
      const report=JSON.parse(result.stdout),expected=retain?2*n:n;
      assert.equal(report.optimum,expected);
      assert.equal(report.trials,2*n);
      const policy=new Map(report.policy.map(r=>[key(r,retain),r.action]));
      assert.equal(policy.size,expected);
      const accepted=data.cases.filter(row=>row.allow.includes(policy.get(key(row,retain)))).length;
      assert.equal(accepted,expected);
      rows.push({domains:n,trial_count:2*n,evidence_retained:retain,expected_optimum:expected,
        actual_optimum:report.optimum,independent_policy_correct:accepted,cli_exit:result.status});
    }
  }
  // One connected domain still exceeds the explicit exact-search bound.
  const data=fixture(32);
  for(let i=1;i<32;i++)data.cases.push({id:'bridge-'+i,trial:'review-absent-'+(i-1),
    handoff:'Review package '+i,facts:{evidence:'absent'},allow:['request evidence']});
  const path=join(dir,'connected.json');writeFileSync(path,JSON.stringify(data));
  const unavailable=spawnSync(process.execPath,[cli,'ceiling',path],{encoding:'utf8',timeout:30000});
  assert.equal(unavailable.status,2);assert.match(unavailable.stderr,/one component/);
  console.log(JSON.stringify({trial_ok:true,verdict_count:5,rows,connected_refusal:unavailable.status},null,2));
} finally {
  rmSync(dir,{recursive:true,force:true});
}
