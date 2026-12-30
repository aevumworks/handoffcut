# Embedding batch source and row ownership before request dispatch

[Gemini Python SDK issue #3610](https://github.com/googleapis/python-genai/issues/3610)
describes the unsupported bare file-string example in the experimental
`batches.create_embeddings` docstring. Native SDK 3.12.0 also exposes a
distinct request-source boundary: validating the typed source does not
independently validate the final HTTP inputConfig against the intended
file or ordered inline-row roster.

```sh
python -m pip install google-genai==3.12.0 httpx2==2.18.2 google-auth==2.63.7 pydantic==2.14.4
python -B examples/genai-embedding-batch-source-replay.py
```

Fourteen fictional layouts, each using the real synchronous and
asynchronous SDK through MockTransport, produce 28 controlled calls.
The fake receiver returns a successful job name whenever it receives
a request; it does not validate or execute a real job.

| Layout | Wire result |
| --- | --- |
| Typed/dict approved file | exact file |
| Bare documented file string | locally rejected |
| Empty/blank file | sent empty/blank selector |
| Flat two-text inline batch with dimensionality | exact two rows |
| Nested two texts | one row with two parts |
| Empty or missing inline contents | sent empty/missing request roster |
| Missing intended dimensionality | two rows, omitted setting |
| Both typed source branches | locally rejected |
| HTTP extra_body retargets file | different file on wire |
| HTTP extra_body adds second branch | two source keys on wire |

Six control calls exactly match their separately declared inputConfig;
four are refused locally; eighteen return the fake success with a
different inputConfig. This is **not evidence that the real API accepts
those requests** or a new upstream SDK defect: grouping and extra_body
are explicit caller choices. The boundary matters when a batch runner
must enforce an independent approved file or input row contract before
using a transport or before interpreting resulting job identity.

[Recorded native results](genai-embedding-batch-source-observed.json)
contain counts, source-key sets and selected canonical JSON digests
rather than text or credentials. Every request goes only to the
fictional MockTransport hostname, no live API, paid inference, uploaded
file or remote batch. The check concerns selected inputConfig only,
not the full HTTP request, model suitability, actual receiver admission,
or authorization to submit.

## Independent wire-source receipt

```sh
python -S -B embedding_batch_source_receipt.py examples/embedding-source-approved.json examples/embedding-source-conflict.json --require-approved-sha256 ede7375bf608bb64381f5a933789c6350fe7ae23a79f6dccbad63597d8e2580e
python -S -B -m unittest test_embedding_batch_source_receipt -v
```

The sample rejects a request with an approved inline roster plus an
unapproved file branch (exit 1). An approved contract binds the exact
POST model route and selected inputConfig bytes via an independent
SHA-256. Capture the final request as method, path and parsed body
before the transport submits it. The verifier qualifies a narrowly
supported ordinary file resource name or nonempty ordered inline
text request roster, including per-row role, parts and explicitly
supplied dimensionality/task/title. It preserves duplicates, row
ordering and JSON numeric types, and rejects altered selectors,
cardinality, settings or route. Malformed or unapproved input is
unavailable (exit 2); exact match returns 0. Duplicate JSON keys are
refused.

The raw 28-case SDK replay now independently uses this receipt on
all 24 actual captured mock requests and checks verdict agreement.
Five dependency-free tests cover order, duplicates, collapsed rows,
file and route identity, malformed evidence and digest pins. Output
contains only counts, equality flags and canonical selected-value
digests. It does not execute a dispatch or authorize a retry, attest
to server/model suitability, parse arbitrary multimodal requests,
check headers, host, file contents, quotas, or the complete request.

### Run the actual SDK through an independent local admission boundary

```sh
python -B examples/genai-embedding-batch-admission-replay.py
```

This second experiment connects the selected-source receipt to two
actual SDK transports (sync and async). Both independently known
contracts are created from fictional approved inputs before creating
the SDK client. The MockTransport handler inspects the final wire
method/path/body, then calls a separate **fictional receiver** only
if the selected source and route match. A declined request returns
a local synthetic 400, not a provider response.

Eight scenarios across both modes give 16 actual SDK calls. Four
approved file/inline cases reach the fictional receiver. Ten
different file, reordered/collapsed rows, dual-source and wrong-route
cases reach the local mock transport, but are refused **before**
the fictional admission side effect. Two bare-string cases are
refused by the SDK itself before even reaching the mock transport.
[Recorded native results](genai-embedding-batch-admission-observed.json).

This demonstrates that a local consumer can review a post-transformation
request with independent intent evidence, rather than treating successful
SDK call construction as sufficient. A real application still needs
its own complete transport authorization, destination and account
controls, provider safety policies, and response settlement. No network,
actual provider admission, real dispatch, remote batch or retry occurs
here, and this does not authorize any such activity.

### Bounded canonical input comparison

The selected source digest uses the same compact sorted-key UTF-8 JSON
bytes. Inline request lists are serialized in batches of 32 rows;
other source structures use the canonical streaming encoder. Equal
chunk sequences establish exact byte equality. Different hashes prove
difference; equal hashes with different chunk boundaries trigger an
exact complete-byte comparison. Digest equality alone is not acceptance,
and all fragments are consumed even after a mismatch.

Compared with `4e8d3d4`, two local synthetic input rosters, each with
a last-row text change, produce identical complete reports. With inputs
already allocated, Python 3.12 traced extra peak drops from 4,285,001 to
538,237 bytes for 256 long requests (each contains "甲🦤a" repeated
500 times) and from 3,338,669 to 27,385 bytes for 4,096 short requests
(each contains "甲🦤a"). Seven-run medians were 14.50→11.77 ms and
31.70→60.87 ms respectively. This trades a small amount of short-roster
latency for much lower extra memory; it does not measure model calls
or include parsing the input JSON. The same exact hashes and verdicts
are independently verified, including differing chunk boundaries,
late invalid values, and ordered repeated rows.
