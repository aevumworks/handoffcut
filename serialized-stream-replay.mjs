import OpenAI from 'openai';
import {VERSION} from 'openai/version';
import {review} from './serialized-stream-receipt.mjs';

const client=new OpenAI({apiKey:'offline-fixture',fetch:async()=>{throw Error('unexpected HTTP')}});
const cases=[
 ['plain-false',()=>({model:'fixture',stream:false,messages:[]})],
 ['plain-true',()=>({model:'fixture',stream:true,messages:[]})],
 ['nested-hook-before',()=>{const b={model:'fixture',messages:[{toJSON(){b.stream=true;return {role:'user',content:'fixture'}}}],stream:false};return b;}],
 ['nested-hook-after',()=>{const b={model:'fixture',stream:false,messages:[{toJSON(){b.stream=true;return {role:'user',content:'fixture'}}}]};return b;}],
 ['root-toJSON',()=>({model:'fixture',stream:false,toJSON(){return {model:'fixture',stream:true,messages:[]}}})],
 ['getter',()=>({model:'fixture',get stream(){return true},messages:[]})],
 ['boxed-boolean',()=>({model:'fixture',stream:new Boolean(true),messages:[]})],
 ['nested-only',()=>({model:'fixture',messages:[{stream:true}]})],
 ['raw-true',()=>({model:'fixture',stream:JSON.rawJSON('true'),messages:[]})],
 ['null',()=>({model:'fixture',stream:null,messages:[]})],
];
const rows=[];
for(const [name,make] of cases){
  const body=make();const desc=Object.getOwnPropertyDescriptor(body,'stream');
  const initialBoolean=typeof desc?.value==='boolean'?desc.value:null;
  const opts={path:'/chat/completions',method:'post',body,__metadata:{streamFromBody:true}};
  const built=await client.buildRequest(opts);
  const r=review(built.req.body,opts.stream);
  if(!r.matched) throw Error('native parser choice differed');
  rows.push({name,initialBoolean,encoded:built.req.body,parserMode:opts.stream,receipt:r});
}
console.log(JSON.stringify({sdk:VERSION,rows},null,2));
