# Verify the next model-visible history after a failed turn

[Linger #2133](https://github.com/simplexai-labs/linger/issues/2133)
reports an image turn retained in a session whose configured
model cannot accept images, so subsequent plain-text requests
fail again. This is a reason to distinguish failed-attempt audit
history from the separately approved model-visible history.

We constructed a small real SQLite-file experiment with a
**simulated, declared text-only capability predicate**, not
a Linger/Pi instance, model provider or API request. For each
of two publication policies, initial image/text/audio kind,
and one or three initial attempts, the database is closed
and reopened for every request. Failed-attempt diagnostics
remain in a separate table under both policies.
Four cases that append unsupported image/audio attempts to
model-visible history fail the final plain-text request.
All six cases that publish only simulated settled attempts
accept the final text request, and their independently reviewed
history matches. The append-before-result text controls pass.
In total this is 12 cases and 36 simulated requests backed by
actual local SQLite writes and reads after reopening.
The study does not establish Linger's internal persistence or
correctness, and does not prescribe automatic removal of user text,
retrying model calls, modifying session databases or ignoring a
provider error.

[Actual local observations](failed-turn-observed.json).

## Read-only acceptance of your own admitted evidence

The approved JSON plan must independently specify the prior
model-visible messages, settled appended messages, and failed
message IDs. Example:

```json
{"before":[{"id":"0","role":"user","kind":"text","text":"initial"}],"settled":[{"id":"2","role":"user","kind":"text","text":"continued"}],"failed_ids":["1"]}
```

Compare the delivered model-visible message roster (a JSON array
of the same row shape), using the approved plan SHA-256 retained
before the delivery:

```sh
python -S -B failed_turn_receipt.py approved.json observed.json --require-approved-sha256 APPROVED_SHA256
```

The receipt verifies exact prior and settled entries and order,
identifies missing/extra/changed message IDs and separately flags
failed IDs that entered the delivered roster. It reports IDs,
not message content. It does not infer which turns ought to be
settled, recover missing messages, execute a request or modify
the source. A failed ID overlapping approved history is invalid
evidence. It returns 0 for exact match, 1 for mismatch and 2 for
unavailable/invalid data. Each input is bounded to 4 MiB,
10,000 entries, explicit unique string keys and row IDs.

```sh
python -S -B failed_turn_native.py
python -S -B -m unittest test_failed_turn_receipt
```
