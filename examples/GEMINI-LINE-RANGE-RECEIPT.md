# Verify an agent's line read and continuation separately

A read result can claim truncation for several reasons: an earlier prefix
was intentionally skipped, further lines remain, or an individual line
was shortened. These cases do not have the same continuation rule.

[Gemini CLI #31142](https://github.com/google-gemini/gemini-cli/issues/31142)
reports an inverted range when a start cursor exceeds EOF. The reporter
volunteered a fix; this is a separate receiver-side evidence check, not a
competing PR or claim that we fixed upstream.

## Actual native fixture study

At the pinned Gemini commit
[65067659](https://github.com/google-gemini/gemini-cli/tree/65067659da4db7a7f354379b7aa118b3cf2b749a),
the replay imports actual `processSingleFileContent`, uses actual
filesystem reads on disposable fictional text files, actual Node 24 and
the declared mime/binary-detection dependencies. Three unrelated internal
imports are inert fail-on-use stubs. The exact source and dependency
versions are checked before execution.

The pinned [read-file caller](https://github.com/google-gemini/gemini-cli/blob/65067659da4db7a7f354379b7aa118b3cf2b749a/packages/core/src/tools/read-file.ts#L178-L192)
uses `end + 1` whenever the helper reports truncation. We explicitly
derive that arithmetic from the recorded helper result; the full tool
wrapper, scheduler and model are not executed.

| Fictional source / requested interval | Observed line range | Derived next | Receipt |
| --- | --- | ---: | --- |
| 50 lines, 1–10 | 1–10 | 11 | exact, more lines |
| 50 lines, start 50 | 50–50 | 51 | exact last line, no next |
| 50 lines, start 100 | 51–50 | 51 | request out of range |
| 3 logical lines, final empty line | 3–3 | 4 | exact empty last line, no next |
| One 2,001-character line | 1–1 (shortened) | 2 | selected content differs |
| 2,001 lines, default page | 1–2,000 | 2,001 | exact, more lines |
| 2,001 lines, last page | 2,001–2,001 | 2,002 | exact last line, no next |

There are 18 actual helper invocations. Eleven captured line intervals
contain the exact expected text; only five also agree with the
independent continuation decision. Thirteen derived next-line hints
differ. In particular, the last-page cases are not failures to read
the returned lines: they are invalid advice to ask for another page.
A shortened line requires different handling; a next-line request alone
would not recover omitted characters. This is selected evidence for the
pinned helper and its caller arithmetic, not a provider or model claim.

## Local receiver receipt

Retain the approved source file and its SHA-256 independently. Supply
the requested *one-based* inclusive interval (or use the default 2,000
logical-line page when no end is specified). Capture the actual response
as a JSON object, including the observed continuation if any:

```json
{"content":"line 50","originalLineCount":50,"linesShown":[50,50],
 "isTruncated":true,"suggested_next":51}
```

For example, from the repository root:

```sh
python -S -B line_page_receipt.py approved.txt captured.json --require-source-sha256 SOURCE_HEX --start-line 50
```

The independent result has separate range, exact selected text, and
continuation verdicts. The `expected_next` field is populated only when
the requested page is exact and more source lines exist; `null` means
there is no justified next-line recommendation from this evidence,
including when text is incomplete. It does not authorize a further
read or write. The declared truncation flag is recorded but is not
treated as proof of a further line. The result reports hashes and
counts, not source or captured text.

The supported convention is bounded plain UTF-8 with LF or CRLF and
the same logical line split as the pinned helper: a final LF creates
a final empty logical line, and an empty source has one empty logical
line. BOM and bare CR are refused. CRLF is normalized only for line
text comparison; the independently pinned source digest remains exact
raw bytes. This is selected line-interval acceptance, not proof of
full-file coverage or byte-level transport. No remote content is
fetched by the receipt. Exit 0 matches selected text and continuation,
1 differs, 2 invalid or unavailable. Wrong source pins, invalid capture
shapes, excessive input and unsupported conventions are refused.

## Reproduce the native study

Use Node 24.24.0 and Python 3.10+. Make a new local scratch directory
for the five reviewed public source files, with the exact filenames
below. The replay verifies their SHA-256 before loading anything.

```sh
mkdir -p reviewed-gemini
base=https://raw.githubusercontent.com/google-gemini/gemini-cli/65067659da4db7a7f354379b7aa118b3cf2b749a/packages/core/src
for f in fileUtils constants ignorePatterns; do curl -fsSL "$base/utils/$f.ts" -o "reviewed-gemini/$f.ts"; done
curl -fsSL "$base/tools/tool-error.ts" -o reviewed-gemini/tool-error.ts
curl -fsSL "$base/tools/read-file.ts" -o reviewed-gemini/read-file.ts
npm --prefix reviewed-gemini install --ignore-scripts --no-audit --no-fund isbinaryfile@5.0.7 mime@4.0.7
python -S -B examples/gemini-line-range-replay.py reviewed-gemini
python -S -B -m unittest test_line_page_receipt -v
```

[Recorded native observations](gemini-line-range-observed.json) include
only fictional request coordinates, exactness decisions, and digests.

## Compose several pages: exact single-page reads can still lose lines

The two native reads over a 2,001-line fictional file returned exact
text for lines 1–2,000 and line 2,001. Taken together they cover every
line once, even though the final derived continuation suggests 2,002.
Content coverage and continuation acceptance are separate facts.

The optional sequence mode checks all selected pages against the same
independently pinned source. Give the actual requested ranges and
captured result for each request, in their observed order. Explicitly
declare whether the capture roster is complete (do not infer completeness
from the amount of text or a tool success flag). For example:

```json
{"capture_complete":true,"pages":[
 {"start_line":1,"end_line":2,"page_limit":2000,
  "observation":{"content":"one\ntwo","originalLineCount":3,
  "linesShown":[1,2],"isTruncated":true,"suggested_next":3}},
 {"start_line":3,"end_line":null,"page_limit":2000,
  "observation":{"content":"three","originalLineCount":3,
  "linesShown":[3,3],"isTruncated":true,"suggested_next":null}}
]}
```

```sh
python -S -B line_page_receipt.py approved.txt capture-roster.json --require-source-sha256 SOURCE_HEX --sequence
```

The sequence shares the decoded source and character-length index;
only exact pages contribute to verified logical-line coverage. A
bounded interval sweep reports exact counts of missing and duplicate
lines, the first 16 contiguous spans of each kind, nonexact page count,
and continuation mismatches, without emitting file text. It separately
reports whether observed order was contiguous from line 1. It accepts
at most 256 observed pages within the existing 4 MiB capture budget.
The caller's explicit capture-complete declaration is trusted as a
coverage assertion, not independent proof no other requests occurred.

Exit 0 requires declared complete capture, exact-once source coverage
with no nonexact page, and each expected continuation matching.
Out-of-order exact-once coverage is allowed (the separate contiguous
order flag remains false); reconstruct order separately if required.
Exit 1 is discrepancy or incomplete capture, 2 unavailable. Missing
and duplicate spans are diagnostic, not authorizations to reread.

[Six composition observations](gemini-line-sequence-observed.json)
use the actual two native read results and explicitly labeled local
counterfactuals:

| Case | Verified logical lines | Repeated lines | Overall |
| --- | ---: | ---: | --- |
| Actual two native pages | 2,001 | 0 | Different (final continuation) |
| Correct only the final hint | 2,001 | 0 | Match |
| Repeat first page, omit last | 2,000 | 2,000 | Different |
| Last page alone | 1 | 0 | Different |
| Reorder two exact pages, corrected hint | 2,001 | 0 | Match, order not contiguous |
| Exact pages, capture not complete | 2,001 | 0 | Different |

The counterfactual cases are not additional upstream executions. This
demonstration makes it possible to distinguish already delivered content
from a potentially unsafe continuation instead of redoing all work.

Reproduce alongside the single-page native test:

```sh
python -S -B examples/gemini-line-range-replay.py reviewed-gemini --sequence
```
