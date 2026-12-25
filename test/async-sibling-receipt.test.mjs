import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import test from 'node:test';

const cwd=fileURLToPath(new URL('../',import.meta.url));
const python=['python3','python'].find(bin=>
  spawnSync(bin,['-c','import sys,sqlite3; sys.exit(sys.version_info < (3,11))'],{cwd}).status===0);

test('actual gather and TaskGroup failures do not identify sibling settlement', {
  skip: python ? false : 'requires Python 3.11+ and SQLite',
},()=>{
  const cp=spawnSync(python,['examples/async-sibling-receipt.py'],{cwd,encoding:'utf8',timeout:30000});
  assert.equal(cp.status,0,cp.stderr);
  const rows=JSON.parse(cp.stdout);
  const expected={
    'gather-pending':['RuntimeError',false,false,'unknown','yes'],
    'gather-committed':['RuntimeError',true,false,'yes','yes'],
    'taskgroup-pending':['ExceptionGroup',true,true,'no','no'],
    'taskgroup-committed':['ExceptionGroup',true,false,'yes','yes'],
  };
  for(const [name,[error,done,cancelled,at,after]] of Object.entries(expected)) {
    const r=rows[name];
    assert.equal(r.aggregate_exception,error);
    assert.equal(r.at_failure.worker_done,done);
    assert.equal(r.at_failure.worker_cancelled,cancelled);
    assert.equal(r.at_failure.receiver.complete,done);
    assert.equal(r.at_failure.verdict.exactlyOnce,at);
    assert.equal(r.at_failure.verdict.atLeastOnce,at);
    assert.equal(r.after_settlement.verdict.exactlyOnce,after);
    assert.equal(r.after_settlement.verdict.atLeastOnce,after);
    assert.equal(r.after_settlement.receiver.effects.length,after==='yes'?1:0);
    assert.equal(r.after_settlement.receiver.complete,true);
  }
});
