// Independently project exact text for a deliberately narrow, completed
// Chat Completions SSE body. This is not authentication or a transport capture.
import {createHash} from "node:crypto";
import {choiceReceipt} from "./choice-receipt.mjs";
import {ReceiptExportError,parseReceiptExportJson} from "./study/receipt-summary/export.mjs";
const fail=()=>{throw new ReceiptExportError("Unsupported or incomplete Chat Completions SSE evidence.");};
const digest=x=>createHash("sha256").update(x).digest("hex");
const object=x=>x!==null&&typeof x==="object"&&!Array.isArray(x);
const validText=x=>typeof x==="string"&&!/\p{Surrogate}/u.test(x);

export function wireChatText(bytes,expectedChoices){
    if(!Buffer.isBuffer(bytes)||bytes.length===0||bytes.length>1500000||
       !Number.isInteger(expectedChoices)||expectedChoices<1||expectedChoices>256)fail();
    let body;
    try{body=new TextDecoder("utf-8",{fatal:true}).decode(bytes);}catch{fail();}
    // TextDecoder removes exactly one initial UTF-8 BOM.
    const parts=Array.from({length:expectedChoices},()=>[]);
    const events=[];let data=[],done=false,streamId=null,position=0;
    const dispatch=()=>{
        if(!data.length)return;
        const payload=data.join("\n");data=[];
        if(done)fail();
        if(payload==="[DONE]"){done=true;return;}
        const event=parseReceiptExportJson(payload);
        if(!object(event)||event.object!=="chat.completion.chunk"||typeof event.id!=="string"||
           !event.id||event.id.length>256||!Array.isArray(event.choices)||event.choices.length===0||
           (streamId!==null&&event.id!==streamId))fail();
        streamId=event.id;
        for(const c of event.choices){
            if(events.length>=4096||!object(c)||!Number.isInteger(c.index)||
               c.index<0||c.index>=expectedChoices||!object(c.delta)||
               Object.keys(c.delta).some(k=>!["role","content"].includes(k))||
               (Object.hasOwn(c.delta,"role")&&c.delta.role!=="assistant")||
               (Object.hasOwn(c.delta,"content")&&c.delta.content!==null&&typeof c.delta.content!=="string")||
               !(c.finish_reason===null||c.finish_reason==="stop")||
               (Object.hasOwn(c,"logprobs")&&c.logprobs!==null))fail();
            if(typeof c.delta.content==="string")parts[c.index].push(c.delta.content);
            events.push({index:c.index,finish_reason:c.finish_reason});
        }
    };
    // Only terminated lines are recognized. A single trailing newline
    // doesn't dispatch data or a DONE marker (a blank line is required).
    for(const m of body.matchAll(/([^\r\n]*)(\r\n|\r|\n)/g)){
        if(m.index!==position)fail();
        position=m.index+m[0].length;
        const line=m[1];
        if(line===""){dispatch();continue;}
        if(line.startsWith(":"))continue;
        if(done)fail();
        if(line==="data"){data.push("");continue;}
        if(!line.startsWith("data:"))fail();
        let value=line.slice(5);if(value.startsWith(" "))value=value.slice(1);
        data.push(value);
    }
    if(position!==body.length||data.length||!done||streamId===null)fail();
    const terminal=choiceReceipt({expected_choices:expectedChoices,events});
    if(!terminal.all_stop)fail();
    const texts=parts.map(x=>x.join(""));
    if(!texts.every(validText))fail();
    return {scope:"complete_narrow_chat_sse_text_projection",wireSha256:digest(bytes),
        expectedChoices,expectedTextSha256:texts.map(x=>digest(Buffer.from(x,"utf8"))),
        observedChoiceEvents:events.length,capturedDoneDispatched:true,captureAuthenticityVerified:false,toolInvocations:0};
}
