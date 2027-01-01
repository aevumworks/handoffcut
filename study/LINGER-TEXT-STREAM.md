# Native Linger streaming text clause calibration

A read-only research control on the actual incremental TTS chunker at
[Linger commit 15c0f6c](https://github.com/simplexai-labs/linger/tree/15c0f6c078246d839bd737df97bf9660f7b52630/apps/voice-runtime/src).
This is not a patch, and it does not benchmark a provider, player,
microphone, multi-agent conversation or real speech latency.

In local Node 24.24, 721 partitions of eight fictional Chinese/English
prose samples preserved the ordered letters/numbers/marks, digit groups
and selected ASCII word tokens. A second 2,592-run grid using ordinary
number groups, varying prefix lengths, three option profiles and
single-chunk/one-code-point deltas also had zero changed digit groups.
These are narrowly defined negative controls, not proof for all text.
Punctuation and whitespace changes are not generally scored as errors.
The option variants are test profiles, not advertised production modes.

Twenty additional cases record first clause emission vs amount of
provider text received. With one-code-point deltas, the English,
Chinese, mixed and longer unpunctuated samples first emitted after
24/126, 9/42, 9/99 and 42/157 characters respectively; with a single
batch they could not emit before the entire text arrived. This directly
distinguishes incremental segmentation from delivery batching, but
does not measure time to first audible speech. No API, model, audio
or network is used by the probe.

From a trusted local checkout of that exact revision, with Node 24:

```sh
node study/linger-text-stream-probe.mjs /path/to/linger/apps/voice-runtime/src
```

The script verifies the two exact upstream Git blob digests before
importing isolated copies. The only adapter change is a local TypeScript
import extension so Node runs the pinned source directly. It creates
and cleans its own temporary directory; the input checkout is unchanged.
No third-party source is distributed here. See
[complete observed results](linger-text-stream-observed.json).

A useful next step is to measure actual provider delta arrivals,
first synthesis and first playback separately using authorized local
telemetry; these tests do not justify changing the current chunker.
