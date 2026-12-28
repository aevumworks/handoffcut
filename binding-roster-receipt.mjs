/** Distinguish an explicit roster from unavailable/ambiguous envelope evidence.
 * A receipt does not authorize stopping runners or validate credentials. */
export function admitBindingRoster(body) {
  if (!body || typeof body !== "object" || Array.isArray(body) || !Array.isArray(body.bindings) ||
      body.bindings.length > 10000) return undefined;
  const ids = new Set();
  for (const binding of body.bindings) {
    if (!binding || typeof binding !== "object" || Array.isArray(binding) || typeof binding.id !== "string" ||
        !binding.id.trim() || binding.id.trim()!==binding.id || binding.id.length > 256 || ids.has(binding.id) ||
        typeof binding.enabled !== "boolean") return undefined;
    ids.add(binding.id);
  }
  return body.bindings;
}
export function classifyBindingRoster(body, activeIds) {
  if (!Array.isArray(activeIds) || activeIds.length > 10000 ||
      new Set(activeIds).size !== activeIds.length ||
      activeIds.some(id => typeof id !== "string" || !id || id.length > 256))
    throw new TypeError("invalid active roster observation");
  const roster=admitBindingRoster(body);
  if (!roster) return {status:"unavailable",inferred_absent:[],removal_authorized:false};
  const wanted=new Set(roster.filter(x=>x.enabled).map(x=>x.id));
  return {status:"observed",inferred_absent:activeIds.filter(id=>!wanted.has(id)),removal_authorized:false};
}
