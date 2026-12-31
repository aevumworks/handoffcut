# Selected search witness visible in a preview

Successful retrieval is not evidence that the returned preview still
contains the approved match. This read-only receipt checks a unique exact
literal witness in a hash-pinned, explicitly selected source against its
received preview. It also reports the declared UTF-16 code-unit budget and
whether the preview has well-formed UTF-16. Source or witness ambiguity is
reported as unavailable. It does not search external memory, infer rankings,
generate snippets, or guarantee semantic relevance.

[Linger issue #2168](https://github.com/simplexai-labs/linger/issues/2168)
reports a CRLF preview concern and the reporter plans the upstream fix.
An independent offline test executes the actual pinned Linger
`contentWindow` and tokenizer source modules at commit
`04b08a01da0ca2b2b519cdc07c99a90f95be0c0b`. The two exact Git blobs are
checked before local Node 24 type stripping. No full Linger runtime,
database, network service, or private memories are used.

In 27 invented long-document cases (LF/CRLF/mixed × three unique Latin,
Han and accented witnesses × 200/1200/1500 code units), all nine LF
previews retained the witness; all 18 CRLF/mixed previews omitted it.
The short-document control retained the witness. The receipt flags this
precise match-visibility contract, not all search behavior.

```sh
node linger-preview-native.mjs /path/to/verified/linger/source
node --test preview_witness_receipt.test.mjs
```
