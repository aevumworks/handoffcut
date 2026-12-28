/** Verify explicitly declared restrictive (not additive) tool policies. */
function names(value){
    if(!Array.isArray(value)||value.length>4096||value.some(x=>typeof x!=='string'||!x||x.length>256)||new Set(value).size!==value.length)
        throw new TypeError('expected bounded unique tool names');
    return new Set(value);
}
export function restrictionReceipt(universe,constraints,observed){
    const base=names(universe);
    if(!Array.isArray(constraints)||constraints.length>1000)throw new TypeError('bounded restriction list required');
    let permitted=new Set(base);
    for(const rule of constraints){
        if(!rule||!['AUTO','ANY','NONE'].includes(rule.mode))throw new TypeError('explicit hook mode required');
        if(rule.mode==='NONE'){if(rule.allowedFunctionNames!==undefined&&names(rule.allowedFunctionNames).size!==0)throw new TypeError('contradictory NONE constraint');permitted.clear();continue;}
        if(rule.allowedFunctionNames===undefined)continue;
        const selected=names(rule.allowedFunctionNames);
        if([...selected].some(x=>!base.has(x)))throw new TypeError('independently approved constraint outside base roster');
        permitted=new Set([...permitted].filter(x=>selected.has(x)));
    }
    if(!observed||!['AUTO','ANY','NONE'].includes(observed.mode))
        throw new TypeError('explicit observed mode required');
    const actual=observed.allowedFunctionNames===undefined?null:names(observed.allowedFunctionNames);
    // A missing/empty list without explicit NONE can have provider-specific
    // semantics. Never infer that it disables all tools.
    const ambiguous=observed.mode==='NONE' ? (actual!==null&&actual.size!==0) : (actual===null||actual.size===0);
    const observedSet=observed.mode==='NONE'?new Set():actual??new Set();
    const excess=[...observedSet].filter(x=>!permitted.has(x)).sort();
    const missing=[...permitted].filter(x=>!observedSet.has(x)).sort();
    const withinApproved=!ambiguous&&excess.length===0;
    return {expected:[...permitted].sort(),excess,missing,ambiguous,withinApproved,exact:withinApproved&&missing.length===0};
}
