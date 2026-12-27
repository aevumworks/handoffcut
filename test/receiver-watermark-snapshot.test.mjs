import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import test from 'node:test';
const cwd=fileURLToPath(new URL('../',import.meta.url));
const python=['python3','python'].find(bin=>
  spawnSync(bin,['-c','import sys,sqlite3;sys.exit(sys.version_info<(3,10))'],{cwd}).status===0);
test('settlement watermark and receiver rows must cover the same snapshot',{
  skip:python?false:'requires Python 3.10+ and SQLite WAL'
},()=>{
  const run=()=>spawnSync(python,['examples/receiver-watermark-snapshot.py'],{cwd,encoding:'utf8',timeout:15000});
  const a=run(),b=run();
  assert.equal(a.status,0,a.stderr);
  assert.equal(a.stdout,b.stdout);
  const cases=JSON.parse(a.stdout);
  const expected={
    commit_new_cutoff:{watermarks:[1,2], counts:[1,2], verdicts:['yes','unknown','no']},
    commit_old_cutoff:{watermarks:[1,2],counts:[1,1],verdicts:['yes','yes','yes']},
    rollback_future_cutoff:{watermarks:[1,1],counts:[1,1],verdicts:['unknown','unknown','unknown']},
    rollback_old_cutoff:{watermarks:[1,1],counts:[1,1],verdicts:['yes','yes','yes']},
    unchanged_old_cutoff:{watermarks:[1,1],counts:[1,1],verdicts:['yes','yes','yes']},
  };
  assert.deepEqual(Object.keys(cases).sort(),Object.keys(expected).sort());
  for(const [name,want] of Object.entries(expected)){
    const row=cases[name];
    assert.deepEqual([row.old_watermark,row.fresh_watermark],want.watermarks,name);
    assert.deepEqual([row.old_rows.length,row.fresh_rows.length],want.counts,name);
    for(const [i,key] of ['mixed_export','snapshot_export','fresh_export'].entries()){
      const r=spawnSync(process.execPath,['cli.mjs','receipt-summary','-'],{
        cwd,encoding:'utf8',input:JSON.stringify(row[key]),timeout:10000});
      assert.equal(r.status,0,r.stderr);
      assert.deepEqual(JSON.parse(r.stdout),{exactlyOnce:want.verdicts[i],atLeastOnce:'yes'},name+' '+key);
    }
  }
});
