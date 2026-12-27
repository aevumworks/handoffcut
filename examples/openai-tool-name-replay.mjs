// Offline native SDK test for an explicit provider-specific function-name policy.
import OpenAI from "openai";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {nameReview} from "../tool-name-policy.mjs";
const version=JSON.parse(readFileSync(new URL("./package.json",import.meta.resolve("openai")),"utf8")).version;

const payload='{"city":"SF"}';
const fixtures=[
    {name:"single",parts:["get_weather"],approved:"get_weather",policy:"stable"},
    {name:"split",parts:["get_","weather"],approved:"get_weather",policy:"append"},
    {name:"repeat_identity",parts:["get_weather","get_weather"],approved:"get_weather",policy:"stable"},
    {name:"same_frames_append",parts:["get_weather","get_weather"],approved:"get_weatherget_weather",policy:"append"},
    {name:"changed_identity",parts:["get_weather","get_stock"],approved:"get_weather",policy:"stable"},
    {name:"wrong_split",parts:["get_","stock"],approved:"get_weather",policy:"append"},
];

function event(choice,tool,name,index){
    const functionDelta={arguments:index===0?payload:""};
    if(name!==null)functionDelta.name=name;
    return {index:choice,finish_reason:null,delta:{
        ...(index===0?{role:"assistant"}:{}),
        tool_calls:[{index:tool,...(index===0?{id:"call_"+choice,type:"function"}:{}),function:functionDelta}]
    }};
}
function finish(choice){return {index:choice,finish_reason:"tool_calls",delta:{}};}
function frame(choice){return {id:"fixture-chat",object:"chat.completion.chunk",created:1,model:"fixture",choices:[choice]};}

async function run(fixture,kind){
    // Interleave two choices sharing the tool index but not owner or function name.
    const frames=[frame(event(0,0,fixture.parts[0],0)),frame(event(1,0,"get_time",0)),
        ...fixture.parts.slice(1).map((part,i)=>frame(event(0,0,part,i+1))),frame(finish(1)),frame(finish(0))];
    const body=frames.map(f=>"data: "+JSON.stringify(f)+"\n\n").join("")+"data: [DONE]\n\n";
    let requests=0;
    const client=new OpenAI({apiKey:"offline-fixture",maxRetries:0,baseURL:"https://fixture.invalid/v1",
        fetch:async request=>{
            assert.equal(new URL(request.url??request).hostname,"fixture.invalid");requests++;
            return new Response(body,{status:200,headers:{"content-type":"text/event-stream"}});
        }});
    const req={model:"fixture",messages:[{role:"user",content:"fixture"}],n:2};
    let result;
    if(kind==="helper"){
        try{
            const final=await client.chat.completions.stream(req).finalChatCompletion();
            result={names:final.choices.map(c=>c.message.tool_calls[0].function.name),error:null};
        }catch(e){result={names:null,error:e.constructor.name};}
    }else{
        const byChoice=new Map(), terminal=new Set();
        for await(const chunk of await client.chat.completions.create({...req,stream:true})){
            for(const choice of chunk.choices){
                for(const tc of choice.delta.tool_calls??[]){
                    assert.equal(tc.index,0);
                    if(!byChoice.has(choice.index))byChoice.set(choice.index,{parts:[],arguments:"",id:null});
                    const row=byChoice.get(choice.index);
                    if(tc.id!==undefined&&tc.id!==null)row.id=tc.id;
                    if(tc.function.name!==undefined&&tc.function.name!==null)row.parts.push(tc.function.name);
                    row.arguments+=tc.function.arguments??"";
                }
                if(choice.finish_reason==="tool_calls")terminal.add(choice.index);
            }
        }
        const a=byChoice.get(0),b=byChoice.get(1);
        assert.equal(a.id,"call_0");assert.equal(b.id,"call_1");
        assert.equal(a.arguments,payload);assert.equal(b.arguments,payload);
        assert.deepEqual([...terminal].sort(),[0,1]);
        assert.deepEqual(b.parts,["get_time"]);
        result={parts:a.parts,approvedMatch:nameReview(a.parts,fixture.policy,fixture.approved),
                undefinedPolicyMatch:nameReview(a.parts,undefined,fixture.approved)};
    }
    assert.equal(requests,1);
    return result;
}
const results=[];
for(const fixture of fixtures){
    const helper=await run(fixture,"helper");
    const raw=await run(fixture,"raw");
    assert.deepEqual(raw.parts,fixture.parts);
    assert.equal(raw.approvedMatch,!["changed_identity","wrong_split"].includes(fixture.name));
    assert.equal(raw.undefinedPolicyMatch,false);
    results.push({fixture:fixture.name,policy:fixture.policy,approved:fixture.approved,helper,raw});
}
assert.deepEqual(results[2].helper,results[3].helper);
assert.equal(results[1].helper.names[0],"weather");
assert.equal(results[2].helper.names[0],"get_weather");
assert.equal(results[3].helper.names[0],"get_weather");
assert.deepEqual(results[2].raw.parts,results[3].raw.parts);
console.log(JSON.stringify({version,results},null,2));
