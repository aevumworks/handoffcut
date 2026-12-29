# A preview count is not the file-effect roster

[Gemini CLI #31125](https://github.com/google-gemini/gemini-cli/issues/31125) reports identical basenames in different directories. The reporter has offered an upstream fix; this is an independent, bounded replay and a generic receipt, not a duplicate upstream PR.

Use real Node 24 and the unchanged [pinned source](https://github.com/google-gemini/gemini-cli/blob/65067659da4db7a7f354379b7aa118b3cf2b749a/packages/cli/src/ui/utils/rewindFileOps.ts) downloaded as `rewindFileOps.ts`:

```sh
node --experimental-strip-types examples/gemini-rewind-scope/replay.mjs rewindFileOps.ts
```

The runner verifies the exact upstream source SHA-256 and imports it unchanged from a temporary directory. Test adapters pass pre-shaped file diff data/statistics through; the actual native `calculateTurnStats`, `calculateRewindImpact`, and `revertFileChanges` functions run. Only exact-match revert is exercised; smart patch stubs fail if called. All affected paths are generated inside temporary fixture directories. No original project, UI rendering, live model or real user file is involved.

45 combinations of 1–5 directories, 1–3 names, and 1–3 repeated changes restored 135 real temporary files. Both preview functions undercounted in 27 of the 45 cases. For example, five paths with three distinct basenames and three edits per path display count 3 yet restore 5. A count alone also cannot distinguish two different rosters of equal size.

`file_effect_preview.py` requires separately approved opaque file identities (full, canonical path IDs supplied by the caller), compares the planned effects and displayed identities against them, and refuses mismatching counts, duplicate displayed IDs or stale rosters. It never resolves paths, interprets a basename as authorization, touches files, or performs a revert. It does not establish security against a dishonest producer; evidence must come from the actual planner and actual preview.

```sh
python -S -B -m unittest test_file_effect_preview -v
# contract: {"paths":["client/index.ts","server/index.ts"]}
# observation: {"plan_paths":["client/index.ts","server/index.ts"],"preview_paths":["client/index.ts","server/index.ts"],"preview_count":2}
python -S -B file_effect_preview.py approved.json observed.json --require-contract-sha256 HEX
```

The synthetic receipt test accepts all 45 exact identity rosters and separately recognizes the 27 undercount shapes; it rejects equal-size wrong rosters. This is a conservative independent acceptance gate, not a UI fix.
