import {test} from "node:test";
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {spawnSync} from "node:child_process";
import {readFileSync} from "node:fs";
import {fileURLToPath} from "node:url";
import {wireChatText} from "../wire-chat-text.mjs";
const hash=x=>createHash("sha256").update(x).digest("hex");
const cli=fileURLToPath(new URL("../cli.mjs",import.meta.url));
const event=(choices,id="fixture")=>"data: "+JSON.stringify({id,object:"chat.completion.chunk",choices})+"\n\n";
const choice=(index,content,finish_reason=null)=>({index,delta:{content},finish_reason});
const a=event([choice(0,"你好"),choice(1,"ok")]),b=event([choice(1,null,"stop"),choice(0,"🌍","stop")]);
const done="data: [DONE]\n\n",valid=a+b+done;
test("independent wire digest agrees across newline variants, BOM, comments, multiline data and split surrogate",()=>{
    for(const source of [valid,"\uFEFF"+valid,valid.replaceAll("\n","\r\n"),valid.replaceAll("\n","\r"),
        ": heartbeat\n\n"+valid,valid.replace(',"choices":',',\ndata: "choices":'),
        event([choice(0,"你好\uD83C"),choice(1,"ok")])+event([choice(0,"\uDF0D","stop"),choice(1,null,"stop")])+done]){
        const bytes=Buffer.from(source),r=wireChatText(bytes,2);
        assert.deepEqual(r.expectedTextSha256,[hash("你好🌍"),hash("ok")]);
        assert.equal(r.wireSha256,hash(bytes));assert.equal(r.capturedDoneDispatched,true);
        const p=spawnSync(process.execPath,[cli,"wire-chat-text","-","2"],{input:bytes,encoding:"utf8",timeout:5000});
        assert.equal(p.status,0,p.stderr);assert.deepEqual(JSON.parse(p.stdout),r);
        assert.ok(!p.stdout.includes("你好"));assert.ok(!p.stdout.includes("fixture"));
    }
});
test("checked-in leading BOM example agrees with its exact digest report",()=>{
    const body=readFileSync(new URL("../examples/chat-text-leading-bom.sse",import.meta.url));
    const expected=JSON.parse(readFileSync(new URL("../examples/chat-text-leading-bom-observed.json",import.meta.url),"utf8"));
    assert.deepEqual(wireChatText(body,1),expected);
});
test("rejects unsupported, ambiguous, malformed and unfinished bodies",()=>{
    const malformed=[a+b,a+b+"data: [DONE]\n",valid+"data: [DONE]\n\n",
        "\uFEFF\uFEFF"+valid,": heartbeat\n\n\uFEFF"+valid,
        a+event([choice(0,"x","stop"),choice(1,null,"stop")],"different")+done,
        a+event([choice(0,null,"stop")])+done,
        a+b+event([choice(0,"after")])+done,
        a+event([choice(0,null,"length"),choice(1,null,"stop")])+done,
        a+event([choice(0,"\uD800","stop"),choice(1,null,"stop")])+done,
        a+event([{index:0,delta:{tool_calls:[]},finish_reason:"stop"},choice(1,null,"stop")])+done,
        valid.replace('"id":"fixture"','"id":"fixture","id":"fixture"'),
        valid+"not terminated",valid.replace('data: ','event: '),
        Buffer.concat([Buffer.from([255]),Buffer.from(valid)])];
    for(const source of malformed){
        const bytes=Buffer.isBuffer(source)?source:Buffer.from(source);
        assert.throws(()=>wireChatText(bytes,2));
        const p=spawnSync(process.execPath,[cli,"wire-chat-text","-","2"],{input:bytes,encoding:"utf8",timeout:5000});
        assert.equal(p.status,2);assert.equal(p.stdout,"");assert.ok(!p.stderr.includes("fixture"));
    }
    assert.throws(()=>wireChatText(Buffer.from(valid),1));
    assert.throws(()=>wireChatText(Buffer.from(valid),3));
    assert.throws(()=>wireChatText(Buffer.alloc(1500001),2));
});
