import {Runner} from '@openai/agents';
import {filesystem,InMemoryMemoryStore,Manifest,file,memory,SandboxAgent,shell} from '@openai/agents/sandbox';
import {UnixLocalSandboxClient} from '@openai/agents/sandbox/local';
import {assistantMessage,functionCall,modelResponder,ScriptedModel} from '@openai/agents/testing';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
const sha=b=>createHash('sha256').update(b).digest('hex');
const files=['memories/MEMORY.md','memories/memory_summary.md','memories/skills/fixture.md'].sort();
const expected=Buffer.from('synthetic-violet-marker\n');
const approved={files:files.map(path=>({path,sha256:sha(expected)}))};
const localRoster=sandbox=>({files:files.flatMap(path=>{try{return [{path,sha256:sha(readFileSync(sandbox.state.workspaceRootPath+'/'+path))}]}catch(e){if(e.code==='ENOENT')return [];throw e}})});
const storeRoster=async store=>{const out=[];for(const path of files){const b=await store.read(path);if(b!==null)out.push({path,sha256:sha(b)})}return {files:out}};
async function run(mode){
 const store=new InMemoryMemoryStore();
 let current;const observed=[];
 const chat=modelResponder(async({request})=>{observed.push({current_prompt:request.systemInstructions.includes('synthetic-violet-marker'),older_prompt:request.systemInstructions.includes('synthetic-older-marker'),receiver:localRoster(current),store_at_prompt:await storeRoster(store)});return [assistantMessage('Recorded.')];});
 const note={rollout_slug:'fixture',rollout_summary:'synthetic-violet-marker',raw_memory:'- synthetic-violet-marker'};
 const command={cmd:'printf "%s\\n" "synthetic-violet-marker" | tee memories/MEMORY.md memories/skills/fixture.md > memories/memory_summary.md'};
 const agent=new SandboxAgent({name:'Fixture',model:new ScriptedModel([chat,chat]),capabilities:[filesystem(),shell(),memory({store,generate:{phaseOneModel:new ScriptedModel(Array(2).fill([assistantMessage(JSON.stringify(note))])),phaseTwoModel:new ScriptedModel(Array(2).fill([[functionCall('exec_command',command,{callId:'call_1'})],[assistantMessage('Done.')]]).flat())}})]});
 const runner=new Runner({tracingDisabled:true});
 let first;
 for(let run=0;run<2;run++){
  const entries=run===1&&['copy_empty','copy_older'].includes(mode)?{'memories/memory_summary.md':file({content:mode==='copy_empty'?'':'synthetic-older-marker'})}:{};
  current=await new UnixLocalSandboxClient().create({manifest:new Manifest({entries})});
  try{
   await runner.run(agent,'synthetic fixture turn '+run,{sandbox:{session:current}});
   if(run===0){
    const source=localRoster(current);
    if(JSON.stringify(source)!==JSON.stringify(approved))throw Error('unexpected source marker');
    const prior_store=await storeRoster(store);
    if(mode!=='baseline')for(const path of files)await store.write(path,readFileSync(current.state.workspaceRootPath+'/'+path));
    first={source,prior_store,settled_store:await storeRoster(store)};
   }
  }finally{await current.close()}
 }
 return {mode,first,second:observed[1]};
}
const rows=[];
for(const mode of ['baseline','copy_absent','copy_empty','copy_older'])rows.push(await run(mode));
console.log(JSON.stringify({approved,rows},null,2));
