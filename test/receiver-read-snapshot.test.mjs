import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import test from 'node:test';
import {readFileSync} from 'node:fs';
const cwd=fileURLToPath(new URL('../',import.meta.url));
const python=['python3','python'].find(bin=>
  spawnSync(bin,['-c','import sys,sqlite3;sys.exit(sys.version_info<(3,10))'],{cwd}).status===0);

test('settled writer plus independent connection can still yield stale receipt rows',{
  skip:python?false:'requires Python 3.10+ and SQLite WAL'
},()=>{
  const run=()=>spawnSync(python,['examples/receiver-read-snapshot.py'],{cwd,encoding:'utf8',timeout:15000});
  const a=run(),b=run();
  assert.equal(a.status,0,a.stderr);
  assert.equal(b.status,0,b.stderr);
  assert.equal(a.stdout,b.stdout);
  const rows=JSON.parse(a.stdout);
  const none=[],wrong=[['wanted','v1']],correct=[['wanted','v2']];
  const cases={
    insert_commit:[none,correct,'no','yes'],
    insert_rollback:[none,none,'no','no'],
    update_commit:[wrong,correct,'no','yes'],
    update_rollback:[wrong,wrong,'no','no'],
    delete_commit:[correct,none,'yes','no'],
    delete_rollback:[correct,correct,'yes','yes'],
    begin_without_first_read:[correct,correct,'yes','yes']
  };
  for(const [id,[old,fresh,oldVerdict,freshVerdict]] of Object.entries(cases)){
    const row=rows[id];
    assert.equal(row.writer_settled,true);
    assert.deepEqual(row.old_reader_after_settlement,old,id);
    assert.deepEqual(row.fresh_reader_after_settlement,fresh,id);
    assert.deepEqual(row.same_connection_after_ending_snapshot,fresh,id);
    if(id==='begin_without_first_read') assert.equal(row.before,null);
    else assert.deepEqual(row.before,old,id);
    for(const [key,want] of [['counterfactual_old_rows_as_current_export',oldVerdict],['fresh_current_export',freshVerdict]]){
      const r=spawnSync(process.execPath,['cli.mjs','receipt-summary','-'],{
        cwd,encoding:'utf8',input:JSON.stringify(row[key]),timeout:10000});
      assert.equal(r.status,0,r.stderr);
      assert.deepEqual(JSON.parse(r.stdout),{exactlyOnce:want,atLeastOnce:want},id);
    }
  }

  const fixture=JSON.parse(readFileSync(new URL('../examples/receiver-read-snapshot-cases.json',import.meta.url),'utf8'));
  const state=x=>x.length?x[0][1]:'absent';
  for(const item of fixture.cases){
    const row=rows[item.id];
    const fresh=state(row.fresh_reader_after_settlement);
    assert.deepEqual(item.facts,{writerSettled:String(row.writer_settled),
      oldReaderState:state(row.old_reader_after_settlement),freshReaderState:fresh});
    assert.deepEqual(item.allow,[fresh==='v2'?'accepted':'rejected']);
  }
  for(const [fields,want] of [[['writerSettled','oldReaderState'],4],
                              [['writerSettled','oldReaderState','freshReaderState'],7]]){
    const r=spawnSync(process.execPath,['cli.mjs','audit','examples/receiver-read-snapshot-cases.json',...fields],
      {cwd,encoding:'utf8',timeout:10000});
    assert.equal(r.status,want===7?0:1,r.stderr);
    assert.equal(JSON.parse(r.stdout).bestCorrect,want);
  }
});
