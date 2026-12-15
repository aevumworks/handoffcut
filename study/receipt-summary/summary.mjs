// Experimental reducer for one pre-bound obligation, not a delivery system.
// The caller validates admission, immutable identities and coverage independently.
const empty = Object.freeze({ kind: "empty" });
const wrong = Object.freeze({ kind: "wrong" });
const mixed = Object.freeze({ kind: "mixed" });

export function atom({ authority, effectId, matches }) {
  if (typeof authority !== "string" || !authority || typeof effectId !== "string" ||
      !effectId || typeof matches !== "boolean") {
    throw new TypeError("Validated receiver authority, effect ID and match bit required");
  }
  return matches ? Object.freeze({ kind: "one", authority, effectId }) : wrong;
}

export function merge(a, b) {
  if (a.kind === "empty") return b;
  if (b.kind === "empty") return a;
  if (a.kind === "wrong" && b.kind === "wrong") return wrong;
  if (a.kind === "one" && b.kind === "one" &&
      a.authority === b.authority && a.effectId === b.effectId) return a;
  return mixed;
}

export function summarize(admittedEffects) {
  let state = empty;
  for (const row of admittedEffects) state = merge(state, atom(row));
  return state;
}

export function classify(state, { complete = false } = {}) {
  if (typeof complete !== "boolean") throw new TypeError("complete must be boolean");
  switch (state.kind) {
    case "empty": return { exactlyOnce: complete ? "no" : "unknown", atLeastOnce: complete ? "no" : "unknown" };
    case "wrong": return { exactlyOnce: "no", atLeastOnce: complete ? "no" : "unknown" };
    case "one": return { exactlyOnce: complete ? "yes" : "unknown", atLeastOnce: "yes" };
    case "mixed": return { exactlyOnce: "no", atLeastOnce: "yes" };
    default: throw new TypeError("Unrecognized summary state");
  }
}
