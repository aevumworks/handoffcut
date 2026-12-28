import {planLongWait,waitLongMs} from "../bounded-long-wait.mjs";
const MAX=2147483647,NS=1000000n;
const cases=[];
for(const [name,ms,offsets] of [
  ["maximum_plus_one",MAX+1,[0,0]],
  ["monthly",2592000000,[0,0]],
  ["early_wake",MAX+1,[-100,0]],
  ["oversleep",MAX+1,[100]],
]){
  let now=0n;const chunks=[];
  const r=await waitLongMs(ms,{clock:()=>now,sleep:async(ms)=>{
    const index=chunks.length;chunks.push(ms);now+=BigInt(ms+(offsets[index]||0))*NS;
  }});
  if(BigInt(r.elapsed_ns)<BigInt(ms)*NS||r.polling_authorized)throw Error(name);
  cases.push({name,planned:planLongWait(ms),actual_chunks:chunks,elapsed_ns:r.elapsed_ns});
}
let rejected=0;
for(const invalid of [Infinity,NaN,-1,1.5,Number.MAX_SAFE_INTEGER]){
  try{planLongWait(invalid);}catch(e){if(e instanceof RangeError){rejected++;continue;}throw e;}
  throw Error("invalid interval accepted");
}
const native=await waitLongMs(11,{maxChunkMs:4,maxSleeps:30});
const c=new AbortController(),p=waitLongMs(MAX+1,{signal:c.signal});
queueMicrotask(()=>c.abort());
let aborted=false;
try{await p;}catch(e){if(e.name!=="AbortError")throw e;aborted=true;}
if(!aborted||BigInt(native.elapsed_ns)<11000000n)throw Error("native timer control");
console.log(JSON.stringify({fictional_clock_cases:cases,rejected_interval_count:rejected,
  native_small_deadline_met:true,native_long_timer_aborted:aborted,polling_authorized:false,network_requests:0},null,2));
