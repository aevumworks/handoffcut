import test from 'node:test';
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {resolve} from 'node:path';

test('failed deferred commit can later settle or roll back the same single effect',t=>{
  const probe=spawnSync('python3',['-c','import sqlite3;print(sqlite3.sqlite_version)'],{encoding:'utf8'});
  if(probe.error?.code==='ENOENT')return t.skip('Python unavailable');
  assert.equal(probe.status,0,probe.stderr);
  const version=probe.stdout.trim().split('.').map(Number);
  if(version[0]<3 || (version[0]===3&&version[1]<35))return t.skip('SQLite RETURNING requires 3.35+');
  const p=spawnSync('python3',['-B',resolve('examples/receiver-deferred-commit.py')],{encoding:'utf8'});
  assert.equal(p.status,0,p.stderr);
  const rows=JSON.parse(p.stdout);
  const one=[[1,4,'wanted']];
  assert.deepEqual(rows.map(r=>r.returning),Array.from({length:3},()=>[[1,4]]));
  assert.deepEqual(rows.map(r=>r.reader_before_commit),[[],[],[]]);
  assert.deepEqual(rows.map(r=>r.first_commit_error),[null,'IntegrityError','IntegrityError']);
  assert.deepEqual(rows.map(r=>r.transaction_active_after_first),[false,true,true]);
  assert.deepEqual(rows.map(r=>r.writer_after_first),[one,one,one]);
  assert.deepEqual(rows.map(r=>r.reader_after_first),[one,[],[]]);
  assert.deepEqual(rows.map(r=>r.reader_after_settlement),[one,[],one]);
  assert.deepEqual(rows.map(r=>r.transaction_active_after_settlement),[false,false,false]);
  function summary(e){const proc=spawnSync(process.execPath,['cli.mjs','receipt-summary','-'],{input:JSON.stringify(e),encoding:'utf8'});
    assert.equal(proc.status,0,proc.stderr);return JSON.parse(proc.stdout);}
  const yes={exactlyOnce:'yes',atLeastOnce:'yes'}, no={exactlyOnce:'no',atLeastOnce:'no'},
        unknown={exactlyOnce:'unknown',atLeastOnce:'unknown'};
  assert.deepEqual(rows.map(r=>summary(r.first_export)),[yes,unknown,unknown]);
  assert.deepEqual(rows.map(r=>summary(r.export)),[yes,no,yes]);
});
