# A committed memory store is not a restored memory prompt

[OpenAI Agents JS #3231](https://github.com/openai/openai-agents-js/issues/3231)
reports that consolidated memory left in the workspace does not reach the
side store. The report already provides a reproduction, so this study
adds a **two-boundary acceptance demonstration**, not a duplicate issue
or upstream PR.

The actual public Agents SDK 0.25.0 uses `Runner`, `SandboxAgent`,
`UnixLocalSandboxClient`, `InMemoryMemoryStore` and three
`ScriptedModel` roles. Every file and marker is fictional and created in
a disposable local sandbox; no provider API, real model, user memory,
credentials or external write is used. Tracing is disabled.

Before either session, independently define the three consolidated
artifact identities and expected SHA-256: two final memory documents
and one skill. Observe the first sandbox, its store after settlement,
then the second sandbox and store **during the public chat model's
request callback**, before the second consolidation changes any files.
Run HandoffCut's existing `context_roster_receipt.py` separately over
each stage, using the fixed approved roster.

| Scenario | Source | Store | Receiver | Current marker in prompt |
|---|---|---|---|---|
| Native default | match | differs | differs | no |
| Explicit copy, empty workspace | match | match | match | yes |
| Explicit copy, existing empty summary | match | match | differs | no |
| Explicit copy, existing older summary | match | match | differs | no; older marker appears |

The source and destination URI/session provenance must be established
by the calling application. The verifier compares supplied document
identities and exact hashes; it cannot certify that an untrusted
capture is accurate, that a store is transactional, or that a prompt
was interpreted correctly. The SDK intentionally favors an already
present workspace file during hydration, so the last two cases are
an observable precedence boundary, not a request to overwrite local
files. The explicit copy only concerns the approved synthetic files.
It is not a production synchronization or deletion protocol.

## Reproduce from a clean checkout (Linux)

```sh
npm ci --ignore-scripts --prefix study/agents-memory-publication
node study/agents-memory-publication/replay.mjs > /tmp/memory-publication.json
python -S -B study/agents-memory-publication/review.py /tmp/memory-publication.json
```

Node 24.24.0, Python standard library. The normalized
[checked-in report](observed.json) contains only synthetic roster
counts, hashes and prompt-marker booleans. Do not treat a matched
store alone as consent to modify an existing workspace.

## Overlapping turns and server-side compaction

[Agents JS #3221](https://github.com/openai/openai-agents-js/issues/3221)
reports a lost turn when overlapping runs share a session and a
later completion replaces its history using a compaction item.
The reporter already has a candidate fix; this is an independent
offline validation, not an upstream PR.

With actual SDK 0.25.0, Node 24.24.0 and the pinned dependencies,
two deterministic fixtures use local `MemorySession`,
`ScriptedModel` and explicit promise barriers rather than wall-clock
sleeps. They enumerate all compaction choices and completion orders
for two runs (16 cases) and three runs (96 cases), with a sequential
control for each order. Every answer completed successfully.

| Fixture | Overlapping retained all turns | Sequential retained all turns |
|---|---:|---:|
| Two runs | 4/8 | 8/8 |
| Three runs | 12/48 | 48/48 |

For both fixtures, the persisted history and the following model
request show identical pass/fail outcomes. The existing
`context_roster_receipt.py` checks the independent ordered fixture
markers and content hashes at each boundary: 224 comparisons,
80 mismatches and 144 matches. Cases where a later overlapping
completion carries compaction lose earlier markers; sequential
controls retain them. This demonstrates the value of coordinating
runs that share a session, not an SDK patch or guarantee for
arbitrary distributed persistence.

The fixture uses fictional messages and deliberately encodes the
synthetic model's known input list into its compaction item. It
does **not** decrypt or interpret genuine opaque provider compaction
items. The receipt is evidence for these scripted markers only,
not a general proof of semantic memory retention.

```sh
npm ci --ignore-scripts --prefix study/agents-memory-publication
node study/agents-memory-publication/overlap-two.mjs > two.json
node study/agents-memory-publication/overlap-three.mjs > three.json
python -S -B study/agents-memory-publication/overlap-review.py two.json three.json
```

[Recorded summary](overlap-observed.json). No live AI API, account,
private session or network request to a model is used.
