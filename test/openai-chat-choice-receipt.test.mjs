import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import test from 'node:test';
const cwd=fileURLToPath(new URL('../',import.meta.url));
const python=['python3','python'].find(bin=>spawnSync(bin,['-c','import openai,httpx2,sys; sys.exit(openai.__version__ not in ("3.57.0","3.76.1") or httpx2.__version__!="2.18.2")'],{cwd}).status===0);
test('public OpenAI SDK text delivery does not establish per-choice finish evidence',{
  skip:python?false:'requires optional openai 3.57.0/3.76.1 and httpx2 2.18.2',
},()=>{
  const cp=spawnSync(python,['examples/openai-chat-choice-receipt.py'],{cwd,encoding:'utf8',timeout:30000});
  assert.equal(cp.status,0,cp.stderr);
  const result=JSON.parse(cp.stdout).cases;
  assert.deepEqual(Object.values(result).map(v=>v.terminal_indices),[[0,1],[0],[0],[],[0,1]]);
  assert.deepEqual(Object.values(result).map(v=>v.fixture_contains_done_marker),[true,true,false,false,false]);
  assert.ok(Object.values(result).every(v=>v.layouts_per_mode===3));
  assert.ok(Object.values(result).every(v=>JSON.stringify(v.text)===JSON.stringify(result.complete.text)));
});
