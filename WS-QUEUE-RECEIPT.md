# A successful WebSocket queue admission is not a receiver acknowledgment

[OpenAI Python #4589](https://github.com/openai/openai-python/issues/4589)
reports lost messages after an interrupted reconnect flush. Our isolated
experiment uses the actual SDK 3.76.1 `AsyncResponsesConnection.send`
and reconnect/queue implementation with deterministic in-memory fake
WebSocket transports. No real connection, credentials, live model or API
are involved. The first replacement handshake is held by a barrier,
three distinct synthetic messages are admitted, and all return before
any write. The first replacement can fail before or after recording an
invented peer receipt; the next replacement and a later message succeed.

Three repeats at each of three queue positions and both failure boundaries,
plus three no-failure controls = 21 trials, 84 successful `send()` returns.
In nine before-peer cases one message per trial is unobserved by the peer:
27 of 36 admissions have peer receipts. In nine after-peer cases all 36
have receipts, despite nine locally uncertain writes. Later messages
work in both modes. This is a deterministic transport/queue-boundary
experiment, not a claim about actual network delivery or an upstream fix.

`websocket_send_receipt.review(approved, admitted, attempts, received)`
separately checks an approved unique operation roster, local admission,
write attempt generation/result, and independently captured peer IDs.
It distinguishes queued but not attempted, uncertain write, local return
without receipt, receiver observed and duplicate attempt/receipt. A peer
receipt without a corresponding attempt is not accepted. The receiver
record is trusted supplied evidence, not an authenticated server ACK.
Neither a reconnect nor an absent receipt proves a remote operation did
not occur, so the tool never authorizes retry or automatic re-send.

```sh
python -S -B -m unittest test_websocket_send_receipt
python -m pip install openai==3.76.1 websockets==16.0
python -B examples/openai-ws-queue-replay.py
```

The synthetic captured report is `examples/openai-ws-queue-observed.json`.

## No-install receiver CLI

Retain the approved JSON `{"approved":["q1","q2",...]}` and its independent
SHA-256 before submitting operations. IDs must uniquely identify logical
operations for the whole declared roster, not just a reconnect generation.
The evidence object contains `plan_sha256`, `admitted` (IDs returned by
send), `attempts` (objects with `id`, `generation`, `state` = `returned` or
`uncertain`) and `received` (independently recorded peer IDs). It is not
necessary to expose payloads or exception messages. Then run:

```sh
python -S -B websocket_send_receipt.py approved.json observed.json --require-plan-sha256 APPROVED_SHA256
```

Exit 0 means exact receiver evidence for each unique admitted/attempted
operation; it does **not** mean every local write returned successfully.
The report separately retains the number of uncertain writes. Exit 1
means incomplete or duplicate evidence, 2 invalid/unavailable. No file is
modified, and neither result authorizes automatic retransmission.

```sh
python -S -B try_ws_queue_receipt.py
```

This no-install trial binds the captured native 3.76.1 report by its
original byte digest and checks nine actual subprocess decisions: control,
before-peer drop, after-peer uncertainty, duplicate local attempt, duplicate
peer receipt, peer without attempt, no peer evidence, and two stale pins.
The after-peer case passes the receiver comparison while explicitly
recording an uncertain write. The trial does not run a fresh SDK or connect
to any network.
