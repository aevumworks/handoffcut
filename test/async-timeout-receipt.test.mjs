import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {readFileSync} from 'node:fs';
import test from 'node:test';

const cwd = fileURLToPath(new URL('../', import.meta.url));
const python = ['python3','python'].find(bin =>
  spawnSync(bin,['-c','import sys,sqlite3; sys.exit(sys.version_info < (3,10))'],{cwd}).status===0);

test('identical timeout and cancellation status need not identify a settled effect', {
  skip: python ? false : 'requires Python 3.10+ and SQLite',
}, () => {
  const proc=spawnSync(python,['examples/async-timeout-receipt.py'],{cwd,encoding:'utf8',timeout:30000});
  assert.equal(proc.status,0,proc.stderr);
  const rows=JSON.parse(proc.stdout);
  const state = x => [x.outer_timeout,x.worker_done,x.worker_cancelled];
  assert.deepEqual(state(rows.cancel.at_timeout),state(rows['commit-then-cancel'].at_timeout));
  assert.deepEqual(state(rows.shield.at_timeout),state(rows['shield-cancel'].at_timeout));
  const expected = {
    cancel:['no','no'],
    shield:['unknown','yes'],
    'shield-cancel':['unknown','no'],
    'commit-then-cancel':['yes','yes'],
  };
  for (const [mode,verdicts] of Object.entries(expected)) {
    for (const [i,phase] of ['at_timeout','after_settlement'].entries()) {
      const before=rows[mode][phase];
      assert.equal(before.verdict.exactlyOnce,verdicts[i],mode);
      assert.equal(before.verdict.atLeastOnce,verdicts[i],mode);
    }
  }
  const exported=spawnSync(python,['examples/async-timeout-receipt.py','--mode','shield',
    '--phase','at_timeout','--export-only'],{cwd,encoding:'utf8',timeout:10000});
  assert.equal(exported.status,0,exported.stderr);
  const checked=spawnSync(process.execPath,['cli.mjs','receipt-summary','-'],
    {cwd,encoding:'utf8',input:exported.stdout});
  assert.equal(checked.status,0,checked.stderr);
  assert.deepEqual(JSON.parse(checked.stdout),{exactlyOnce:'unknown',atLeastOnce:'unknown'});
});

test('the observed finite handoffs require receiver evidence beyond task flags', {
  skip: python ? false : 'requires Python 3.10+ and SQLite',
}, () => {
  const proc=spawnSync(python,['examples/async-timeout-receipt.py'],{cwd,encoding:'utf8',timeout:30000});
  assert.equal(proc.status,0,proc.stderr);
  const observations=JSON.parse(proc.stdout);
  const fixture=JSON.parse(readFileSync(new URL('../examples/async-timeout-cases.json',import.meta.url),'utf8'));
  const labels={no:'no-settled-effect',unknown:'review-unknown',yes:'one-settled-effect'};
  for(const row of fixture.cases){
    const actual=observations[row.id].at_timeout;
    assert.deepEqual(row.facts,{workerDone:String(actual.worker_done),
      workerCancelled:String(actual.worker_cancelled),
      receiverComplete:String(actual.receiver.complete),
      receiverCount:String(actual.receiver.effects.length)});
    assert.deepEqual(row.allow,[labels[actual.verdict.exactlyOnce]]);
  }
  for(const [fields,score] of [[[],2],[['workerDone','workerCancelled'],3],
                              [['receiverComplete','receiverCount'],4]]){
    const out=spawnSync(process.execPath,['cli.mjs','audit','examples/async-timeout-cases.json',...fields],
      {cwd,encoding:'utf8'});
    assert.equal(JSON.parse(out.stdout).bestCorrect,score);
  }
});
