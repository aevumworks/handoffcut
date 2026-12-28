// POSIX byte identities compatible with filename_identity_receipt.py.
// Tokens are not paths or permission; this module does not access the filesystem.
const utf8 = new TextDecoder("utf-8",{fatal:true,ignoreBOM:true});

export function displayName(raw) {
  if (!Buffer.isBuffer(raw)) throw new TypeError("bytes required");
  let out="";
  for (let i=0;i<raw.length;) {
    const x=raw[i];
    if(x<128){ out+=String.fromCharCode(x); i++; continue; }
    const n=x>=0xc2&&x<=0xdf?2:x>=0xe0&&x<=0xef?3:x>=0xf0&&x<=0xf4?4:0;
    if(n&&i+n<=raw.length){
      try { out+=utf8.decode(raw.subarray(i,i+n)); i+=n; continue; }
      catch { /* escape the invalid leading byte, then inspect the next byte */ }
    }
    out+="\\udc"+x.toString(16).padStart(2,"0");i++;
  }
  return out;
}

export function filenameToken(raw) {
  if(!Buffer.isBuffer(raw)||raw.length<1||raw.length>255||
     raw.equals(Buffer.from("."))||raw.equals(Buffer.from(".."))||raw.includes(0)||raw.includes(47))
    throw new RangeError("bounded single POSIX filename required");
  return raw.toString("base64").replaceAll("+","-").replaceAll("/","_");
}

export function encodeFilenameRoster(names) {
  if(!Array.isArray(names)||names.length<1||names.length>128)throw new RangeError("roster budget");
  const entries=names.map(raw=>({id_b64:filenameToken(raw),display:displayName(raw)}));
  if(new Set(entries.map(x=>x.id_b64)).size!==entries.length)throw new RangeError("duplicate identity");
  return JSON.stringify({format:"posix-filename-bytes-v1",entries});
}
