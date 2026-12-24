# Observing readiness is not receiving a required event

Inspired by the existing [Antigravity SDK issue #320](https://github.com/google-antigravity/antigravity-sdk-python/issues/320),
this independent example separates the readiness observer's role
from the event consumer's role. The fixture uses a local asyncio
queue containing two fictional required events: a terminal error and
an end-of-turn marker. No SDK, remote agent, API or user data is used.

```sh
python examples/queue-observation.py
```

| Operation order | Observer removes events | Observer only observes |
| --- | --- | --- |
| Observer then consumer | 0/2 delivered, 2 discards, fail | 2/2 delivered, pass |
| Consumer then observer | 2/2 delivered, pass | 2/2 delivered, pass |

Both observers can report readiness, yet arrival at the intended
consumer differs. The controlled replay records event identity and
actor, instead of treating an empty queue or a readiness flag as
evidence of delivery.

## Audit an instrumented local trace

```json
{
  "required": ["terminal-error", "end-of-turn"],
  "complete": true,
  "events": [
    {"id":"terminal-error","op":"observe","actor":"observer"},
    {"id":"terminal-error","op":"deliver","actor":"consumer"},
    {"id":"end-of-turn","op":"deliver","actor":"consumer"}
  ]
}
```

```sh
python examples/queue-observation.py --trace trace.json
```

Under this deliberately strict must-deliver contract, every required
ID must have one consumer delivery and cannot be discarded or settled
by an observer. Duplicate deliveries, unexpected IDs and observed
discards fail even on an incomplete trace. A missing delivery fails
only when the caller independently declares trace coverage complete.
Otherwise the receipt is unknown, including when all expected IDs
are observed once. Exit 0 is pass, 1 fail, 2 unknown or invalid input.

This is a read-only trace contract, not a generalized queue protocol,
a production exactly-once guarantee, or a patch for the upstream issue.
Trace coverage and required IDs must come from independent instrumentation;
the checker cannot prove that the log itself is complete. The replay
deliberately uses sequential operation orders, not a frequency estimate
of asynchronous race outcomes.
