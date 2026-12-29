# The same context documents can arrive in the wrong order

[Gemini CLI issue #31137](https://github.com/google-gemini/gemini-cli/issues/31137)
reports reversed import order in flat memory. We independently ran the
real memoryImportProcessor, paths, and debugLogger modules at commit
65067659da4db7a7f354379b7aa118b3cf2b749a, verified their exact source
digests, and used Node 24.24's built-in TypeScript stripping. No
dependency stubs, actual model, account or API call are involved.

Eight fictional local Markdown fixtures compare the same pinned native
module with a narrowly modified disposable copy that iterates the
flat-mode import list in source order. This is a local experimental
control, not a submitted upstream patch.

Five of eight native flat outputs differ in order from the explicitly
approved first-encounter depth-first roster. All eight native outputs
contain the same selected documents with matching digests of their
trimmed content. A repeated first/last import can mask the reversal.
Nested, shared and cyclic imports demonstrate that comparing only a
set of filenames is insufficient. The candidate matches all eight
approved rosters. The results concern ordered context, not any measured
change to model behavior, priority semantics or safety.

## Read-only ordered context acceptance

Approve a JSON file with an ordered roster. Each entry has a literal
relative logical path and SHA-256 of the intended context content:

```json
{"files":[{"path":"GEMINI.md","sha256":"<content digest>"},{"path":"a.md","sha256":"<content digest>"}]}
```

Capture the actual ordered roster through the trusted producer and
pass it to the independent receipt:

```sh
python -S -B context_roster_receipt.py approved.json observed.json \
  --require-approved-sha256 <independent approved roster digest>
```

Exit 0 exact roster; 1 difference; 2 invalid/unavailable evidence.
Membership, content and order are distinct verdicts. The receipt never
reads the referenced files, interprets instructions, dispatches a model,
or grants execution permission. It requires unique plain relative ASCII
logical paths and exact hashes of caller-approved context bytes. In
the native fixture, the producer's defined flat body trims surrounding
whitespace; the expected hashes explicitly use those trimmed UTF-8
strings. The synthetic framing parser is not a general parser for
untrusted Markdown with embedded file markers.

```sh
python -S -B -m unittest test_context_roster_receipt -v
# Retrieve these exact upstream source files into a disposable directory:
base=https://raw.githubusercontent.com/google-gemini/gemini-cli/65067659da4db7a7f354379b7aa118b3cf2b749a/packages/core/src/utils
mkdir upstream-memory
for f in memoryImportProcessor paths debugLogger; do
  curl -fLsS "$base/$f.ts" -o "upstream-memory/$f.ts"
done
node examples/gemini-flat-memory-replay.mjs upstream-memory
```

[16 actual native/candidate results](gemini-flat-memory-observed.json).
