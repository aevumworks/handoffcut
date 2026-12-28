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
