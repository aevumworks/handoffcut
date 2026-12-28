/** Actual pinned AsyncLocalStorage lock-owner logic with a fictional lease adapter. */
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdtemp,writeFile,readFile,rename,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {publishBounded} from '../bounded-manifest-publish.mjs';

const raw=await readFile(process.argv[2]);
const sha=b=>createHash('sha256').update(b).digest('hex');
assert.equal(sha(raw),'061a31a236b65fba433f90a980fc21b7b55d62eb5c099db84275338eef76e587');
const original=raw.toString('utf8');
const root=await mkdtemp(path.join(tmpdir(),'linger-lock-fence-'));
try{
  // Replace only the dependency import with a fictional lease adapter.
  // The pinned source's AsyncLocalStorage, queue, fence, callback and release
  // logic is otherwise exact. No real proper-lockfile heartbeat is simulated.
  const stub=path.join(root,'lease.mjs');
  await writeFile(stub,`let owner;
export let releases=0;
export default {async lock(path,options){owner=options;return async()=>{releases++;};}};
export function compromise(){owner.onCompromised(new Error("fictional lease loss"));}
`);
  const module=path.join(root,'filesystem-lock.ts');
  const adapted=original.replace('import lockfile from "proper-lockfile";','import lockfile from "./lease.mjs";');
  assert.notEqual(adapted,original);
  await writeFile(module,adapted);
  const {withDirectoryLock,assertDirectoryLock}=await import(pathToFileURL(module));
  const lease=await import(pathToFileURL(stub));
  const target=path.join(root,'manifest'),staged=path.join(root,'temp');
  const old='fictional-old',next='fictional-new';
  const outcomes=[];
  for(const scenario of ['valid_retry','lost_during_pause','lost_after_rename']){
    await writeFile(target,old);await writeFile(staged,next);
    let attempts=0;let receipt;let outer='returned';
    const releasesBefore=lease.releases;
    try{
      await withDirectoryLock(root,async()=>{
        receipt=await publishBounded({staged,target,oldSha:sha(old),newSha:sha(next),maxAttempts:2,delayMs:0},{
          assertOwner:assertDirectoryLock,
          replace:async(a,b)=>{
            attempts++;
            if(scenario!=='lost_after_rename'&&attempts===1)
              throw Object.assign(new Error('fictional holding reader'),{code:'EPERM'});
            await rename(a,b);
            if(scenario==='lost_after_rename')lease.compromise();
          },
          pause:async()=>{if(scenario==='lost_during_pause')lease.compromise();}
        });
        return receipt;
      });
    }catch(e){assert.equal(e.message,'fictional lease loss');outer='rejected';}
    const observed=await readFile(target,'utf8');
    const result={scenario,attempts,outer,receipt,published_bytes:observed===next?'new':'old',
      releases:lease.releases-releasesBefore};
    outcomes.push(result);
    if(scenario==='valid_retry')assert.equal(receipt.status,'published');
    if(scenario==='lost_during_pause'){
      assert.equal(attempts,1);assert.equal(receipt.status,'ownership_lost');
      assert.equal(observed,old);assert.equal(await readFile(staged,'utf8'),next);
    }
    if(scenario==='lost_after_rename'){
      assert.equal(receipt.status,'uncertain');assert.equal(observed,next);
    }
    assert.equal(outer,scenario==='valid_retry'?'returned':'rejected');
  }
  console.log(JSON.stringify({source_sha256:sha(raw),outcomes},null,2));
}finally{await rm(root,{recursive:true,force:true});}
