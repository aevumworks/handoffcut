// Native Linger utility only, with pinned exact Git blobs; synthetic text.
import {stripTypeScriptTypes} from 'node:module';
import {createHash} from 'node:crypto';
import {readFileSync,writeFileSync,mkdirSync,mkdtempSync,rmSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {tmpdir} from 'node:os';
import {pathToFileURL} from 'node:url';
import {reviewPreview,sourceDigest} from './preview_witness_receipt.mjs';

const root=resolve(process.argv[2]);
const pinned=[
 ['apps/node-services/src/bm25.ts','bm25.js','362a5dc06ae4dabf5196d1b9e70a29d0b9110b06'],
 ['apps/node-services/src/memory/search/content-window.ts','memory/search/content-window.js','b5b3187a30a8643ad550b2e5468769bc8b94e15a']
];
const d=mkdtempSync(join(tmpdir(),'preview-native-'));
try{
 mkdirSync(join(d,'memory/search'),{recursive:true});
 writeFileSync(join(d,'package.json'),'{"type":"module"}');
 for(const [src,dest,pin] of pinned){
  const raw=readFileSync(join(root,src));
  const actual=createHash('sha1').update(Buffer.from('blob '+raw.length+'\0')).update(raw).digest('hex');
  if(actual!==pin)throw new Error('unapproved source blob');
  writeFileSync(join(d,dest),stripTypeScriptTypes(raw.toString('utf8'),{mode:'transform'}));
 }
 const {contentWindow}=await import(pathToFileURL(join(d,'memory/search/content-window.js')));
 const {tokenizeSearchText}=await import(pathToFileURL(join(d,'bm25.js')));
 const cases=[];
 for(const mode of ['LF','CRLF','mixed']){
  for(const witness of ['cobalt','蓝鲸','café']){
   for(const maxCodeUnits of [200,1200,1500]){
    const sep=mode==='CRLF'?'\r\n\r\n':'\n\n';
    const third=mode==='mixed'?'\r\n\r\n':sep;
    const source='## Dispatch notes'+sep+'background description '.repeat(100)+third+
                 'Confirmed '+witness+' on Friday.'+sep+'End.';
    const preview=contentWindow(source,new Set(tokenizeSearchText(witness)),maxCodeUnits);
    const result=reviewPreview({source,sourceSha256:sourceDigest(source),witness,preview,maxCodeUnits});
    cases.push({mode,witness,maxCodeUnits,previewCodeUnits:preview.length,...result});
   }
  }
 }
 const short='Confirmed cobalt on Friday.';
 const shortPreview=contentWindow(short,new Set(tokenizeSearchText('cobalt')),200);
 const control=reviewPreview({source:short,sourceSha256:sourceDigest(short),witness:'cobalt',preview:shortPreview,maxCodeUnits:200});
 console.log(JSON.stringify({commit:'04b08a01da0ca2b2b519cdc07c99a90f95be0c0b',cases,control}));
}finally{rmSync(d,{recursive:true,force:true});}
