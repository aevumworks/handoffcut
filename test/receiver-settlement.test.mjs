import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import test from 'node:test';

const cwd = fileURLToPath(new URL('../', import.meta.url));
const python = ['python3','python'].find(bin =>
  spawnSync(bin,['-c','import sys,sqlite3; sys.exit(sys.version_info < (3,10) or sqlite3.sqlite_version_info < (3,35,0))'],{cwd}).status===0);

test('SQLite insertion observations are not settled receiver evidence', {
  skip: python ? false : 'Requires Python 3.10+ with SQLite 3.35+',
},()=>{
  const cases=[
    ['commit',[2],1,[],[[2,'v2']],'yes'],
    ['rollback',[2],1,[],[],'no'],
    ['same-version',[],0,[[1,'v2']],[[1,'v2']],'yes'],
    ['wrong-version',[],0,[[1,'v1']],[[1,'v1']],'no'],
  ];
  for(const [name,ids,changes,before,after,expected] of cases){
    const proc=spawnSync(python,['examples/receiver-settlement.py',name],{cwd,encoding:'utf8'});
    assert.equal(proc.status,0,proc.stderr);
    const row=JSON.parse(proc.stdout);
    assert.deepEqual(row.returned_ids,ids,name);
    assert.equal(row.changes,changes,name);
    assert.equal(row.cursor_lastrowid,2,name);
    assert.equal(row.last_insert_id_after_settlement,2,name);
    assert.deepEqual(row.visible_to_reader_before_commit,before,name);
    assert.deepEqual(row.after,after,name);
    const verdict=spawnSync(process.execPath,['cli.mjs','receipt-summary','-'],{cwd,encoding:'utf8',input:JSON.stringify(row.receiver_export)});
    assert.equal(verdict.status,0,verdict.stderr);
    assert.deepEqual(JSON.parse(verdict.stdout),{exactlyOnce:expected,atLeastOnce:expected},name);
  }
});
