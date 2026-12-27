// Verify one pre-approved obligation against a caller-admitted receiver export.
// No HTTP sends, retry decisions, or claim of independent receiver completeness.
import {ReceiptExportError,checkReceiptExport} from "./study/receipt-summary/export.mjs";

const exactKeys=(x,keys)=> x!==null && typeof x==="object" && !Array.isArray(x) &&
    Object.keys(x).length===keys.length && keys.every(k=>Object.hasOwn(x,k));
const id=x=>typeof x==="string" && x.length>0 && x.length<=256 && x.trim()===x &&
    !/[\u0000-\u001f\u007f]/u.test(x);
const hash=x=>typeof x==="string" && /^[a-f0-9]{64}$/.test(x);
const fail=()=>{throw new ReceiptExportError("Invalid or conflicting delivery evidence.");};
const bindingKeys=["authority","operation","target","payloadSha256"];

export function deliveryGate(approved,received){
    if(!exactKeys(approved,bindingKeys) ||
       ![approved.authority,approved.operation,approved.target].every(id) ||
       !hash(approved.payloadSha256)) fail();
    if(!exactKeys(received,["complete","operation","effects"]) ||
       typeof received.complete!=="boolean" || received.operation!==approved.operation ||
       !Array.isArray(received.effects) || received.effects.length>4096) fail();
    const seen=new Map(), projected=[];
    let matching=0;
    for(const row of received.effects){
        if(!exactKeys(row,[...bindingKeys,"effectId"]) ||
           ![row.authority,row.operation,row.target,row.effectId].every(id) ||
           !hash(row.payloadSha256)) fail();
        // A duplicate observation can be deduplicated only when the entire
        // receiver identity and its binding agree, including wrong effects.
        const key=JSON.stringify([row.authority,row.effectId]);
        const binding=JSON.stringify([row.operation,row.target,row.payloadSha256]);
        if(seen.has(key)){
            if(seen.get(key)!==binding) fail();
            continue;
        }
        seen.set(key,binding);
        const matches=bindingKeys.every(k=>row[k]===approved[k]);
        if(matches)matching++;
        projected.push({authority:row.authority,effectId:row.effectId,matches});
    }
    return {...checkReceiptExport({complete:received.complete,effects:projected}),
            distinctEffects:projected.length,matchingEffects:matching,
            wrongEffects:projected.length-matching,complete:received.complete};
}
