// Actual OpenAI Node helper vs separately consumed raw choice evidence.
import OpenAI from "openai";
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync, writeFileSync, mkdtempSync, rmSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {fileURLToPath} from "node:url";
import {spawnSync} from "node:child_process";
const version=JSON.parse(readFileSync(new URL("./package.json",import.meta.resolve("openai")),"utf8")).version;
const python=process.env.PYTHON??"python";
const digest=x=>createHash("sha256").update(x,"utf8").digest("hex");
const args='{"query":"图😀"}';
const plan={choices:[0,1],calls:[0,1].map(i=>({choice:i,tool:0,id:"call_"+i,name:"lookup",arguments_sha256:digest(args)}))};
const contract={selected_choice:0,plan};
const root=mkdtempSync(join(tmpdir(),"handoff-node-selected-"));
const approved=join(root,"approved.json"),observed=join(root,"observed.json");
const approvedBytes=JSON.stringify(contract);
writeFileSync(approved,approvedBytes,{flag:"wx"});

function chunk(choice,delta,finish_reason=null){
    return {id:"fixture",object:"chat.completion.chunk",created:1,model:"fixture",
        choices:[{index:choice,delta,finish_reason}]};
}
function start(choice,id){
    return chunk(choice,{role:"assistant",tool_calls:[{index:0,id,type:"function",function:{name:"lookup",arguments:args.slice(0,7)}}]});
}
function endArgs(choice){return chunk(choice,{tool_calls:[{index:0,function:{arguments:args.slice(7)}}]});}
function wire(order,{ids=["call_0","call_1"],late=false,wrong=false}={}){
    const chunks=[start(0,ids[0]),start(1,ids[1]),endArgs(0),endArgs(1),
        ...order.map(i=>chunk(i,{},wrong&&i===0?"length":"tool_calls"))];
    if(late)chunks.push(chunk(0,{tool_calls:[{index:0,function:{arguments:" "}}]}));
    return new TextEncoder().encode(chunks.map(c=>"data: "+JSON.stringify(c)+"\n\n").join("")+"data: [DONE]\n\n");
}
const cases={
    both_selected_first:wire([0,1]),
    both_sibling_first:wire([1,0]),
    selected_only_finished:wire([0]),
    sibling_only_finished:wire([1]),
    swapped_call_ids:wire([0,1],{ids:["call_1","call_0"]}),
    duplicate_call_ids:wire([0,1],{ids:["call_0","call_0"]}),
    selected_wrong_finish:wire([0,1],{wrong:true}),
    selected_late_fragment:wire([0,1],{late:true}),
};
function project(raw,chunk){
    for(const c of chunk.choices){
        for(const t of c.delta.tool_calls??[])
            raw.push({kind:"delta",choice:c.index,tool:t.index,id:t.id??null,
                name:t.function.name??null,fragment:t.function.arguments??""});
        if(c.finish_reason!=null)raw.push({kind:"finish",choice:c.index,reason:c.finish_reason});
    }
}
function receipt(raw,lifecycle){
    writeFileSync(observed,JSON.stringify({lifecycle,raw}));
    const invocation=spawnSync(python,["-S","-B",fileURLToPath(new URL("../selected_tool_receipt.py",import.meta.url)),
        approved,observed,"--require-contract-sha256",digest(approvedBytes)],{encoding:"utf8",timeout:10000});
    if(![0,1].includes(invocation.status))throw Error("receipt unavailable: "+invocation.stderr);
    const report=JSON.parse(invocation.stdout);
    delete report.contract_sha256;
    return report;
}
async function replay(bytes,size,helper){
    let requests=0;
    const client=new OpenAI({apiKey:"offline-fictional",baseURL:"https://fixture.invalid/v1",maxRetries:0,
        fetch:async request=>{
            assert.equal(new URL(request.url??request).hostname,"fixture.invalid");
            requests++;
            const stream=new ReadableStream({start(controller){
                for(let i=0;i<bytes.length;i+=size)controller.enqueue(bytes.slice(i,i+size));
                controller.close();
            }});
            return new Response(stream,{status:200,headers:{"content-type":"text/event-stream"}});
        }});
    const req={model:"fixture",messages:[{role:"user",content:"fixture"}],n:2};
    const raw=[],done=[];
    let lifecycle="iteration_returned",error=null;
    try{
        if(helper){
            const stream=client.chat.completions.stream(req);
            stream.on("chunk",c=>project(raw,c));
            stream.on("tool_calls.function.arguments.done",event=>{
                done.push([event.index,event.name,digest(event.arguments)]);
            });
            await stream.done();
        }else{
            for await(const chunk of await client.chat.completions.create({...req,stream:true}))project(raw,chunk);
        }
    }catch(e){
        lifecycle="aborted";
        error=e.constructor.name;
    }
    assert.equal(requests,1);
    const result={receipt:receipt(raw,lifecycle),lifecycle,error};
    if(helper){
        result.done_count=done.length;
        result.done_projection_sha256=digest(JSON.stringify(done));
    }
    return result;
}
try{
    const results={};
    const py=JSON.parse(readFileSync(new URL("./openai-selected-tool-observed.json",import.meta.url),"utf8"));
    for(const [name,body] of Object.entries(cases)){
        const raw=await replay(body,body.length,false),helper=await replay(body,body.length,true);
        assert.deepEqual(raw,await replay(body,1,false));
        assert.deepEqual(helper,await replay(body,1,true));
        // Only compare semantic receipt; Python raw evidence and Node raw
        // observations use the same independently authored selection plan.
        assert.deepEqual(raw.receipt,py.cases[name].selected_receipt,name);
        assert.equal(helper.done_projection_sha256,py.cases[name].done_projection_sha256,name);
        results[name]={raw,helper};
    }
    assert.equal(results.selected_only_finished.helper.done_projection_sha256,
                 results.sibling_only_finished.helper.done_projection_sha256);
    console.log(JSON.stringify({openai:version,mock_runs:4*Object.keys(cases).length,live_requests:0,cases:results},null,2));
}finally{
    rmSync(root,{recursive:true,force:true});
}
