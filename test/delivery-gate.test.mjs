import assert from "node:assert/strict";
import {test} from "node:test";
import {spawnSync} from "node:child_process";
import {mkdtempSync,writeFileSync,rmSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {createHash} from "node:crypto";
import {fileURLToPath} from "node:url";

const cli=fileURLToPath(new URL("../cli.mjs",import.meta.url));
const approved={authority:"receiver-eu",operation:"demo-17",target:"approved-inbox",
    payloadSha256:"a".repeat(64)};
const row={...approved,effectId:"1"};
const exportOf=(effects,complete=true)=>({operation:approved.operation,complete,effects});

test("actual delivery-gate CLI binds the approved operation, target and payload",()=>{
    const folder=mkdtempSync(join(tmpdir(),"handoff-delivery-"));
    try{
        const p=join(folder,"approved.json");
        const bytes=JSON.stringify(approved);
        writeFileSync(p,bytes);
        const pin=createHash("sha256").update(bytes).digest("hex");
        const cases=[
            [exportOf([row]),0,"yes","yes",1,1],
            [exportOf([row,row]),0,"yes","yes",1,1],
            [exportOf([]),1,"no","no",0,0],
            [exportOf([row],false),1,"unknown","yes",1,1],
            [exportOf([],false),1,"unknown","unknown",0,0],
            [exportOf([{...row,target:"other"}]),1,"no","no",1,0],
            [exportOf([{...row,payloadSha256:"b".repeat(64)}]),1,"no","no",1,0],
            [exportOf([{...row,authority:"other"}]),1,"no","no",1,0],
            [exportOf([{...row,operation:"other"}]),1,"no","no",1,0],
            [exportOf([row,{...row,effectId:"2"}]),1,"no","yes",2,2],
            [exportOf([row,{...row,effectId:"2",target:"other"}]),1,"no","yes",2,1],
            [exportOf([{...row,target:"a"},{...row,target:"b"}]),2],
            [exportOf([row,{...row,payloadSha256:"b".repeat(64)}]),2],
            [{...exportOf([row]),operation:"other"},2],
        ];
        const run=(input,approval=pin)=>spawnSync(process.execPath,
            [cli,"delivery-gate",p,"-","--require-contract-sha256",approval],
            {input:typeof input==="string"?input:JSON.stringify(input),encoding:"utf8",timeout:5000});
        for(const [input,status,exact,least,distinct,matched] of cases){
            const r=run(input);assert.equal(r.status,status,r.stderr);
            if(status===2){assert.equal(r.stdout,"");continue;}
            const result=JSON.parse(r.stdout);
            assert.equal(result.contractSha256,pin);
            assert.deepEqual([result.exactlyOnce,result.atLeastOnce,result.distinctEffects,result.matchingEffects],
                             [exact,least,distinct,matched]);
            assert.equal(result.wrongEffects,distinct-matched);
            assert.equal(result.complete,input.complete);
            assert.ok(!r.stdout.includes(approved.target));
        }
        assert.equal(run(exportOf([row]),"0".repeat(64)).status,2);
        assert.equal(run('{"complete":true,"complete":false,"operation":"demo-17","effects":[]}').status,2);
    }finally{rmSync(folder,{recursive:true,force:true});}
});
