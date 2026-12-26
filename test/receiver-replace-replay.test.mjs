import test from 'node:test';
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';

test('real SQLite duplicate logical row replacement can delete dependents', t=>{
  const probe=spawnSync('python3',['-c','import sqlite3;print(sqlite3.sqlite_version)'],{encoding:'utf8'});
  if(probe.error?.code==='ENOENT') return t.skip('Python unavailable');
  assert.equal(probe.status,0,probe.stderr);
  const version=probe.stdout.trim().split('.').map(Number);
  if(version[0]<3 || (version[0]===3&&version[1]<35)) return t.skip('SQLite RETURNING requires 3.35+');
  const p=spawnSync('python3',['examples/receiver-replace-replay.py'],{encoding:'utf8'});
  assert.equal(p.status,0,p.stderr);
  const rows=JSON.parse(p.stdout);
  assert.deepEqual(rows.map(r=>r.changes),[0,1,1]);
  assert.deepEqual(rows.map(r=>r.same_logical_row),[true,true,true]);
  assert.deepEqual(rows.map(r=>r.same_row_identity),[true,true,false]);
  assert.deepEqual(rows.map(r=>r.attachments_preserved),[true,true,false]);
  for(const row of rows) assert.deepEqual(row.reader_while_open,row.before);
  assert.deepEqual(rows[1].returning,[[1,'v2']]);
  assert.deepEqual(rows[2].returning,[[2,'v2']]);
});
