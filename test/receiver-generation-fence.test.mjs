import test from 'node:test';
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {resolve} from 'node:path';

test('native generation fence checks at completion, not only at worker startup', t=>{
  const p=spawnSync('python3',['-B',resolve('examples/receiver-generation-fence.py')],
    {encoding:'utf8',timeout:30000});
  if(p.error?.code==='ENOENT')return t.skip('Python unavailable');
  assert.equal(p.status,0,p.stderr);
  const rows=JSON.parse(p.stdout);
  const expected=[
    ['blind_after_new_completion', [1], [1], false],
    ['prechecked_after_new_completion', [1], [1], false],
    ['atomic_after_new_completion', [0], [1], true],
    ['blind_before_new_completion', [1], [0], false],
    ['atomic_before_new_completion', [0], [1], true],
    ['current_worker_retry', [], [1,0], true],
    ['no_takeover', [1], [], true]
  ];
  assert.deepEqual(rows.map(r=>[r.case,r.old_completions.map(x=>x.changed_rows),
    r.new_completions.map(x=>x.changed_rows),r.generation_bound_export.effects[0].matches]),expected);
  for(const r of rows){
    assert.equal(r.old_precheck,true);
    assert.equal(r.naive_export.effects[0].matches,true);
    if(r.order!=='alone'){
      assert.deepEqual(r.scheduler_observations.before_takeover_commit,[1,'A','running',null,null,null]);
      assert.deepEqual(r.scheduler_observations.after_takeover_commit,[2,'B','running',null,null,null]);
    }
    for(const o of [...r.old_completions,...r.new_completions]){
      assert.equal(JSON.stringify(o.independent_before_commit)===JSON.stringify(o.independent_after_commit),o.changed_rows===0);
    }
    for(const e of [r.naive_export,r.generation_bound_export]){
      const result=spawnSync(process.execPath,['cli.mjs','receipt-summary','-'],
        {encoding:'utf8',input:JSON.stringify(e),timeout:10000});
      assert.equal(result.status,0,result.stderr);
      const verdict=e.effects[0].matches?'yes':'no';
      assert.deepEqual(JSON.parse(result.stdout),{exactlyOnce:verdict,atLeastOnce:verdict});
    }
  }
  assert.deepEqual(rows[0].settled,[2,'B','done','A-artifact',1,'A']);
  assert.deepEqual(rows[2].settled,[2,'B','done','B-artifact',2,'B']);
});
