// Read-only native Linger text segmentation experiment, no provider, audio or network.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import {createHash} from "node:crypto";
import {pathToFileURL} from "node:url";
if(process.argv.length!==3) throw Error("usage: node study/linger-text-stream-probe.mjs /path/to/approved/voice-runtime/src");
const pins={"incremental-tts-chunker.ts":"d70897ef597ebf6786232972e02db9dffe66e80f","tts-text.ts":"564154f582111a8d8d561d61dc0fe3fa5ed57637"};
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),"linger-text-stream-"));
try {
  for(const [name,pin] of Object.entries(pins)){
    const raw=fs.readFileSync(path.join(process.argv[2],name));
    const actual=createHash("sha1").update("blob "+raw.length+"\0").update(raw).digest("hex");
    if(actual!==pin)throw Error("approved source mismatch "+name);
    const code=name==="incremental-tts-chunker.ts"?raw.toString("utf8").replace("./tts-text.js","./tts-text.ts"):raw;
    fs.writeFileSync(path.join(tmp,name),code);
  }
  const {IncrementalTtsChunker}=await import(pathToFileURL(path.join(tmp,"incremental-tts-chunker.ts")));
  const {sanitizeTextForSpeech,joinSpeechSegments,weightedSpeechLength}=await import(pathToFileURL(path.join(tmp,"tts-text.ts")));
function partition(){
const samples=[
 "The sample report contains 1,234 records at 12:30. The mean is 3.14159 and the units are meters.",
 "Please read the following number carefully, 1234567890123456789012345678901234567890 is the printed reference.",
 "The observer recorded a remarkably long internationallyrecognizedscientificmeasurementlabel followed by a second note.",
 "先读取报告中的一千条记录，然后确认平均值为3.14159，会议定在12:30，最后检查版本号2027-01-01。",
 "今天的实验共有1,234个样本。The local test uses 3.14 as an ordinary measurement. 然后继续第二部分。",
 "A short introduction. Here are the observations from the second experiment and a further explanation of results.",
 "数值为十二点三四。随后检查这一份实验报告并将下一个结果同步到记录中，所有内容均为虚构样本。",
 "The label AlphaBetaGammaDeltaEpsilonZetaEtaThetaIotaKappaLambda is a fictional item in the table."
];
const sig=s=>Array.from(s).filter(c=>/[\p{L}\p{N}\p{M}]/u.test(c)).join("");
const nums=s=>s.match(/\d+(?:[.,:\-]\d+)*/g)||[];
let total=0,contentMismatch=0,numericMismatch=0,fragmented=0;const bySample=[];
for(const text of samples){
 const chars=Array.from(text);const partitions=[[text],chars,...Array.from({length:chars.length-1},(_,i)=>[chars.slice(0,i+1).join(''),chars.slice(i+1).join('')])];
 let counts={runs:0,contentMismatch:0,numericMismatch:0,fragmented:0,minFirstWeight:Infinity,maxFirstWeight:0,firstExample:null};
 const expect=sanitizeTextForSpeech(text);
 for(const chunks of partitions){
  const c=new IncrementalTtsChunker();const out=[];for(const chunk of chunks)out.push(...c.push(chunk));out.push(...c.flush());
  const joined=out.map(x=>x.text).reduce(joinSpeechSegments,'');
  counts.runs++;total++;
  const same=sig(joined)===sig(expect);
  if(!same){counts.contentMismatch++;contentMismatch++}
  if(JSON.stringify(nums(joined))!==JSON.stringify(nums(expect))){counts.numericMismatch++;numericMismatch++}
  const expectedWords=expect.match(/[A-Za-z]{2,}/g)||[];
  const gotWords=joined.match(/[A-Za-z]{2,}/g)||[];
  if(JSON.stringify(expectedWords)!==JSON.stringify(gotWords)){counts.fragmented++;fragmented++}
  if((!same||JSON.stringify(nums(joined))!==JSON.stringify(nums(expect)))&&!counts.firstExample)counts.firstExample={partition:chunks.length,firstLength:chunks[0].length,text:joined};
  if(out.length){const w=weightedSpeechLength(out[0].text);counts.minFirstWeight=Math.min(counts.minFirstWeight,w);counts.maxFirstWeight=Math.max(counts.maxFirstWeight,w)}
 }
 bySample.push(counts);
}
return {node:process.version,total,contentMismatch,numericMismatch,fragmented,bySample};
}
function numeric(){
const numbers=['3.14159','1,234','12:30','2027-01-01','-0.25','1.2.3'];
const prefixes=['数值为','当前报告中测量数值为','实验结果已经核实当前平均数值为','结果为','平均温度约为','The measured sample value is '];
const variants=[{}, {prosePausesOnly:true,unspacedSentenceMinWeight:20,shortOpeningMinWeight:8,openingListMinWeight:30}, {splitFirstClauseOnComma:false,firstClauseForceWeight:42,laterClauseMaxWeight:140}];
let runs=0,bad=0;const examples=[];const countByMode=[0,0,0];
for(const [mi,opts] of variants.entries())for(const pre of prefixes)for(const n of numbers)for(let spare=0;spare<12;spare++){
 const text=pre+'很'.repeat(spare)+n+(pre.startsWith('The')?' units.':'，请继续查看第二组结果。');
 const chars=Array.from(text),expected=sanitizeTextForSpeech(text).match(/-?\d+(?:[.,:\-]\d+)*/g)||[];
 for(const chunks of [[text],chars]){
  const c=new IncrementalTtsChunker(opts),out=[];for(const x of chunks)out.push(...c.push(x));out.push(...c.flush());
  const joined=out.map(x=>x.text).reduce(joinSpeechSegments,'');runs++;
  const got=joined.match(/-?\d+(?:[.,:\-]\d+)*/g)||[];
  if(JSON.stringify(got)!==JSON.stringify(expected)){
    bad++;countByMode[mi]++;if(examples.length<8) examples.push({mode:mi,text,expected,got,clauses:out.map(x=>x.text),pieces:chunks.length})
  }
 }
}
return {runs,bad,countByMode,examples};
}
function delivery(){
const samples=[
["english","The documents are ready. I verified the three attachments and the current version. Please review the result before sharing it."],
["chinese","报告已经整理完成。我核对了三份附件和当前版本的内容，请在正式分享前再看一遍最终结果。"],
["mixed","结果已经准备好了。The report includes all three fictional attachments, with source rows intact. 你现在可以继续查看结果。"],
["long","The sample contains a long descriptive paragraph with no punctuation until the final sentence ends and the final report includes the relevant rows and files."]
];
const out=[];
for(const [name,text] of samples){
 const chars=Array.from(text);
 for(const deltaSize of [1,4,8,16,chars.length]){
  const c=new IncrementalTtsChunker();let first=null,clauses=[];
  for(let i=0;i<chars.length;i+=deltaSize){
   const emitted=c.push(chars.slice(i,i+deltaSize).join(''));
   if(emitted.length&&first===null)first={received:Math.min(i+deltaSize,chars.length),weight:weightedSpeechLength(emitted[0].text)};
   clauses.push(...emitted)
  }
  let tail=c.flush();if(tail.length&&first===null)first={received:chars.length,weight:weightedSpeechLength(tail[0].text),flushOnly:true};clauses.push(...tail)
  out.push({name,deltaSize,total:chars.length,first,clauses:clauses.length});
 }
}
return out;
}
console.log(JSON.stringify({source_commit:"15c0f6c078246d839bd737df97bf9660f7b52630",partition:partition(),numeric:numeric(),delivery:delivery()},null,2));
} finally {fs.rmSync(tmp,{recursive:true,force:true});}
