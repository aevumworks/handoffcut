import assert from 'node:assert/strict';
import test from 'node:test';
import {spawnSync} from 'node:child_process';
import {mkdtempSync,writeFileSync,readFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {choiceReceipt} from '../choice-receipt.mjs';
const e=(index,finish_reason)=>({index,finish_reason});

test('exact per-choice evidence is distinct from ordered arrival or normal stop',()=>{
  const valid=choiceReceipt({expected_choices:2,events:[e(1,null),e(0,null),e(1,'length'),e(0,'stop')]});
  assert.equal(valid.matches_one_finish_contract,true);assert.equal(valid.all_stop,false);
  assert.deepEqual(valid.non_stop_indices,[1]);
  const bad=choiceReceipt({expected_choices:2,events:[e(0,'stop'),e(0,'stop'),e(0,null),e(2,'stop')]});
  assert.deepEqual(bad.missing_finish_evidence,[1]);assert.deepEqual(bad.duplicate_finish_indices,[0]);
  assert.deepEqual(bad.events_after_first_finish,[{event_index:1,choice_index:0},{event_index:2,choice_index:0}]);
  assert.deepEqual(bad.unexpected_choice_events,[{event_index:3,choice_index:2}]);
  assert.equal(bad.matches_one_finish_contract,false);
  assert.throws(()=>choiceReceipt({expected_choices:2,events:[{index:0,finish_reason:'unknown'}]}));
  assert.throws(()=>choiceReceipt({expected_choices:2,events:[{index:0,finish_reason:null,content:'not projected'}]}));
});

test('actual file CLI accepts only declared choice event evidence and keeps inputs unchanged',()=>{
  const dir=mkdtempSync(join(tmpdir(),'choice-receipt-'));const path=join(dir,'trace.json');
  try{
    for(const [events,code] of [[[e(0,'stop'),e(1,'stop')],0],[[e(0,'stop')],1],[[{index:0}],2]]){
      const data=JSON.stringify({expected_choices:2,events});writeFileSync(path,data);
      const r=spawnSync(process.execPath,['choice-receipt.mjs',path],{encoding:'utf8'});
      assert.equal(r.status,code,r.stderr);assert.equal(readFileSync(path,'utf8'),data);
    }
  }finally{rmSync(dir,{recursive:true,force:true});}
});
