// Explicit local evidence contract for one chat stream, not a transport parser.
import {closeSync,fstatSync,openSync,readSync,statSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {ReceiptExportError,parseReceiptExportJson} from './study/receipt-summary/export.mjs';
class ChoiceReceiptError extends Error {}
const REASONS=new Set(['stop','length','tool_calls','content_filter','function_call']);

export function choiceReceipt(input) {
  if (!input || !Number.isInteger(input.expected_choices) || input.expected_choices<1 || input.expected_choices>256 ||
      !Array.isArray(input.events) || input.events.length>4096 ||
      Object.keys(input).some(k=>!['expected_choices','events'].includes(k))) throw new ChoiceReceiptError('invalid receipt shape');
  const n=input.expected_choices, finishes=Array.from({length:n},()=>[]);
  const unexpected=[],afterFinish=[],seen=new Set();
  for (const [event_index,e] of input.events.entries()) {
    if(!e || !Number.isSafeInteger(e.index) || e.index<0 || e.index>1000000 ||
       !(e.finish_reason===null || REASONS.has(e.finish_reason)) ||
       Object.keys(e).some(k=>!['index','finish_reason'].includes(k))) throw new ChoiceReceiptError('invalid projected choice observation');
    if(e.index>=n){unexpected.push({event_index,choice_index:e.index});continue;}
    if (seen.has(e.index))afterFinish.push({event_index,choice_index:e.index});
    if(e.finish_reason!==null){seen.add(e.index);finishes[e.index].push(e.finish_reason);}
  }
  const missing=[],duplicates=[],nonStop=[];
  const choices=finishes.map((reasons,index)=>{
    if(!reasons.length)missing.push(index);
    if(reasons.length>1)duplicates.push(index);
    if(reasons.some(r=>r!=='stop'))nonStop.push(index);
    return {index,finish_reasons:reasons};
  });
  const matches=!missing.length&&!duplicates.length&&!unexpected.length&&!afterFinish.length;
  return {expected_choices:n,observed_events:input.events.length,choices,
    missing_finish_evidence:missing,duplicate_finish_indices:duplicates,
    unexpected_choice_events:unexpected,events_after_first_finish:afterFinish,
    non_stop_indices:nonStop,all_choices_have_finish_evidence:!missing.length,
    matches_one_finish_contract:matches,all_stop:matches&&!nonStop.length};
}

const MAX_BYTES=500000;
function readBounded(path) {
  const stat=statSync(path);
  if(!stat.isFile()||stat.size>MAX_BYTES)throw new ChoiceReceiptError('expected bounded local JSON file');
  const fd=openSync(path,'r');
  try{
    const opened=fstatSync(fd);
    if(!opened.isFile()||opened.size>MAX_BYTES)throw new ChoiceReceiptError('expected bounded local JSON file');
    const data=Buffer.alloc(MAX_BYTES+1);
    let length=0;
    while(length<data.length){
      const count=readSync(fd,data,length,data.length-length,null);
      if(count===0)break;
      length+=count;
    }
    if(length>MAX_BYTES)throw new ChoiceReceiptError('input exceeds review budget');
    return data.subarray(0,length);
  } finally { closeSync(fd); }
}

function main(args){
  try {
    if(args.length!==1)throw new ChoiceReceiptError('usage: node choice-receipt.mjs FILE.json');
    const data=readBounded(args[0]);
    const r=choiceReceipt(parseReceiptExportJson(new TextDecoder('utf-8',{fatal:true}).decode(data)));
    console.log(JSON.stringify(r,null,2));return Number(!r.matches_one_finish_contract);
  } catch(e){
    // Parser and filesystem errors can include input fragments and paths.
    const message=e instanceof ChoiceReceiptError||e instanceof ReceiptExportError
      ? e.message : 'Could not read projected choice receipt as JSON.';
    console.error('Cannot evaluate choice receipt: '+message);return 2;
  }
}
if (process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href)process.exitCode=main(process.argv.slice(2));
