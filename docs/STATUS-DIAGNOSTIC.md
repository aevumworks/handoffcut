# Error diagnostic availability is not body identity

[OpenAI Python issue #4594](https://github.com/openai/openai-python/issues/4594)
asks to display a designated message when a compatible endpoint wraps one
error object in a JSON list. The existing discussion already includes a
candidate that preserves the list body. This is an independent application
acceptance control, not an upstream patch or a live service test.

The read-only helper `status_diagnostic_receipt.py` distinguishes four
observations: HTTP status, the SDK's documented-by-source body projection,
availability of a single designated message, and whether the exception's
display includes that message. A direct object or a list containing exactly
one explicitly wrapped error can be inspected. Multiple list entries,
bare list objects and non-string/empty messages remain unavailable. Do not
choose one arbitrarily. It neither decides whether to retry nor logs raw
provider text; its receipt contains only status/shape flags.

The pinned 3.76.1 SDK and httpx2 MockTransport return invented bodies
through the real sync and async `models.list()` error path, not via any
network endpoint. Ten JSON shapes × three statuses × two client modes =
60 mock requests. All preserve the expected SDK-specific body projection
and HTTP status. Six single-wrapped-error cases have an available message
in the retained body but status-only exception text; the other 54 match
the declared display policy. Changing a list to a mapping would fail
body-profile comparison even if the display improved. This is not a
claim that all compatible providers use the same error schema.

Reproduce with the standard library and optional pinned SDK:

```sh
python -S -B -m unittest test_status_diagnostic_receipt -v
python -m pip install openai==3.76.1 httpx2==2.18.4
python -B test_status_diagnostic_receipt.py
```

See [captured synthetic receipts](../examples/status-diagnostic-observed.json).
