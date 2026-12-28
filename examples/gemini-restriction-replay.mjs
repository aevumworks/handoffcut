import {readFileSync,mkdtempSync,writeFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
import {restrictionReceipt} from '../tool-restriction-receipt.mjs';
const file=process.argv[2];
if(!file)throw new Error('provide exact pinned hookAggregator.ts');
const source=readFileSync(file,'utf8');
const pin='c5c16d0c17243e70a0e79f2b917cab70a399142ed77fe549a989b0cbe47713d7';
if(createHash('sha256').update(source).digest('hex')!==pin)throw new Error('source pin mismatch');
const begin=source.indexOf('  private mergeToolSelectionOutputs(');
const end=source.indexOf('  /**\n   * Simple merge',begin);
if(begin<0||end<=begin)throw new Error('missing method boundary');
const temp=mkdtempSync(join(tmpdir(),'restriction-native-'));
try{
    // Actual pinned merge method; stub only the three inert enum constants.
    const code="const FunctionCallingConfigMode={AUTO:'AUTO',ANY:'ANY',NONE:'NONE'};\nexport class NativeAggregator{\n"+source.slice(begin,end)+"\n}\n";
    const path=join(temp,'actual.mts');writeFileSync(path,code);
    const {NativeAggregator}=await import(pathToFileURL(path));
    const native=new NativeAggregator();
    const universe=['fixture_a','fixture_b','fixture_c','fixture_d'];
    const rule=(allowed,mode='AUTO')=>({mode,allowedFunctionNames:allowed});
    const merge=(constraints)=>native.mergeToolSelectionOutputs(constraints.map(toolConfig=>({hookSpecificOutput:{toolConfig}}))).hookSpecificOutput.toolConfig;
    const subsets=Array.from({length:16},(_,mask)=>universe.filter((_,i)=>mask&(1<<i)));
    let exact=0,widened=0,ambiguous=0;const cases=[];
    for(const a of subsets)for(const b of subsets){
        const constraints=[rule(a),rule(b)];
        const receipt=restrictionReceipt(universe,constraints,merge(constraints));
        if(receipt.exact)exact++;
        if(receipt.excess.length)widened++;
        if(receipt.ambiguous)ambiguous++;
        if(a.length===0&&b.length===0 || a.length===1&&b.length===1&&a[0]!==b[0]&&cases.length<2){
            cases.push({constraints,receipt});
        }
    }
    let noneExact=0;
    for(const allowed of subsets){
        const constraints=[rule(allowed,'ANY'),rule([],'NONE')];
        if(restrictionReceipt(universe,constraints,merge(constraints)).exact)noneExact++;
    }
    const selective=[rule(['fixture_a','fixture_b']),rule(['fixture_b','fixture_c'])];
    const narrowed=restrictionReceipt(universe,selective,{mode:'NONE',allowedFunctionNames:[]});
    const exactControl=restrictionReceipt(universe,selective,{mode:'AUTO',allowedFunctionNames:['fixture_b']});
    if(exact!==15||widened!==240||ambiguous!==1||noneExact!==16||!narrowed.withinApproved||narrowed.exact||!exactControl.exact)
        throw new Error('independent scope controls failed');
    console.log(JSON.stringify({source_commit:'65067659da4db7a7f354379b7aa118b3cf2b749a',source_sha256:pin,
        scope:'actual additive merge method; hypothetical independent restrictive policy; no tools dispatched',
        exhaustive_pairs:256,exact,widened,ambiguous,explicit_none_controls:16,explicit_none_exact:noneExact,cases,narrowed,exactControl},null,2));
}finally{rmSync(temp,{recursive:true,force:true});}
