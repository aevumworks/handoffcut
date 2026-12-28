# Verify a fact's source occurrence separately from its speaker and time

[Linger issue #1828](https://github.com/simplexai-labs/linger/issues/1828)
describes attribution to the first message in a multi-message chunk.
The reporter is working on the upstream issue; this is a separate
read-only receipt experiment, not a Linger patch or an additional report.

The native replay downloads two exact public files at
[d4a41984](https://github.com/simplexai-labs/linger/tree/d4a41984ce984932e767746e417cb43b219ecc14).
It extracts the actual factChunk, messageAt, roomSectionAt and contentStart
helpers and executes the original tokenizer from bm25.ts under Node 24.24.
Eight invented chunk fixtures have independently known source spans.
No PostgreSQL, live extraction model, user messages, or full application
integration was used.

* Four of eight speaker/time projections matched. The remaining four
  attribute a later source to the first heading of the selected whole chunk.
* A repeated statement with the same speaker/time passes the coarse
  projection, but cannot prove which occurrence supplied the fact.
* All eight exact independently supplied anchor controls pass; all
  eight observations from the helper lack an exact span and thus fail
  the stronger occurrence receipt.

```javascript
import { reviewFactSpan, sha256Text } from './fact-span-receipt.mjs';
// approval supplied independently of the candidate, using exact UTF-16 offsets
const result = reviewFactSpan(sourceText, approvedAnchor, observedAttribution);
```

The approved anchor contains sourceSha256, start, end (exclusive UTF-16
offsets), spanSha256, speaker and mentionedAt. The observation contains
speaker and mentionedAt, plus sourceSha256/start/end if an exact source
anchor is actually available. Same-source identical text at a different
offset is not the selected occurrence. The helper refuses mismatched
approved digests and broken surrogate boundaries. Projection equality
is not occurrence equality, and neither proves truth or resolves
ambiguous semantic extraction. See [normalized native observations](linger-fact-span-observed.json).
