# A stored correction is not evidence an earlier action used it

The [first-request steering study](AGENTS-FIRST-REQUEST-STEERING.md) compares correction timing. This follow-on uses actual `SQLiteSession`, reopens the stored database after each run, and checks both the ordinary and streamed runner. All scenarios are invented, and the ScriptedModel and toy local list tool do not call a provider or perform real effects.

With Agents SDK 0.30.0/OpenAI 3.76.1: two runner modes × four input scenarios × two local tool-effect policies × four repetitions = 64 native runs, 128 scripted model calls and 64 reopened sessions. Every run finishes "done", has no pending input, and stores both red and blue as user messages. Only the persisted chronological order separates prequeued correction from folded initial input. In prequeued cases the stored tool call comes before blue. The folded-wrong-argument control includes blue on the first model request but deliberately calls the toy tool with red.

The experimental local tool wrapper compares the independently expected first user-message roster and the independently expected literal argument blue. It still allows the SDK to enter the local tool wrapper; it withholds the toy list append on mismatch and returns a local withheld result. It does not prevent arbitrary SDK/provider dispatch, approve a new tool, or retry after a correction. In 32 baseline runs every tool appends. In 32 gated runs, 8 approved fictional matches append, 24 out-of-contract effects are withheld. The complete stored history and first request are both needed to understand why; a final filtered list of user messages cannot establish the first-call boundary. This is a narrow example of application-side enforcement, not a generalized authorization policy or a guarantee of real model or remote behavior.

```sh
python -B examples/agents-session-correction-cut-replay.py
```

[Observed native result](agents-session-correction-cut-observed.json). No upstream change, no duplicate [#7055](https://github.com/openai/openai-agents-python/issues/7055).

The current replay uses the reusable [first-action receipt](FIRST-ACTION-RECEIPT.md) for the guarded fixture. The same 64-run timeline and local-effect outcomes are preserved; the additional receipt independently verifies selected first-request messages, fixture operation/request labels, actual generated call ID/name and precise raw arguments. The wrapper still separately checks parsed color.
