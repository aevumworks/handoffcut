/** A caller-approved bounded retry on a private, quiet single-writer directory. */
import {createHash} from 'node:crypto';
import {lstat,readFile,rename,realpath} from 'node:fs/promises';
import path from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
const MAX=8*1024*1024;
const hash=bytes=>createHash('sha256').update(bytes).digest('hex');
const pin=x=>typeof x==='string'&&/^[0-9a-f]{64}$/.test(x);
const retryable=new Set(['EPERM','EACCES','EBUSY']);
async function fingerprint(file){
  const before=await lstat(file);
  if(!before.isFile()||before.isSymbolicLink()||before.nlink!==1||before.size>MAX)throw new Error('ordinary bounded single-link file required');
  const bytes=await readFile(file);
  const after=await lstat(file);
  if(bytes.length!==before.size||after.size!==before.size||after.ino!==before.ino||
      after.dev!==before.dev||after.mtimeMs!==before.mtimeMs||after.ctimeMs!==before.ctimeMs)throw new Error('file changed');
  return hash(bytes);
}
async function absent(file){
  try{await lstat(file);return false;}catch(e){if(e.code==='ENOENT')return true;throw e;}
}
export async function publishBounded({staged,target,oldSha,newSha,maxAttempts,delayMs},
    {pause=delay,replace=rename,assertOwner=()=>{}}={}){
  if(!pin(oldSha)||!pin(newSha)||oldSha===newSha||!Number.isInteger(maxAttempts)||
      maxAttempts<1||maxAttempts>5||!Number.isInteger(delayMs)||delayMs<0||delayMs>1000)
    throw new TypeError('explicit pins and bounded retry policy required');
  if(await realpath(path.dirname(staged))!==await realpath(path.dirname(target))||
     await realpath(staged)===await realpath(target))throw new Error('distinct sibling files required');
  const attempts=[];
  if(typeof assertOwner!=='function')throw new TypeError('synchronous ownership assertion required');
  const owns=()=>{
    try{
      const value=assertOwner();
      // A thenable cannot serve as the synchronous fence before rename.
      if(value&&typeof value.then==='function'){Promise.resolve(value).catch(()=>{});return false;}
      return true;
    }catch{return false;}
  };
  for(let i=0;i<maxAttempts;i++){
    if(!owns())return {status:"ownership_lost",attempts};
    try{
      if(await fingerprint(staged)!==newSha||await fingerprint(target)!==oldSha)
        return {status:'precondition_changed',attempts};
    }catch{return {status:'precondition_unavailable',attempts};}
    if(!owns())return {status:"ownership_lost",attempts};
    try{await replace(staged,target);}
    catch(e){
      let preserved=false;
      try{preserved=await fingerprint(staged)===newSha&&await fingerprint(target)===oldSha;}catch{}
      const allowed=retryable.has(e?.code);
      attempts.push({outcome:allowed?'blocked':'other_error',preserved});
      if(!preserved||!allowed)return {status:'uncertain',attempts};
      if(i+1===maxAttempts)return {status:'blocked_preserved',attempts};
      await pause(delayMs);
      continue;
    }
    let matched=false;
    try{matched=owns()&&await absent(staged)&&await fingerprint(target)===newSha&&owns();}catch{}
    attempts.push({outcome:matched?'published':'unverified'});
    return {status:matched?'published':'uncertain',attempts};
  }
  throw new Error('unreachable');
}
