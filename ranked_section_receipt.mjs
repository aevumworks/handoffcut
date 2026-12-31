// Verify that a disclosed preview is navigable via an approved capped section roster.
// The caller supplies ranked IDs and the preview ID; no ranking, reading, or edits.
function ids(list){
  return Array.isArray(list)&&list.length<=512&&list.every(x=>typeof x==='string'&&x.length>0&&x.length<=512);
}
export function reviewRankedSections({sourceIds,rankedIds,previewId,selectedIds,cap}){
  if(!ids(sourceIds)||!ids(rankedIds)||!ids(selectedIds)||!rankedIds.length||
    new Set(sourceIds).size!==sourceIds.length||new Set(rankedIds).size!==rankedIds.length||
    !Number.isSafeInteger(cap)||cap<1||cap>512)throw new Error('invalid approved section roster');
  const source=new Set(sourceIds);
  if(!rankedIds.every(x=>source.has(x))||!rankedIds.includes(previewId))throw new Error('unbound preview/rank identity');
  const selected=new Set(selectedIds);
  const missingRanked=rankedIds.slice(0,cap).filter(x=>!selected.has(x));
  const previewIncluded=selected.has(previewId);
  const unknown=selectedIds.filter(x=>!source.has(x));
  const duplicate=selected.size!==selectedIds.length;
  const overCap=selectedIds.length>cap;
  return {matches:previewIncluded&&!missingRanked.length&&!unknown.length&&!duplicate&&!overCap,
          previewIncluded,missingRanked,unknown,duplicate,overCap};
}
