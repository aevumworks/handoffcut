import {test} from 'node:test';
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';

const root=fileURLToPath(new URL('../',import.meta.url));
const native=spawnSync('python3',['--version'],{encoding:'utf8'});
test('native conflict-free INSERT result does not prove idempotent request equality',
     {skip:native.status!==0?'optional Python fixture':false},()=>{
  const replay=spawnSync('python3',['examples/receiver-request-identity.py'],{cwd:root,encoding:'utf8'});
  assert.equal(replay.status,0,replay.stderr);
  const rows=JSON.parse(replay.stdout);
  assert.deepEqual(rows.map(r=>r.bound_outcome),['replayed','key_conflict','key_conflict','applied']);
  assert.deepEqual(rows.map(r=>r.second_returned),[[],[],[],[[2]]]);
  assert.deepEqual(rows.map(r=>r.settled_effect_count),[1,1,1,2]);
  assert.ok(rows.every(r=>r.reader_before_first_commit_count===0));
  assert.equal(rows[0].effect_id,rows[1].effect_id);
  assert.equal(rows[0].request_payload_sha256,rows[0].stored_payload_sha256);
  assert.notEqual(rows[1].request_payload_sha256,rows[1].stored_payload_sha256);
  function receipt(data){
    const proc=spawnSync(process.execPath,['cli.mjs','receipt-summary','-'],
                        {cwd:root,input:JSON.stringify(data),encoding:'utf8'});
    assert.equal(proc.status,0,proc.stderr);
    return JSON.parse(proc.stdout);
  }
  const verdicts=rows.map(r=>[receipt(r.version_only_export),receipt(r.bound_export)]);
  const yes={exactlyOnce:'yes',atLeastOnce:'yes'},no={exactlyOnce:'no',atLeastOnce:'no'};
  assert.deepEqual(verdicts,[[yes,yes],[yes,no],[no,no],[yes,yes]]);
});
