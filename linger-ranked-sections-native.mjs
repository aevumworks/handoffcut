// Pinned source-derived pure helper only. No Linger DB, workspace, or API.
import {stripTypeScriptTypes} from 'node:module';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {reviewRankedSections} from './ranked_section_receipt.mjs';
const path=resolve(process.argv[2],'apps/node-services/src/memory/knowledge-query.ts');
const raw=readFileSync(path);
const pin='d2427473a7d195a32be31395a10e3e515f883676';
if(createHash('sha1').update(Buffer.from('blob '+raw.length+'\0')).update(raw).digest('hex')!==pin)
 throw new Error('unapproved source');
const source=raw.toString('utf8');
const cap=source.match(/^const MAX_ENTRY_SECTIONS = ([0-9]+);$/m);
const start=source.indexOf('function entrySections(');
const end=source.indexOf('export async function readPersonalKnowledgeEvidence(',start);
if(!cap||start<0||end<start)throw new Error('source boundaries unavailable');
// Extract exactly the pure function and constant unchanged from the pinned file.
const js=stripTypeScriptTypes(cap[0]+'\n'+source.slice(start,end)+'\nexport {entrySections};',{mode:'transform'});
const {entrySections}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
function* permutations(a){
 if(a.length===0){yield [];return;}
 for(let i=0;i<a.length;i++)for(const tail of permutations(a.filter((_,j)=>j!==i)))yield [a[i],...tail];
}
const chunks=Array.from({length:8},(_,i)=>({id:'section-'+i,heading:'Synthetic '+i}));
const sourceIds=chunks.map(c=>c.id),cases=[];
for(const matched of [[0,2,5],[1,2,4,6],[0,1,3,5,7],[0,1,2,4,6,7]]){
 let total=0,missingPreview=0,missingRankedCases=0,exact=0;
 for(const ranked of permutations(matched.map(i=>sourceIds[i]))){
  const selected=entrySections(chunks,new Set(ranked)).map(x=>x.sectionId);
  const result=reviewRankedSections({sourceIds,rankedIds:ranked,previewId:ranked[0],selectedIds:selected,cap:Number(cap[1])});
  total++;missingPreview+=!result.previewIncluded;missingRankedCases+=result.missingRanked.length>0;exact+=result.matches;
  if(result.unknown.length||result.duplicate||result.overCap)throw new Error('invalid native roster');
 }
 cases.push({matched:matched.length,permutations:total,missingPreview,missingRankedCases,exact});
}
console.log(JSON.stringify({commit:'04b08a01da0ca2b2b519cdc07c99a90f95be0c0b',sourceBlob:pin,cap:Number(cap[1]),cases}));
