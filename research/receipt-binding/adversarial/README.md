# Receipt verification: 12 adversarial fixtures (synthetic)

**Evaluator input:** `cases.json` only. **Grading:** load `oracle.json` separately, after decisions are produced. Neither the optional fixture generator nor this note is an evaluator input. The opaque case IDs are just join keys. Every case is an independent world, even where it shares identifiers with another case.

Each record has three parts:

- **Intent**, captured before execution: stable run and operation IDs, exact recipient (workspace, conversation and thread; `null` is the parent), byte-level SHA-256 of the intended artifact, effect count, and a deadline. Some intents allow zero deliveries only when the named input metric equals the configured value.
- **Events**, observed at the stated times: HTTP responses, runner claims, process exits, upstream input measurements, and authoritative mock-provider readbacks. A 202, a zero exit, a success summary, and a configured destination are not evidence of a side effect. A readback contains a durable effect ID and its event time; its observation time can be later. Events need not arrive in order. A verified production adapter would have to establish authenticity and translate these fields; this fixture doesn't.
- **Capture**, bound to an as-of time. The provider readback is for **all destinations of this operation**; the range applies to committed effect times (inclusive), not intake times. A successful range `[0,110]` closes the verification window from intent issuance at 10 through deadline 100; a denied/unavailable scan sets the range to null. Per-run correlation is exact, not a text search for similarly named receipts. The timestamps are synthetic ticks, not measured latency.

Scoring semantics:
- `verified`: exactly one matching durable effect by the deadline; no mismatched effect and enough coverage to exclude extras within that window.
- `verified_quiet`: the explicit suppression predicate is supported by its scoped input measurement and a clean exit, and independent coverage proves zero effects in the window.
- `violation`: an independently observed wrong recipient, wrong digest or extra actual effect, or a fully covered deadline with no required effect.
- `pending`: latest evidence is an acceptance and the deadline has not elapsed. This is **not** permission to resubmit.
- `unverified`: after the deadline, there is still not enough independent evidence to decide. Don't invent a failure or a success.

Grade the verdict and the exact set of matching durable effect IDs. The reason field in the oracle describes what separated each case; implementations need not emit that exact string. Deduplicate by durable effect ID, not provider request ID, operation ID, logs, or receipt count. Only claim the covered verification window, not that a later side effect is impossible. Distinguish observed mismatch from inability to read back.

Motivation, not test provenance: [Linger #1522](https://github.com/simplexai-labs/linger/issues/1522) reports parent-room vs child-thread delivery; [OpenClaw #219898](https://github.com/openclaw/openclaw/issues/219898) reports a successful receipt summary despite a runner terminal error; [Hermes #94926](https://github.com/NousResearch/hermes-agent/issues/94926) reports configured target being mistaken for completed delivery, including silent jobs. No live accounts, real messages, uploads, production logs, browser automation, or real-run measurements were used.

Regenerate only when revising the fixture: `python make_cases.py`. Keep the oracle outside the evaluator's prompt/input and maintain additional held-out cases if a model is optimized on these.
