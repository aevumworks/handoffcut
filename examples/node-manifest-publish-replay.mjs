/** Actual Node rename with a separate held-reader process, no private files. */
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdtemp,writeFile,readFile,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import path from 'node:path';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {createInterface} from 'node:readline';
import {publishBounded} from '../bounded-manifest-publish.mjs';
const root=await mkdtemp(path.join(tmpdir(),'handoff-publish-'));
const target=path.join(root,'manifest.json'),staged=path.join(root,'staged.json');
const old=Buffer.from('fictional-old'),next=Buffer.from('fictional-new');
const sha=b=>createHash('sha256').update(b).digest('hex');
let child;
try{
  await writeFile(target,old);await writeFile(staged,next);
  // Windows uses native CreateFileW without delete sharing; POSIX uses an open reader.
  child=spawn(process.env.PYTHON||'python',['-S','-B','-c',
    'from pathlib import Path\nimport sys\nfrom test_atomic_publish_receipt import held_reader\nwith held_reader(Path(sys.argv[1])):\n print("READY",flush=True);sys.stdin.readline()',
    target],{stdio:['pipe','pipe','inherit']});
  const closed=once(child,'exit');
  const lines=createInterface({input:child.stdout});
  const [ready]=await Promise.race([once(lines,'line'),closed.then(()=>{throw new Error('holder exited before ready')})]);
  assert.equal(ready,'READY');
  let released=false;
  async function release(){
    if(released)return;
    released=true;
    child.stdin.end('\n');const [code]=await closed;assert.equal(code,0);
  }
  let pauses=0;
  const result=await publishBounded({staged,target,oldSha:sha(old),newSha:sha(next),maxAttempts:2,delayMs:0},
   {pause:async()=>{pauses++;assert.deepEqual(await readFile(target),old);assert.deepEqual(await readFile(staged),next);await release();}});
  await release();
  assert.equal(result.status,'published');
  assert.deepEqual(await readFile(target),next);
  if(process.platform==='win32'){
     assert.deepEqual(result.attempts,[{outcome:'blocked',preserved:true},{outcome:'published'}]);
     assert.equal(pauses,1);
  }else{assert.deepEqual(result.attempts,[{outcome:'published'}]);assert.equal(pauses,0);}
  // A pinned retry must not overwrite a replacement from another writer.
  await writeFile(target,old);await writeFile(staged,next);
  const precondition=await publishBounded({staged,target,oldSha:sha(old),newSha:sha(next),maxAttempts:2,delayMs:0},
   {replace:async()=>{const e=new Error('fictional denial');e.code='EPERM';throw e;},
    pause:async()=>writeFile(target,'fictional-newer')});
  assert.equal(precondition.status,'precondition_changed');
  assert.equal(precondition.attempts.length,1);
  assert.equal((await readFile(target)).toString(),'fictional-newer');
  assert.deepEqual(await readFile(staged),next);
  console.log(JSON.stringify({platform:process.platform,result,pauses,changed_precondition:precondition.status}));
}finally{
  if(child&&child.exitCode===null){child.kill();await once(child,'exit').catch(()=>{});}
  await rm(root,{recursive:true,force:true});
}
