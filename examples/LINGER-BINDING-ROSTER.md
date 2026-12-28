# A malformed binding response is not an authoritative empty roster

[Linger #1802](https://github.com/simplexai-labs/linger/issues/1802)
reports a fail-open binding-list response as one of several control-plane
issues. The pinned current source
[HttpChannelsTeamHubClient](https://github.com/simplexai-labs/linger/blob/e92271cf705a6ddd71437a052c9c9be1aaae30f4/apps/node-services/src/channels/teamhub-client.ts)
still converts a missing or wrong-type bindings field to an empty array.
The [supervisor](https://github.com/simplexai-labs/linger/blob/e92271cf705a6ddd71437a052c9c9be1aaae30f4/apps/node-services/src/channels/supervisor.ts)
treats unavailable (undefined) results as no reconciliation and an
observed empty array as no wanted bindings.

This offline replay executes the full pinned native client using a
fictional injected fetch and exact pinned channel bridge module. The
only baseline change is a test-local import path. Candidate replaces
the list method's return expression with a minimal envelope admission
helper. Fourteen cases × raw/candidate = 28 actual mock client calls.

Seven invalid 200 responses cause the original client to imply one or
both active binding IDs are absent under an independent projection of
the supervisor's wanted-map rule. A null array entry instead makes that
projection fail. The candidate returns unavailable in all malformed
cases; explicit empty, valid enabled and explicitly disabled cases
remain distinct and unchanged. Network error and HTTP 500 remain
unavailable. This tests the client and a fictional projection, not
actual supervisor runner termination, credentials, rooms or a real
TeamHub session.

The advisory `classifyBindingRoster` requires a bounded array, unique
nonempty trimmed IDs and literal Boolean enabled flags. An explicit
empty valid array is distinct from missing/padded/duplicate entries.
The receipt never authorizes removal, stopping, restart or external
actions. It validates only minimal envelope shape, not full wire schema,
authentication, authoritative completeness, stale-response generation
or service health. No upstream modification, duplicate issue or PR.

```sh
node --experimental-strip-types examples/linger-binding-roster-replay.mjs /path/to/pinned/teamhub-client.ts /path/to/pinned/channel-bridge.ts
node --test test/binding-roster-receipt.test.mjs
```

[Actual recorded client/fixture projection](linger-binding-roster-observed.json).
