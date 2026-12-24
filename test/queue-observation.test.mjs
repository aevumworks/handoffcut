import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {mkdtempSync, writeFileSync, rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import test from 'node:test';

const cwd = fileURLToPath(new URL('../', import.meta.url));
const python = ['python3','python'].find(bin =>
  spawnSync(bin,['-c','import sys; sys.exit(sys.version_info < (3,10))'],{cwd}).status===0);

test('observer must not settle required receiver events', {skip: !python}, ()=>{
  const proc=spawnSync(python,['examples/queue-observation.py'],{cwd,encoding:'utf8'});
  assert.equal(proc.status,0,proc.stderr);
  const rows=JSON.parse(proc.stdout);
  assert.equal(rows.drain_observer_first.result.verdict,'fail');
  assert.deepEqual(rows.drain_observer_first.result.observer_settled,['end-of-turn','terminal-error']);
  for (const name of ['drain_consumer_first','observe_observer_first','observe_consumer_first']) {
    assert.equal(rows[name].result.verdict,'pass');
    assert.equal(rows[name].result.delivered.length,2);
  }
});

test('incomplete trace never claims a delivery guarantee', {skip: !python}, ()=>{
  const folder=mkdtempSync(join(tmpdir(),'queue-receipt-'));
  try {
    const path=join(folder,'trace.json');
    const required=['e'];
    const delivered={id:'e',op:'deliver',actor:'consumer'};
    for (const [complete,events,verdict,exit] of [
      [false,[], 'unknown',2],
      [false,[delivered], 'unknown',2],
      [true,[], 'fail',1],
      [true,[delivered], 'pass',0],
      [false,[delivered,delivered], 'fail',1],
      [true,[{id:'e',op:'observe',actor:'observer'}], 'fail',1],
      [false,[{id:'e',op:'deliver',actor:'observer'}], 'fail',1],
      [true,[{id:'unknown',op:'deliver',actor:'consumer'}], 'fail',1],
    ]) {
      writeFileSync(path,JSON.stringify({required,events,complete}));
      const proc=spawnSync(python,['examples/queue-observation.py','--trace',path],{cwd,encoding:'utf8'});
      assert.equal(proc.status,exit,proc.stderr);
      assert.equal(JSON.parse(proc.stdout).verdict,verdict);
    }
  } finally {rmSync(folder,{recursive:true,force:true});}
});
