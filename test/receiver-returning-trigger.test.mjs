import test from 'node:test';
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {resolve} from 'node:path';

test('native RETURNING rows and direct changes can agree while committed receiver state differs',t=>{
  const probe=spawnSync('python3',['-c','import sqlite3;print(sqlite3.sqlite_version)'],{encoding:'utf8'});
  if(probe.error?.code==='ENOENT')return t.skip('Python unavailable');
  assert.equal(probe.status,0,probe.stderr);
  const version=probe.stdout.trim().split('.').map(Number);
  if(version[0]<3 || (version[0]===3&&version[1]<35))return t.skip('SQLite RETURNING requires 3.35+');
  const p=spawnSync('python3',['-B',resolve('examples/receiver-returning-trigger.py')],{encoding:'utf8'});
  assert.equal(p.status,0,p.stderr);
  const rows=JSON.parse(p.stdout);
  assert.deepEqual(rows.map(r=>r.returning),Array.from({length:3},()=>[[1,'v2']]));
  assert.deepEqual(rows.map(r=>r.changes),[1,1,1]);
  assert.deepEqual(rows.map(r=>r.reader_before_commit),[[],[],[]]);
  assert.deepEqual(rows.map(r=>r.reader_after_commit),[[[1,'wanted','v2']],[[1,'wanted','v2']],[[1,'wanted','v1']]]);
  assert.deepEqual(rows.map(r=>r.writer_after_statement),rows.map(r=>r.reader_after_commit));
  const summaries=rows.map(r=>{
    const proc=spawnSync(process.execPath,['cli.mjs','receipt-summary','-'],{
      input:JSON.stringify(r.export),encoding:'utf8'});
    assert.equal(proc.status,0,proc.stderr);
    return JSON.parse(proc.stdout);
  });
  assert.deepEqual(summaries,[{exactlyOnce:"yes",atLeastOnce:"yes"},{exactlyOnce:"yes",atLeastOnce:"yes"},{exactlyOnce:"no",atLeastOnce:"no"}]);
  assert.deepEqual(rows.map(r=>r.export.effects[0].matches),[true,true,false]);
});
