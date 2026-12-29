import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import {registerHooks} from 'node:module';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
const dir=path.resolve(process.argv[2]||'.');
const pins={
 'fileUtils.ts':'c65f862822101c44b99aa364b64c50b4793e581a626d582338ce1f20f9bc7f3b',
 'constants.ts':'ef48d1d3f8f605713b4c074d43899ed2ad073c890088859a5a840c24c525d040',
 'ignorePatterns.ts':'f07da06e1fb361c9ecb13ba1174f8b8b3ad78a7f8a9c6421b44e4a7137c1aa7d',
 'tool-error.ts':'2501d3a8d72afda2c7b8f2ef946783489238960ea26dd0512ad33e9e66523132',
 'read-file.ts':'a06c043d4039e9812c04e34148397f9c197836e237c70d536d9eba40f1c7d3a2',
};
for(const [name,pin] of Object.entries(pins)){
 if(createHash('sha256').update(await fs.readFile(path.join(dir,name))).digest('hex')!==pin)throw Error('source pin differs: '+name);
}
for(const [name,v] of [['isbinaryfile','5.0.7'],['mime','4.0.7']]){
 const pkg=JSON.parse(await fs.readFile(path.join(dir,'node_modules',name,'package.json'),'utf8'));
 if(pkg.version!==v)throw Error('native dependency differs');
}
const base=pathToFileURL(dir+path.sep).href;
const stub=(body)=>'data:text/javascript,'+encodeURIComponent(body);
const mappings={
 './constants.js':new URL('constants.ts',base).href,
 './ignorePatterns.js':new URL('ignorePatterns.ts',base).href,
 '../tools/tool-error.js':new URL('tool-error.ts',base).href,
 '../tools/memoryTool.js':stub('export function getCurrentGeminiMdFilename(){throw Error("unused memory helper invoked")}'),
 './debugLogger.js':stub('export const debugLogger={warn(){throw Error("unexpected debug flow")}};'),
 './paths.js':stub('export function resolveToRealPath(){throw Error("unused path helper invoked")}'),
};
registerHooks({resolve(specifier,context,next){return mappings[specifier]?{url:mappings[specifier],shortCircuit:true}:next(specifier,context);}});
const {processSingleFileContent}=await import(new URL('fileUtils.ts',base).href);
const root=await fs.mkdtemp(path.join(os.tmpdir(),'range-fictional-'));
const files={
 simple:Array.from({length:50},(_,i)=>'line '+(i+1)).join('\n'),
 trailing:'a\nb\n',
 empty:'',
 long:'x'.repeat(2001),
 mixed:'short\n'+'x'.repeat(2001)+'\nlast',
 page:Array.from({length:2001},(_,i)=>'line '+(i+1)).join('\n'),
 crlf:'a\r\nb\r\nc',
};
const inputs=[
 ['simple',1,10],['simple',11,20],['simple',50,undefined],['simple',51,undefined],['simple',100,undefined],
 ['simple',49,99],['simple',1,50],['simple',25,24],
 ['trailing',3,undefined],['trailing',4,undefined],['empty',1,undefined],['empty',2,undefined],
 ['long',1,undefined],['mixed',2,2],['mixed',3,undefined],['page',undefined,undefined],['page',2001,undefined],['crlf',2,3],
];
const rows=[];
try {
 for(const [name,source] of Object.entries(files))await fs.writeFile(path.join(root,name+'.txt'),source);
 for(const [name,start,end] of inputs){
  const a=await processSingleFileContent(path.join(root,name+'.txt'),root,undefined,start,end);
  if(typeof a.llmContent!=='string'||!Array.isArray(a.linesShown))throw Error('unexpected native result');
  rows.push({file:name,start:start??null,end:end??null,total:a.originalLineCount,range:a.linesShown,truncated:a.isTruncated,chars:a.llmContent.length,content:a.llmContent,
    // This is the pinned read-file.ts caller's unconditional arithmetic,
    // not execution of the full tool wrapper.
    wrapper_next:a.isTruncated?a.linesShown[1]+1:null});
 }
} finally {await fs.rm(root,{recursive:true,force:true});}
console.log(JSON.stringify({rows,files},null,2));
