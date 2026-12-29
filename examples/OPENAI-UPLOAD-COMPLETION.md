# Upload completion: unknown is not zero or missing

[OpenAI Python #4575](https://github.com/openai/openai-python/issues/4575)
reports that strict response validation rejects a completed upload with
a null nested file size. This is independent receiver-side research,
not another SDK issue or a proposed edit to its generated classes.

The native offline replay uses OpenAI 3.76.1, HTTPX2 2.18.2 and Pydantic
2.14.4. Eight controlled upload completion/readback pairs each run with
strict response validation disabled and enabled. The same synthetic
12-byte approved file is read back through the pinned file ID, never a
different ID returned by the completion response.

* 4 of 16 observations satisfy the raw completion identity, declaration
  and exact readback receipt: a known size or explicit null with exact bytes.
* 10 SDK calls return normally but fail the receipt (wrong identity, missing
  size, coerced string, incorrect zero or changed same-length receiver bytes).
* One strict validation error nevertheless has independently verified exact
  readback and a linked, explicitly null size declaration.
* One strict null error has changed receiver content; it is not accepted.
  The error alone does not establish either remote outcome.

Run the offline receipt tests and pinned native replay:
```sh
python -S -B -m unittest test_upload_completion_receipt -v
python -m pip install openai==3.76.1 httpx2==2.18.2 pydantic==2.14.4
python -B examples/openai-upload-completion-replay.py
```

See [recorded observations](openai-upload-completion-observed.json).
For a caller who independently knows the approved upload and file IDs,
the CLI verifies a pinned JSON contract (`upload_id`, `file_id`,
`bytes`, `sha256`), an admitted capture of the raw completion and exact
receiver request, and optional independently downloaded receiver bytes:
```sh
python upload_completion_receipt.py contract.json capture.json \
  --receiver downloaded.bin --require-contract-sha256 APPROVED_SHA256
```
Use the raw JSON before the SDK converts field types. The receipt explicitly
distinguishes null, missing, integer zero, string, and mismatching declarations.
An explicit null is accepted only with correct linkage and exact independently
supplied receiver bytes. A caller who cannot establish the approved file ID
or supply those bytes has insufficient evidence for acceptance.
The receipt does not prove capture authenticity, execute requests, authorize
retries or describe real provider behavior. All HTTP in the replay is mocked.
