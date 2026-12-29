// Actual pinned Gemini CLI exporter, locally generated fictional history only.
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import crypto from 'node:crypto';
import {pathToFileURL} from 'node:url';
const source=path.resolve(process.argv[2]);
const bytes=await fs.readFile(source);
if(crypto.createHash('sha256').update(bytes).digest('hex')!=='4fcbb5ea7039464359474ce1bacf724bb53453b022fe202631ea3e14af0f8e17')throw Error('pinned source mismatch');
const {exportHistoryToFile}=await import(pathToFileURL(source).href);
const call=name=>({functionCall:{name,args:{value:7}}});
const response=name=>({functionResponse:{name,response:{result:'OK'}}});
const cases={
  separate:[{role:'model',parts:[call('first')]},{role:'model',parts:[call('second')]},{role:'user',parts:[response('first')]},{role:'user',parts:[response('second')]}],
  parallel:[{role:'model',parts:[call('first'),call('second')]},{role:'user',parts:[response('first'),response('second')]}],
  text_before:[{role:'model',parts:[{text:'Working.'},call('first')]}],
  text_after:[{role:'model',parts:[call('first'),{text:'Done.'}]}],
  split_text:[{role:'model',parts:[{text:'One '},{text:'sentence.'}]}],
  safe_separator:[{role:'model',parts:[call('first'),{text:'\n\n'},call('second')]}]
};
const root=await fs.mkdtemp(path.join(os.tmpdir(),'gemini-chat-export-'));
try{
 const out=[];
 for(const [name,history] of Object.entries(cases)){
  const md=path.join(root,name+'.md'),json=path.join(root,name+'.json');
  await exportHistoryToFile({history,filePath:md});await exportHistoryToFile({history,filePath:json});
  const jsonText=await fs.readFile(json,'utf8');
  const returned=JSON.parse(jsonText);
  if(JSON.stringify(returned)!==JSON.stringify(history))throw Error('JSON roster changed');
  out.push({case:name,history:returned,json_text:jsonText,markdown:await fs.readFile(md,'utf8')});
 }
 console.log(JSON.stringify(out));
}finally{await fs.rm(root,{recursive:true,force:true})}
