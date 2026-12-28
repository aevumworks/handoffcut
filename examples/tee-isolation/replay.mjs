import OpenAI from 'openai';
import {readFileSync} from 'node:fs';
import {isolatedTee,isolateEvents} from '../../isolate-stream-events.mjs';

const chunk=choice=>({id:'invented_c',object:'chat.completion.chunk',created:1,model:'fixture',choices:[choice]});
const frames=[
    chunk({index:0,delta:{role:'assistant',audio:{id:'invented_a',data:'YWJj',transcript:'fixture A'}}}),
    chunk({index:0,delta:{audio:{data:'ZA==',transcript:'fixture B'}},finish_reason:'stop'}),
    chunk({index:0,delta:{audio:{expires_at:0}}}),
];
const sse=frames.map(f=>'data: '+JSON.stringify(f)+'\n\n').join('')+'data: [DONE]\n\n';
let fetches=0;
const client=new OpenAI({apiKey:'invented-local-key',maxRetries:0,fetch:async()=>{
    fetches++;
    return new Response(sse,{headers:{'content-type':'text/event-stream'}});
}});
const params={model:'fixture',messages:[{role:'user',content:'invented prompt'}],stream:true};
const get=()=>client.chat.completions.create(params);
async function collect(branch,mutate=false){
    const out=[];
    for await(const event of branch){
        if(mutate&&event.choices[0].delta.audio?.transcript){
            // Invented logger redaction; mutate only the delivered object.
            event.choices[0].delta.audio.transcript='redacted';
            event.choices[0].finish_reason='length';
        }
        const c=event.choices[0];
        out.push({transcript:c.delta.audio?.transcript??null,reason:c.finish_reason??null,
            reason_is_present:Object.hasOwn(c,'finish_reason')});
    }
    return out;
}
const direct=await collect(await get());
let [a,b]=(await get()).tee();
const rawUnchanged=[await collect(a),await collect(b)];
[a,b]=(await get()).tee();
const shared=[await collect(a,true),await collect(b)];
[a,b]=isolatedTee(await get());
const isolated=[await collect(a,true),await collect(b)];
[a,b]=(await get()).tee();
const lateClone=[await collect(a,true),await collect(isolateEvents(b))];
[a,b]=isolatedTee(await get());
await a.return(); // cancel before first next; sibling remains intact
const beforeStartCancel=await collect(b);
[a,b]=isolatedTee(await get());
const first=await a.next();if(first.done)throw new Error('unexpected completion');
await a.return();
const afterFirstCancel=await collect(b);

const same=(x,y)=>JSON.stringify(x)===JSON.stringify(y);
if(!rawUnchanged.every(x=>same(x,direct))||same(shared[1],direct)||!same(isolated[1],direct)||
   same(lateClone[1],direct)||!same(beforeStartCancel,direct)||!same(afterFirstCancel,direct)||
   !direct.every(x=>x.reason_is_present)||fetches!==7)throw new Error('unexpected native tee behavior');
console.log(JSON.stringify({sdk:JSON.parse(readFileSync(new URL('./node_modules/openai/package.json',import.meta.url))).version,
    scope:'actual SDK fake SSE of invented events; no live model/audio playback',
    fetches,direct,rawUnchanged,shared,isolated,lateClone,beforeStartCancel,afterFirstCancel},null,2));
