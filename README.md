# HandoffCut

[Configuration interpolation offsets](INTERPOLATION-OFFSETS.md): preserve exact source positions and valid marker-containing references during assignment.

[Portable artifact guard](PORTABLE-ARTIFACT-GUARD.md): verify real in-memory and on-disk delivery, including successful empty-byte saves with missing readback.

[Batch-stable context window](BATCH-CONTEXT-WINDOW.md): explicit invocation groups, fewer context-start changes and the measured retention tradeoff.

[Warning scope setup recovery](WARNING-SCOPE.md): preserve the outer warning receiver when staged local filter configuration raises.

[File-read trace receipt](FILE-READ-TRACE-RECEIPT.md): independently compare read sizes and exact returned boundaries instead of trusting a mock.

[Python source structure receipt](AST-SOURCE-RECEIPT.md): detect parse-tree drift after code handoff without executing either file.

[Search scope receipt](SEARCH-SCOPE-RECEIPT.md): actual local search frontends disagree on a fixed include-glob roster; compare explicit approved matching paths without crawling files or invoking models.
[Local stdout stage receipt](STDOUT-STAGE-RECEIPT.md): distinguish observed raw bytes, complete lines, stderr progress and final delivery at an explicit checkpoint.

[Local CPU budget evidence](LOCAL-CPU-BUDGET.md): distinguish reported host CPUs from calling-thread affinity and supplied quota limits before choosing a local worker pool.

[Passive completion mailbox](COMPLETION-MAILBOX.md): observer cancellation is separate from queued result delivery.

[Shared in-flight work](SHARED-INFLIGHT.md): independent waiter timeouts, cooperative last-waiter cancellation, and generation isolation for local initialization.

[![Offline handoff receipts](https://github.com/aevumworks/handoffcut/actions/workflows/offline.yml/badge.svg)](https://github.com/aevumworks/handoffcut/actions/workflows/offline.yml)

**What must survive an agent's context reset?** Two tasks both say “Resume”. One is paused; the other should continue. HandoffCut finds conflicting histories, computes the cheapest fields to retain, and builds a question tree for recovering missing facts. Its independent receipts also check what actually arrived at a handoff boundary.

[Open the interactive lab](https://aevumworks.github.io/handoffcut/) · [中文](README.zh-CN.md) · [Research and reproducibility](study/README.md) · [Full technical reference](REFERENCE.md)

[Build and consume a lightweight local npm package](NPM-LOCAL-PACKAGE.md): offline installation, all CLI commands and public imports tested, including JSON node/byte budget preflight. No npm registry publication.

## Try the context solver in 30 seconds

From the source checkout with Node.js 20+ (no dependencies, model access or API account):

```sh
node cli.mjs ceiling examples/cross.json
node cli.mjs ceiling examples/cross.json paused
```

The first command finds an irresolvable cross-trial conflict and exits 1: both trials look identical at the critical decision. The second includes `paused`, making both solvable, and exits 0. Try compiling a plan and independently verifying it with Python 3.10+:

```sh
node cli.mjs compile examples/release.json > plan.json
node cli.mjs resume plan.json examples/seen.json
python verify.py examples/release.json plan.json
```

[Input format, exact solver bounds and integration example](REFERENCE.md#from-a-regression-to-a-repair). The plans advise which facts to ask for or which labeled actions remain valid; they do not authorize or execute an action.

## Optional native SDK experiment

[Tool default-factory receipt](docs/DEFAULT-FACTORY-RECEIPT.md): a correct required-field schema still produced 3 silently wrong defaults and 9 factory errors on each of two actual SDK versions. Reproduce with local text callbacks, no API key or service.

## Choose a handoff to verify

Run these complete synthetic trials from a clone or extracted source. Python 3.10+ recommended; use Node.js 20+ for the combined stream/receiver gate. No dependencies, network, account or API key are required.

| What can go wrong | Run | Explanation / recorded verdicts |
| --- | --- | --- |
| How many review tasks can one retained field resolve? | `node examples/try-joint-components.mjs` | [5 actual CLI verdicts](examples/try-joint-components-observed.json), up to 4,096 independent trials; connected bound stays enforced. |
| Valid SQLite file, missing committed turns | `python -S -B examples/try-sqlite-turn-snapshot.py` | [6 real CLI controls](examples/try-sqlite-turn-snapshot-observed.json) |
| Stream returned, but receiver did not settle | `python -S -B examples/try-stream-settlement.py` | [9 actual SQLite controls](examples/try-stream-settlement-observed.json) |
| Complete tool arguments, wrong selected owner | `python -S -B examples/try-tool-handoff.py` | [9 CLI controls](examples/try-tool-handoff-observed.json) |
| Final response complete, live fragments missing | `python -S -B examples/try-responses-handoff.py` | [19 CLI invocations](examples/try-responses-handoff-observed.json) |
| HTTP success or returned SDK object lacks usable text | `python -S -B -m unittest test_response_envelope_receipt` | [Response envelope receipt](RESPONSE-ENVELOPE-RECEIPT.md) |
| Readable JSON handoff, exact query values | `python -S -B examples/try-readable-query-handoff.py` | [5 actual CLI chains](examples/try-readable-query-handoff-observed.json), including an intentionally refused ambiguous array. |
| Context evidence changed during a handoff | `python -S -B examples/try-context-bundle.py` | [Known source bundle controls](examples/context-bundle-observed.json) |
| Context proposal should be checked before acceptance | `python -S -B examples/try-context-proposal.py` | [Proposal controls](examples/context-proposal-observed.json) |
| Cancelled work must stop, sibling must continue | `python -S -B examples/try-cancel-quiescence.py` | [Captured native task traces](examples/GEMINI-CANCEL-QUIESCENCE.md) |

## Research beyond the synthetic solver

- [DC-Bench reproducibility](study/README.md): on the fixed published 800-pair input set at the 2k history view, the exact task-level ceiling for a deterministic lookup is 372/800. This is a bound for those inputs, not LLM accuracy.
- [Did it send twice, or just look twice?](https://aevumworks.github.io/handoffcut/#receipts) An independent receiver effect identity distinguishes a duplicate observation from a duplicate effect. [Assumptions and exact small-case study](study/receipt-summary/README.md).
- [Pinned Gemini tracker replay](examples/gemini-tracker/README.md): compare actual concurrent graph mutations against independent expected state; successful calls alone do not establish matching state. [Local SQLite transaction prototype](examples/gemini-tracker/SQLITE-TRANSACTION.md) and [sealed delivery prototype](examples/gemini-tracker/SEALED-DELIVERY.md).
- [Public Gemini request boundary](GEMINI-CONTENT-WIRE.md): 64 actual offline mock HTTP request bodies contrast direct SDK input with private preprocessing.
- [Full technical reference](REFERENCE.md): all prior native SDK experiments, capture formats, quantitative results, and individual actual-receiver receipts. The document preserves the preceding complete landing page rather than replacing any evidence.

## Use the checks with your own evidence

Start with the original approved contract, capture the actual observed handoff, and independently verify its boundaries. Relevant guides:

- [Combined stream and settlement gate](REFERENCE.md#use-the-combined-stream-settlement-gate-on-your-own-admitted-evidence)
- [Standalone SQLite turn snapshot receipt](examples/SQLITE-TURN-SNAPSHOT-RECEIPT.md): distinguish a valid but stale WAL main-file copy from the complete independently approved turn roster.
- [Local receiver export](REFERENCE.md#check-a-local-receiver-export)
- [Tool argument done events](REFERENCE.md#a-returned-stream-may-have-emitted-incomplete-tool-argument-done-events)
- [Public tool parameter binding receipt](TOOL-PARAMETER-RECEIPT.md): compare advertised names with actual local callback results.
- [Delivery export without dispatch](REFERENCE.md#verify-your-own-admitted-delivery-export-without-dispatching-anything)
- [Independent polling deadline](REFERENCE.md#independently-review-a-captured-polling-deadline)
- [Bind a tested Git tree to a reviewed patch](REFERENCE.md#bind-a-reviewed-git-patch-to-the-test-reports-exact-tree)
- [Verify exact byte editing delivery](BYTE-EDIT-RECEIPT.md): visible line equality does not prove unchanged source bytes.

The receipts do not dispatch tools, authorize retries, infer missing evidence, or guarantee real-world delivery. Use only independently approved evidence and retain private traces locally. Read each command's scope and exit codes.

## Verify locally

```sh
npm test
npm run test:queue
```

Node.js 24 and Python 3.12 recommended. These checks run without model calls. The full suite includes optional native SDK integration fixtures; don't mistake a skipped fixture for proof. [Offline workflow](.github/workflows/offline.yml). The generated [single-file lab](docs/index.html) opens directly from disk; the [v0.1.0 released HTML](https://github.com/aevumworks/handoffcut/releases/download/v0.1.0/handoffcut.html) is a historical release, not the current source checkout.

[MIT License](LICENSE) · [Data attribution](NOTICE.md) · [Full reference and scope](REFERENCE.md#what-is-guaranteed)

- [Async SDK lazy-import receipt](GEMINI-LAZY-IMPORT.md): independently distinguish warm success from first error-path imports.
- [Explicit xarray backend selection](XARRAY-BACKEND-SELECTION.md): compare actual dataset reads by engine name versus a known class; inventory entry-point metadata without loading plugins.

- [Serialized stream parser receipt](SERIALIZED-STREAM-RECEIPT.md): verify parser mode against the actual JSON body.

- [Parquet test lifecycle receipt](PARQUET-TEST-LIFECYCLE.md): check test-case outcomes with native registry state across fixture lifecycles.

[Shared-reference value tree receipt](JSON-REFERENCE-TREE-RECEIPT.md):
a reused object is not necessarily circular. Pin actual serializer source,
compare complete independent value trees, and distinguish false marker
substitutions from literal markers and genuine ancestor backedges.

[Live transcription versus structured events](LIVE-TEXT-MARKER-RECEIPT.md): offline diagnostic of possible tool-like text without a same-name event; nothing is executed.

[Output-budget termination](BUDGET-TERMINATION-RECEIPT.md): distinguish explicitly observed length exhaustion from other terminal states, without retrying.

- [Test lifecycle step receipt](LIFECYCLE-STEP-RECEIPT.md): independently reconcile explicit hook, fixture, body and nested step evidence in a Playwright run.

- [Nullable tool-row identity](NULLABLE-TOOL-ROWS.md): validate ordered IDs and null/empty/Unicode values in both structured and model-facing text projections.

- [Incremental TypeScript emit parity](TS-EMIT-PARITY.md): check deterministic clean versus incremental JavaScript without executing delivered output.

- [Multipart filename identity](examples/OPENAI-MULTIPART-NAME-IDENTITY.md): explicit occurrence aliases and independent local receiver checks for JSONL names, digests and MIME types.

[Failed-turn history receipt](FAILED-TURN-RECEIPT.md): check admitted prior/settled history separately from failed attempt IDs; actual SQLite local model of publication policies, not a Linger runtime test.

[Pi modality receipt](PI-MODALITY-RECEIPT.md): compare independently approved input capability with generated Pi profiles; compiled pinned Linger methods and typed stand-ins, no server invocation.

[Portable Memory Evidence Gate](MEMORY-EVIDENCE-GATE.md): combine exact original preview spans with ranked navigation identity, in a standalone 14 KiB ZIP.

- [Direct text tool-part ownership](TOOL-PART-OWNER-RECEIPT.md): actual ADK artifact-loader replay and independent outbound group checks.

[Explicit ripgrep mode receipt](RG-MODE-RECEIPT.md): one mode selector, independently approved NUL path rosters, actual mixed-flag controls.

[A2A artifact-stream delivery receipt](A2A-ARTIFACT-STREAM-RECEIPT.md) checks exact text chunks and settlement flags even when final text matches.

[A2A staged text-artifact receiver](A2A-ARTIFACT-STAGE.md) allows grouping changes and withholds an accepted snapshot until EOF.

[Output model reuse receipt](OPENAI-OUTPUT-REUSE.md) distinguishes typed SDK output objects from generic serialized dictionaries.

[Guarded output model JSON projection](OPENAI-OUTPUT-PROJECTION.md) removes only known local fields and verifies original output identity.


[Small schedule receipt](SMALL-SCHEDULE-RECEIPT.md): exact bounded two-worker schedule trace review.
