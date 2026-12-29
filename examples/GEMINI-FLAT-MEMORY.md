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

## Compile an exact context bundle, not a delimiter-concatenated prompt

The same approved ordered roster can now drive a deterministic local
bundle compiler. For this new workflow, the approved SHA-256 refers to
each **raw UTF-8 document's bytes**, with no trimming or newline
normalization. It does not claim to be the Gemini flat renderer.
The compiler reads only those explicitly listed ordinary source files,
compares their digests, and creates a new exclusive structured JSON
candidate with ordered literal strings. Embedded file-looking markers
are just text; no document content is interpreted. The receiver
independently checks membership, order, exact decoded content bytes,
the approved-plan digest and canonical encoding without reading source
files again.

```sh
python -S -B context_bundle.py compile approved.json ./docs candidate.json \
  --require-approved-sha256 <approved-roster-digest>

python -S -B context_bundle.py verify approved.json candidate.json \
  --require-approved-sha256 <approved-roster-digest>
```

The compiler never overwrites an existing path, including an existing
candidate or source. Use an explicitly designated, quiet directory
owned by the caller; this is not a filesystem sandbox or a race-proof
reader. Linked components are unsupported. A failed write could leave
an incomplete new candidate; inspect it rather than publishing it.
The file and total raw content budgets are 1 MiB and 2 MiB respectively,
with an 8 MiB bundle bound. Logical paths follow the receipt's narrow
ASCII contract. The bundle contains the original document contents:
keep it private unless separately approved for sharing. It is not a
model prompt, dispatch authorization or instruction-priority policy.

A dependency-free fictional demo creates four documents (Chinese,
CRLF, marker-like text, and an empty file) in a disposable directory.
Seven real CLI verdicts pass/reject as expected, including independent
readback, same-content reordering, newline changes, noncanonical
encoding and refusal to overwrite. Source and approval stay unchanged.

```sh
python -S -B examples/try-context-bundle.py
```

[Observed bundle trial](context-bundle-observed.json).


A separate actual Node 24 consumer reads the Python-created bundle,
independently checks exact decoded UTF-8 bytes and document order
against literal inputs, then re-serializes it. For the three-document
fixture, the JSON bytes are identical. Python accepts that round-trip
and refuses the same files in reverse order. This is an interoperability
control, not a claim of canonical JSON compatibility with arbitrary
third-party serializers.

```sh
node examples/context-bundle-node-trial.mjs
```

[Observed cross-runtime trial](context-bundle-node-observed.json).

## Propose the ordered roster without manually assembling hashes

Start by explicitly listing the documents and their order:

```sh
python -S -B context_bundle.py propose ./docs proposed.json \
  --document GEMINI.md --document nested/a.md --document notes.md
```

This reads only the listed UTF-8 files (no discovery, imports or
directory traversal), creates a new candidate roster, and reports its
digest plus `approval_required: true`. The returned digest identifies
the proposal; **it is not itself approval**. Review the proposed order
and source content independently, then retain the independently
approved digest to use in the compile/verify commands above.
Proposals have the same byte/file bounds as compilation, and may
contain sensitive logical paths and hashes.

If a source changes after proposal, compiling with the old approved
plan fails before creating a bundle. A new explicit proposal has a
different digest; the old digest cannot approve it, and the original
proposal remains untouched. A new approval is separately needed. The
CLI requires that digest but cannot prove who approved it, and never
authorizes model execution or sharing.

```sh
python -S -B examples/try-context-proposal.py
```

Nine actual CLI controls in a disposable fictional directory verify
that a proposal cannot overwrite, omitted/old approval and changed
sources fail, a separately approved new proposal compiles, the
receiver can verify it, and the old roster refuses the new bundle.
[Observed proposal trial](context-proposal-observed.json).
