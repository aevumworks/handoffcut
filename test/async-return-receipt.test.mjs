import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import test from 'node:test';

const cwd = fileURLToPath(new URL('../', import.meta.url));
const python = ['python3','python'].find(bin =>
  spawnSync(bin,['-c','import sys,sqlite3; sys.exit(sys.version_info < (3,11))'],{cwd}).status===0);

test('identical successful outer result and task flags need not identify committed receiver effects',
  {skip: python ? false : 'requires Python 3.11+ and SQLite'}, () => {
  const proc = spawnSync(python,['examples/async-return-receipt.py'],{cwd,encoding:'utf8',timeout:30000});
  assert.equal(proc.status,0,proc.stderr);
  const rows = JSON.parse(proc.stdout);
  const observation = row => [row.result,row.worker_done,row.worker_cancelled,row.worker_cancelling];
  assert.deepEqual(observation(rows.settled), ['ok',true,false,0]);
  assert.deepEqual(observation(rows.settled), observation(rows['cleared-no-effect']));
  assert.deepEqual(observation(rows['suppressed-commit']), ['ok',true,false,1]);
  assert.deepEqual(observation(rows['suppressed-commit']), observation(rows['suppressed-no-effect']));
  for (const [mode, expected] of Object.entries({
    settled:'yes','suppressed-no-effect':'no','suppressed-commit':'yes','cleared-no-effect':'no'
  })) {
    assert.equal(rows[mode].receiver.complete,true);
    assert.equal(rows[mode].receiver.effects.length,expected==='yes'?1:0);
    assert.deepEqual(rows[mode].verdict,{exactlyOnce:expected,atLeastOnce:expected});
  }
});
