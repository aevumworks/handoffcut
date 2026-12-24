import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import test from 'node:test';

const cwd = fileURLToPath(new URL('../', import.meta.url));
const python = ['python3','python'].find(bin =>
  spawnSync(bin,['-c','import sys,sqlite3; sys.exit(sys.version_info < (3,10))'],{cwd}).status===0);

test('SQLite export count and high-water bound do not establish snapshot membership', {
  skip: python ? false : 'Requires Python 3.10+ with SQLite',
},()=>{
  const proc=spawnSync(python,['examples/snapshot-export.py'],{cwd,encoding:'utf8'});
  assert.equal(proc.status,0,proc.stderr);
  const {cases}=JSON.parse(proc.stdout);
  assert.equal(Object.keys(cases).length,3);
  for (const [mutation,modes] of Object.entries(cases)) {
    assert.equal(Object.keys(modes).length,4);
    for (const row of Object.values(modes)) {
      assert.equal(row.initial.length,row.final.length,mutation);
      assert.equal(row.same_initial, JSON.stringify(row.initial) === JSON.stringify(row.observed));
    }
    assert.deepEqual(modes.snapshot.observed,[1,2,3,4,5,6]);
  }
  assert.equal(cases.seen.offset.equal_count_to_initial,true);
  assert.equal(cases.seen.offset.same_initial,false);
  assert.equal(cases.seen.offset.same_final,false);
  assert.deepEqual(cases.seen.offset.missing_initial,[3]);
  assert.deepEqual(cases.seen.offset.added_vs_initial,[7]);
  assert.equal(cases.seen.highwater.same_initial,true);
  assert.equal(cases.unseen.highwater.same_initial,false);
  assert.deepEqual(cases.unseen.highwater.missing_initial,[3]);
});
