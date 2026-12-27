import {classify, summarize} from "./summary.mjs";

export class ReceiptExportError extends Error {}

// JSON.parse validates syntax but collapses repeated names. Check the valid
// raw text without reconstructing values; decoded names are scoped per object.
export function parseReceiptExportJson(text) {
  const parsed = JSON.parse(text);
  const stack = [];
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    const top = stack.at(-1);
    if (ch === '"') {
      const start = i;
      // Syntax was already validated, so an escape always has a following
      // code unit and an unescaped closing quote always exists.
      while (++i < text.length && text[i] !== '"') {
        if (text[i] === "\\") i++;
      }
      if (top?.names && top.expectName) {
        const name = JSON.parse(text.slice(start, i + 1));
        if (top.names.has(name)) {
          throw new ReceiptExportError("Receipt JSON object contains repeated member names.");
        }
        top.names.add(name);
        top.expectName = false;
      }
    } else if (ch === "{" || ch === "[") {
      if (stack.length >= 16) {
        throw new ReceiptExportError("Receipt JSON nesting exceeds the supported limit.");
      }
      stack.push(ch === "{" ? {names: new Set(), expectName: true} : {});
    } else if (ch === "}" || ch === "]") {
      stack.pop();
    } else if (ch === "," && top?.names) {
      top.expectName = true;
    }
  }
  return parsed;
}

const isObject = value => value !== null && typeof value === "object" && !Array.isArray(value);
const isId = value => typeof value === "string" && value.trim().length > 0;

// Validate shape and agreement only. Admission, binding and coverage are caller assertions.
export function checkReceiptExport(input) {
  if (!isObject(input) || !Object.hasOwn(input, "effects") || !Array.isArray(input.effects) ||
      Object.keys(input).some(key => key !== "effects" && key !== "complete")) {
    throw new ReceiptExportError("Receipt export must be an object containing effects and optional complete.");
  }
  const complete = Object.hasOwn(input, "complete") ? input.complete : false;
  if (typeof complete !== "boolean") throw new ReceiptExportError("complete must be a boolean.");
  if (input.effects.length > 4096) throw new ReceiptExportError("Receipt export is limited to 4,096 effect records.");

  function* uniqueEffects() {
    const byAuthority = new Map();
    for (const row of input.effects) {
      if (!isObject(row) || !isId(row.authority) || !isId(row.effectId) ||
          typeof row.matches !== "boolean" || Object.keys(row).length !== 3 ||
          !Object.hasOwn(row, "authority") || !Object.hasOwn(row, "effectId") || !Object.hasOwn(row, "matches")) {
        throw new ReceiptExportError("Each effect must contain authority, effectId and boolean matches.");
      }
      const {authority, effectId, matches} = row;
      if (!byAuthority.has(authority)) byAuthority.set(authority, new Map());
      const byId = byAuthority.get(authority);
      if (byId.has(effectId)) {
        if (byId.get(effectId) !== matches) {
          throw new ReceiptExportError("Repeated effect identity has conflicting match claims.");
        }
        continue;
      }
      byId.set(effectId, matches);
      yield row;
    }
  }

  return classify(summarize(uniqueEffects()), {complete});
}
