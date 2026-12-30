# Responses event parsing: compare the installed versions before optimizing

[OpenAI Python issue #4445](https://github.com/openai/openai-python/issues/4445)
reported the cost of validating a large event union. The installed 3.72.0
implementation tried the union validation first. The installed 3.76.1
implementation already contains cached tagged variant/adapter dispatch.
This is an independent evaluation of the released versions, not an
upstream patch or a claim that our project implemented the optimization.

## Offline native comparison

Python 3.12.16, Linux x86-64, Pydantic 2.14.4, httpx2 2.18.2. Two fresh
processes per SDK (alternating current, old, current, old); five timing
trials per process, 2,000 preconstructed events per trial. We used a mixed
synthetic roster of text delta, tool-argument delta, reasoning-summary
text delta and response completion, repeated uniformly. This is a
controlled parsing workload, not an estimate of event frequencies in an
actual provider response. Mock sync and async transports used the same
SSE bytes; no request went to the model service, no tool was executed.
Times are process CPU microseconds per event, including full local
request/stream and projection overhead for the sync/async modes.

| Path | 3.72.0 medians (two processes) | 3.76.1 medians (two processes) |
| --- | ---: | ---: |
| Parser only | 89.363 / 109.002 µs | 10.615 / 16.760 µs |
| Mock sync stream | 177.592 / 133.684 µs | 47.872 / 47.073 µs |
| Mock async stream | 158.243 / 165.342 µs | 45.323 / 47.777 µs |

Both versions produced the identical class-and-value projection for all
2,000 events in both stream modes, with the same SHA-256 on each run.
Four strictly valid events and four additional incomplete/unrecognized
synthetic events also yielded the same loose construction and stream
projections. An unknown event still produced a typed object in the
recorded examples; matching that behavior is backward-compatibility
observation only, not validation of success or evidence of provider
behavior. Maintain a separate application-level acceptance gate.

The observed per-process medians varied. We make no claim of a universal
speedup, production CPU percentage, throughput, billing reduction, or
network latency; the values here are not CI thresholds. [Raw timing
trials and shared semantic projection](observed.json) retain the results.

## Reproduce

Use separate clean virtual environments for each SDK version and the
same machine and dependencies. In each environment, run from the repo
root:

```sh
python -m pip install openai==3.72.0 pydantic==2.14.4 httpx2==2.18.2
python -B examples/responses-event-cpu/replay.py > older.json
```

Repeat in a separate environment with `openai==3.76.1` and save the output
to `current.json`. Repeat in alternating order for a useful CPU comparison.
The script uses a synthetic key, a local mock URL and explicit transport;
network connect and address resolution are forbidden during observation.

For a fast, no-timing qualification, use `--semantic-only`. The CI matrix
runs both pinned SDKs and compares their actual result classes, values,
2,000-event count and digest with the stored common projection. It does
not gate on timing. This experiment covers Pydantic 2.14.4 only; Pydantic
1, other event types, mixed production streams and other SDK versions
remain outside the measured scope.
