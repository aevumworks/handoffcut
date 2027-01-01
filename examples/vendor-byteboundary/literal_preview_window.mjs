// Exact literal evidence span in original UTF-16 coordinates.
function input(content,term,maxChars){
  if(typeof content!=="string"||typeof term!=="string"||!term.length||
     !content.isWellFormed()||!term.isWellFormed()||
     !Number.isSafeInteger(maxChars)||maxChars<1)throw new TypeError("invalid literal window input");
}
const split=(s,i)=>i>0&&i<s.length&&/^[\uDC00-\uDFFF]$/.test(s[i])&&/^[\uD800-\uDBFF]$/.test(s[i-1]);
export function literalWindow(content,term,maxChars){
  input(content,term,maxChars);
  const found=content.indexOf(term);
  if(found<0)return {status:"unavailable",reason:"literal_not_found"};
  if(content.length<=maxChars)return {status:"pass",start:0,end:content.length,preview:content};
  const capacity=maxChars-2;
  if(capacity<term.length)return {status:"unavailable",reason:"insufficient_budget"};
  let start=Math.max(0,Math.min(found-Math.floor((capacity-term.length)/3),content.length-capacity));
  let end=Math.min(content.length,start+capacity);
  if(split(content,start))start++;
  if(split(content,end))end--;
  if(start>found||end<found+term.length)return {status:"unavailable",reason:"scalar_boundary"};
  return {status:"pass",start,end,preview:(start?"…":"")+content.slice(start,end)+(end<content.length?"…":"")};
}
export function inspectWindow(content,term,maxChars,w){
  input(content,term,maxChars);
  if(w?.status!=="pass")return {matched:false,reason:"unavailable"};
  const {start,end,preview}=w;
  if(!Number.isSafeInteger(start)||!Number.isSafeInteger(end)||start<0||end<start||end>content.length||
     split(content,start)||split(content,end))return {matched:false,reason:"invalid_span"};
  if((start?"…":"")+content.slice(start,end)+(end<content.length?"…":"")!==preview)
    return {matched:false,reason:"not_source_span"};
  if(preview.length>maxChars)return {matched:false,reason:"budget"};
  if(!content.slice(start,end).includes(term))return {matched:false,reason:"literal_missing"};
  return {matched:true};
}
