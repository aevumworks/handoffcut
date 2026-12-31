# A readable JSON handoff that does not flatten heterogeneous keys

The [native Markdown key-set study](MARKDOWN-KEYSET-RECEIPT.md)
demonstrates that a readable table can silently omit values. When
an exact JSON delivery is required, this optional stdlib-only tool
retains the approved UTF-8 bytes inside a single fenced code block.
The envelope includes byte length and SHA-256, and the receiver
requires the independently approved digest. It does not parse generic
Markdown or execute any embedded instructions or code.

```sh
python -S -B markdown_json_envelope.py source.json --require-source-sha256 APPROVED_SHA256 > delivery.md
python -S -B markdown_json_envelope.py delivery.md --decode --require-source-sha256 APPROVED_SHA256 > received.json
```

Exact original whitespace, key spelling, large integer and decimal
lexemes survive without conversion. Duplicate JSON keys, nonfinite
numbers, invalid UTF-8, CR line endings, unsupported oversized input,
incorrect digests and extra envelope content are refused. The command
writes only stdout; choose new output paths. This is not encryption,
source authentication, an arbitrary Markdown extractor or a substitute
for selecting an approved source.

With actual markdown-it-py 4.0.0 (CommonMark mode), all 64 prior authored
key-set fixtures plus five controls (Unicode, literal backticks, large
integer, formatting, escaped text) yield one fenced token whose literal
content equals the original source plus delimiter newline. Exact
receiver byte recovery succeeds in all 69 cases. Other renderers or
copy/paste paths are not certified.

```sh
python -S -B -m unittest test_markdown_json_envelope
# Optional actual parser replay after installing markdown-it-py==4.0.0:
python -B markdown_json_envelope_replay.py
```

## End-to-end handoff example

`python -S -B examples/try-readable-query-handoff.py` runs both standalone CLIs in fresh subprocesses using invented filter plans. It checks exact source recovery, the literal query artifact, independent approved digest, and receiver rejection of altered query values. An ambiguous comma-array is deliberately refused. Temporary files are removed at the end; no URL or HTTP request is produced. See the [recorded results](examples/try-readable-query-handoff-observed.json).
