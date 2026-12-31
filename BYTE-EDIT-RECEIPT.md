# Verify literal byte edits before accepting a handoff

An agent can return the right visible text while inadvertently rewriting
line endings or another byte range. UTF-8 text, CRLF, CR and LF cannot
be treated as interchangeable when exact artifact identity matters.

This receipt never edits a file or executes a patch. It compares the
delivered bytes against an independently approved byte-splice plan. All
offsets are zero-based positions in the original source; all literals
are canonical lower-case hex. The source and plan must have independent
SHA-256 pins. Each distinct ascending edit must match the old bytes,
and the complete expected result must equal the delivered file. The
report contains hashes and counts rather than source contents.

```json
{
  "source_sha256": "<SHA-256 of the original source>",
  "edits": [{"offset": 5, "old_hex": "6f6c640d", "new_hex": "4e4557"}]
}
```

For the source bytes `old\r\nold\r\r\n`, this fictional plan
replaces only the second literal `old\r` with `NEW`. Supply the
reviewed plan digest rather than deriving approval from an untrusted
delivery.

```sh
python -S -B byte_edit_receipt.py source.txt approved.json delivered.txt --require-plan-sha256 APPROVED_SHA256
```

Exit 0 proves equality to the declared splice plan, 1 indicates an
old-byte or delivered-result mismatch, 2 means unavailable/ambiguous
evidence. The profile permits insertions or deletions but rejects
overlapping and same-offset edits, no-op edits, mismatched pins and
inputs over 1 MiB. It makes no semantic-code equivalence or historical
execution claim. The earlier exact line-span receipt remains available
for its original narrower newline profile.

## Native offline evidence

```sh
python -S -B byte_edit_native_trial.py
python -S -B -m unittest test_byte_edit_receipt
```

The trial performs 64 actual local file edit/read/write combinations
using four Unicode prefix choices, four separator patterns and four
terminal endings. Binary I/O controls match 64/64 independent expected
byte strings. Python universal-newline reading followed by LF writing
matches only 8/64, although all 64 results have identical visible
`splitlines()` sequences to their corresponding expected delivery.
No private files or SDK calls are involved. This is an ordinary I/O
behavior under deliberately varied source separators, not a claim that
Python text I/O is defective.

[Recorded outcomes](byte-edit-native-observed.json).
