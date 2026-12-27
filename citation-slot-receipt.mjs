// A narrow receipt over collected URL citation events and content-part snapshots.
// The independently approved part roster is required; no final response claim.
import {urlCitationSpan} from "./citation-span.mjs";

const nat=v=>Number.isSafeInteger(v)&&v>=0&&v<=100_000;
const partKey=o=>JSON.stringify([o.item_id,o.output_index,o.content_index]);
function identity(o){
  if(!o||typeof o.item_id!=="string"||!o.item_id||o.item_id.length>200||
     !nat(o.output_index)||!nat(o.content_index))throw new Error("invalid part identity");
}
function annotationKey(text,a){
  urlCitationSpan(text,a);
  if(typeof a.url!=="string"||!a.url||a.url.length>8192||
     typeof a.title!=="string"||a.title.length>8192)throw new Error("invalid citation projection");
  return JSON.stringify([a.type,a.start_index,a.end_index,a.url,a.title]);
}
const makeCounts=()=>({matched:0,missing:0,different:0,conflicting:0,unknown:0,extra:0,text_mismatch:0});
function status(c){
  if(c.missing||c.different||c.conflicting||c.extra||c.text_mismatch)return "different";
  return c.unknown?"unknown":"matches";
}
function add(map,key,value){
  if(!map.has(key))map.set(key,new Set());
  map.get(key).add(value);
}

export function reviewCitationSlots(contract,events) {
  if(!Array.isArray(contract)||contract.length===0||contract.length>128||
     !Array.isArray(events)||events.length>10_000)throw new Error("receipt budget");
  const expected=new Map(), ids=new Map(), outputs=new Map();
  let slots=0, work=0;
  function boundedKey(text,a){
    work+=typeof text==='string'?text.length:0;
    if(work>8_000_000)throw new Error('citation work budget');
    return annotationKey(text,a);
  }
  for(const p of contract){
    identity(p);
    if(typeof p.text!=="string"||!Array.isArray(p.annotations)||!p.annotations.length||
       p.annotations.length>128)throw new Error("expected explicit nonempty URL citation inventory");
    if((ids.has(p.item_id)&&ids.get(p.item_id)!==p.output_index)||
       (outputs.has(p.output_index)&&outputs.get(p.output_index)!==p.item_id)||
       expected.has(partKey(p)))throw new Error("ambiguous expected part identity");
    ids.set(p.item_id,p.output_index);outputs.set(p.output_index,p.item_id);
    expected.set(partKey(p),{text:p.text,annotations:p.annotations.map(a=>boundedKey(p.text,a))});
    slots+=p.annotations.length;
  }
  const live=new Map(), done=new Map();
  let nullEvents=0, totalRelevant=0;
  for(const e of events) {
    if(e?.type!=="response.output_text.annotation.added"&&e?.type!=="response.content_part.done")continue;
    identity(e);
    const k=partKey(e), p=expected.get(k);
    if(!p)throw new Error("unknown or inconsistent observed part identity");
    totalRelevant++;
    if(e.type==="response.output_text.annotation.added"){
      if(!nat(e.annotation_index))throw new Error("invalid annotation index");
      if(!live.has(k))live.set(k,new Map());
      if(e.annotation===null){nullEvents++;add(live.get(k),e.annotation_index,null);}
      else add(live.get(k),e.annotation_index,boundedKey(p.text,e.annotation));
    }else{
      if(e.part?.type!=="output_text"||typeof e.part.text!=="string"||
         !Array.isArray(e.part.annotations)||e.part.annotations.length>128)throw new Error("invalid part snapshot");
      work+=e.part.text.length;
      if(work>8_000_000)throw new Error("citation work budget");
      const projection={text:e.part.text,annotations:e.part.annotations.map(a=>boundedKey(e.part.text,a))};
      add(done,k,JSON.stringify(projection));
    }
  }
  const l=makeCounts(), f=makeCounts();
  let snapshots=0, missingSnapshots=0, conflictingSnapshots=0;
  for(const [k,p] of expected){
    const seen=live.get(k)??new Map();
    for(let i=0;i<p.annotations.length;i++){
      const alternatives=seen.get(i);
      if(!alternatives){l.missing++;continue;}
      const actual=[...alternatives].filter(x=>x!==null);
      if(actual.length>1)l.conflicting++;
      else if(actual.length===0)l.unknown++;
      else if(actual[0]!==p.annotations[i])l.different++;
      else l.matched++;
    }
    for(const i of seen.keys())if(i>=p.annotations.length)l.extra++;
    const fs=done.get(k);
    if(!fs){missingSnapshots++;f.unknown+=p.annotations.length;continue;}
    snapshots++;
    if(fs.size!==1){conflictingSnapshots++;f.conflicting+=p.annotations.length;continue;}
    const observed=JSON.parse([...fs][0]);
    if(observed.text!==p.text)f.text_mismatch++;
    for(let i=0;i<p.annotations.length;i++){
      if(i>=observed.annotations.length)f.missing++;
      else if(observed.annotations[i]===p.annotations[i])f.matched++;
      else f.different++;
    }
    f.extra+=Math.max(0,observed.annotations.length-p.annotations.length);
  }
  return {expected_parts:expected.size,expected_slots:slots,observed_relevant_records:totalRelevant,
          null_annotation_records:nullEvents,available_part_snapshots:snapshots,
          missing_part_snapshots:missingSnapshots,conflicting_part_snapshots:conflictingSnapshots,
          live:{status:status(l),...l},final_parts:{status:status(f),...f}};
}
