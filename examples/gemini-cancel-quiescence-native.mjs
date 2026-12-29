import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
import { readFileSync } from 'node:fs';
const root=pathToFileURL(resolve(process.argv[2])+'/');
const manifest=JSON.parse(readFileSync(new URL('package.json',root),'utf8'));
if(manifest.name!=='@google/gemini-cli-core'||manifest.version!=='0.74.1')throw Error('use pinned test SDK');
const { Scheduler } = await import(new URL('dist/src/scheduler/scheduler.js', root));
const { ROOT_SCHEDULER_ID } = await import(new URL('dist/src/scheduler/types.js', root));
const { MessageBus } = await import(new URL('dist/src/confirmation-bus/message-bus.js', root));
const { PolicyEngine } = await import(new URL('dist/src/policy/policy-engine.js', root));
const { ApprovalMode, PolicyDecision } = await import(new URL('dist/src/policy/types.js', root));
const { Kind } = await import(new URL('dist/src/tools/tools.js', root));
async function run(mode){
const name='fictional_probe';
const policy=new PolicyEngine({rules:[{toolName:name,decision:PolicyDecision.ALLOW,priority:100}],defaultDecision:PolicyDecision.DENY,approvalMode:ApprovalMode.DEFAULT});
const messageBus=new MessageBus(policy,false);
let scheduler, events=[];
const caller=new AbortController();
const tool={name,displayName:name,description:'in-memory marker only',kind:Kind.Edit,canUpdateOutput:false,
 schema:{name,parametersJsonSchema:{type:'object',properties:{}}},
 build:params=>({params,getDescription:()=>name,toolLocations:()=>[],shouldConfirmExecute:async()=>false,
  execute:async({abortSignal})=>{
   events.push('started');abortSignal.addEventListener('abort',()=>events.push('abort_observed'),{once:true});
   events.push('cancel_request');if(mode!=='native')caller.abort();scheduler.cancelAll();events.push('cancel_return');
   await Promise.resolve();if(!abortSignal.aborted || mode==='ignores_abort')events.push('effect');events.push('settled');
   return {llmContent:'marker',returnDisplay:'marker'};
  }})};
const registry={getTool:n=>n===name?tool:undefined,getAllToolNames:()=>[name]};
const config={getPolicyEngine:()=>policy,toolRegistry:registry,getToolRegistry:()=>registry,getHookSystem:()=>undefined,
 isInteractive:()=>false,getApprovalMode:()=>ApprovalMode.DEFAULT,getTelemetryLogPromptsEnabled:()=>false,
 getTelemetryTracesEnabled:()=>false,getUsageStatisticsEnabled:()=>false,getTelemetryEnabled:()=>false,getSessionId:()=> 'fictional',
 getShellExecutionConfig:()=>({}),getActiveModel:()=> 'fictional',isContextManagementEnabled:()=>false,getEnableHooks:()=>false};
scheduler=new Scheduler({context:{config,toolRegistry:registry,messageBus,promptId:'p'},getPreferredEditor:()=>undefined,schedulerId:ROOT_SCHEDULER_ID});
try {const r=await scheduler.schedule([{callId:'c1',name,args:{},isClientInitiated:false,prompt_id:'p',schedulerId:ROOT_SCHEDULER_ID}],caller.signal);events.push('reported');return {mode,status:r[0]?.status,events};}
finally{scheduler.dispose()}

}

const cases=[];for(let i=0;i<3;i++)for(const mode of ['native','explicit_abort','ignores_abort'])cases.push(await run(mode));
console.log(JSON.stringify({sdk:manifest.name+'@'+manifest.version,cases}));
