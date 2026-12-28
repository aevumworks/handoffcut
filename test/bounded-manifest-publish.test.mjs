import {test} from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp,writeFile,readFile,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {publishBounded} from '../bounded-manifest-publish.mjs';
const sha=s=>createHash('sha256').update(s).digest('hex');
test('bounded denial does not remove either file or retry unknown error',async()=>{
  const root=await mkdtemp(path.join(tmpdir(),'manifest-retry-test-'));
  try{
    const staged=path.join(root,'staged'),target=path.join(root,'manifest');
    await writeFile(staged,'new');await writeFile(target,'old');
    const plan={staged,target,oldSha:sha('old'),newSha:sha('new'),maxAttempts:3,delayMs:0};
    let count=0,pauses=0;
    const deny=async()=>{count++;throw Object.assign(new Error(),{code:'EPERM'});};
    const r=await publishBounded(plan,{replace:deny,pause:async()=>{pauses++;}});
    assert.equal(r.status,'blocked_preserved');assert.equal(count,3);assert.equal(pauses,2);
    assert.equal(await readFile(staged,'utf8'),'new');assert.equal(await readFile(target,'utf8'),'old');
    const u=await publishBounded(plan,{replace:async()=>{throw Object.assign(new Error(),{code:'EIO'});},
     pause:async()=>assert.fail('unexpected retry')});
    assert.equal(u.status,'uncertain');assert.equal(u.attempts.length,1);
    await assert.rejects(publishBounded({...plan,maxAttempts:6}),TypeError);
  }finally{await rm(root,{recursive:true,force:true});}
});
