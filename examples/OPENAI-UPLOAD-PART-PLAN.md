# A completed upload request need not contain the approved parts

The caller independently approves the byte length and ordered hashes
of the chunks, not merely the count of returned part IDs. In the
[existing OpenAI Python issue #4580](https://github.com/openai/openai-python/issues/4580),
a zero chunk size sends create followed directly by complete with no
parts. The local replay extends this observation to explicit length,
chunk segmentation and the file's source identity between create and
first read. It does not file a duplicate issue.

Actual OpenAI Python 3.76.1 and HTTPX2 2.18.2 are run with a deliberately
permissive fictional HTTP transport. A six-byte local fixture is
independently approved as three two-byte parts. The transport parses
the actual multipart bodies, returns fictional IDs and records the
complete request's ordered part IDs. Three cases replace the local
fixture in the mock create handler, after the caller has approved it.

| Native helper input | Bytes per part | Transport-plan receipt |
| --- | --- | --- |
| Exact original | 2, 2, 2 | match |
| Zero part size | none | different |
| Negative part size | 6 | different |
| Wrong explicit total | 2, 2, 2 | different |
| Same-size replacement | 2, 2, 2 | different |
| Shorter file after create | 2, 2 | different |
| Longer file after create | 2, 2, 2, 2 | different |

Both sync and async helpers return a completed response in this
fictional transport. This does **not** establish what a real provider
would accept, nor any specific provider-side failure. A bounded caller
adapter independently checks a small snapshot against the approved
plan before invoking the SDK with immutable bytes. It stops the three
invalid-size cases without sending a request and preserves the exact
part plan in the four admitted cases per mode. No automatic retries,
cancellation or real network calls are involved.

## Verify a captured ordered request plan

Use an independently retained contract hash. The contract contains
`source_size`, `part_size` and `parts` (ordered records with `bytes` and
`sha256`). The admitted observation contains `trace_complete`,
`upload_id`, `create_bytes`, `parts` (records with `id`, `upload_id`,
`bytes` and `sha256`), and `complete` (`upload_id`, ordered `part_ids`).
The receipt binds the identity, checks the approved exact part
contents in completion order, rejects duplicate/missing/extra IDs,
and distinguishes changed declared size. Unavailable or malformed
input exits 2, mismatch exits 1, exact observed plan exits 0. Neither
capture authenticity nor remote storage is established. Use the
separate [completion/readback receipt](OPENAI-UPLOAD-COMPLETION.md)
when actual receiver evidence is available.

```sh
python -S -B upload_part_plan_receipt.py approved.json captured.json --require-contract-sha256 APPROVED_SHA256
python -S -B -m unittest test_upload_part_plan_receipt -v
python -m pip install openai==3.76.1 httpx2==2.18.2
python -B examples/openai-upload-part-plan-replay.py
```

[Recorded 28 native mock scenarios](openai-upload-part-plan-observed.json).
The snapshot adapter is limited to 1 MiB for this demonstration and
does not promise support for multi-gigabyte uploads, source locking,
network durability, or automatic dispatch authorization.

For the separate single-request multipart byte-scope boundary, see
[explicit source range approval and the native seekability replay](OPENAI-MULTIPART-FILE-RANGE.md).
