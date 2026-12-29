import fs from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import path from 'node:path';
import crypto from 'node:crypto';
import os from 'node:os';
const source=await fs.readFile(process.argv[2]);
if(crypto.createHash('sha256').update(source).digest('hex')!=='bbfaa88a27f4e578ff4443cd41ec190d922fde8dd7b6c27214d27a37ba44f37f')throw Error('source pin');
const libBytes=await fs.readFile(path.resolve(process.argv[3]));
if(crypto.createHash('sha256').update(libBytes).digest('hex')!=='1470a3a757e4bb0de73e0b2c032b549aedef68eb6189cf22a701f55d8b2b55e5')throw Error('dependency pin');
const s=source.toString('utf8');
const temp=await fs.mkdtemp(path.join(os.tmpdir(),'fuzzy-replay-'));
try{
// The upstream dependency is CommonJS. Pin and load the identical bytes
// with an explicit .cjs extension, independent of the calling package scope.
const lib=path.join(temp,'levenshtein.cjs');
await fs.writeFile(lib,libBytes,{flag:'wx'});
function body(start,next){let a=s.indexOf(start),b=s.indexOf(next,a+start.length);if(a<0||b<0)throw Error('source marker');return s.slice(a,b)}
const code=[
 'import levenshtein from '+JSON.stringify(pathToFileURL(lib).href)+';',
 'const logEditStrategy=()=>{}; class EditStrategyEvent { constructor(x){ } }',
 body('const FUZZY_MATCH_THRESHOLD','interface ReplacementContext'),
 body('function restoreTrailingNewline(','/**\n * Escapes characters'),
 body('function stripWhitespace(', 'async function calculateFuzzyReplacement('),
 'export '+s.slice(s.indexOf('async function calculateFuzzyReplacement('))
].join('\n');
const isolated=path.join(temp,'isolated.ts');await fs.writeFile(isolated,code);
const {calculateFuzzyReplacement}=await import(pathToFileURL(isolated).href);
const rows=[
 ['comparison','    if temperature >= target:\n        return "warm"','    if temperature <= target:\n        return "warm"'],
 ['numeric','    shipping_cents = subtotal + 1500','    shipping_cents = subtotal + 1000'],
 ['identifier','    total_cents = subtotal + fee_cents','    total_cents = subtotal + tax_cents'],
 ['operator','    total_cents = subtotal - fee_cents','    total_cents = subtotal + fee_cents'],
 ['string-whitespace','    label = "New York shipment"','    label = "NewYork shipment"'],
 ['indent','        total_cents = subtotal + fee_cents','    total_cents = subtotal + fee_cents'],
 ['exact','    total_cents = subtotal + fee_cents','    total_cents = subtotal + fee_cents'],
 ['unrelated','    total_cents = subtotal + fee_cents','    print("entirely different text")']
];
const output=[];
for(const [name,current,old] of rows){
 const content='def demo():\n'+current+'\n    return None\n';
 const result=await calculateFuzzyReplacement({}, {currentContent:content,params:{old_string:old,new_string:'    result = 1'}});
 output.push({case:name,source:content,old,observed:result?.matchRanges??[],candidate:result?.newContent??content,changed:!!result&&result.newContent!==content});
}
console.log(JSON.stringify(output));
}finally{await fs.rm(temp,{recursive:true,force:true})}
