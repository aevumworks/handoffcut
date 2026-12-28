# OpenAI Go #1427: preserve caller-owned file IDs in unused capacity

[Original issue #1427](https://github.com/openai/openai-go/issues/1427)
identified a slice append that overwrites IDs reserved for a later batch.
Two public replies independently suggested checking the error paths and
clipping the slice capacity. This follow-up uses the **actual official
SDK**, including its existing concurrent upload test and mocked HTTP
transport, at [36dd0099](https://github.com/openai/openai-go/tree/36dd009932145c08117fae82661ae777d6e5bd9f).

Go 1.26.0 actual regression results:

| Native SDK path | Unmodified helper | Capacity-clipped candidate |
|---|---|---|
| Concurrent uploads, caller reserves two further IDs | fails | passes |
| Upload failure | passes | passes |
| Batch create failure | fails | passes |
| Batch poll failure | fails | passes |

The tests also preserve the expected outgoing batch IDs, request order
and original failure identity. All 36 named parent/subtest pass
entries in the complete `TestVectorStoreFileBatchHelper` suite passed
with the candidate. No full SDK suite, race-detector run or live API
was performed in this follow-up. The single capacity clip is exactly
the change discussed in the issue; this is an independently verified
upstream-ready regression and candidate, **not** a submitted or merged PR.

To reproduce with Go 1.26.0 and Python, use a new independent checkout:

```sh
git clone https://github.com/openai/openai-go.git upstream-go
git -C upstream-go checkout 36dd009932145c08117fae82661ae777d6e5bd9f
python -B examples/openai-go-vector-reserved/replay.py upstream-go
```

The replay checks the pinned clean checkout, applies the regression alone,
verifies three failures/one success, applies the candidate and verifies
the complete helper suite, then reverses only the two supplied patches.
It refuses a modified checkout rather than touching other work.
The SDK requests use fictional credentials and its existing stub transport;
Go dependencies may be downloaded but no provider requests are sent.
[Observed actual outcomes](observed.json) · [native CI](../../.github/workflows/openai-go-reserved-slice-native.yml).

The patch contextual lines originate in OpenAI Go, distributed under
the [Apache-2.0 license](UPSTREAM-LICENSE.txt) from the pinned upstream checkout.
