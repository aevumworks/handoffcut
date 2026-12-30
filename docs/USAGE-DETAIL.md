# Response text success is not a usage-detail receipt

A service response can contain text without providing the selected
accounting evidence. Applications that need cached prompt and
reasoning-token breakdowns should distinguish a reported zero from
missing/null, verify response identity and arithmetic, and preserve
the actual captured values. The [Chat Completions usage object](https://platform.openai.com/docs/api-reference/chat/object)
defines the prompt, completion, total, and optional detail counters.

## Actual SDK experiment

OpenAI Python SDK 3.76.1 and httpx2 2.18.4, local in-memory
MockTransport only. Fifteen fictional response variants are sent
through sync and async actual SDK response parsing: 30 mock requests.
Every response returns the fictional text. Four (valid, explicit
zero, in both modes) qualify for the selected detail receipt.
The other 26 return text but fail the separate evidence check:

- 12 cases lack usage or a required detail (absent or null).
- 14 contain a known discrepancy: incorrect selected response ID,
  arithmetic mismatch, detail above the parent count, or invalid
  numerical type/value in the selected counter.

The independent receipt reads the actual raw JSON response body.
It checks nonnegative exact integer counts, total = prompt +
completion, cached <= prompt, reasoning <= completion. It does
**not** presume all optional detail categories sum to their parent
or substitute missing counts with zero. An application that does not
need these two details may have a valid result even if this
particular receipt reports unavailable. The experiment is not a
claim of an SDK bug or actual provider billing.

```sh
python -m pip install openai==3.76.1 httpx2==2.18.4
python -B examples/openai-usage-detail-replay.py
python -S -B -m unittest test_usage_detail_receipt
```

Use a separately retained response identity association (for the
selected completion) with a JSON plan containing `id` and `model`.
Review the captured raw body, not a reconstructed SDK display.

```sh
python -S -B usage_detail_receipt.py approved.json observed.json --require-plan-sha256 APPROVED_SHA256
```

Exit 0 qualifies the requested counts, 1 known discrepancy, 2
unavailable evidence. Report exposes only selected numeric counts
and hashes, not completion text. It neither verifies a response was
billed nor calculates spend or subscription quota. No model call, API
key, network request, account data, or automatic action is involved
in the replay. For streamed completion use the separate terminal
wire receipt; this is a selected nonstreaming usage check.

[Native recorded result](../examples/openai-usage-detail-observed.json).
