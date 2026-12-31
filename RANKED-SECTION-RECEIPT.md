# Ranked search preview section is navigable

A preview from the best-ranked section may be visible but not directly
navigable if its section ID is dropped by a cap. This receipt accepts
explicitly approved source-section IDs, ranked matching IDs, the preview
section ID, the cap and the selected section IDs. It checks that the preview
is represented and all top-ranked IDs up to the cap are retained; display
order is ignored and neighboring sections can fill remaining slots. Unknown,
duplicate or over-cap IDs are reported. It neither performs search nor reads,
reorders or edits actual memory.

[Linger issue #2170](https://github.com/simplexai-labs/linger/issues/2170)
reports ranked preview selection; the reporter intends to address it. This
is an independent offline acceptance tool, not an upstream patch.
The native test executes the exact source-derived `entrySections` pure helper
and its cap from pinned Linger commit
`04b08a01da0ca2b2b519cdc07c99a90f95be0c0b`. The complete original source file
Git blob is verified before extracting the unchanged function and stripping
TypeScript types locally. No database, actual search, or private knowledge
workspace is involved. The ranked IDs are synthetic and explicit.

For eight invented source sections, every permutation of selected match
sets of sizes 3, 4, 5 and 6 is evaluated (870). At 3 and 4, all selected
match contracts are fulfilled. At 5, 24/120 omit the top preview ID;
at 6, 240/720 omit it. Across all configurations, 768/870 fail the top-cap
selection contract, with 264 omitting the preview ID specifically.
This is helper-level selection evidence, not an estimate of production
failure probability or general search quality.

```sh
node linger-ranked-sections-native.mjs /path/to/verified/linger/source
node --test ranked_section_receipt.test.mjs
```
