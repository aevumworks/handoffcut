// Convert documented Responses URL citation code-point offsets to UTF-16 boundaries.
// The original, unnormalized output_text part is required.
export function urlCitationSpan(text, annotation) {
  if (typeof text !== "string" || text.length > 1_000_000 ||
      annotation?.type !== "url_citation") throw new Error("unsupported citation input");
  const {start_index:start,end_index:end} = annotation;
  if (!Number.isSafeInteger(start) || !Number.isSafeInteger(end) ||
      start < 0 || end <= start) throw new Error("invalid citation bounds");
  let point = 0, unit = 0, startUnit = null, endUnit = null;
  for (const scalar of text) {
    const cp = scalar.codePointAt(0);
    if (cp >= 0xd800 && cp <= 0xdfff) throw new Error("unpaired surrogate");
    if (point === start) startUnit = unit;
    if (point === end) endUnit = unit;
    point++; unit += scalar.length;
  }
  if (point === end) endUnit = unit;
  if (startUnit === null || endUnit === null) throw new Error("citation out of part bounds");
  return {start_utf16:startUnit,end_utf16:endUnit,text:text.slice(startUnit,endUnit)};
}
