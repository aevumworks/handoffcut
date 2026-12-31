import {createHash} from 'node:crypto';
const sha=s=>createHash('sha256').update(s,'utf8').digest('hex');
// A witness is an independently approved unique literal in a selected source.
// This does not validate retrieval rankings, create snippets, or read memory.
export function reviewPreview({source,sourceSha256,witness,preview,maxCodeUnits}){
 if(typeof source!=='string'||source.length>1_000_000||!source.isWellFormed()||sha(source)!==sourceSha256||
    typeof witness!=='string'||!witness||!witness.isWellFormed()||witness.length>4096||
    typeof preview!=='string'||preview.length>1_000_000||
    !Number.isSafeInteger(maxCodeUnits)||maxCodeUnits<1||maxCodeUnits>1_000_000)
     throw new Error('invalid approved preview evidence');
 const start=source.indexOf(witness);
 const unique=start>=0&&start===source.lastIndexOf(witness);
 if(!unique) return {status:'unavailable',witnessIncluded:null,withinDeclaredBudget:preview.length<=maxCodeUnits,previewWellFormed:preview.isWellFormed()};
 const included=preview.includes(witness);
 return {status:included?'present':'absent',witnessIncluded:included,
         sourceWitnessOffsetCodeUnits:start,withinDeclaredBudget:preview.length<=maxCodeUnits,previewWellFormed:preview.isWellFormed()};
}
export {sha as sourceDigest};
