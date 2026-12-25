import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {readFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import test from 'node:test';

const cwd=fileURLToPath(new URL('../',import.meta.url));

test('observed Python process pool errors lose worker identity under raw exception transport',()=>{
  const observed=JSON.parse(readFileSync(new URL('../examples/observed-python-worker-errors.json',import.meta.url),'utf8'));
  const fixture=JSON.parse(readFileSync(new URL('../examples/python-worker-error-cases.json',import.meta.url),'utf8'));
  assert.equal(observed.sdk,'3.76.1');
  assert.equal(observed.observations.length,8);
  for(const row of fixture.cases){
    const raw=observed.observations.find(x=>x.case===row.id&&x.mode==='raw');
    const envelope=observed.observations.find(x=>x.case===row.id&&x.mode==='envelope');
    assert.equal(raw.parent.kind,row.handoff);
    assert.equal(envelope.pool_usable,true);
    assert.deepEqual(row.facts,{
      poolUsable:String(raw.pool_usable),workerType:envelope.parent.kind,
      status:envelope.parent.http_status===null?'none':String(envelope.parent.http_status)
    });
    assert.equal(raw.pool_usable,row.id==='value_error');
  }
  for(const [fields,score] of [[[],2],[['poolUsable'],2],[['workerType'],4],[['status'],4]]){
    const out=spawnSync(process.execPath,['cli.mjs','audit','examples/python-worker-error-cases.json',...fields],
      {cwd,encoding:'utf8'});
    assert.equal(JSON.parse(out.stdout).bestCorrect,score);
  }
});
