import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import test from 'node:test';
const cwd=fileURLToPath(new URL('../',import.meta.url));
const python=['python3','python'].find(bin=>spawnSync(bin,
  ['-c','import sys,sqlite3; sys.exit(sys.version_info < (3,10))'],{cwd}).status===0);
test('actual loopback HTTP timeouts do not establish receiver settlement',{
  skip:python?false:'requires Python 3.10+ and SQLite'
},()=>{
  const p=spawnSync(python,['-B','examples/http-timeout-receipt.py'],{cwd,encoding:'utf8',timeout:30000});
  assert.equal(p.status,0,p.stderr);
  const rows=JSON.parse(p.stdout);
  assert.deepEqual(Object.values(rows).map(r=>r.client_error),Array(3).fill('TimeoutError'));
  const unknown={exactlyOnce:'unknown',atLeastOnce:'unknown'};
  const yes={exactlyOnce:'yes',atLeastOnce:'yes'};
  const no={exactlyOnce:'no',atLeastOnce:'no'};
  assert.deepEqual(rows.never_committed.at_timeout.receipt,unknown);
  assert.deepEqual(rows.committed_after_timeout.at_timeout.receipt,unknown);
  assert.deepEqual(rows.never_committed.after_settlement.receipt,no);
  assert.deepEqual(rows.committed_after_timeout.after_settlement.receipt,yes);
  assert.deepEqual(rows.committed_before_timeout.at_timeout.receipt,{exactlyOnce:'unknown',atLeastOnce:'yes'});
  assert.deepEqual(rows.committed_before_timeout.after_settlement.receipt,yes);
  assert.deepEqual(Object.values(rows).map(r=>r.at_timeout.committed_rows),[1,0,0]);
  assert.deepEqual(Object.values(rows).map(r=>r.after_settlement.committed_rows),[1,0,1]);
});
