// Offline conjunction of admitted lifecycle, choice and receiver observations.
// The caller owns evidence acquisition and scope. This never sends or retries.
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
    if(!exactKeys(approved,["stream","receiver"])||!exactKeys(approved.stream,["operation","requestSha256","expectedChoices"])||
       !id(approved.stream.operation)||!hash(approved.stream.requestSha256)||
       !Number.isInteger(approved.stream.expectedChoices)||approved.stream.expectedChoices<1||approved.stream.expectedChoices>256||
       !exactKeys(observed,["operation","requestSha256","lifecycle","events"])||
       !id(observed.operation)||!hash(observed.requestSha256)||!lifecycleValues.has(observed.lifecycle)||
       !Array.isArray(observed.events)||observed.events.length>4096||
       ((observed.lifecycle==="not_opened"||observed.lifecycle==="not_observed")&&observed.events.length)) unavailable();
    const receiver=deliveryGate(approved.receiver,received);
    if(approved.stream.operation!==approved.receiver.operation) unavailable();
    const streamBindingMatched=observed.operation===approved.stream.operation&&observed.requestSha256===approved.stream.requestSha256;
    const choice=choiceReceipt({expected_choices:approved.stream.expectedChoices,events:observed.events});
    const iterationReturned=observed.lifecycle==="iteration_returned";
    const streamMatched=streamBindingMatched&&iterationReturned&&choice.all_stop;
    return {matched:streamMatched&&receiver.exactlyOnce==="yes",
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
