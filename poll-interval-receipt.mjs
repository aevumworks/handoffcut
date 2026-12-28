// Observe an actual Node timer boundary, without authorizing polling or retry.
const MAX=2147483647;
export function observePollInterval({requested,native_ms,forwarded}){
  if(typeof requested!=="string"||!requested||requested.length>64||
     !Number.isSafeInteger(native_ms)||native_ms<1||native_ms>MAX||
     !(forwarded===null||typeof forwarded==="string"&&forwarded.length<=64))
    throw new TypeError("invalid timer observation");
  const n=Number(requested);
  if(String(n)!==requested)throw new TypeError("noncanonical timer observation");
  const overflow=n>MAX;
  return {overflow_to_minimum:overflow&&native_ms===1,
          explicit_overflow_forwarded:forwarded!==null&&Number(forwarded)>MAX,
          zero_requested:n===0,
          observation_only:true,polling_authorized:false};
}
