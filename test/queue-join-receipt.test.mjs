import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import test from 'node:test';
import {readFileSync} from 'node:fs';
const cwd=fileURLToPath(new URL('../',import.meta.url));
const python=['python3','python'].find(bin=>
  spawnSync(bin,['-c','import sys,sqlite3,asyncio;sys.exit(sys.version_info<(3,10))'],{cwd}).status===0);

test('native queue join cannot distinguish missing, duplicate or changed committed work',{
  skip:python?false:'requires Python 3.10+ and SQLite'
},()=>{
  const run=()=>spawnSync(python,['examples/queue-join-receipt.py'],{cwd,encoding:'utf8',timeout:15000});
  const a=run(),b=run();
  assert.equal(a.status,0,a.stderr);
  assert.equal(b.status,0,b.stderr);
  assert.equal(a.stdout,b.stdout);
  const rows=JSON.parse(a.stdout);
  for (const row of Object.values(rows)){
    assert.equal(row.join_returned,true);
    assert.equal(row.queue_size,0);
    assert.equal(row.worker_settled,true);
  }
  assert.equal(rows.approved.receipt.matches,true);
  assert.equal(rows.cancel_before_commit.caller_cancelled,true);
  assert.equal(rows.cancel_after_commit.caller_cancelled,true);
  assert.deepEqual(rows.cancel_before_commit.receipt.missing,['B']);
  assert.equal(rows.cancel_before_commit.receipt.matches,false);
  assert.deepEqual(rows.cancel_after_commit.receipt,rows.approved.receipt);
  assert.equal(rows.duplicate.receipt.receiver_count,2);
  assert.deepEqual(rows.duplicate.receipt.duplicate,['A']);
  assert.deepEqual(rows.duplicate.receipt.missing,['B']);
  assert.equal(rows.duplicate.receipt.matches,false);
  assert.equal(rows.changed.receipt.receiver_count,2);
  assert.deepEqual(rows.changed.receipt.changed_payload,['B']);
  assert.equal(rows.changed.receipt.matches,false);
  const fixture=JSON.parse(readFileSync(new URL('../examples/queue-join-observed-cases.json',import.meta.url),'utf8'));
  for(const item of fixture.cases){
    const row=rows[item.id],r=row.receipt;
    assert.deepEqual(item.facts,{queueEmpty:String(row.queue_size===0),joinReturned:String(row.join_returned),
      workerSettled:String(row.worker_settled),callerCancelled:String(row.caller_cancelled),
      receiverCount:String(r.receiver_count),identityExact:String(!r.missing.length&&!r.duplicate.length&&!r.unexpected.length),
      payloadExact:String(!r.changed_payload.length)});
    assert.deepEqual(item.allow,[r.matches?'accepted':'rejected']);
  }
  for(const [fields,want] of [
    [['queueEmpty','joinReturned','workerSettled'],3],
    [['receiverCount','identityExact'],4],
    [['receiverCount','identityExact','payloadExact'],5]]){
    const result=spawnSync(process.execPath,['cli.mjs','audit','examples/queue-join-observed-cases.json',...fields],
      {cwd,encoding:'utf8'});
    assert.equal(result.status,want===5?0:1,result.stderr);
    assert.equal(JSON.parse(result.stdout).bestCorrect,want);
  }
});
