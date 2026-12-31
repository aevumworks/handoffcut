import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import path from 'node:path';
const sha='a250815519e2a89054a6b45efa82eff1df0c6f591ad1f3f2f391014651eadad0';
const source=path.resolve(process.argv[2]??'');
const bytes=await readFile(source);
if(createHash('sha256').update(bytes).digest('hex')!==sha)throw Error('source pin mismatch');
const {jsonToMarkdown}=await import(pathToFileURL(source).href);
const partitions=[];
for(let mask=0;mask<8;mask++){
  let keys=['a'];for(const [i,k] of ['b','c','d'].entries()){
    if(mask&(1<<i))keys.push(k);else keys[keys.length-1]+=','+k;
  }
  partitions.push(keys);
}
const rows=[];
for(let i=0;i<8;i++)for(let j=0;j<8;j++){
  const keys=[partitions[i],partitions[j]];
  // Invented unique ASCII token values cannot be produced by key labels.
  const data=keys.map((ks,row)=>Object.fromEntries(ks.map((k,col)=>[k,'MARK_'+row+'_'+col+'_END'])));
  const want=data.flatMap(x=>Object.values(x));
  const text=jsonToMarkdown(data);
  const counts=Object.fromEntries(want.map(v=>[v,text.split(v).length-1]));
  rows.push({left:i,right:j,data,output:text,missing:want.filter(v=>counts[v]===0),duplicate:want.filter(v=>counts[v]>1),match:want.every(v=>counts[v]===1)});
}
console.log(JSON.stringify({source_sha256:sha,cases:rows}));
