// Offline conjunction of admitted lifecycle, choice and receiver observations.
// The caller owns evidence acquisition and scope. This never sends or retries.
import {createHash} from "node:crypto";
import {choiceReceipt} from "./choice-receipt.mjs";
import {deliveryGate} from "./delivery-gate.mjs";
import {ReceiptExportError} from "./study/receipt-summary/export.mjs";

const exactKeys=(x,keys)=>x!==null&&typeof x==="object"&&!Array.isArray(x)&&
    Object.keys(x).length===keys.length&&keys.every(k=>Object.hasOwn(x,k));
const id=x=>typeof x==="string"&&x.length>0&&x.length<=256&&x.trim()===x&&!/[\u0000-\u001f\u007f]/u.test(x);
const hash=x=>typeof x==="string"&&/^[a-f0-9]{64}$/.test(x);
const unavailable=()=>{throw new ReceiptExportError("Invalid or conflicting stream settlement evidence.");};
const lifecycleValues=new Set(["not_opened","iteration_failed","iteration_returned","not_observed"]);

export function streamSettlementGate(approved,observed,received){
    if(!exactKeys(approved,["stream","receiver"])||!(exactKeys(approved.stream,["operation","requestSha256","expectedChoices"])||exactKeys(approved.stream,["operation","requestSha256","expectedChoices","expectedTextSha256"]))||
       !id(approved.stream.operation)||!hash(approved.stream.requestSha256)||
       !Number.isInteger(approved.stream.expectedChoices)||approved.stream.expectedChoices<1||approved.stream.expectedChoices>256||
       !exactKeys(observed,["operation","requestSha256","lifecycle","events"])||
       !id(observed.operation)||!hash(observed.requestSha256)||!lifecycleValues.has(observed.lifecycle)||
       !Array.isArray(observed.events)||observed.events.length>4096||
       ((observed.lifecycle==="not_opened"||observed.lifecycle==="not_observed")&&observed.events.length)) unavailable();
    const receiver=deliveryGate(approved.receiver,received);
    if(approved.stream.operation!==approved.receiver.operation) unavailable();
    const streamBindingMatched=observed.operation===approved.stream.operation&&observed.requestSha256===approved.stream.requestSha256;
    const textContract=Object.hasOwn(approved.stream,"expectedTextSha256");
    const n=approved.stream.expectedChoices;
    let textMatched=null,textMismatchCount=null;
    let projected=observed.events;
    if(textContract){
        const expected=approved.stream.expectedTextSha256;
        if(!Array.isArray(expected)||expected.length!==n||!expected.every(hash))unavailable();
        const parts=Array.from({length:n},()=>[]);
        let size=0;
        projected=observed.events.map(e=>{
            if(!exactKeys(e,["index","finish_reason","content"])||
               !(e.content===null||typeof e.content==="string"))unavailable();
            if(e.content!==null){
                size+=e.content.length;if(size>1000000)unavailable();
                if(Number.isSafeInteger(e.index)&&e.index>=0&&e.index<n)parts[e.index].push(e.content);
            }
            return {index:e.index,finish_reason:e.finish_reason};
        });
        textMismatchCount=0;
        for(let i=0;i<n;i++){
            const text=parts[i].join("");
            // Buffer would silently replace lone surrogate halves; reject.
            if(/\p{Surrogate}/u.test(text))unavailable();
            if(createHash("sha256").update(text,"utf8").digest("hex")!==expected[i])textMismatchCount++;
        }
        textMatched=textMismatchCount===0;
    }
    const choice=choiceReceipt({expected_choices:n,events:projected});
    const iterationReturned=observed.lifecycle==="iteration_returned";
    const streamMatched=streamBindingMatched&&iterationReturned&&choice.all_stop;
    return {matched:streamMatched&&receiver.exactlyOnce==="yes"&&(!textContract||textMatched),
        ...(textContract?{textMatched,textMismatchCount}:{}),
        streamMatched,streamBindingMatched,lifecycle:observed.lifecycle,
        expectedChoices:choice.expected_choices,observedEvents:choice.observed_events,
        missingFinishCount:choice.missing_finish_evidence.length,
        duplicateFinishCount:choice.duplicate_finish_indices.length,
        unexpectedChoiceCount:choice.unexpected_choice_events.length,
        eventsAfterFinishCount:choice.events_after_first_finish.length,
        nonStopCount:choice.non_stop_indices.length,
        allStop:choice.all_stop,receiver,
        // Explicit scope: received event projection is not wire-level DONE.
        wireTerminationVerified:false,toolInvocations:0};
}
