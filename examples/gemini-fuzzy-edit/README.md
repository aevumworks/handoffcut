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
