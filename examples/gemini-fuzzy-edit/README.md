# Fuzzy edit matches do not establish the approved old text

[Gemini CLI #31149](https://github.com/google-gemini/gemini-cli/issues/31149)
reports a comparison operator changed by fuzzy matching. We use entirely
fictional shipment/temperature/arithmetic snippets instead of editing
any real file. The replay extracts the actual pinned pure
`calculateFuzzyReplacement` function, its indentation and newline
helpers and constants from
[edit.ts](https://github.com/google-gemini/gemini-cli/blob/65067659da4db7a7f354379b7aa118b3cf2b749a/packages/core/src/tools/edit.ts)
and the actual lockfile-pinned fast-levenshtein 2.0.6 implementation.
Only telemetry is stubbed; no full CLI, LLM, tool execution or file edit
is simulated or claimed.

Eight actual function calls: six mismatched old texts (comparison,
numeric literal, identifier, arithmetic operator, whitespace inside a
string, and indentation) still yield candidate replacements; exact old
text is accepted and unrelated text is not selected. In particular,
whitespace can be meaningful, so ignoring whitespace indiscriminately
is not an appropriate correctness test.

The independent precondition receipt requires a separately approved
source digest, ordered explicit inclusive one-based line ranges,
literal old-line content, and an exact proposed match-range roster.
It accepts only the exact control. It does not execute the edit, infer
semantic equivalence, or claim the proposed new text is correct.
CRLF is recognized as a line delimiter but the independently pinned
source digest covers the exact original bytes. An application must bind
the receipt to the same settled source immediately before applying its
own authorized edit.

```sh
curl -fsSL https://raw.githubusercontent.com/google-gemini/gemini-cli/65067659da4db7a7f354379b7aa118b3cf2b749a/packages/core/src/tools/edit.ts -o edit.ts
curl -fsSL https://registry.npmjs.org/fast-levenshtein/-/fast-levenshtein-2.0.6.tgz -o fast-levenshtein.tgz
# Verify package SHA-256 bb4b50306b8b0f048475efddae11810e245937dca8ae85498ab4a171697bbf3c before extracting.
tar -xzf fast-levenshtein.tgz package/levenshtein.js
node examples/gemini-fuzzy-edit/replay.mjs edit.ts package/levenshtein.js > native.json
python -S -B examples/gemini-fuzzy-edit/check_native.py native.json
python -S -B -m unittest test_exact_edit_span_receipt
```

The replay independently verifies the exact upstream source and dependency
file digests before importing the isolated function. No duplicate issue
or upstream PR; this is a reusable receiver-side proposal check.

## Verify the delivered bytes, too

A correct range receipt still cannot establish whether the actual output was
written correctly. In the same native replay, five of the six stale old-text
cases even produce exactly the same final text as the exact control.
Comparing output alone therefore also loses the approved-source precondition.

`review_delivery(source_bytes, plan, candidate_bytes)` requires both the
approved source SHA-256 and explicit old/new literal lines in ordered
one-based inclusive spans. It independently derives the complete expected
output; wrong literal replacements, unchanged output, extra lines and
unapproved surrounding changes are rejected even with a correct old-range
receipt. It also refuses stale old text that happens to produce the same
bytes. It supports uniform LF or CRLF UTF-8, retains the source terminal
newline convention for nonempty results, and permits deletion with an empty
replacement list. Mixed endings and invalid ranges are rejected. This
is a read-only byte contract, not evidence of edit history or semantics.

```python
import hashlib
from exact_edit_span_receipt import review_delivery
source = b"header\nx = 1\nfooter\n"
plan = {"source_sha256": hashlib.sha256(source).hexdigest(),
        "spans": [{"start": 2, "end": 2,
                   "old_lines": ["x = 1"], "new_lines": ["x = 2"]}]}
assert review_delivery(source, plan, b"header\nx = 2\nfooter\n")["matched"]
assert not review_delivery(source, plan, b"header\nx = 2\nother\n")["matched"]
```

The native replay checks eight candidate byte sequences and four negative
delivery controls. No source files are changed by the checker.

## From caseless search to exact approved delivery

A caseless candidate is not an approved edit. [ByteBoundary's exact
casefold locator](https://github.com/aevumworks/byteboundary/blob/93166b3c8cdc08cd0f595215631143a02ccb94c1/casefold_span_receipt.py)
returns two valid original byte ranges for a fictional CRLF document
containing `Straße report=old` and `STRASSE report=old`. Only the
second line is independently approved. The existing two receipts
remain distinct:

- `candidate_line_receipt.bind` verifies the selected original byte
  span, the source/query digests, Unicode version and the approved
  literal line/range. It does not infer edit authority from search
  results or certify that the search roster is exhaustive.
- `review_delivery` compares the full proposed output against the
  separately approved old/new lines.

Real CPython replay: five cases (exact approved update, other match,
right range/wrong delivery, extra surrounding change, unchanged).
Only the first passes both gates. The original temporary source stays
unchanged. This is a bounded read-only preview for a single line,
not an editing command or a semantic code proof.

```sh
mkdir -p byteboundary-source
curl -fsSL https://raw.githubusercontent.com/aevumworks/byteboundary/93166b3c8cdc08cd0f595215631143a02ccb94c1/casefold_span_receipt.py -o byteboundary-source/casefold_span_receipt.py
python -S -B examples/gemini-fuzzy-edit/casefold_handoff_replay.py byteboundary-source
python -S -B -m unittest test_candidate_line_receipt
```

The replay verifies the locator's independent SHA256
`7bc2b249c3a4ffdf2934231a8c78acb69acd05e6726e98d98d2ada55e9ac2af6`
before executing it against original fictional files.

## From whole-text normalization to independent line approval

[ByteBoundary's pinned normalization-span locator](https://github.com/aevumworks/byteboundary/blob/f38f149872a9c1303b70e572eca8e4b6e842ed69/normalization_span_receipt.py) distinguishes a normalized hit from one separable original UTF-8 span. The actual local replay uses a fictional CRLF file containing a compatibility ligature `ﬃ`, `fi`, and fullwidth `ｆｉ`. Three NFKC search hits for `fi` include one partial ligature that has no complete original span. The two remaining candidates are valid normalized matches, but only the second physical line is approved.

`bind_normalized` checks the raw source/query digests, explicit normalization form, runtime Unicode version, chosen original byte range, and that independently normalizing its prefix, span, and suffix gives exactly the whole normalized document. It then checks the separate literal approved line. A control supplies a seemingly valid raw `e` in `e` plus combining acute, with matching hashes and even an approved line; the isolated character would normalize to `e`, but the complete text NFC composes it to `é`. The selected range is refused independently of the search reporter's claims. Exact delivered bytes are then compared against the separate old/new line plan; only one of five constructed delivery cases matches both gates.

```sh
mkdir -p byteboundary-source
curl -fsSL https://raw.githubusercontent.com/aevumworks/byteboundary/f38f149872a9c1303b70e572eca8e4b6e842ed69/normalization_span_receipt.py -o byteboundary-source/normalization_span_receipt.py
python -S -B examples/gemini-fuzzy-edit/normalization_handoff_replay.py byteboundary-source
python -S -B -m unittest test_normalized_candidate_line
```

[Recorded verdicts](normalization-handoff-observed.json). The actual locator file hash is pinned independently, and source bytes remain unchanged. This is a bounded local **read-only** check for a selected span and approved single-line delivery; it does not prove roster completeness, semantic code equivalence, user intent or permission to edit. No real project or external system is modified.
