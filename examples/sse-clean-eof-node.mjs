// Real published SDK SSE iterator; all bytes supplied by a local synthetic stream.
import {readFileSync} from 'node:fs';
import {_iterSSEMessages} from 'openai/core/streaming';
import {VERSION} from 'openai/version';
const fixtures=JSON.parse(readFileSync(0,'utf8'));
const output={};
for(const {name,wire,interrupted} of fixtures){
  const body=Buffer.from(wire,'utf8');
  const partitions=[[body], ...Array.from({length:Math.max(0,body.length-1)},(_,i)=>[
    body.subarray(0,i+1),body.subarray(i+1)]),Array.from(body,b=>Uint8Array.of(b))];
  const seen=new Map();
  for(const parts of partitions){
    let pos=0;
    const response=new Response(new ReadableStream({pull(controller){
      if(pos<parts.length)controller.enqueue(parts[pos++]);
      else if(interrupted)controller.error(new Error('synthetic interrupted read'));
      else controller.close();
    }}));
    const eventTypes=[];let error=false;
    try{
      for await(const event of _iterSSEMessages(response,new AbortController())){
        if(event.data)eventTypes.push(JSON.parse(event.data).type);
      }
    }catch(e){
      if(e.message!=='synthetic interrupted read')throw e;
      error=true;
    }
    const key=JSON.stringify({eventTypes,error});
    seen.set(key,(seen.get(key)??0)+1);
  }
  output[name]={partitions:partitions.length,results:[...seen].map(([k,n])=>({...JSON.parse(k),count:n}))};
}
console.log(JSON.stringify({version:VERSION,fixtures:output}));
