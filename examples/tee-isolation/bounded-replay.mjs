import OpenAI from 'openai';
import {boundedEventFanout} from '../../bounded-event-fanout.mjs';
const N=128,CAP=4;
const chunks=Array.from({length:N},(_,i)=>({id:'fixture',object:'chat.completion.chunk',created:1,model:'m',
 choices:[{index:0,delta:{content:'fixture-'+i},finish_reason:i===N-1?'stop':null}]}));
const sse=chunks.map(f=>'data: '+JSON.stringify(f)+'\n\n').join('')+'data: [DONE]\n\n';
let requests=0;
const client=new OpenAI({apiKey:'invented-local-key',maxRetries:0,fetch:async()=>{
    requests++;return new Response(sse,{headers:{'content-type':'text/event-stream'}});
}});
const params={model:'m',messages:[{role:'user',content:'fixture'}],stream:true};
const stream=()=>client.chat.completions.create(params);
const expected=chunks.map(x=>x.choices[0].delta.content);
const same=x=>JSON.stringify(x)===JSON.stringify(expected);
async function collect(branch,{mutate=false}={}){
    const out=[];
    for await(const event of branch){
        out.push(event.choices[0].delta.content);
        if(mutate)event.choices[0].delta.content='edited';
    }
    return out;
}
let [a,b]=(await stream()).tee();
const rawFast=await collect(a),rawLate=await collect(b);
if(!same(rawFast)||!same(rawLate))throw new Error('native control not exact');

async function runBounded(cancel){
    const f=boundedEventFanout(await stream(),{capacity:CAP});
    const [fast,slow]=f.branches;
    const fastValues=[];
    // Consume exactly capacity while the sibling remains unstarted.
    for(let i=0;i<CAP;i++){
        const x=await fast.next();fastValues.push(x.value.choices[0].delta.content);
        x.value.choices[0].delta.content='edited';
    }
    const pending=fast.next();
    await new Promise(resolve=>setImmediate(resolve));
    const before=f.snapshot();
    if(before.producedEvents!==CAP||before.queued[1]!==CAP||!before.awaiting[0]||before.inFlight)
        throw new Error('source pulled beyond bounded backlog');
    let slowRun;
    if(cancel)await slow.return();else slowRun=collect(slow);
    const next=await pending;
    if(next.done)throw new Error('premature termination');
    fastValues.push(next.value.choices[0].delta.content);
    fastValues.push(...await collect(fast,{mutate:true}));
    const slowValues=cancel?[]:await slowRun;
    const final=f.snapshot();
    if(!same(fastValues)||(!cancel&&!same(slowValues))||final.maxQueued.some(n=>n>CAP)||final.queued.some(n=>n!==0))
        throw new Error('bounded delivery mismatch');
    return {cancelSlow:cancel,atBlockedDemand:before,final,fastExact:true,slowExact:cancel?null:true,
        fastCount:fastValues.length,slowCount:slowValues.length};
}
const resumed=await runBounded(false),canceled=await runBounded(true);
console.log(JSON.stringify({scope:'actual SDK synthetic SSE; application event queue, not network buffering or measured memory',
    requests,nativeFastBeforeSlow:rawFast.length,nativeLateExact:true,capacity:CAP,resumed,canceled},null,2));
