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
