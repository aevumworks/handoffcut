import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';

test('installation-free actual CLI component trial reproduces checked evidence',()=>{
  const entry=fileURLToPath(new URL('../examples/try-joint-components.mjs',import.meta.url));
  const result=spawnSync(process.execPath,[entry],{encoding:'utf8',timeout:60000});
  assert.equal(result.status,0,result.stderr);
  assert.deepEqual(JSON.parse(result.stdout),JSON.parse(readFileSync(new URL('../examples/try-joint-components-observed.json',import.meta.url))));
});
