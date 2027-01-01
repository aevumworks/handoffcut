// Count prospective value occurrences in a trusted, acyclic plain-data graph.
// No JSON text or expanded object is allocated.
export function dagBudget(root,{limit=8192,maxDepth=32}={}) {
  if(!Number.isSafeInteger(limit)||limit<1||limit>1_000_000||
     !Number.isInteger(maxDepth)||maxDepth<0||maxDepth>64)throw new RangeError('invalid budget');
  const memo=new Map(),active=new Set();
  let edges=0,objects=0;
  const cap=limit+1;
  function visit(value,depth) {
    if(depth>64)throw new RangeError('graph depth unavailable');
    if(value===null||typeof value==='boolean'||typeof value==='string'||
       (typeof value==='number'&&Number.isFinite(value)))return [1,0];
    if(typeof value!=='object'||(!Array.isArray(value)&&Object.getPrototypeOf(value)!==Object.prototype))
      throw new TypeError('plain data required');
    if(active.has(value))throw new TypeError('acyclic graph required');
    if(memo.has(value))return memo.get(value);
    if(++objects>8192)throw new RangeError('unique object budget');
    active.add(value);
    let size=1,height=0;
    try {
      const keys=Object.keys(value);
      if(Array.isArray(value)&&(keys.length!==value.length||keys.some((k,i)=>k!==String(i))))
        throw new TypeError('dense plain arrays required');
      edges+=keys.length;
      if(edges>8192)throw new RangeError('edge budget');
      for(const k of keys){
        const descriptor=Object.getOwnPropertyDescriptor(value,k);
        if(!descriptor||!Object.hasOwn(descriptor,'value'))throw new TypeError('plain data descriptors required');
        const [count,childHeight]=visit(descriptor.value,depth+1);
        size=Math.min(cap,size+count);
        height=Math.max(height,childHeight+1);
      }
    }finally{active.delete(value);}
    const result=[size,height];memo.set(value,result);return result;
  }
  const [size,height]=visit(root,0);
  return {within_budget:size<=limit&&height<=maxDepth,expanded_nodes:size<=limit?size:null,
          expanded_nodes_at_least:size>limit?cap:size,max_depth:height,unique_objects:objects,unique_edges:edges};
}
