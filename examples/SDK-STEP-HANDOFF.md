# SDK step handoff: five histories, one saved status

[OpenAI Python issue #4542](https://github.com/openai/openai-python/issues/4542)
reports stale legacy Assistants step snapshots. This independent offline
example uses the actual SDK's SSE parser, not a mock implementation of the
handler. It illustrates a narrow context-retention contract, not modern
Responses API behavior or a production reliability measurement.

With Node 20+ and a Python environment containing
`openai==3.76.1` and `httpx2==2.18.2`:

```sh
python examples/sdk-step-handoff.py > step-cases.json
node cli.mjs audit step-cases.json
node cli.mjs audit step-cases.json terminal_event
node cli.mjs compile step-cases.json > step-plan.json
python verify.py step-cases.json step-plan.json
```

| Evidence supplied to classifier | Groups | Best correct out of 5 |
| --- | ---: | ---: |
| Only final step status | 1 | 1 |
| Final step status + observed step terminal event | 5 | 5 |

Every fixture has an identical synthetic message-creation step ID.
Four streams end after a distinct step-terminal event (completed,
failed, expired, cancelled); the fifth ends without a terminal step
event. All five final step snapshots say `in_progress` in the pinned
SDK. The callback records which terminal event actually arrived.
The exact solver finds a conflict and chooses one field; its lower
bound is independently verified by Python. The fifth label
`unsettled` means no terminal step event was observed, not proof that
work is running or that an external effect did not occur.

Source identity: installed `_assistants.py` Git blob
`79b07fbba5ce8c5aa8d2c98ecac90bc38d8dc6b0` matched upstream main on
2026-12-25. The first audit exits 1, the second exits 0 and the
independent verification succeeds. No API calls or external effects;
the fixture uses only MockTransport and a non-secret placeholder.
If a future SDK fixes the snapshot behavior, this ambiguity may no
longer exist. If a reader also sees raw events or final run status,
its information set differs. These five cases do not establish a
general minimum context schema, actual agent accuracy, or retry policy.
