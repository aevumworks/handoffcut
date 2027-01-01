// Combined independent source-span, preview identity and ranked-navigation gate.
// Files use array-only records to avoid duplicate JSON object-member ambiguity.
import {createHash} from "node:crypto";
import {openSync,fstatSync,readSync,closeSync} from "node:fs";
import {pathToFileURL} from "node:url";
import {inspectWindow,literalWindow} from "./examples/vendor-byteboundary/literal_preview_window.mjs";
import {reviewRankedSections} from "./ranked_section_receipt.mjs";

const MAX_BYTES=2*1024*1024;
const digest=b=>createHash("sha256").update(b).digest("hex");
const exactly=(x,n)=>Array.isArray(x)&&x.length===n;
function approved(plan){
 if(!exactly(plan,7)||plan[0]!==1)throw new Error("unsupported plan");
 const [,sections,rankedIds,previewId,term,maxChars,cap]=plan;
 if(!Array.isArray(sections)||!sections.length||sections.length>512||
    typeof term!=="string"||!term.length||!term.isWellFormed()||
    !Number.isSafeInteger(maxChars)||maxChars<1||maxChars>262144||
    !Array.isArray(rankedIds)||rankedIds[0]!==previewId)throw new Error("invalid approved plan");
 const byId=new Map();let total=0;
 for(const entry of sections){
  if(!exactly(entry,2)||typeof entry[0]!=="string"||typeof entry[1]!=="string"||
     !entry[1].isWellFormed()||byId.has(entry[0]))throw new Error("invalid source section");
  total+=entry[1].length;if(total>1048576)throw new Error("source text budget");
  byId.set(entry[0],entry[1]);
 }
 const sourceIds=[...byId.keys()];
 const top=byId.get(previewId);
 if(typeof top!=="string"||!top.includes(term))throw new Error("approved literal absent");
 // Validate the approved roster independently before inspecting the delivery.
 reviewRankedSections({sourceIds,rankedIds,previewId,selectedIds:[],cap});
 return {sourceIds,byId,rankedIds,previewId,term,maxChars,cap};
}
export function reviewMemoryEvidence(plan,delivery){
 const {sourceIds,byId,rankedIds,previewId,term,maxChars,cap}=approved(plan);
 if(!exactly(delivery,3)||typeof delivery[1]!=="string"||
    (delivery[2]!==null&&!exactly(delivery[2],3)))throw new Error("invalid delivery");
 const [selectedIds,observedId,span]=delivery;
 const navigation=reviewRankedSections({sourceIds,rankedIds,previewId,selectedIds,cap});
 const identityMatched=observedId===previewId;
 let literal=span===null?{matched:false,reason:"unavailable"}:
   inspectWindow(byId.get(previewId),term,maxChars,{status:"pass",start:span[0],end:span[1],preview:span[2]});
 const knownMismatch=!navigation.matches||!identityMatched||(!literal.matched&&literal.reason!=="unavailable");
 return {status:knownMismatch?"review":literal.matched?"pass":"unavailable",identityMatched,navigation,literal};
}
function readBounded(file){
 const fd=openSync(file,"r");
 try{
  const stat=fstatSync(fd);if(!stat.isFile()||stat.size>MAX_BYTES)throw new Error("bounded file required");
  const bytes=Buffer.alloc(stat.size+1);let length=0;
  while(length<bytes.length){const n=readSync(fd,bytes,length,bytes.length-length,null);if(n===0)break;length+=n;}
  if(length!==stat.size)throw new Error("file changed during reading");
  return bytes.subarray(0,length);
 }finally{closeSync(fd);}
}
const parse=raw=>JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(raw));
export function demo(){
 const text="## Notes\r\n\r\n"+"background ".repeat(200)+"\r\n\r\n海棠🌌 confirmed Friday";
 const plan=[1,[["first","intro"],["second","earlier"],["top",text]],["top","first","second"],"top","海棠",32,2];
 const w=literalWindow(text,"海棠",32),span=[w.start,w.end,w.preview];
 const good=[["first","top"],"top",span];
 const badNav=[["first","second"],"top",span];
 const stale=[["first","top"],"first",span];
 const wrong=[["first","top"],"top",[w.start,w.end,w.preview+"!"]];
 const absent=[["first","top"],"top",null];
 return {invented_demo:true,cases:[good,badNav,stale,wrong,absent].map(x=>reviewMemoryEvidence(plan,x))};
}
function main(args){
 try{
  if(args.length===1&&args[0]==="--demo"){console.log(JSON.stringify(demo(),null,2));return 0;}
  if(args.length!==4||args[2]!=="--require-plan-sha256")throw new Error("usage: plan.json delivery.json --require-plan-sha256 PIN");
  const plan=readBounded(args[0]);if(digest(plan)!==args[3])throw new Error("plan pin mismatch");
  const result=reviewMemoryEvidence(parse(plan),parse(readBounded(args[1])));
  console.log(JSON.stringify(result,null,2));return result.status==="pass"?0:result.status==="review"?1:2;
 }catch{console.error("Memory evidence unavailable or invalid contract");return 2;}
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href)process.exitCode=main(process.argv.slice(2));
