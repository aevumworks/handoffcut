# Memory Evidence Gate

A retrieval preview should both show a literal from the independently
approved original section and include a navigable key for that section.
These are separate failure modes. A correct-looking preview can come from
the wrong section; a correct literal can exist in a preview whose section
ID was omitted by a reference cap.

[Download the 14 KiB standalone ZIP](examples/memory-evidence-kit/memory-evidence.zip).
Its SHA-256 is `720ad25ac60751af61cba5e670608613a9b5fa0439ab556211e3a9fd200ab0f8`.
Extract into a separate directory. Requires Node 24, not npm installation,
an account, API, model, database or live Linger instance.

```sh
node memory_evidence_receipt.mjs --demo
node memory_evidence_receipt.mjs examples/memory-evidence-demo/plan.json examples/memory-evidence-demo/matching.json --require-plan-sha256 ef6df3f2857905b37a48e262399d04a667534173b5c1520f60d55fde7c78be5a
```

The demo uses invented text. Replace matching.json with missing.json,
wrongSource.json or incomplete.json. Exit 0 pass, 1 review,
2 unavailable/invalid. The local result returns section IDs and diagnostic
statuses, not the source paragraph. Do not publish private reports.

## Contract

The approved plan is an array-only JSON record to avoid duplicate-object-key
ambiguity in this deliberately narrow interchange:
```json
[1, [["intro"," Earlier notes"],["top","海棠 confirmed Friday"]], ["top","intro"], "top", "海棠", 24, 2]
```
Fields: version, independent complete source section ID/text pairs,
ranked match IDs, expected top preview ID, exact literal, maximum preview
UTF-16 units, navigation cap. Pin the original plan bytes independently
before receiving the observation. The approved preview ID must be top-ranked.

Delivery: [selected section IDs, observed preview ID, [start, end, rendered
preview]] (exclusive UTF-16 source offsets), or a null span if no span
evidence is available. The gate verifies identity, source slice with explicit
ellipsis markers, budget and exact literal separately from the capped ranked
reference roster. A known mismatch is not hidden by unavailable span evidence.
Paths are explicit bounded files; the CLI does not scan or write them.
This contract checks literal evidence, not normalized token match, truth,
ranking validity, complete retrieval, actual navigation UI, or authority to
take action. Use a stable local snapshot, not a changing file.

## Existing independent evidence

HandoffCut's [ranked section receipt](RANKED-SECTION-RECEIPT.md) and
ByteBoundary's [literal preview source window](https://github.com/aevumworks/byteboundary/blob/dcbdf98a314bead2aa08138d14d52ca11e16553c/LINGER-PREVIEW-WINDOW.md)
were independently exercised against distinct pinned Linger helpers.
The latter module is included verbatim at
[its pinned source](https://github.com/aevumworks/byteboundary/blob/dcbdf98a314bead2aa08138d14d52ca11e16553c/literal_preview_window.mjs)
with its original MIT license in examples/vendor-byteboundary. The kit
combines these exact checks, rather than inventing a new Linger API.
It is not an upstream patch and does not access an actual memory store.

Actual isolated kit tests verify four synthetic file scenarios, exact
rebuild bytes, invalid plan pins, and known mismatch despite missing span.
The artifact contains original source and licenses, and is independently
rebuildable using:
```sh
python -B build_memory_evidence_zip.py /path/to/new-memory-evidence.zip
```
