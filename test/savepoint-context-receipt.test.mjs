import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import test from 'node:test';

const cwd=fileURLToPath(new URL('../',import.meta.url));
const python=['python3','python'].find(bin =>
  spawnSync(bin,['-c','import sys,sqlite3; sys.exit(sys.version_info < (3,10))'],{cwd}).status===0);

function check(mode,outcome,visibleAtRelease,expectedFinal){
  const proc=spawnSync(python,['examples/savepoint-context-receipt.py',mode,outcome],{cwd,encoding:'utf8'});
  assert.equal(proc.status,0,proc.stderr);
  const r=JSON.parse(proc.stdout);
  assert.equal(r.release_succeeded,true);
  assert.deepEqual(r.visible_before_release,[]);
  assert.equal(r.transaction_after_release,!visibleAtRelease);
  assert.equal(r.visible_after_release.length,visibleAtRelease?1:0);
  assert.equal(r.visible_after_close.length,expectedFinal?1:0);
  assert.deepEqual(r.visible_after_close,r.visible_after_context);
  assert.equal(r.exception_observed,outcome==='rollback');
  const actual=spawnSync(process.execPath,['cli.mjs','receipt-summary','-'],
    {cwd,encoding:'utf8',input:JSON.stringify(r.receiver_export)});
  assert.equal(actual.status,0,actual.stderr);
  const verdict=expectedFinal?'yes':'no';
  assert.deepEqual(JSON.parse(actual.stdout),{exactlyOnce:verdict,atLeastOnce:verdict});
}

test('savepoint release visibility depends on an already-open outer transaction',{
  skip: python?false:'Python 3.10+ required',
},()=>{
  for(const mode of ['legacy-empty','legacy-dml','explicit-begin']){
    for(const outcome of ['commit','rollback']){
      check(mode,outcome,mode==='legacy-empty',mode==='legacy-empty'||outcome==='commit');
    }
  }
});

const pep249=python&&spawnSync(python,['-c','import sys;sys.exit(sys.version_info < (3,12))'],{cwd}).status===0;
test('explicit PEP249 autocommit=False retains outer rollback scope',{
  skip: pep249?false:'Python 3.12+ required',
},()=>{
  check('pep249','commit',false,true);
  check('pep249','rollback',false,false);
});
