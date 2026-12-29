import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
const moduleRoot=await fs.mkdtemp(path.join(os.tmpdir(),'rewind-module-'));
try {
 const input=await fs.readFile(process.argv[2]);
 assert.equal(createHash('sha256').update(input).digest('hex'),'0c6a6f880852c0db219f4e1dcd4c95361fb1127ec108831949b0d8a02280be3e');
 await fs.writeFile(path.join(moduleRoot,'rewindFileOps.ts'),input);
 await fs.writeFile(path.join(moduleRoot,'package.json'),JSON.stringify({type:'module'}));
 const core=path.join(moduleRoot,'node_modules','@google','gemini-cli-core');
 const diff=path.join(moduleRoot,'node_modules','diff');
 for (const directory of [core,diff]) {await fs.mkdir(directory,{recursive:true}); await fs.writeFile(path.join(directory,'package.json'),JSON.stringify({type:'module',exports:'./index.js'}));}
 await fs.writeFile(path.join(core,'index.js'),`export const getFileDiffFromResultDisplay = value => value;
 export const computeModelAddedAndRemovedLines = stats => stats;
 export const coreEvents = {emitFeedback(){throw new Error('unexpected feedback')}};
 export const debugLogger = {error(){throw new Error('unexpected error')},debug(){}};`);
 await fs.writeFile(path.join(diff,'index.js'),`export function createPatch(){throw new Error('smart revert not in test scope')}
 export function applyPatch(){throw new Error('smart revert not in test scope')}`);
 const {calculateTurnStats,calculateRewindImpact,revertFileChanges}=await import(pathToFileURL(path.join(moduleRoot,'rewindFileOps.ts')).href);
const records=[];
for(let n=1;n<=5;n++) for(let names=1;names<=3;names++) for(let repeats=1;repeats<=3;repeats++){
 const root=await fs.mkdtemp(path.join(os.tmpdir(),'rewind-fixture-'));
 try{
 const user={id:'u',type:'user',content:[{text:'fictional test'}]};
 const toolCalls=[];const expected=new Map();
 for(let i=0;i<n;i++){
  const fileName=`item${i%names}.ts`;const filePath=path.join(root,`dir${i}`,fileName);
  await fs.mkdir(path.dirname(filePath),{recursive:true});
  expected.set(filePath,'before\n');let prior='before\n';
  for(let j=0;j<repeats;j++){
   const next=`after ${j}\n`;toolCalls.push({resultDisplay:{filePath,fileName,originalContent:prior,newContent:next,isNewFile:false,diffStat:{addedLines:1,removedLines:1},fileDiff:'fixture'}});prior=next;
  }
  await fs.writeFile(filePath,prior);
 }
 const conversation={messages:[user,{id:'g',type:'gemini',toolCalls}]};
 const turn=calculateTurnStats(conversation,user), impact=calculateRewindImpact(conversation,user);
 await revertFileChanges(conversation,'u');
 let restored=0;for(const [p,original] of expected){assert.equal(await fs.readFile(p,'utf8'),original);restored++}
 records.push({paths:n,distinctNames:Math.min(n,names),repeats,turnCount:turn.fileCount,impactCount:impact.fileCount,restored});
 } finally{await fs.rm(root,{recursive:true,force:true})}
}
const wrong=records.filter(r=>r.turnCount!==r.restored||r.impactCount!==r.restored);
assert.equal(records.length,45); console.log(JSON.stringify({cases:records.length,underreported:wrong.length,totalRestored:records.reduce((s,r)=>s+r.restored,0),records},null,2));

} finally { await fs.rm(moduleRoot,{recursive:true,force:true}); }
