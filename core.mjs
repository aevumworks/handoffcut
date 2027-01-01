// HandoffCut. All guarantees are conditional on the supplied finite case set.
const isObject = x => x !== null && typeof x === "object" && !Array.isArray(x);
const label = x => typeof x === "string" && x.trim().length > 0;
const requireThat = (ok, message) => { if (!ok) throw new Error(message); };

function check(data) {
  requireThat(isObject(data) && isObject(data.costs), "Expected {costs, cases}.");
  const fields = Object.keys(data.costs).sort();
  requireThat(fields.length <= 10, "Exact search accepts up to 10 fields.");
  for (const k of fields) {
    const c = data.costs[k];
    requireThat(label(k) && Number.isInteger(c) && c > 0 && c <= 1000000,
      "Each field needs a name and an integer cost between 1 and 1000000.");
  }
  requireThat(Array.isArray(data.cases) && data.cases.length > 0 && data.cases.length <= 4096,
    "Provide between 1 and 4096 cases.");
  const ids = new Set();
  for (const [i, row] of data.cases.entries()) {
    requireThat(isObject(row) && label(row.id) && !ids.has(row.id), "Missing or repeated id on case " + (i + 1));
    ids.add(row.id);
    requireThat(typeof row.handoff === "string", row.id + " needs a string handoff.");
    requireThat(isObject(row.facts) && Object.keys(row.facts).length === fields.length &&
      fields.every(k => Object.hasOwn(row.facts, k) && typeof row.facts[k] === "string"),
      row.id + " needs one string value per field in costs.");
    requireThat(Array.isArray(row.allow) && row.allow.length > 0 && row.allow.length <= 64 &&
      row.allow.every(label) && new Set(row.allow).size === row.allow.length,
      row.id + " needs 1–64 distinct nonempty action names.");
  }
  return fields;
}

function group(rows, key) {
  const buckets = new Map();
  for (const r of rows) {
    const k = key(r);
    if (!buckets.has(k)) buckets.set(k, []);
    buckets.get(k).push(r);
  }
  return buckets;
}

const byHandoff = rows => group(rows, r => r.handoff);
const byField = (rows, field) => group(rows, r => r.facts[field]);
const project = (rows, fields) => group(rows, r => JSON.stringify([r.handoff, ...fields.map(k => r.facts[k])]));
const common = rows => rows[0].allow.filter(a => rows.every(r => r.allow.includes(a))).sort();

// First eliminate remaining actions, then shrink to an inclusion-minimal witness.
// A pair need not suffice. {a,b}, {b,c}, {a,c} is the smallest example.
function shrink(rows) {
  const witness = [rows[0]];
  let left = rows[0].allow;
  for (const row of rows.slice(1)) {
    const next = left.filter(a => row.allow.includes(a));
    if (next.length < left.length) witness.push(row);
    left = next;
    if (!left.length) break;
  }
  for (let i = witness.length - 1; i >= 0; i--) {
    if (!common(witness.filter((_, j) => i !== j)).length) witness.splice(i, 1);
  }
  return witness;
}

function inspect(rows, fields) {
  const buckets = project(rows, fields);
  let conflicts = 0, bestCorrect = 0, witness = null;
  for (const bucket of buckets.values()) {
    const counts = new Map();
    let best = 0;
    for (const row of bucket) {
      for (const a of row.allow) {
        const n = (counts.get(a) || 0) + 1;
        counts.set(a, n);
        best = Math.max(best, n);
      }
    }
    bestCorrect += best;
    if (best < bucket.length) {
      conflicts++;
      if (!witness) witness = shrink(bucket).map(r => r.id);
    }
  }
  return {total: rows.length, groups: buckets.size, conflicts, bestCorrect, witness};
}

export function audit(data, retained = []) {
  const fields = check(data);
  requireThat(Array.isArray(retained) && retained.every(f => fields.includes(f)) &&
    new Set(retained).size === retained.length, "Unknown or repeated retained field.");
  return inspect(data.cases, retained);
}

// One trial scores a point only if every one of its cases passes. The same
// observable input must get the same answer, including across different trials.
export function ceiling(data, retained = []) {
  const base = audit(data, retained);
  const trials = new Set();
  for (const row of data.cases) {
    requireThat(label(row.trial), row.id + " needs a trial name.");
    trials.add(row.trial);
  }
  const buckets = [...project(data.cases, retained).values()];
  const forced = new Map();
  for (const bucket of buckets) {
    for (const [trial, part] of group(bucket, r => r.trial)) {
      if (!common(part).length && !forced.has(trial)) {
        forced.set(trial, {trial, witness: shrink(part).map(r => r.id)});
      }
    }
  }
  const residual = buckets.map(b => b.filter(r => !forced.has(r.trial)))
    .filter(b => b.length && !common(b).length);
  const involved = new Set(residual.flat().map(r => r.trial));
  // Every inconsistent observation bucket connects its participating trials.
  // Consistent buckets remain consistent after any exclusions, so they add
  // no coupling. Independent components can be optimized and summed exactly.
  const parent = new Map([...involved].map(t => [t, t]));
  function root(t) {
    let r = t;
    while (parent.get(r) !== r) r = parent.get(r);
    while (parent.get(t) !== t) {
      const next = parent.get(t);
      parent.set(t, r);
      t = next;
    }
    return r;
  }
  for (const bucket of residual) {
    const first = root(bucket[0].trial);
    for (const row of bucket) parent.set(root(row.trial), first);
  }
  // Preserve the existing traversal and tie selection for previously
  // supported input sizes; large disconnected cases use the decomposition.
  const bucketsByRoot = group(residual, b => root(b[0].trial));
  const components = involved.size <= 16 ? [{trials:[...involved], buckets:residual}] :
    [...group([...involved], root)].map(([r, trials]) => ({trials,
      buckets: bucketsByRoot.get(r)}));
  requireThat(components.every(c => c.trials.length <= 16),
    "More than 16 interacting trials in one component after local exclusions. Reduce the connected domain.");
  const best = [];
  let crossWitness = null;
  for (const component of components) {
    let localBest = [...component.trials];
    const seen = new Set();
    function search(drops) {
      if (drops.size >= localBest.length) return;
      const key = JSON.stringify([...drops].sort());
      if (seen.has(key)) return;
      seen.add(key);
      for (const bucket of component.buckets) {
        const active = bucket.filter(r => !drops.has(r.trial));
        if (!active.length || common(active).length) continue;
        const witness = shrink(active);
        crossWitness ??= witness.map(r => r.id);
        for (const trial of new Set(witness.map(r => r.trial))) {
          search(new Set([...drops, trial]));
        }
        return;
      }
      localBest = [...drops];
    }
    search(new Set());
    best.push(...localBest);
  }
  const omitted = new Set([...forced.keys(), ...best]);
  const policy = [];
  for (const bucket of buckets) {
    const active = bucket.filter(r => !omitted.has(r.trial));
    if (!active.length) continue;
    const allow = common(active);
    requireThat(allow.length, "No valid action after exclusions.");
    policy.push({handoff: active[0].handoff,
      facts: Object.fromEntries(retained.map(k => [k, active[0].facts[k]])), action: allow[0]});
  }
  return {trials: trials.size, localBound: trials.size - forced.size,
    optimum: trials.size - omitted.size, rowCeiling: base.bestCorrect,
    forced: [...forced.values()], crossWitness, additionalDrops: best, policy};
}

// Each witness forces every valid fixed selection to keep at least one field
// that varies inside it. Branch only on those fields. Positive costs bound the search.
function fixed(data, fields) {
  const {costs} = data;
  // Exact duplicate constraints do not alter any projection or the first
  // shrinking witness: a duplicate can never remove another allowed label.
  // Keep the first occurrence and its original evidence ID.
  const signatures = new Set();
  const cases = data.cases.filter(row => {
    const key = JSON.stringify([row.handoff, ...fields.map(k => row.facts[k]),
      [...row.allow].sort()]);
    if (signatures.has(key)) return false;
    signatures.add(key);
    return true;
  });
  let best = {cost: Infinity};
  const seen = new Set(), proof = new Map();
  function search(mask, cost) {
    if (cost >= best.cost || seen.has(mask)) return;
    seen.add(mask);
    const keep = fields.filter((_, i) => mask & (1 << i));
    for (const bucket of project(cases, keep).values()) {
      if (common(bucket).length) continue;
      const witness = shrink(bucket);
      const split = fields.filter(k => witness.some(r => r.facts[k] !== witness[0].facts[k]));
      const bits = split.reduce((s, k) => s | (1 << fields.indexOf(k)), 0);
      if (!proof.has(bits)) proof.set(bits, witness.map(r => r.id));
      for (const k of split.sort((a, b) => costs[a] - costs[b])) {
        search(mask | (1 << fields.indexOf(k)), cost + costs[k]);
      }
      return;
    }
    best = {cost, fields: keep};
  }
  search(0, 0);
  return {...best, witnesses: [...proof.values()]};
}

// Exact minimax question tree. A subproblem is determined by its surviving rows.
// Any question previously asked is constant on those rows and cannot split them.
function adaptive(data, fields) {
  // Identical complete observations always survive or disappear together
  // along any question path. Retain their intersection of allowed labels,
  // in first-observed group order. Base counts and fixed proof witnesses
  // still use the original rows.
  const representatives = [...project(data.cases, fields).values()].map(rows =>
    rows.length === 1 ? rows[0] : {...rows[0], allow: common(rows)});
  const index = new Map(representatives.map((r, i) => [r, i]));
  const memo = new Map();
  function solve(rows) {
    const allow = common(rows);
    if (allow.length) return {cost: 0, allow};
    const key = rows.map(r => index.get(r)).join(",");
    if (memo.has(key)) return memo.get(key);
    let best = {cost: Infinity};
    for (const field of fields) {
      if (data.costs[field] >= best.cost) continue;
      const parts = byField(rows, field);
      if (parts.size < 2) continue;
      const branches = [];
      let cost = 0;
      for (const [value, group] of parts) {
        const node = solve(group);
        cost = Math.max(cost, data.costs[field] + node.cost);
        if (cost >= best.cost) break;
        branches.push({value, node});
      }
      if (cost < best.cost) best = {cost, field, branches};
    }
    memo.set(key, best);
    return best;
  }
  const roots = [...byHandoff(representatives)].map(([handoff, rows]) => ({handoff, node: solve(rows)}));
  return {cost: Math.max(...roots.map(r => r.node.cost)), roots};
}

export function compile(data) {
  const fields = check(data);
  const base = inspect(data.cases, []);
  const impossible = inspect(data.cases, fields).witness;
  if (impossible) return {format: "handoffcut/1", base, impossible};
  return {format: "handoffcut/1", base, fixed: fixed(data, fields), adaptive: adaptive(data, fields)};
}

// Only query a plan you compiled or verified. This function never calls a tool.
export function resume(plan, handoff, known = {}) {
  requireThat(plan?.format === "handoffcut/1" && isObject(known) && typeof handoff === "string",
    "Expected a compiled plan, string handoff and known facts object.");
  if (plan.impossible) return {status: "inconsistent", witness: plan.impossible};
  let node = plan.adaptive.roots.find(r => r.handoff === handoff)?.node;
  if (!node) return {status: "unseen", handoff};
  while (node.branches) {
    const field = node.field;
    if (!Object.hasOwn(known, field)) return {status: "ask", field, choices: node.branches.map(b => b.value)};
    node = node.branches.find(b => b.value === known[field])?.node;
    if (!node) return {status: "unseen", field};
  }
  return {status: "ready", allow: [...node.allow]};
}
