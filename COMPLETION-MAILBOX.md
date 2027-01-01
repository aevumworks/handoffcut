# Observe completion without consuming result events

A bounded queue has a receiver. Passive completion observers should not
take its data or terminal event, and canceling one observer must not
cancel the other observers' shared completion state.

`completion_mailbox.CompletionMailbox(capacity)` is an asyncio utility
for one event loop, one receiver and serialized producer operations.
It accepts immutable text chunks and one explicit terminal outcome
(`done`, `failed`, `cancelled`). Concurrent producer operations, a
second receiver and publications after completion are rejected. Each
observer waits on its own event waiter. A completion observation means
the producer's terminal was admitted to the queue, **not** that the
receiver delivered the result. A receiver explicitly closing early
wakes a blocked producer and unfinished observers with
`ReceiverAbandoned`. If a blocked finish is canceled before admission,
no terminal success is recorded. The caller can decide what to do next;
there is no automatic retry.

Cooperative use only: explicitly close an abandoned async generator
(`contextlib.aclosing` is convenient) and arrange cancellation for an
inactive producer. This is a bounded event-count queue, not a byte cap,
a persistent broker, an acknowledgment protocol, or a guarantee against
process death or arbitrary repeated cancellation. No network or agent
execution is performed.

```sh
python -S -B -m unittest test_completion_mailbox -v
python -S -B completion_mailbox_replay.py
```

48 actual asyncio cases: 2 queue capacities, 3 data counts, 2 terminal
outcomes, 4 observer cancellation phases. 224 data/terminal events
preserved, 24 premature observer cancellations leave another observer
and all receiver events intact. The replay matches
[recorded evidence](completion-mailbox-observed.json).
Eight additional unit tests cover terminal admission, rejected concurrent
producer operations, late writes, explicit receiver abandonment, blocked
terminal cancellation and one receiver. This own-library recipe is not
a patch or a claim of reproducing any particular external SDK.
