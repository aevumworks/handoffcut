# Shared values are not circular backedges

[Gemini CLI #31207](https://github.com/google-gemini/gemini-cli/issues/31207)
reports a serializer replacing a reused ordinary object with a circular
marker. The author has a fix planned; this is a separate, offline value
identity experiment, not a competing upstream change.

The reviewed native public source is
[safeJsonStringify.ts at 4b0312ccb8e6](https://github.com/google-gemini/gemini-cli/blob/4b0312ccb8e66991d2d927894b1baf2eaf4c3268/packages/core/src/utils/safeJsonStringify.ts),
executed from its exact byte-pinned file. Four ordinary leaf shapes
(object, explicit null, array, nested object), three container forms
and one to four occurrences compare separately allocated copies with
shared instances. Four additional cases distinguish literal markers,
actual circular ancestors and repeated references to a cyclic object.

In 100 native serialization cases, 63 retain the independently approved
value tree and 37 differ at 73 paths. The separately allocated copies,
a single self-cycle, a root backedge and a literal marker all match.
A restricted ancestor-stack projection of the same trusted synthetic
fixtures preserves all 100 independent expected trees. The receipt
compares parsed JSON types, literal scalar values, array positions and
object member identity, reporting only difference paths and kinds.
A marker string is not by itself a loss; the expected structured value
at that position decides.

The projection is deliberately restricted to bounded, trusted ordinary
data used in this study, not a replacement for a general JavaScript
serializer. No getter, custom serialization, live service, actual user
log, or authorization policy is tested. This experiment checks semantic
value-tree coverage, not reference graph reconstruction.

Run `node --test json-reference-tree-receipt.test.mjs` for the controls.
With the exact reviewed public file locally, run
`node json-reference-tree-replay.mjs safeJsonStringify.ts` to reproduce
the captured native outcomes. The source digest must match.

## Compare actual captured JSON files

The dependency-free Python CLI compares two settled JSON files:

```sh
python -S -B json_value_tree_file_review.py approved.json observed.json --require-approved-sha256 APPROVED_DIGEST
```

The independently retained approval SHA-256 must match. It compares full
literal value trees, not whitespace or object member order. JSON numbers
are compared as exact decimal values (1 and 1.00 are equal); booleans are
not numbers. Duplicate members, nonfinite numbers, invalid Unicode and
out-of-budget input are unavailable, not matches. Output identifies
difference paths and kinds, with no values. Scope trusted files, 2 MiB
per file, 8192 nodes, depth 32. Exit 0 matches, 1 differs, 2 unavailable.

The native file trial writes 11 independent approval/observation pairs,
including six actual serializer outputs. It also tests a large integer
rounded by ordinary JavaScript, explicit decimal equivalence, missing
null, duplicate keys and wrong approval pin. Each input remains unchanged.
`node json-value-tree-file-trial.mjs safeJsonStringify.ts` reproduces the
file decisions with the same exact public source.

## Retain the actual cycle origin as separate evidence

Two genuinely different in-memory graphs can produce exactly the same
projected tree, even after the shared-sibling fix. A backedge to the root,
a backedge to the enclosing child, and a literal string can all appear
as `{"child":{"back":"[Circular]"}}`. When the ancestor matters, keep a
separate ledger instead of interpreting the marker string itself.

```js
import {projectPlainGraphWithCycles, compareTree} from './json-reference-tree-receipt.mjs';

const graph = {child: {}};
graph.child.back = graph;
const approved = projectPlainGraphWithCycles(graph);
// approved.tree = {child: {back: '[Circular]'}}
// approved.cycles = [{path: ['child', 'back'], ancestor: []}]
const delivered = JSON.parse(JSON.stringify(approved));
console.log(compareTree(approved, delivered).matched); // true
```

The optional projection returns the same value tree as the existing
`projectPlainGraph`, a bounded list of actual backedges in traversal
order, and the number of visited value occurrences. Each path is an
array of string object keys or numeric array indices; the root path is
`[]`. Literal marker strings do not create entries. A shared object
expanded through two branches records each real backedge occurrence
relative to that branch, not a false cycle at the shared object.

Use an independently retained approval when comparing a delivered
envelope: tests serialize both envelopes and distinguish identical
projected trees with different ancestor targets. This is a diagnostic
for **trusted ordinary data** and does not reconstruct reference identity,
authenticate a claimed ledger, execute actions, or define the semantics
of custom getters or object serialization. The same 8,192-node and
32-depth expansion bounds apply; a graph too large to represent is
unavailable, not silently truncated. The old value-tree-only API and
its archived native outcomes stay unchanged.

## Preflight large shared DAGs before allocating the value tree

A graph with only 25 unique ordinary objects can expand into
millions of JSON value occurrences. Counting unique references,
or falsely treating shared siblings as circular, cannot justify a
context-size budget. The optional acyclic-graph preflight counts
expanded node occurrences without constructing the expanded tree:

```js
import {dagBudget} from './json-dag-budget.mjs';
let graph = {leaf: 1};
for (let i = 0; i < 24; i++) graph = {left: graph, right: graph};
console.log(dagBudget(graph));
// within_budget: false, expanded_nodes: null,
// expanded_nodes_at_least: 8193, unique_objects: 25, max_depth: 25
```

The default budget (8,192 value occurrences, depth 32) matches
the existing plain-data projection. This is a **node-count**
budget, not bytes, tokens or API context limits. The result
reports exact count when it fits the declared node budget and
otherwise a saturating lower bound. Each unique object is
visited once and child sizes are reused, but each reference
contributes its expanded size. A real cycle, unsupported value,
sparse array or accessor is unavailable; it is not reported as
a passing tree. The function is for trusted ordinary in-memory
data only, not proxies, custom serializers, arbitrary objects or
actual user logs. It never invokes accessors on those ordinary
data properties. It does not replace the cycle ledger.

500 seeded small DAGs agreed with the existing actual expansion
counter. In 21 alternating repetitions on this local Node 24
runtime, a 9-object DAG expanded to 767 occurrences and the
preflight took 0.028 ms median versus 0.659 ms for allocation.
A 25-object, 49-edge over-budget graph took 0.030 ms median to
reject versus 4.433 ms for the existing bounded expansion before
its explicit rejection. These are synthetic local measurements,
not end-to-end serialization or guaranteed throughput.

```sh
node --test json-dag-budget.test.mjs
node json-dag-budget-benchmark.mjs
```

[Observed local timings](json-dag-budget-observed.json).

## Exact minified UTF-8 byte admission before serialization

Node counts alone miss large strings reused in many positions.
Use the optional byte-and-node preflight for a trusted plain DAG
in an ordinary, unmodified JavaScript runtime:

```js
import {dagJsonBudget} from './json-dag-budget.mjs';
const shared = {text: '汉🌙'.repeat(1024)};
const payload = Array(1000).fill(shared);
const admission = dagJsonBudget(payload, {maxBytes: 4096});
console.log(admission.within_budget); // false
```

This measures **native minified JSON UTF-8 bytes**, not model
tokens, HTTP payload framing, compression, pretty-printing or
custom serializers. It accounts for brackets, braces, comma/colon
punctuation, JSON number spellings, Unicode codepoints and JSON
escaping, including isolated UTF-16 surrogates. Sizes are
accumulated with saturation, so the expanded text is never
allocated. The existing expanded-node and depth bounds still
apply independently. Cycles, sparse arrays, nonordinary
prototypes and custom serialization are unsupported/throw.
Input is trusted ordinary data, not proxies or patched global
prototypes. The byte result is exact when it fits the declared
byte limit and otherwise a lower bound (limit + 1).

The tests compare against actual
`Buffer.byteLength(JSON.stringify(...), 'utf8')` across 500
seeded shared DAGs and 45 scalar/array/object cases, including
CJK, emoji, quotes, slashes, control characters, isolated
surrogates and decimal/exponential numbers. At the exact byte
boundary the preflight passes; one byte below it rejects.

One local 21-repetition experiment uses 1,000 references to a
shared invented text object. This has only 2,001 expanded nodes
but produces 11,276,001 bytes. Native serialization plus byte
measurement took 142.67 ms median; exact preflight at a 32 MiB
limit took 0.59 ms, and early rejection at a 4 KiB limit took
0.72 ms. Preflight does not perform serialization; these
measurements compare the two ways of deciding size admission,
not complete delivery performance or a guarantee on other data.

```sh
node --test json-dag-byte-budget.test.mjs
node json-dag-byte-budget-benchmark.mjs
```

[Local byte-admission observations](json-dag-byte-budget-observed.json).
