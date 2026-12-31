# Check literal key-set identity before displaying JSON objects as a table

[Gemini CLI #31208](https://github.com/google-gemini/gemini-cli/issues/31208)
reports comma-joined key-set collisions. The reporter has a fix planned;
this independent experiment does not submit a competing patch.

We ran the actual upstream TypeScript markdownUtils.ts at commit
4b0312ccb8e66991d2d927894b1baf2eaf4c3268 (source SHA-256 pinned in replay)
with Node 24.24.0, offline. All eight ways to partition four invented
key components into comma-bearing keys were tested in all 64 ordered pairs.
Eight identical-key-set controls preserve every marker; all 56
heterogeneous pairs render an incorrect table, losing 108 unique marker
values in total. The input objects use deliberately unique ASCII marker
values, not real user data.

The independent receiver checks exact unordered key sets with no
delimiter encoding, marker occurrence counts, and a table classification
for this simple fixture. It rejects an unexpected heterogeneous table
even if all markers occur. Marker presence does not prove correct
row/column association, general Markdown equivalence, or preservation
of arbitrary user data.

```sh
python -S -B -m unittest test_markdown_keyset_receipt
# With the independently downloaded, exact upstream file:
node --experimental-strip-types markdown_keyset_replay.mjs markdownUtils.ts
```

Use a JSON plan of deliberately unique MARK_row_column_END values and
the produced Markdown as input:
```sh
python -S -B markdown_keyset_receipt.py plan.json observed.md --require-plan-sha256 APPROVED_SHA256
```

Exit 0 match, 1 discrepancy, 2 unavailable. No model/API is called.
