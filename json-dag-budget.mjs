// Count prospective value occurrences in a trusted, acyclic plain-data graph.
// No expanded JSON text or expanded object is allocated.
// Exact UTF-8 length of native minified JSON string escaping, capped at cap.
function quotedBytes(s,cap) {
  let n=2;
  for(let i=0;i<s.length&&n<cap;i++){
    const c=s.charCodeAt(i);
    if(c===34||c===92||c===8||c===9||c===10||c===12||c===13)n+=2;
    else if(c<32)n+=6;
    else if(c<128)n++;
    else if(c<2048)n+=2;
    else if(c>=0xd800&&c<=0xdbff&&i+1<s.length&&s.charCodeAt(i+1)>=0xdc00&&s.charCodeAt(i+1)<=0xdfff){n+=4;i++;}
    else if(c>=0xd800&&c<=0xdfff)n+=6;
    else n+=3;
  }
  return Math.min(n,cap);
}
function measure(root,{limit=8192,maxDepth=32,maxBytes=null}={}) {
  if(!Number.isSafeInteger(limit)||limit<1||limit>1_000_000||
     !Number.isInteger(maxDepth)||maxDepth<0||maxDepth>64)throw new RangeError('invalid budget');
  if(maxBytes!==null&&(!Number.isSafeInteger(maxBytes)||maxBytes<1||maxBytes>64*1024*1024))throw new RangeError('invalid byte budget');
  const byteCap=maxBytes===null?0:maxBytes+1;
  const memo=new Map(),active=new Set();
  let edges=0,objects=0;
  const cap=limit+1;
  function visit(value,depth) {
    if(depth>64)throw new RangeError('graph depth unavailable');
    if(value===null||typeof value==='boolean'||typeof value==='string'||
       (typeof value==='number'&&Number.isFinite(value)))return [1,0,maxBytes===null?0:typeof value==='string'?quotedBytes(value,byteCap):Math.min(byteCap,JSON.stringify(value).length)];
    if(typeof value!=='object'||(!Array.isArray(value)&&Object.getPrototypeOf(value)!==Object.prototype))
      throw new TypeError('plain data required');
    if(maxBytes!==null){
      if(Object.getPrototypeOf(value)!==(Array.isArray(value)?Array.prototype:Object.prototype))throw new TypeError('ordinary prototype required');
      const custom=Object.getOwnPropertyDescriptor(value,'toJSON');
      if(custom&&(!Object.hasOwn(custom,'value')||typeof custom.value==='function'))throw new TypeError('custom serialization unavailable');
    }
    if(active.has(value))throw new TypeError('acyclic graph required');
    if(memo.has(value))return memo.get(value);
    if(++objects>8192)throw new RangeError('unique object budget');
    active.add(value);
    let size=1,height=0,bytes=maxBytes===null?0:Math.min(byteCap,2);
    try {
      const keys=Object.keys(value);
      if(Array.isArray(value)&&(keys.length!==value.length||keys.some((k,i)=>k!==String(i))))
        throw new TypeError('dense plain arrays required');
      edges+=keys.length;
      if(edges>8192)throw new RangeError('edge budget');
      if(maxBytes!==null)bytes=Math.min(byteCap,bytes+Math.max(0,keys.length-1));
      for(const k of keys){
        const descriptor=Object.getOwnPropertyDescriptor(value,k);
        if(!descriptor||!Object.hasOwn(descriptor,'value'))throw new TypeError('plain data descriptors required');
        const [count,childHeight,childBytes]=visit(descriptor.value,depth+1);
        if(maxBytes!==null)bytes=Math.min(byteCap,bytes+childBytes+(Array.isArray(value)?0:quotedBytes(k,byteCap)+1));
        size=Math.min(cap,size+count);
        height=Math.max(height,childHeight+1);
      }
    }finally{active.delete(value);}
    const result=[size,height,bytes];memo.set(value,result);return result;
  }
  const [size,height,bytes]=visit(root,0);
  const result={within_budget:size<=limit&&height<=maxDepth&&(maxBytes===null||bytes<=maxBytes),expanded_nodes:size<=limit?size:null,
          expanded_nodes_at_least:size>limit?cap:size,max_depth:height,unique_objects:objects,unique_edges:edges};
  if(maxBytes!==null)Object.assign(result,{minified_utf8_bytes:bytes<=maxBytes?bytes:null,minified_utf8_bytes_at_least:bytes});
  return result;
}
export function dagBudget(root,{limit=8192,maxDepth=32}={}) {
  return measure(root,{limit,maxDepth});
}
export function dagJsonBudget(root,{limit=8192,maxDepth=32,maxBytes=1024*1024}={}) {
  if(maxBytes===null)throw new RangeError('byte budget required');
  return measure(root,{limit,maxDepth,maxBytes});
}
