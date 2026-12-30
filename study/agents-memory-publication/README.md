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
