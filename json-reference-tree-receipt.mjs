// Literal value-tree comparison for already parsed, ordinary JSON data.
// No arbitrary JavaScript object or service is inspected.
export function compareTree(expected, observed) {
  const differences=[];
  let visits=0;
  const kind=v=>v===null?'null':Array.isArray(v)?'array':typeof v;
  function add(path,reason){differences.push({path,reason});}
  function walk(a,b,path,depth) {
    if(++visits>8192||depth>32)throw new RangeError('bounded value tree required');
    const ta=kind(a),tb=kind(b);
    if(ta!==tb){add(path,'type');return;}
    if(ta==='array'){
      for(let i=0;i<Math.max(a.length,b.length);i++){
        const p=[...path,i];
        if(i>=a.length)add(p,'extra');else if(i>=b.length)add(p,'missing');else walk(a[i],b[i],p,depth+1);
      }
    }else if(ta==='object'){
      const keys=[...new Set([...Object.keys(a),...Object.keys(b)])].sort();
      for(const k of keys){
        const p=[...path,k];
        if(!Object.hasOwn(a,k))add(p,'extra');else if(!Object.hasOwn(b,k))add(p,'missing');else walk(a[k],b[k],p,depth+1);
      }
    }else if(['null','string','number','boolean'].includes(ta)){
      if(!Object.is(a,b))add(path,'value');
    }else throw new TypeError('JSON value required');
    if(differences.length>8192)throw new RangeError('difference budget');
  }
  walk(expected,observed,[],0);
  return {matched:differences.length===0,differences};
}

// Explicit plain-data projection for trusted synthetic graph experiments only.
// A backedge to a current ancestor is not the same as a shared sibling.
export function projectPlainGraph(source) {
  const ancestors=new Set();
  let nodes=0;
  function visit(value,depth) {
    if(++nodes>8192||depth>32)throw new RangeError('bounded graph expansion required');
    if(value===null||typeof value==='boolean'||typeof value==='string'||
       (typeof value==='number'&&Number.isFinite(value))) return value;
    if(typeof value!=='object')throw new TypeError('plain data only');
    if(ancestors.has(value))return '[Circular]';
    if(!Array.isArray(value)&&Object.getPrototypeOf(value)!==Object.prototype)
      throw new TypeError('plain data only');
    ancestors.add(value);
    try{
      if(Array.isArray(value))return Array.from(value,v=>visit(v,depth+1));
      return Object.fromEntries(Object.entries(value).map(([k,v])=>[k,visit(v,depth+1)]));
    }finally{ancestors.delete(value);}
  }
  return visit(source,0);
}
