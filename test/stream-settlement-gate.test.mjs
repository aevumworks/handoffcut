import assert from "node:assert/strict";
import {test} from "node:test";
import {spawnSync} from "node:child_process";
import {mkdtempSync,writeFileSync,rmSync,readFileSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {createHash} from "node:crypto";
import {fileURLToPath} from "node:url";
const cli=fileURLToPath(new URL("../cli.mjs",import.meta.url));
const receiver={authority:"receiver-demo",operation:"op-demo",target:"target-demo",payloadSha256:"a".repeat(64)};
const approved={stream:{operation:"op-demo",requestSha256:"b".repeat(64),expectedChoices:2},receiver};
const observed={operation:"op-demo",requestSha256:"b".repeat(64),lifecycle:"iteration_returned",
    events:[{index:0,finish_reason:"stop"},{index:1,finish_reason:"stop"}]};
const row={...receiver,effectId:"effect-1"};
const exportOf=(effects,complete=true)=>({operation:receiver.operation,complete,effects});

test("stream gate binds independent choice count, lifecycle and receiver settlement",()=>{
    const folder=mkdtempSync(join(tmpdir(),"handoff-stream-settlement-"));
    try{
        const a=join(folder,"approved.json"),b=join(folder,"observed.json");
        const bytes=JSON.stringify(approved),pin=createHash("sha256").update(bytes).digest("hex");
        writeFileSync(a,bytes);
        const cases=[
            [observed,exportOf([row]),0,true,"yes"],
            [{...observed,lifecycle:"iteration_failed"},exportOf([row]),1,false,"yes"],
            [{...observed,lifecycle:"not_opened",events:[]},exportOf([row]),1,false,"yes"],
            [{...observed,lifecycle:"not_observed",events:[]},exportOf([row]),1,false,"yes"],
            [{...observed,events:[observed.events[0]]},exportOf([row]),1,false,"yes"],
            [{...observed,events:[...observed.events,observed.events[0]]},exportOf([row]),1,false,"yes"],
            [{...observed,events:[observed.events[0],{index:1,finish_reason:"length"}]},exportOf([row]),1,false,"yes"],
            [{...observed,operation:"wrong-op"},exportOf([row]),1,false,"yes"],
            [{...observed,requestSha256:"c".repeat(64)},exportOf([row]),1,false,"yes"],
            [observed,exportOf([]),1,true,"no"],
            [observed,exportOf([row],false),1,true,"unknown"],
            [observed,exportOf([row,{...row,effectId:"effect-2"}]),1,true,"no"],
            [observed,exportOf([{...row,target:"wrong-target"}]),1,true,"no"],
            [{...observed,expectedChoices:1},exportOf([row]),2],
            [{...observed,lifecycle:"not_opened"},exportOf([row]),2],
            [{...observed,lifecycle:"unexpected"},exportOf([row]),2],
            [{...observed,events:[null]},exportOf([row]),2],
            [observed,exportOf([row,{...row,target:"wrong-target"}]),2],
            [observed,{...exportOf([row]),operation:"wrong-op"},2]
        ];
        const run=(stream,received,approval=pin)=>{
            writeFileSync(b,JSON.stringify(stream));
            const before=readFileSync(b);
            const p=spawnSync(process.execPath,[cli,"stream-settlement-gate",a,b,"-","--require-contract-sha256",approval],
                {input:JSON.stringify(received),encoding:"utf8",timeout:5000});
            assert.deepEqual(readFileSync(b),before);assert.equal(readFileSync(a,"utf8"),bytes);
            return p;
        };
        for(const [stream,received,status,streamMatched,exactlyOnce] of cases){
            const r=run(stream,received);assert.equal(r.status,status,r.stderr);
            if(status===2){assert.equal(r.stdout,"");continue;}
            const report=JSON.parse(r.stdout);
            assert.equal(report.contractSha256,pin);assert.equal(report.matched,status===0);
            assert.equal(report.streamMatched,streamMatched);assert.equal(report.receiver.exactlyOnce,exactlyOnce);
            assert.equal(report.wireTerminationVerified,false);assert.equal(report.toolInvocations,0);
            assert.equal(report.expectedChoices,2);
            for(const token of ["op-demo","target-demo","receiver-demo","effect-1"])assert.ok(!r.stdout.includes(token));
        }
        assert.equal(run(observed,exportOf([row]),"0".repeat(64)).status,2);
        const mismatch=structuredClone(approved);mismatch.stream.operation="wrong-op";
        writeFileSync(a,JSON.stringify(mismatch));
        const p=spawnSync(process.execPath,[cli,"stream-settlement-gate",a,b,"-"],{input:JSON.stringify(exportOf([row])),encoding:"utf8"});
        assert.equal(p.status,2);assert.equal(p.stdout,"");
    }finally{rmSync(folder,{recursive:true,force:true});}
});

test("optional exact text digest qualifies each choice without returning text",()=>{
    const contentHash=s=>createHash("sha256").update(s,"utf8").digest("hex");
    const contract=structuredClone(approved);
    contract.stream.expectedTextSha256=[contentHash("你好🌍"),contentHash("ok")];
    const base={...observed,events:[{index:0,finish_reason:null,content:"你好"},
        {index:1,finish_reason:"stop",content:"ok"},{index:0,finish_reason:"stop",content:"🌍"}]};
    const folder=mkdtempSync(join(tmpdir(),"handoff-text-contract-"));
    try{
        const a=join(folder,"a.json"),b=join(folder,"b.json");
        const run=(c,s)=>{
            writeFileSync(a,JSON.stringify(c));writeFileSync(b,JSON.stringify(s));
            return spawnSync(process.execPath,[cli,"stream-settlement-gate",a,b,"-"],
                {input:JSON.stringify(exportOf([row])),encoding:"utf8",timeout:5000});
        };
        for (const [candidate,status,count] of [
            [base,0,0],
            [{...base,events:base.events.slice(1)},1,1],
            [{...base,events:[{...base.events[0],content:"ok"},{...base.events[1],content:"你好🌍"},base.events[2]]},1,2],
            [{...base,events:[{...base.events[0],content:"你好\uD83C"},base.events[1],{...base.events[2],content:"\uDF0D"}]},0,0],
            [{...base,events:[{...base.events[0],content:"\uD800"},...base.events.slice(1)]},2],
            [{...base,events:[{index:0,finish_reason:null},...base.events.slice(1)]},2],
        ]){
            const p=run(contract,candidate);assert.equal(p.status,status,p.stderr);
            if(status===2){assert.equal(p.stdout,"");continue;}
            const r=JSON.parse(p.stdout);assert.equal(r.streamMatched,true);
            assert.equal(r.textMatched,status===0);assert.equal(r.textMismatchCount,count);
            assert.equal(r.matched,status===0);assert.ok(!p.stdout.includes("你好"));
        }
        assert.equal(run({...contract,stream:{...contract.stream,expectedTextSha256:[]}},base).status,2);
    }finally{rmSync(folder,{recursive:true,force:true});}
});
