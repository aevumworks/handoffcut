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

test('actual choice file rejects ambiguous raw JSON and keeps errors private',()=>{
  const dir=mkdtempSync(join(tmpdir(),'choice-receipt-'));
  const path=join(dir,'fictional-private-path.json');
  try{
    const raw=[
      '{"expected_choices":2,"expected_choices":1,"events":[{"index":0,"finish_reason":"stop"}]}',
      '{"expected_choices":2,"expected_choice\\u0073":1,"events":[{"index":0,"finish_reason":"stop"}]}',
      '{"expected_choices":1,"events":[{"index":0,"finish_reason":null,"finish_reason":"stop"}]}',
      '{"expected_choices":1,"events":[{"index":0,"finish_reason":"length","finish_reaso\\u006e":"stop"}]}',
      '{"expected_choices":1,"events":[{"index":1,"index":0,"finish_reason":"stop"}]}',
      '{"expected_choices":1,"events":[],"events":[{"index":0,"finish_reason":"stop"}]}',
      '{"expected_choices":1,"events":[{"index":0,"index":0,"finish_reason":"stop"}]}'
    ];
    for(const data of raw){
      writeFileSync(path,data);
      const r=spawnSync(process.execPath,['choice-receipt.mjs',path],{encoding:'utf8'});
      assert.equal(r.status,2,r.stderr);
      assert.equal(r.stdout,'');assert.match(r.stderr,/repeated member names/);
      assert.equal(readFileSync(path,'utf8'),data);
    }
    const inputs=[
      Buffer.from('{"fictional-secret-value": invalid'),Buffer.from([0xff,0xfe]),
      Buffer.from(' '.repeat(500001))
    ];
    for(const data of inputs){
      writeFileSync(path,data);
      const r=spawnSync(process.execPath,['choice-receipt.mjs',path],{encoding:'utf8'});
      assert.equal(r.status,2,r.stderr);assert.equal(r.stdout,'');
      assert.doesNotMatch(r.stderr,/fictional-secret-value|fictional-private-path/);
      assert.deepEqual(readFileSync(path),data);
    }
    const missing=spawnSync(process.execPath,['choice-receipt.mjs',join(dir,'fictional-private-path-missing.json')],{encoding:'utf8'});
    assert.equal(missing.status,2);assert.equal(missing.stdout,'');
    assert.doesNotMatch(missing.stderr,/fictional-private-path/);
    const valid='{"expected_choice\\u0073":2,"events":[{"index":1,"finish_reason":"stop"},{"index":0,"finish_reason":"stop"}]}';
    writeFileSync(path,valid);let r=spawnSync(process.execPath,['choice-receipt.mjs',path],{encoding:'utf8'});
    assert.equal(r.status,0,r.stderr);assert.equal(JSON.parse(r.stdout).all_stop,true);
    const padded=valid+' '.repeat(500000-Buffer.byteLength(valid));
    writeFileSync(path,padded);r=spawnSync(process.execPath,['choice-receipt.mjs',path],{encoding:'utf8'});
    assert.equal(r.status,0,r.stderr);assert.equal(readFileSync(path,'utf8'),padded);
    writeFileSync(path,'{"expected_choices":2,"events":[{"index":0,"finish_reason":"stop"}]}');
    r=spawnSync(process.execPath,['choice-receipt.mjs',path],{encoding:'utf8'});
    assert.equal(r.status,1,r.stderr);assert.deepEqual(JSON.parse(r.stdout).missing_finish_evidence,[1]);
  }finally{rmSync(dir,{recursive:true,force:true});}
});
