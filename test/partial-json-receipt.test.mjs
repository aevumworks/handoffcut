import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import test from 'node:test';

const cwd=fileURLToPath(new URL('../',import.meta.url));
const python=['python3','python'].find(bin=>
  spawnSync(bin,['-c','import jiter,importlib.metadata,sys; sys.exit(importlib.metadata.version("jiter")!="0.21.0")'],{cwd}).status===0);

test('actual jiter partial snapshots can equal final values before JSON syntax completes', {
  skip: python ? false : 'requires optional jiter 0.21.0',
},()=>{
  const cp=spawnSync(python,['examples/partial-json-receipt.py'],{cwd,encoding:'utf8',timeout:30000});
  assert.equal(cp.status,0,cp.stderr);
  const result=JSON.parse(cp.stdout);
  assert.equal(result.jiter,'0.21.0');
  assert.equal(result.rows.length,10);
  assert.deepEqual(result.rows.map(r=>r.proper_prefix_full_value_offsets),[
    [40],[39,40],[10],[10],[11],[11],[13],[13],[13,14],[13,14]]);
  assert.ok(result.rows.every(r=>r.proper_prefix_complete_syntax_offsets.length===0));
  assert.equal(result.rows.reduce((n,r)=>n+r.proper_prefixes,0),176);
  assert.deepEqual(result.control,{strict_value_equals_final:true,terminal_event_observed:false});
});
