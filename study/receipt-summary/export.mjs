import {classify, summarize} from "./summary.mjs";

export class ReceiptExportError extends Error {}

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
