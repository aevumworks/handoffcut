/** Actual pinned isolated Linger atomicWrite helper; fictional snapshot/manifest only. */
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdtemp,writeFile,readFile,readdir,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {createInterface} from 'node:readline';

const raw=await readFile(process.argv[2]);
const sha=b=>createHash('sha256').update(b).digest('hex');
assert.equal(sha(raw),'ff0123d70d0fb9efd5867be5452b94ca6a1b47de717f32bfba6372a9d428d07d');
const source=raw.toString('utf8');
const start=source.indexOf('async function atomicWrite(');
const missing=source.indexOf('function isMissing(',start);
const end=source.indexOf('\n}',missing)+2;
assert.ok(start>=0&&missing>start&&end>missing);
const root=await mkdtemp(path.join(tmpdir(),'linger-raw-publication-'));
let child;
try{
  // Keep exact function bodies. Provide an explicit fictional lock oracle,
  // not Linger's directory lock or the full Raw writer.
  const helper=path.join(root,'helper.ts');
  await writeFile(helper,"import fs from 'node:fs/promises';\nimport {randomUUID} from 'node:crypto';\nlet lockChecks=0;let failAt=0;\nexport function setFailure(n:number){lockChecks=0;failAt=n;}\nfunction assertDirectoryLock(){lockChecks++;if(lockChecks===failAt)throw new Error('fictional lost lock');}\nexport "+source.slice(start,end));
  const {atomicWrite,setFailure}=await import(pathToFileURL(helper));
  const folder=path.join(root,'raw');
  await (await import('node:fs/promises')).mkdir(folder);
  const old='fictional old',next='fictional new';
  const prior=sha(old),update=sha(next);
  const manifest=path.join(folder,'manifest.json');
  await atomicWrite(path.join(folder,prior+'.md'),old);
  await atomicWrite(manifest,JSON.stringify({contentHash:prior}));
  child=spawn(process.env.PYTHON||'python',['-S','-B','-c',
    'from pathlib import Path\nimport sys\nfrom test_atomic_publish_receipt import held_reader\nwith held_reader(Path(sys.argv[1])):\n print("READY",flush=True);sys.stdin.readline()',manifest],
    {stdio:['pipe','pipe','inherit']});
  const closed=once(child,'exit');
  const lines=createInterface({input:child.stdout});
  const [ready]=await Promise.race([once(lines,'line'),closed.then(()=>{throw new Error('holder exited early')})]);
  assert.equal(ready,'READY');
  // Same ordering as Linger's source: write snapshot, then manifest.
  await atomicWrite(path.join(folder,update+'.md'),next);
  let errorCode=null;
  try{await atomicWrite(manifest,JSON.stringify({contentHash:update}));}
  catch(e){errorCode=e.code??'other';}
  const before=JSON.parse(await readFile(manifest,'utf8')).contentHash;
  const files=await readdir(folder);
  assert.ok(files.includes(prior+'.md')&&files.includes(update+'.md'));
  assert.equal(files.filter(f=>f.endsWith('.tmp')).length,0);
  assert.equal(await readFile(path.join(folder,prior+'.md'),'utf8'),old);
  assert.equal(await readFile(path.join(folder,update+'.md'),'utf8'),next);
  if(process.platform==='win32'){
    assert.ok(['EPERM','EACCES','EBUSY'].includes(errorCode),String(errorCode));
    assert.equal(before,prior);
  }else{assert.equal(errorCode,null);assert.equal(before,update);}
  child.stdin.end('\n');const [childCode]=await closed;assert.equal(childCode,0);
  if(errorCode!==null)await atomicWrite(manifest,JSON.stringify({contentHash:update}));
  assert.equal(JSON.parse(await readFile(manifest,'utf8')).contentHash,update);
  // Explicit second lock assertion failure, before rename: temporary cleanup,
  // published revision remains unchanged. Not the real directory lock.
  setFailure(2);
  let refused=false;
  try{await atomicWrite(manifest,JSON.stringify({contentHash:prior}));}
  catch(e){refused=e.message==='fictional lost lock';}
  assert.ok(refused);
  assert.equal(JSON.parse(await readFile(manifest,'utf8')).contentHash,update);
  assert.equal((await readdir(folder)).filter(f=>f.endsWith('.tmp')).length,0);
  console.log(JSON.stringify({platform:process.platform,node:process.version,rename_error:errorCode,
    manifest_before_release:before===prior?'old':'new',both_snapshots_preserved:true,
    temp_manifest_removed:true,explicit_recovery:'new',lock_oracle_refused_and_preserved:true}));
}finally{
  if(child&&child.exitCode===null){child.kill();await once(child,'exit').catch(()=>{});}
  await rm(root,{recursive:true,force:true});
}
