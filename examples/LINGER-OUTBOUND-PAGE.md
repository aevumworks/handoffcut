# A parsed outbound page is not a validated routing receipt

[Linger #1802](https://github.com/simplexai-labs/linger/issues/1802) already reports malformed outbound envelopes. This separate offline replay runs the pinned full native HttpChannelsTeamHubClient with a fabricated fetch. Source, bridge and test inputs are pinned; no production service or upstream code changes.

The [wire declaration](https://github.com/simplexai-labs/linger/blob/e92271cf705a6ddd71437a052c9c9be1aaae30f4/contracts/openapi/components/im-channels.yaml#L457-L483) requires three routing strings, an integer watermark, Boolean has_more and events. Its SHA-256 is 8b0667e9e446877a12e26d3c40dec9c88f029f758b7db214a94600e461536fdc. The [server projection](https://github.com/simplexai-labs/linger/blob/e92271cf705a6ddd71437a052c9c9be1aaae30f4/apps/teamhub/internal/imchannel/outbound.go) can legitimately return empty projected items with a progressing watermark. It is therefore not a rejected shape.

Twenty inputs × two native client variants = 40 actual mock calls. Fourteen malformed truthy 200 bodies pass the original JSON parser despite missing/wrong routing, watermark or event fields. Candidate rejects them as unavailable and preserves all three controls including empty projected pages. The original also returns null for a null body; transport/500 are unavailable. The candidate is a minimal shape preflight including trimmed nonempty routing IDs and JS safe integer boundaries, not full schema validation. It establishes neither chronology nor completeness, actor identity, room-generation authority or authorization for status advancement. No actual supervisor delivery, cursor commits or network effects were executed. The user should not treat this experiment as a fix deployed to Linger.

```sh
node --experimental-strip-types examples/linger-outbound-page-replay.mjs /path/to/pinned/teamhub-client.ts /path/to/pinned/channel-bridge.ts
node --test test/outbound-page-receipt.test.mjs
```

[Observed native client results](linger-outbound-page-observed.json).
