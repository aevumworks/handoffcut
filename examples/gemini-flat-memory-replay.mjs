/** Independently pinned real Gemini CLI modules; fictional local markdown only. */
import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import {stripTypeScriptTypes} from 'node:module';
import {pathToFileURL,fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {spawnSync} from 'node:child_process';

const rootRepo=path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const pins={
 memoryImportProcessor:'27d10c72f71f22beff20c6886fcc75943f01ac5808920095488f3a6d5247f525',
 paths:'07bb24ef1f2aff1d3e1149c7d3a9e742782579068025ccc3a7a37c620f86ac76',
 debugLogger:'7d60d5a4094fc50815eb59fd66eebb17b67105554995ba0563e1566e3b5577b9',
};
const sha=x=>createHash('sha256').update(x).digest('hex');
const cases=[
 {name:'no_import',files:{'GEMINI.md':'root only\n'},want:['GEMINI.md']},
 {name:'one_import',files:{'GEMINI.md':'root\n@./a.md\n','a.md':'alpha\n'},want:['GEMINI.md','a.md']},
 {name:'three_imports',files:{'GEMINI.md':'root\n@./a.md\n@./b.md\n@./c.md\n','a.md':'alpha\n','b.md':'beta\n','c.md':'gamma\n'},want:['GEMINI.md','a.md','b.md','c.md']},
 {name:'nested',files:{'GEMINI.md':'root\n@./a.md\n@./b.md\n','a.md':'alpha\n@./x.md\n@./y.md\n','b.md':'beta\n@./z.md\n','x.md':'x','y.md':'y','z.md':'z'},want:['GEMINI.md','a.md','x.md','y.md','b.md','z.md']},
 {name:'shared',files:{'GEMINI.md':'root\n@./a.md\n@./b.md\n@./c.md\n','a.md':'alpha\n@./shared.md\n','b.md':'beta\n@./shared.md\n','c.md':'gamma','shared.md':'shared'},want:['GEMINI.md','a.md','shared.md','b.md','c.md']},
 {name:'direct_repeat',files:{'GEMINI.md':'root\n@./a.md\n@./b.md\n@./a.md\n','a.md':'alpha','b.md':'beta'},want:['GEMINI.md','a.md','b.md']},
 {name:'cycle',files:{'GEMINI.md':'root\n@./a.md\n@./b.md\n','a.md':'alpha\n@./GEMINI.md\n','b.md':'beta'},want:['GEMINI.md','a.md','b.md']},
 {name:'code_fence',files:{'GEMINI.md':'root\n```text\n@./ignored.md\n```\n@./a.md\n@./b.md\n','ignored.md':'not an import','a.md':'alpha','b.md':'beta'},want:['GEMINI.md','a.md','b.md']},
];

async function run(){
 const source=process.argv[2];if(!source)throw Error('provide verified upstream source directory');
 const temp=await fs.mkdtemp(path.join(os.tmpdir(),'fictional-gemini-import-'));
 try{
  delete process.env.GEMINI_DEBUG_LOG_FILE;
  const modules=await Promise.all(Object.entries(pins).map(async ([name,pin])=>{
   const raw=await fs.readFile(path.join(source,name+'.ts'));
   if(sha(raw)!==pin)throw Error('upstream source digest mismatch');
   return [name,raw.toString('utf8')];
  }));
  const variants=[];
  for(const mode of ['native','source_order_candidate']){
   const dir=path.join(temp,mode);await fs.mkdir(dir);
   await fs.writeFile(path.join(dir,'package.json'),'{"type":"module"}');
   for(const [name,raw] of modules){
    let text=raw;
    if(mode==='source_order_candidate'&&name==='memoryImportProcessor'){
     const prior='for (let i = imports.length - 1; i >= 0; i--)';
     if(text.split(prior).length!==2)throw Error('candidate match count');
     text=text.replace(prior,'for (let i = 0; i < imports.length; i++)');
    }
    await fs.writeFile(path.join(dir,name+'.js'),stripTypeScriptTypes(text));
   }
   variants.push([mode,(await import(pathToFileURL(path.join(dir,'memoryImportProcessor.js')))).processImports]);
  }
  const rows=[];
  for(const fixture of cases){
   const directory=path.join(temp,fixture.name);await fs.mkdir(directory);
   for(const [name,text] of Object.entries(fixture.files))await fs.writeFile(path.join(directory,name),text);
   const root=path.join(directory,'GEMINI.md');
   const expected={files:fixture.want.map(name=>({path:name,sha256:sha(fixture.files[name].trim())}))};
   const approved=Buffer.from(JSON.stringify(expected));
   const planPath=path.join(temp,'approved.json'),obsPath=path.join(temp,'observed.json');
   await fs.writeFile(planPath,approved);
   for(const [mode,processor] of variants){
    const result=await processor(fixture.files['GEMINI.md'],directory,false,
      {processedFiles:new Set([root]),maxDepth:8,currentDepth:0,currentFile:root},directory,'flat');
    // Native framing is parsed only for controlled, marker-free fictional inputs.
    const entries=[];const lines=result.content.split('\n');let i=0;
    while(i<lines.length){
     const line=lines[i++];
     if(!line.startsWith('--- File: ')||!line.endsWith(' ---'))throw Error('unexpected native block header');
     const absolute=line.slice(10,-4),name=path.relative(directory,absolute).split(path.sep).join('/');
     if(!Object.hasOwn(fixture.files,name))throw Error('unexpected file');
     const body=[];
     while(i<lines.length&&lines[i]!==`--- End of File: ${absolute} ---`)body.push(lines[i++]);
     if(i>=lines.length)throw Error('missing block end');
     i++;
     entries.push({path:name,sha256:sha(body.join('\n'))});
     if(i<lines.length&&lines[i++]!=='')throw Error('separator');
    }
    await fs.writeFile(obsPath,JSON.stringify({files:entries}));
    const check=spawnSync(process.env.PYTHON||'python',['-S','-B',path.join(rootRepo,'context_roster_receipt.py'),
      planPath,obsPath,'--require-approved-sha256',sha(approved)],{encoding:'utf8',timeout:20000});
    if(check.status!==0&&check.status!==1)throw Error('receipt unavailable');
    const r=JSON.parse(check.stdout);
    if(!r.membership_matched||!r.content_matched||(mode==='source_order_candidate'&&!r.matched))throw Error('unexpected file roster');
    rows.push({case:fixture.name,mode,expected:fixture.want,observed:entries.map(x=>x.path),
      membership_matched:r.membership_matched,content_matched:r.content_matched,ordered_matched:r.ordered_paths_matched});
   }
  }
  return {upstream:'65067659da4db7a7f354379b7aa118b3cf2b749a',node:process.version,cases:rows.length,rows};
 }finally{await fs.rm(temp,{recursive:true,force:true});}
}
console.log(JSON.stringify(await run(),null,2));
