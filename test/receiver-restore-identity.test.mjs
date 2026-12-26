import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import test from 'node:test';

const cwd=fileURLToPath(new URL('../',import.meta.url));
const python=['python3','python'].find(bin=>
  spawnSync(bin,['-c','import sys,sqlite3; sys.exit(sys.version_info < (3,10))'],{cwd}).status===0);

test('restoring a SQLite AUTOINCREMENT snapshot can reuse observed identity', {
  skip: python ? false : 'requires Python 3.10+ and SQLite',
},()=>{
  const proc=spawnSync(python,['examples/receiver-restore-identity.py'],{cwd,encoding:'utf8',timeout:30000});
  assert.equal(proc.status,0,proc.stderr);
  const rows=JSON.parse(proc.stdout);
  const yes={exactlyOnce:'yes',atLeastOnce:'yes'};
  const no={exactlyOnce:'no',atLeastOnce:'yes'};
  assert.deepEqual(rows['replayed-observation'].historical_epoch_scoped,yes);
  assert.deepEqual(rows.continuous.historical_epoch_scoped,no);
  assert.deepEqual(rows.restored.observations.map(r=>r.id),['1','1']);
  assert.deepEqual(rows.restored.observations.map(r=>r.epoch),[0,1]);
  assert.deepEqual(rows.restored.historical_unscoped,yes);
  assert.deepEqual(rows.restored.historical_epoch_scoped,no);
  assert.deepEqual(rows.restored.current_snapshot,yes);
  assert.equal(rows.restored.current_count,1);
});
