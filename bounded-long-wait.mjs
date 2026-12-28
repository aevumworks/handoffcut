/** Wait for one explicitly selected finite interval without native timer overflow.
 * This is not a polling loop: it makes no requests and grants no retry authority.
 */
import {setTimeout as delay} from "node:timers/promises";
const MAX_TIMER=2147483647;
const MAX_INTERVAL=365*24*60*60*1000;
const NS=1000000n;
function config(ms,chunk,budget){
  if(!Number.isSafeInteger(ms)||ms<0||ms>MAX_INTERVAL||
     !Number.isSafeInteger(chunk)||chunk<1||chunk>MAX_TIMER||
     !Number.isSafeInteger(budget)||budget<1||budget>256||
     Math.ceil(ms/chunk)>budget)throw new RangeError("unsupported finite wait or chunk budget");
}
export function planLongWait(ms,{maxChunkMs=MAX_TIMER,maxSleeps=256}={}){
  config(ms,maxChunkMs,maxSleeps);
  const chunks=[];
  while(ms>0){const chunk=Math.min(ms,maxChunkMs);chunks.push(chunk);ms-=chunk;}
  return chunks;
}
// Clock supplies a monotonic integer nanosecond reading. Injected callbacks
// are for tests; the default native sleep observes AbortSignal.
export async function waitLongMs(ms,{
  maxChunkMs=MAX_TIMER,maxSleeps=256,signal,
  clock=()=>process.hrtime.bigint(),
  sleep=(chunk,signal)=>delay(chunk,undefined,{signal})
}={}){
  config(ms,maxChunkMs,maxSleeps);
  signal?.throwIfAborted();
  const start=clock();
  if(typeof start!=="bigint"||start<0n)throw new TypeError("invalid monotonic clock");
  let previous=start,sleeps=0;
  const deadline=start+BigInt(ms)*NS;
  for(;;){
    signal?.throwIfAborted();
    const now=clock();
    if(typeof now!=="bigint"||now<previous)throw new Error("monotonic clock regressed");
    if(now>=deadline)return {completed:true,sleeps,elapsed_ns:String(now-start),polling_authorized:false};
    if(sleeps===maxSleeps)throw new Error("sleep budget exhausted before deadline");
    previous=now;
    const remainingMs=Number((deadline-now+NS-1n)/NS);
    // Ceiling guards against waking before the requested monotonic deadline.
    const chunk=Math.min(remainingMs,maxChunkMs);
    await sleep(chunk,signal);
    sleeps++;
  }
}
