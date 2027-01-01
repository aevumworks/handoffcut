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
function projectGraph(source, trackCycles) {
  const ancestors=new Map();
  const cycles=[];
  let nodes=0;
  function visit(value,depth,path) {
    if(++nodes>8192||depth>32)throw new RangeError('bounded graph expansion required');
    if(value===null||typeof value==='boolean'||typeof value==='string'||
       (typeof value==='number'&&Number.isFinite(value))) return value;
    if(typeof value!=='object')throw new TypeError('plain data only');
    if(ancestors.has(value)){
      // Keep typed paths: numeric array position differs from an object key.
      if(trackCycles)cycles.push({path,ancestor:ancestors.get(value)});
      return '[Circular]';
    }
    if(!Array.isArray(value)&&Object.getPrototypeOf(value)!==Object.prototype)
      throw new TypeError('plain data only');
    ancestors.set(value,path);
    try{
      if(Array.isArray(value))return Array.from(value,(v,i)=>visit(v,depth+1,trackCycles?[...path,i]:null));
      return Object.fromEntries(Object.entries(value).map(([k,v])=>[k,visit(v,depth+1,trackCycles?[...path,k]:null)]));
    }finally{ancestors.delete(value);}
  }
  const tree=visit(source,0,trackCycles?[]:null);
  return {tree,cycles,visited_nodes:nodes};
}

export function projectPlainGraphWithCycles(source) {
  return projectGraph(source,true);
}

export function projectPlainGraph(source) {
  return projectGraph(source,false).tree;
}
