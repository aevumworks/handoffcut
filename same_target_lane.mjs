// Serialize only the caller's explicit target key; a failed task cannot poison later work.
export function createTargetLane(){
  const tails=new Map();
  return function run(key,operation){
    if(typeof key!=="string"||!key||typeof operation!=="function")throw new TypeError("stable target key and operation required");
    const previous=tails.get(key)??Promise.resolve();
    const result=previous.then(operation);
    const settled=result.then(()=>{},()=>{});
    tails.set(key,settled);
    settled.then(()=>{if(tails.get(key)===settled)tails.delete(key);});
    return result;
  };
}
