// Check observed parser choice against captured JSON, not a pre-serialization property.
import {createHash} from 'node:crypto';
export function review(body,observed) {
  if (typeof body!=='string' || Buffer.byteLength(body)>4*1024*1024 || typeof observed!=='boolean')
    throw new Error('bounded observed JSON and parser mode required');
  const obj=JSON.parse(body);
  if (!obj || typeof obj!=='object' || Array.isArray(obj)) throw new Error('JSON object required');
  const expected=Object.hasOwn(obj,'stream') && obj.stream===true;
  return {matched:expected===observed,expected,observed,sha256:createHash('sha256').update(body).digest('hex')};
}
