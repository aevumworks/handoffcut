import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import test from 'node:test';
import {readFileSync} from 'node:fs';

const cwd=fileURLToPath(new URL('../',import.meta.url));
const python=['python3','python'].find(bin=>
  spawnSync(bin,['-c','import sys,sqlite3,asyncio;sys.exit(sys.version_info<(3,10))'],{cwd}).status===0);

test('real cancelled asyncio wrapper can leave a committing thread running',{
  skip:python?false:'requires Python 3.10+ and SQLite'
},()=>{
  const run=()=>spawnSync(python,['examples/thread-cancel-receipt.py'],{cwd,encoding:'utf8',timeout:30000});
  const a=run(),b=run();
  assert.equal(a.status,0,a.stderr);
  assert.equal(b.status,0,b.stderr);
  assert.equal(a.stdout,b.stdout);
  const rows=JSON.parse(a.stdout);
  const state=r=>[r.cancel_return,r.caller_cancelled_error,r.wrapper_done,r.wrapper_cancelled];
  for(const row of Object.values(rows))assert.deepEqual(state(row.at_cancel),[true,true,true,true]);
  assert.equal(rows.queued.at_cancel.inner_cancelled,true);
  assert.equal(rows.queued.after_settlement.worker_started,false);
  assert.deepEqual(rows.running_no_commit.at_cancel,rows.running_commit.at_cancel);
  assert.deepEqual(rows.running_no_commit.after_settlement.verdict,{exactlyOnce:'no',atLeastOnce:'no'});
  assert.deepEqual(rows.running_commit.after_settlement.verdict,{exactlyOnce:'yes',atLeastOnce:'yes'});
  assert.deepEqual(rows.committed_before_cancel.at_cancel.verdict,{exactlyOnce:'unknown',atLeastOnce:'yes'});
  assert.deepEqual(rows.committed_before_cancel.after_settlement.verdict,{exactlyOnce:'yes',atLeastOnce:'yes'});
  const fixture=JSON.parse(readFileSync(new URL('../examples/thread-cancel-observed-cases.json',import.meta.url),'utf8'));
  for(const row of fixture.cases){
    const {at_cancel:a,after_settlement:b}=rows[row.id];
    assert.deepEqual(row.facts,{wrapperDone:String(a.wrapper_done),wrapperCancelled:String(a.wrapper_cancelled),
      innerCancelled:String(a.inner_cancelled),receiverCompleteAtCancel:String(a.receiver.complete),
      receiverCountAtCancel:String(a.receiver.effects.length),
      receiverCompleteAfterSettlement:String(b.receiver.complete),receiverCountAfterSettlement:String(b.receiver.effects.length)});
    assert.deepEqual(row.allow,[b.verdict.exactlyOnce==='yes'?'one-settled-effect':'no-settled-effect']);
  }
  for(const [fields,want] of [
    [['wrapperDone','wrapperCancelled'],2],
    [['innerCancelled','receiverCompleteAtCancel','receiverCountAtCancel'],3],
    [['receiverCompleteAfterSettlement','receiverCountAfterSettlement'],4]]){
    const result=spawnSync(process.execPath,['cli.mjs','audit','examples/thread-cancel-observed-cases.json',...fields],
      {cwd,encoding:'utf8'});
    assert.equal(result.status,want===4?0:1,result.stderr);
    assert.equal(JSON.parse(result.stdout).bestCorrect,want);
  }
});
