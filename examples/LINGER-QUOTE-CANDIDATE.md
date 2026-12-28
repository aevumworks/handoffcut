# Text-only quote matching is not message identity

The earlier Linger [quote cache issue #1563](https://github.com/simplexai-labs/linger/issues/1563)
has a durable-id mapping contribution (#1765). This independent experiment
is about the fallback that remains when no authoritative mapping is
available, not about enlarging the cache or storing users' message text.

At pinned main
[e92271cf](https://github.com/simplexai-labs/linger/blob/e92271cf705a6ddd71437a052c9c9be1aaae30f4/packages/service-kit/src/channel-bridge.ts),
the native function normalizes Markdown and attachment names, prefers
the newest exact match, then falls back to newest substring matches.
That is useful for recovering a possible candidate, but distinct Room
messages can have indistinguishable text. The original pinned full
module is executed locally with synthetic data only and is not copied
into this repository.

Twelve deliberately constructed fixtures:

* Six wrong selections among seven ambiguous visible windows (including
  duplicate body, normalized Markdown, same link label with different
  URL, attachment/body collision, repeated substring and exact/partial
  conflict); one reverse-containment control selects the intended ID.
* Two known unique visible controls match; two empty/missing controls
  select nothing.
* One deliberately absent intended older message yields a wrong
  selection even though the observed window contains only one visible
  candidate.

The advisory receipt preserves every plausible candidate instead of
treating the newest text match as authoritative. It identifies seven
ambiguous windows; it explicitly **does not authorize attaching a
context message** even when there is a unique visible candidate.
A genuine external-reference-to-Room-ID binding or user clarification
is still required for exact identity. A text-only guess cannot recover
a missing older message. The observed error count 7/12 is from selected
adversarial fictional controls, not an estimate of production frequency.

```sh
node --experimental-strip-types examples/linger-quote-candidate-replay.mjs /path/to/pinned/channel-bridge.ts
node --test test/quote-candidate-receipt.test.mjs
```

The source checksum is pinned in the replay. The small standalone
`quoteCandidates` function takes already normalized text and a bounded
observed window; it does not read messages, reproduce the platform's
full resolver, issue network requests, persist snippets, or change
Linger behavior. [Recorded actual helper output](linger-quote-candidate-observed.json).
