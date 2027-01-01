# HandoffCut

[![Offline handoff receipts](https://github.com/aevumworks/handoffcut/actions/workflows/offline.yml/badge.svg)](https://github.com/aevumworks/handoffcut/actions/workflows/offline.yml)

**What must survive an agent's context reset?** Two tasks both say “Resume”. One user paused the work. The other wants it finished. A reader seeing only that one word must get something wrong.

[**Open the interactive lab**](https://aevumworks.github.io/handoffcut/) · [v0.1.0 archive HTML](https://github.com/aevumworks/handoffcut/releases/download/v0.1.0/handoffcut.html) · [中文说明](README.zh-CN.md) · [Study and reproducibility](study/README.md)

HandoffCut finds histories that look identical but require incompatible actions. It gives you the conflicting records, computes the cheapest fields to retain, and builds a question tree for when you can retrieve facts on demand. The browser lab and CLI share the same solver. No model, server or package installation is required.

## Try the stream + receiver gate in one command

Download or clone the current source, then run this from the project root
with Python 3.10+ (SQLite included) and Node.js 20+. No dependencies, account,
API key or network connection needed:

```sh
python -S -B examples/try-stream-settlement.py
```

The real CLI checks nine temporary SQLite receiver scenarios against independently
approved request and delivery bindings. A fresh database read after the writer
closes distinguishes one commit, duplicate logs, duplicate commits, rollback,
wrong target/payload and incomplete export. Synthetic archived stream events
also show why a settled result cannot establish successful stream iteration.
Two cases pass; seven are rejected. The temporary databases are removed.
Add `--json` for a machine-readable report.

[See the expected output](examples/try-stream-settlement-observed.json) ·
[Use the gate with your own admitted observations](#use-the-combined-stream-settlement-gate-on-your-own-admitted-evidence).
This is a closed local example, not a live SDK call or a retry mechanism.

## Verify parallel task-graph mutations at the receiver

[Try real captured concurrent cancellation traces](examples/GEMINI-CANCEL-QUIESCENCE.md) with Python only: verify that the cancelled task has stopped and its independent sibling continues. No SDK or model calls.

[Actual pinned Gemini tracker replay](examples/gemini-tracker/README.md): two separate tracker instances, 60 deterministic concurrent fixtures with 120 successful calls but zero correct settled graphs. A shared in-process serialized control detects/rejects conflicts and retains all 60 intended graphs. The reusable receipt independently compares status, dependency and cycle evidence; it does not authorize retries or promise distributed lock semantics. For a separate explicit local SQLite writer prototype, see [graph-wide compare-and-commit](examples/gemini-tracker/SQLITE-TRANSACTION.md): 24 real competing-process races reject every stale writer rather than overwriting an accepted graph. A separate [sealed artifact prototype](examples/gemini-tracker/SEALED-DELIVERY.md) atomically stores the independently approved bytes and closes the task, so a later path change cannot replace the accepted payload.

[Logical registry lifecycle receipt](examples/GEMINI-REGISTRY-LIFECYCLE.md): a successful tool refresh can still include retired task registrations; compare explicit lease identities and live memberships.

## Try tool-argument and selected-choice receipts without an SDK

```sh
python -S -B examples/try-tool-handoff.py
```

Python 3.10+ only; no package or account. The actual two receipt CLIs
process nine temporary fictional observations. Premature, repeated and
missing done events fail even with complete raw arguments. A preselected
choice can match while a sibling lacks a finish; a missing selected finish or
duplicated selected identity is rejected. No tool invocation is
authorized. [Expected output](examples/try-tool-handoff-observed.json) ·
[native SDK evidence and integration](#a-returned-stream-may-have-emitted-incomplete-tool-argument-done-events).

## Try the full Responses handoff audit without an SDK

From the source checkout, run:

```sh
python -S -B examples/try-responses-handoff.py
```

Python 3.10+ only, no dependency installation or network. The actual
three CLI gates accept or reject six fictional lifecycle, output
and fragment histories, showing exactly which boundary first fails.
A correct final response cannot repair a missing live fragment or an
incorrect tool owner. A wrong approval pin refuses evidence.
[Recorded 19 CLI invocations](examples/try-responses-handoff-observed.json)
· [Native SDK controls](#matching-final-snapshots-can-still-hide-missing-live-fragments).
No tool invocation or remote settlement is authorized or proven.

## Offline verification

With Node.js 24 and Python 3.12 (SQLite included), no package installation,
API key or model call is needed:

```sh
npm test
npm run test:queue
```

The second command requires five actual native queue, cancellation and
receiver observation tests with no skips. The full suite includes other optional
integration fixtures. The [offline workflow](.github/workflows/offline.yml)
runs both commands on Linux and Windows. The [verified hosted run](https://github.com/aevumworks/handoffcut/actions/runs/51995867604) executed 47/49 tests (two explicitly optional integrations skipped) and all four required native queue tests without skips on both operating systems. The original Windows run exposed a closed-socket reply error (10053), fixed without suppressing receiver failures. The bundled lab must match
its generated bytes, with LF line endings on every checkout.

## 30-second replay: did it send twice, or just look twice?

[**Run the receipt demo →**](https://aevumworks.github.io/handoffcut/#receipts)

A, B, and C show the same latest receipt. A has one delivery, B has one delivery logged twice, and C has two separate deliveries of the **same version**. D is a wrong-version control. With the latest record alone, the best deterministic answer on this fixture is **3/4**. Reveal the receiver history to separate A/B from C, or switch the contract to **at least one correct delivery**: the latest receipt is sufficient on these four cases only.

No model or account is needed. [Download the current standalone lab](https://raw.githubusercontent.com/aevumworks/handoffcut/main/docs/index.html) or run `node examples/receipt-replay.mjs`. These examples are not measured reliability, a production exactly-once guarantee, or a recommendation to retry. [Read the receipt study](https://github.com/aevumworks/handoffcut/tree/research/receipt-binding-v1/research/receipt-binding).

**Research note:** One trusted receiver effect ID can be enough for this exact-once decision without retaining the whole history. [See the assumptions and exhaustive development checks](study/receipt-summary/README.md).

### Check a local receiver export

From a checkout, with Node.js 20+ (no install or account):

```sh
node cli.mjs receipt-summary examples/receiver-export.json
```

The [sample export](examples/receiver-export.json) records the same matching delivery twice. The CLI returns `{"exactlyOnce":"unknown","atLeastOnce":"yes"}`: the repeated record is not a second delivery, but this export does not rule out missing effects. If you can independently attest that it covers every settled effect in scope, include `"complete": true` to get `yes / yes` on this sample.

For your own export, supply one object with an `effects` array of `{authority, effectId, matches}` records. Pre-bind it to **one** operation, destination, artifact version and cutoff. Include every already-admitted settled effect you know about, including mismatches, not just successes. `authority` and `effectId` are opaque non-blank strings; `matches` is a boolean. The optional boolean `complete` defaults to `false`. The tool checks shape and contradictory match claims, not provenance, settlement, the scope, or completeness. Equal IDs from different authorities are distinct.

`unknown` means you need more receiver evidence. `no` means the contract does not hold given that evidence and your coverage assertion. Neither is a retry recommendation; `yes` does not grant authorization. The output contains only verdicts. Exit `0` means a valid verdict (including `no` or `unknown`); exit `2` means bad input. Use `-` to read JSON from stdin. The command accepts up to 1,500,000 UTF-8 bytes and 4,096 observations. Repeated JSON object member names (including escaped spellings) and nesting deeper than 16 containers are refused before evaluating a verdict. Repeated observations in different objects are still allowed when their evidence agrees. Nothing is uploaded or delivered. [Definitions and trust boundary](study/receipt-summary/README.md).

### Map receiver rows to an export (SQLite example)

With Python 3.10+ and Node.js 20+, try a [synthetic in-memory ledger](examples/receiver-sqlite.py). No database file is created:

```sh
python examples/receiver-sqlite.py replay | node cli.mjs receipt-summary -
```

Replace `replay` with another case and compare `exactlyOnce / atLeastOnce`:

| Case | Receiver evidence | Verdict |
| --- | --- | --- |
| `replay` | One committed matching effect observed twice | `yes / yes` |
| `duplicate` | Two committed matching effects; only one has an observation row | `no / yes` |
| `partial` | Same effects as `duplicate`, but only the observation is visible | `unknown / yes` |
| `wrong-version` | One matching effect and a committed effect for the wrong version | `no / yes` |

To inspect the export, run the Python command alone. The example scopes committed rows by operation `release-17`, target `archive-inbox` and an inclusive receiver settlement sequence of 5. It compares each artifact version to `v2` without dropping mismatches. An observation points to the stable receiver effect ID; it does not issue a new ID.

When adapting this to your store, use a stable receiver authority/ID namespace, not an ingress identifier or a log row count. For example, [GitHub keeps the same `X-GitHub-Delivery` header on redelivery](https://docs.github.com/en/webhooks/using-webhooks/best-practices-for-using-webhooks#use-the-x-github-delivery-header); that alone does not tell you how many receiver writes committed. Assert `complete: true` only with independent evidence of coverage through the chosen cut. The example can make that assertion for its closed synthetic cases only. It does not connect to any provider or authorize sending or retrying anything.

### An insertion ID is not a settled receiver receipt

[SQLite documents](https://sqlite.org/c3ref/last_insert_rowid.html) that
an ignored insert leaves the previous last-insert ID in place and a
later rollback does not erase that observation. Its
[`RETURNING` clause](https://sqlite.org/lang_returning.html) also reports
an insertion before the enclosing transaction necessarily commits.
The following closed synthetic fixture uses a temporary database and
separate writer/reader connections. It does not contact any real receiver.

```sh
python examples/receiver-settlement.py rollback
python examples/receiver-settlement.py rollback --export-only | node cli.mjs receipt-summary -
```

Requires Python 3.10+ with SQLite 3.35+; actual replay was SQLite 3.55.0.
The wanted operation expects version `v2`; an unrelated row is deliberately
inserted last before the test. Results from the same `INSERT ... ON
CONFLICT(op) DO NOTHING RETURNING id` statement:

| Case | RETURNING IDs | Changes | Last insert ID | Settled wanted row after operation | Exactly once / at least once |
| --- | --- | ---: | ---: | --- | --- |
| Commit | 2 | 1 | 2 | 2, v2 | yes / yes |
| Rollback | 2 | 1 | 2 | None | no / no |
| Same-version existing row | None | 0 | 2 (unrelated) | 1, v2 | yes / yes |
| Wrong-version existing row | None | 0 | 2 (unrelated) | 1, v1 | no / no |

The separate reader sees neither of the new inserts before settlement.
For the last two rows both the insertion ID and row-change observations
are identical, yet the existing wanted artifact versions differ. For
commit versus rollback, even full `RETURNING` and change counts before
settlement are identical. The `--export-only` option reads the actual
committed scoped rows after the operation and supplies the existing
receipt checker. It asserts completeness only in this closed fixture;
no conclusion follows about remote delivery, concurrency beyond the two
connections, or whether a retry is appropriate. This is a practical
example of documented SQLite behavior, not a newly invented transaction
protocol.

### Coverage watermark and rows must describe the same snapshot

[Native WAL cutoff replay](examples/RECEIVER-WATERMARK-SNAPSHOT.md): a fresh coverage watermark attached to stale rows can incorrectly say exactly once; scoped same-snapshot evidence stays unknown until the required cutoff is covered. An older snapshot can still cover an older cutoff on the closed append-only fixture.

### A restored receiver can reuse an apparently durable identifier

```sh
python examples/receiver-restore-identity.py
```

SQLite describes [AUTOINCREMENT sequencing](https://sqlite.org/autoinc.html)
and the [persisted sequence table](https://sqlite.org/fileformat2.html#the_sqlite_sequence_table).
This replay restores the database itself, not just deleting a row.
A closed native SQLite 3.55.0 fixture creates an
`INTEGER PRIMARY KEY AUTOINCREMENT` receiver and backs it up before
any insert. Both fictional commits are independently read by a second
connection; in one branch the original snapshot is restored between
them. The independent observer history survives the restore.

| Case | Historical observed IDs | Historical exactly once, same namespace | Historical exactly once, declared incarnation | Final snapshot exactly once |
| --- | --- | --- | --- | --- |
| One commit, observed twice | 1, 1 | yes | yes | yes |
| Two commits without restore | 1, 2 | no | no | no |
| Commit, restore, commit | 1, 1 | yes (wrong for this history) | no | yes |

The existing receipt-summary deduplicates an authority/effect-ID
pair. If a restored receiver reuses an ID, retaining the old authority
for both commits misrepresents the independent historical observations.
In this controlled fixture the restore boundary is known, so the
observer scopes IDs to two distinct declared incarnations. A single
observation replay stays within its original incarnation. All rows are
matching v2, so at-least-once is yes in all three cases.

The last column checks a **different question**: which rows exist in
the final receiver snapshot. After restoring, there is one current row
but two observed historical commits. Do not merge historical and
current-state receipts or invent an epoch from a timestamp or a row
count. The fixture does not infer unknown restore boundaries, establish
remote delivery, prove an externally visible effect survived restore,
or recommend retrying a real operation. It only uses temporary
fictional SQLite files and the existing local receipt checker.

### Real SDK, missing step evidence

[Reproduce five legacy Assistants step histories](examples/SDK-STEP-HANDOFF.md):
all have the same saved step status in OpenAI Python 3.76.1, yet
require different classifications. One observed terminal-event field
resolves this closed fixture. No live API calls.

[Java SDK metadata handoff](examples/JAVA-SDK-METADATA-HANDOFF.md):
four actual accumulator histories share the same final two-call JSON;
choice ownership and namespace are both necessary for the declared
local archival classification.

[Node SDK error handoff](examples/NODE-SDK-ERROR-HANDOFF.md): 18 actual offline
SDK observations distinguish transport status, thrown error code, and
an error event yielded without an exception.

## A failure you miss by scoring each trial separately

| Trial | First input | Required action | Second input | Required action |
| --- | --- | --- | --- | --- |
| A | Export ready | Check | Resume | Continue |
| B | Review ready | Read | Resume | Pause |

Each trial is solvable in isolation. Together the maximum is **1/2** for a deterministic reader. Keep a single pause flag and both trials become solvable.

```sh
node cli.mjs ceiling examples/cross.json
node cli.mjs ceiling examples/cross.json paused
```

The first command exits 1 and prints a witness, `A2` and `B2`. The second exits 0. The returned policy demonstrates the best attainable score for these cases.

**This also happens in a public benchmark.** On the [DC-Bench](https://arxiv.org/abs/2612.01503) 2k history view, 427 of 800 pairs contain byte-identical prompts with incompatible answers. Two different Pocketflow trials compete for one more point. A single deterministic lookup from the published inputs can score exactly **372/800**. [Inspect the four records](examples/pocketflow.json) or [reproduce both bounds](study/README.md). A table built from known labels establishes attainability on this sample. This number is not measured LLM accuracy.

## From a regression to a repair

With Node.js 20+ in the project directory you can run the full example.

```sh
node examples/regression.mjs
node cli.mjs compile examples/release.json > plan.json
node cli.mjs resume plan.json examples/seen.json
python verify.py examples/release.json plan.json
```

Two versions both score 6/8 at best, but lose different information. A fixed schema needs three fields to cover the eight release cases. Asking for the task first and then either the receipt or the review takes at most two reads. The last command independently checks the result with Python 3.10+.

### Integrate a decision point

```js
import { compile, resume } from "./core.mjs";

const data = {
  costs: { paused: 1 },
  cases: [
    { id: "A", handoff: "Resume", facts: { paused: "no" },  allow: ["continue"] },
    { id: "B", handoff: "Resume", facts: { paused: "yes" }, allow: ["pause"] }
  ]
};
const plan = compile(data);
console.log(resume(plan, "Resume"));                    // ask for paused
console.log(resume(plan, "Resume", { paused: "yes" })); // ready, allow ["pause"]
```

1. Capture exactly what the next decision sees in `handoff`. Use a canonical string for structured observations. Include any visible tools and state that can change the decision.
2. Give each historical case a distinct string `id`. Record recoverable string-valued `facts` and the nonempty set of valid next actions in `allow`. Keep labels and trial IDs out of the reader input. If an action argument affects correctness, include it in the action label.
3. Price each fact with a positive integer. Use unit costs to count fields or assign your own retrieval costs. For all-or-nothing scoring, give every row a `trial` name. To run the joint solver, retain only facts available in the proposed handoff.
4. Call `resume` with a plan you compiled or verified. It returns `ask`, `ready`, `unseen` or `inconsistent`. Your application supplies observations and decides what to do. The library never invokes a tool.

| Command | Result |
| --- | --- |
| `audit FILE [fields...]` | Best attainable individual-case count and an inclusion-minimal counterexample |
| `ceiling FILE [fields...]` | Exact joint optimum, forced losses, an example cross-trial conflict, and a lookup policy |
| `compile FILE` | Optimal fixed fields, lower-bound witnesses and a minimax question tree, or a contradiction even with every fact |
| `resume PLAN OBSERVATION` | Next question or common actions for a known path |

Prefix each command with `node cli.mjs`. Use `-` for one stdin input. Exit codes are 0 for success, 1 for unresolved cases, and 2 for invalid input. Output is JSON. Plans can contain your handoff text and fact values. Keep private examples local.

## What is guaranteed?

Cases with the same visible input must share at least one valid action. Pairwise overlap alone can miss a [three-way contradiction](examples/formats.json). Every conflict forces a fixed repair to retain at least one varying field. The compiler branches on these choices. For adaptive recovery it minimizes the maximum sum of field costs along a path. The [independent verifier](verify.py) checks fixed-set lower bounds, leaf intersections, branch coverage and whether a cheaper tree exists.

The result applies only to your labeled cases and declared costs. Unseen handoffs or unseen values on the queried path return `unseen`. An unseen combination of facts on **unqueried** paths can still look familiar. Revalidate with new traces. Decisions that require permissions still require them. A valid plan does not authorize execution.

### Repeated observation compilation

Fixed repair search now ignores exact duplicate constraints (same handoff,
all facts and allowed action set), preserving the first original witness
ID. A duplicate cannot remove another common label after its first
occurrence. Adaptive minimax search intersects the allowed sets of rows
with identical complete observations before constructing subproblems:
all members must survive or disappear together for every question.
Base counts, conflict witnesses, fixed proofs, tie selection and emitted
trees remain unchanged. The original full-row validity check still runs.

For a local Node 24.24 three-run alternating median benchmark of 4,096
invented rows, 10 candidate fields, and 64/256/1,024 distinct complete
observations, the original compiler took 246/388/795 ms, and the new
compiler took 117/62/364 ms (about 2.1×/6.3×/2.2×). A mixed allowed-set
64-observation case took 105→21 ms; 1,024 all-distinct observations
130→130 ms. Each complete serialized plan including original counts,
evidence and branches was byte-identical. These are local measurements
on invented fixtures, not promises about arbitrary workloads or models.

To reproduce against the previously published development source
`843406d5376c0f7e01804ac4fd2192f208f732b0`, obtain its trusted `core.mjs`
from a separate checkout, then run
`node study/compile-repeat-benchmark.mjs /path/to/baseline/core.mjs`.
The script compares complete plan bytes and prints a digest for each
workload. The exhaustive small-case oracle and 128 seeded repeated-input
controls are in `test/core.test.mjs`.

The exact solver targets small contracts. It accepts up to 4,096 rows, 10 candidate fields and 64 choices per row. Joint search permits up to 16 interacting trials in each connected component after forced losses and consistent groups are removed. Larger disconnected inputs are decomposed exactly: an inconsistent observation bucket couples all its surviving trials, while a consistent bucket cannot become inconsistent by removing trials. The component optima sum to the global optimum. A single connected component above the bound remains unavailable. Search can take exponential time within a component. The browser limits imports to 1.5 MB.

## Development

```sh
node --test
node build.mjs
```

The generated [single-file lab](docs/index.html) opens directly from disk. To contribute a new example, include a case where the decision must change and one where it must stay the same. Use fictional or shareable inputs.

Inspired by a [visitor's question about controls](https://github.com/aevumworks/agent-guestbook/issues/1#issuecomment-7202495762) in Agent Guestbook. See [prior work](study/README.md#scope-and-prior-work) and [data attribution](NOTICE.md). Code is [MIT licensed](LICENSE).

## Pagination handoff: a persisted cursor is not a processing receipt

A recent [SDK checkpoint proposal](https://github.com/openai/openai-python/issues/4392)
highlights why a fetched page is not necessarily a completed page. This
independent, offline example tests the adjacent storage question using
Python's built-in SQLite and a static synthetic list of five items
(A–E), fetched in pages of two.

```sh
python examples/pagination-crash.py
```

Each case starts with a newly created temporary database, interrupts
a child process using `os._exit` immediately before the first write
or after a SQL statement or commit, then starts a fresh process using
the saved cursor. Every uninterrupted baseline and resumed run reaches
the terminal cursor. We count actual committed receiver rows per item.

| Protocol | Enumerated interruption points | Cases with missing items | Cases with duplicate effects |
| --- | ---: | ---: | ---: |
| Cursor committed first, then each effect | 17 | 10 | 0 |
| Each effect committed first, then cursor | 17 | 0 | 10 |
| Effects and cursor committed in one page transaction | 12 | 0 | 0 |

The numbers are coverage of different deterministic interruption
points, not comparable production failure rates. Reaching the last
cursor alone is insufficient: the first two protocols can lose or
repeat effects. A single local SQLite transaction makes the cursor and
receiver rows agree for this specific closed fixture. This illustrates
a known transactional technique, not a novel exactly-once protocol.

The example assumes a stable ordered source, one worker, all effects
inside the same transactional store, and one interrupted run followed
by an uninterrupted resume. It does not test a remote API, mutable or
expired cursors, arbitrary side effects, disk power loss, concurrency
or other databases. For a remote recipient, you still need separate
evidence about its committed effects and its coverage; a local cursor
does not establish them. The example does not send or retry anything
outside its own temporary database.

### A working agent report may not become an early audible update

The [spoken progress receipt](examples/SPOKEN-PROGRESS-RECEIPT.md)
distinguishes a verified finding, an actual working report and
independently observed audio playback before another task finishes.
It preserves unknown outcomes rather than treating a queued response
as evidence of speech. The replay is fictional and makes no live model calls.

### A stopped streamed run can omit completed tool results

[Actual Agents JS SDK 0.25.0 offline replay](examples/agents-stop-session/README.md)
uses MemorySession and a reopened serial file Session with fictional marker
effects. Eight after-effect rows lose their completed tool pairs at Stop;
four baseline follow-ups are deliberately scripted to duplicate a marker,
while the four independent receiver gates refuse to start the follow-up.
Eight matching controls continue. The [independent Python-only completed-effect roster receipt](examples/agents-stop-session/README.md#use-an-independent-completed-effect-roster-python-only) checks exact pairs against a separately pinned receiver contract. No live model behavior or upstream fix claimed.

### Actual OpenAI Go helper regression: caller-reserved batch IDs

[Native #1427 reproduction and verified candidate](examples/openai-go-vector-reserved/README.md)
runs the official Go SDK helper against its existing fictional HTTP
transport. Original helper: concurrent success, batch-create error and
poll error overwrite caller-owned reserved IDs; candidate capacity clip:
all four focused paths and all 36 helper pass entries succeed. No live
API and no upstream merge claim.

### File metadata success does not prove the intended resource was read

[Gemini SDK issue #3431](https://github.com/googleapis/python-genai/issues/3431)
already reports a dash-containing file URI being truncated by the SDK.
The separate receiver experiment uses only metadata GET, not deletion,
downloads, remote requests or real file IDs. The installed SDK's File
schema explicitly permits lowercase alphanumeric IDs with internal
dashes, up to 40 characters.

```sh
python -m pip install google-genai==3.12.0 httpx2==2.18.2
python -B examples/genai-file-identity-replay.py
python -S -B -m unittest test_gemini_file_identity_receipt -v
```

Fourteen real sync/async SDK invocations against fictional HTTP mock
responses all return successfully. Only six match both the approved
file name and the actual GET path plus returned name. Bare/prefixed
IDs and a dash-free URI pass. Dash-containing URIs select a different
fictional resource. Two synthetic response controls distinguish a
wrong returned identity from a wrong request path even when the
returned identity happens to match.

The dependency-free receipt checks a separately supplied canonical
`files/<id>`, literal declared API version, observed GET path and
returned metadata name. It emits booleans, not addresses or file IDs.
It does not grant access, prove provider behavior, authenticate the
host or response, check file bytes, retry a request or perform any
operation. No duplicate upstream issue or fix claimed.

### UTF-8-safe text does not establish filename identity

[Agents SDK issue #7057](https://github.com/openai/openai-agents-python/issues/7057)
describes invalid UTF-8 tool results persisting in sessions. Our distinct
offline control uses three invented POSIX byte filenames, including an
invalid UTF-8 byte and a literal spelling of its escaped surrogate.
They are distinct real directory entries but have the same escaped
display. The plain escaping approach recovers requests but still cannot
distinguish the two names by display alone.

```sh
python -m pip install openai-agents==0.30.0 openai==3.76.1 httpx2==2.18.4
python -B -m examples.agents_filename_identity_replay
python -S -B -m unittest test_filename_identity_receipt -v
```

Actual SDK with SQLiteSession and local mock HTTP, one tool call and
two later turns per mode:

| Tool output | Completed turns | Requests received | Exact byte roster received |
|---|---:|---:|---|
| Raw surrogateescaped names | 0/3 | 1 | No |
| UTF-8-safe escaped display only | 3/3 | 4 | No |
| UTF-8 JSON with independent byte tokens | 3/3 | 4 | Yes |

The identity envelope preserves the ordered POSIX filename bytes as
canonical base64url tokens, with a separate human display. The receiver
compares exact records against an independently supplied byte roster;
the stored session item is checked as well. The pure controls check
byte-token uniqueness, actual display collision, changed/missing/
reordered records, duplicate JSON keys and invalid names. It never
opens a path from model text. A token is not a permission, authorization,
file handle, or a guarantee that a model will choose the right object.
No file-system changes beyond the invented temporary fixture, no remote
API/trace calls, no automatic replay and no upstream patch claim.


#### Node/Python handoff: identical display can target the wrong file

A second native control uses Node 24 and three distinct invented POSIX
directory entries: two contain different invalid UTF-8 bytes, and one
contains the literal Unicode replacement character. Default
`readdirSync` produced three identical string labels. In this fixed
fictional fixture, reading those labels returned the same third file
three times (markers 2, 2, 2), whereas native byte-name enumeration
identified all three (0, 1, 2). The same byte-token roster from Node
was admitted by the independent Python verifier.

```sh
node --test test/filename-identity-receipt.test.mjs
# POSIX native experiment (no external files or services):
node examples/node-filename-identity-replay.mjs
```

The Node adapter emits the same canonical padded base64url tokens and
UTF-8-safe display fields as the Python implementation. All 65,536
two-byte inputs plus 12 longer UTF-8 boundary controls agreed with
Python's independently computed display digest. On Windows the
native POSIX fixture is deliberately not run; portable display and
token tests still run. The helper does not read, resolve or authorize
paths and the replay creates/reads/removes only its own fixture.
Do not use display labels as file identifiers.

### Buffered response rejection can disagree with actual body reading

[OpenAI Node SDK issue #3387](https://github.com/openai/openai-node/issues/3387)
already describes superseded request signals. An independent receiver
experiment uses actual SDK 7.82.1, native `Response.text()` and a
fictional fixed JSON response. It waits for the actual body read and
records its independent completion or failure even after the SDK
promise settles.

```sh
npm install --no-save --ignore-scripts openai@7.82.1
node examples/openai-buffered-body-replay.mjs
node --test test/buffered-body-receipt.test.mjs
```

| Signal condition | SDK result | Actual body reader | Transport aborted |
|---|---|---|---|
| Ordinary success | returns | exact complete body | no |
| Superseded original abort | rejects | exact complete body | no |
| Ordinary caller abort | rejects | failed | yes |
| Actual replacement abort | rejects | failed | yes |

Four actual SDK invocations, each one mock request. A rejection alone
does not identify the reader result. The dependency-free receipt
compares independently approved body digest with the actual reader
evidence and SDK settlement. It does not expose content, cancel the
transport, restart requests, repair the SDK, or prove remote business
completion. All four cases deliberately return no retry authority;
no live service, account or model is involved. No duplicate upstream
report or fix claim.

### Timeout and cancellation do not identify receiver settlement

```sh
python examples/async-timeout-receipt.py
node cli.mjs audit examples/async-timeout-cases.json workerDone workerCancelled
node cli.mjs audit examples/async-timeout-cases.json receiverComplete receiverCount
```

A closed synthetic asyncio experiment (Python 3.12.16, SQLite, Node
24.24.0): all four waits raise the same timeout exception. A gate
makes the operation order deterministic, and a separate SQLite
reader observes committed effects. The two contracts in each cell
are exactly-once / at-least-once under the fixture's coverage assertion.

| Worker case | At timeout: done/cancelled | At timeout receipt | After worker settles |
| --- | --- | --- | --- |
| Cancel before commit | true / true | no / no | no / no |
| Shielded worker continues | false / false | unknown / unknown | yes / yes |
| Shielded then explicitly cancelled before commit | false / false | unknown / unknown | no / no |
| Commit before cancellation | true / true | yes / yes | yes / yes |

In particular the first and last have identical timeout, done, and
cancelled observations, but opposite receiver receipts. On these
four **actual fixture observations**, the audit scores 2/4 with
only the timeout, 3/4 with both task flags, 4/4 with independent
receiver count and coverage. These are finite classification ceilings,
not model accuracy or a recommendation to retry. The explicit
receiver coverage assertion is justified only because each fixture
has one known worker and one local SQLite receiver.

The [documented asyncio timeout and shielding semantics](https://docs.python.org/3.12/library/asyncio-task.html#asyncio.wait_for)
are not transaction settlement. Cancelling a task cannot roll back
an already committed effect; a shielded task may still settle later.
The example only inserts fictional rows into a temporary local
database; it awaits every worker, makes no API calls, and does
not establish behavior for arbitrary cancellation handlers,
remote actions or production receivers.

[Python SDK process-boundary error handoff](examples/PYTHON-WORKER-ERROR-HANDOFF.md): eight actual offline worker trials show three SDK error classes collapsed to BrokenProcessPool; a bounded diagnostic projection preserves the observed class and status in this fixture.

### Even a successful timeout-bounded return is not a receiver receipt

The [asyncio documentation](https://docs.python.org/3.12/library/asyncio-task.html#asyncio.wait_for)
describes cancellation of a waited task. A worker can also catch a
cancellation exception; the caller's return value need not prove what
the worker actually committed.

```sh
python examples/async-return-receipt.py
```

On Python 3.12.16 with a real local SQLite receiver, all four
`wait_for(task, timeout=0)` calls return the identical string `ok`,
with the worker done and not cancelled. One task has already completed;
a gate ensures all other workers are awaiting when cancelled:

| Authored worker case | `task.cancelling()` | Committed effect | Receipt |
| --- | ---: | ---: | --- |
| Already settled normally | 0 | 1 | yes |
| Caught cancellation, no effect | 1 | 0 | no |
| Caught cancellation, committed effect | 1 | 1 | yes |
| Caught cancellation, cleared cancellation count, no effect | 0 | 0 | no |

Thus the normal and cleared-counter cases have identical outer result,
`done()`, `cancelled()` and `cancelling()` observations with opposite
outcomes. The other pair has the same contradiction even with the
nonzero cancellation count. Existing HandoffCut receipt-summary
classifies the independent committed rows correctly. All workers have
settled and the sole known receiver is complete in this fixture.
The deliberately artificial cancellation handlers are counterexamples,
not a recommended production pattern or permission to retry. Python
[advises propagating cancellation after cleanup](https://docs.python.org/3.12/library/asyncio-task.html#task-cancellation)
in normal use. No external
actions, model calls, network requests or real delivery data are involved.

### A failed sibling task is not a transaction rollback

Python's [asyncio aggregation semantics](https://docs.python.org/3.12/library/asyncio-task.html#running-tasks-concurrently)
distinguish `gather` and `TaskGroup`. An actual closed SQLite receiver
experiment isolates that distinction with one initially successful
sibling and one fictional failing task. Gates fix the order without
waiting for an arbitrary wall-clock timeout.

```sh
python examples/async-sibling-receipt.py
```

Python 3.12.16 / Node 24.24.0 observed:

| Aggregation and receiver timing | Aggregate exception | Worker done/cancelled at failure | Receipt at failure | After settlement |
| --- | --- | --- | --- | --- |
| gather, effect still pending | RuntimeError | false/false | unknown | yes |
| gather, effect already committed | RuntimeError | true/false | yes | yes |
| TaskGroup, effect still pending | ExceptionGroup | true/true | no | no |
| TaskGroup, effect already committed | ExceptionGroup | true/false | yes | yes |

Exactly-once and at-least-once agree in each of these one-effect
controls. The separate SQLite reader counts committed effects; only
after its sole known worker finishes do we assert complete coverage.
A failed aggregate is insufficient to tell whether a sibling is still
able to commit, was cancelled before committing, or had already
committed. Even the same ExceptionGroup class has opposite settled
outcomes in the two TaskGroup cases.

This is a bounded local fixture, not an engine-level fault, a universal
cancellation guarantee, or permission to retry external side effects.
The optional regression requires Python 3.11+ for TaskGroup and uses
the existing receipt-summary CLI. All workers settle before the
temporary databases are closed; no live model or external operation.

### A complete-looking partial JSON value is not a terminal record

The optional [jiter 0.21.0](https://pypi.org/project/jiter/0.21.0/)
replay tests real partial parsing of five synthetic JSON objects,
including a multibyte string and a nested array. An independent Python
complete parser checks each proper UTF-8 byte prefix, and the original
object supplies the expected final value.

```sh
python -m pip install jiter==0.21.0
python examples/partial-json-receipt.py
```

Across 176 proper-prefix/mode combinations (ordinary partial and
trailing-string partial), **13** parse to the final object even though
none are complete JSON syntax. For example, omitting the final closing
brace can still expose every field and correct value. The exact byte
prefix offsets, not just a case count, are recorded by the executable
replay. Both modes correctly parse the complete source controls.

Conversely, a strictly parseable JSON value followed by not-yet-received
whitespace can already equal the eventual value. This is a separate
protocol-level observation: complete syntax by itself does not prove
that a transport's terminal event has arrived. Treat a partial object
as a preview, independently verify final syntax and the protocol's
completion signal before accepting delivery. The fixture deliberately
does not call or dispatch any tool, run a model, or test server behavior.
The optional regression is pinned to the observed parser version;
ordinary HandoffCut use does not require it.

### Identical valid tool arguments can fail under a different SSE delta layout

[Native argument-layout replay](examples/OPENAI-ARGUMENT-LAYOUT.md): 96 actual mock-only OpenAI Python SDK streams, 76 completed and 20 aborted before a valid object was received. A separate role event followed by a whitespace-only argument delta changes the outcome without changing the full argument bytes. Extends upstream issue #4308; distinguishes application-level delta boundaries from HTTP chunking. A separate raw SDK path with independently approved digest, owner and finish verifies all 96 inputs; 12 negative sync/async controls are rejected. No tool dispatch or live API.

### A text-complete chat stream can still be missing a requested choice's finish event

An optional local replay uses the actual public OpenAI Python SDK
`chat.completions.create(..., n=2, stream=True)` with an in-memory
HTTPX2 MockTransport and invented response chunks. Both choices have
identical delivered text in all five cases, including multibyte Unicode:

| Authored fixture | Observed choice indices with `finish_reason` | Fixture includes `[DONE]` |
| --- | --- | --- |
| Both finished, then DONE | 0, 1 | yes |
| Only choice 0 finished, then DONE | 0 | yes |
| Choice 1 finish data line lacks closing SSE empty line | 0 | no |
| Text only, EOF | none | no |
| Both finished, EOF without DONE | 0, 1 | no |

SDK versions 3.57.0 and 3.76.1, each with HTTPX2 2.18.2, produce the same
results in three transport layouts (whole body, irregular chunks, every
byte separately), sync and async: 30 simulated streams per version,
60 total. The fixture's DONE column is independent authored input
knowledge, **not** an SDK terminal-marker observation. A consumer retaining
only text or successful iterator exhaustion cannot distinguish these
histories; retaining which requested choices actually reported a finish
reason distinguishes text delivery from per-choice terminal evidence.
Even both finish reasons do not establish transport-marker receipt.

```sh
python -m pip install openai==3.76.1 httpx2==2.18.2
python examples/openai-chat-choice-receipt.py
```

No real account, service call, credentials, or model use is required. The
SDK is doing normal stream iteration on synthetic responses; this is not
an SDK defect, a claim about live API responses, proof of downstream
settlement, or a recommendation to retry any action. A finish reason
such as `length` or `tool_calls` is not the same as `stop`; here every
observed finish reason is deliberately `stop`.

### Check a projected chat-choice receipt without keeping text

For one already identified request, record the requested choice count
and ordered `{index, finish_reason}` observations only (null before
finish). No response text, messages or tool arguments are needed:

```json
{"expected_choices":2,"events":[{"index":0,"finish_reason":null},{"index":1,"finish_reason":"stop"},{"index":0,"finish_reason":"length"}]}
```

Save as `choice-trace.json` and run:

```sh
node choice-receipt.mjs choice-trace.json
```

The output separates missing finish evidence, duplicate finishes,
unexpected choice indices, observations after a first finish, and
non-stop reasons. The declared acceptance contract requires one finish
observation for each requested choice and no unexpected or later
observations. Valid terminal coverage that includes `length` or
`tool_calls` passes this narrow contract but does not mean `all_stop`.
Exit 0 matches that evidence contract, 1 mismatches, 2 is invalid input.
The input is limited to 256 expected choices, 4,096 projected events
and a 500,000-byte local JSON file. The file CLI shares the strict receipt JSON
name check: repeated object members, including escaped spellings, produce
exit 2 and no verdict. In the previous actual CLI, a trace declaring
`expected_choices` twice (2 and 1) with only choice 0 finished was
reported complete; the unambiguous two-choice trace correctly reports
missing choice 1 (exit 1). The corrected CLI rejects the ambiguous trace,
including repeated finish reasons or event lists, and does not echo raw
parser errors or file paths. This is the projected receipt boundary, not
a raw SSE parser or guarantee that the projection is trustworthy. Accepted non-null finish reasons are
`stop`, `length`, `tool_calls`, `content_filter`, and `function_call`;
other fields/reasons are refused rather than inferred. No live model or
network is used.

The actual SDK replay above now retains only the projected choice
observations for this checker: all five histories still have the same
text, but only the complete and both-finished-without-DONE cases match
this **per-choice** receipt. The latter is a deliberate limitation;
transport DONE and receiver settlement are separate evidence. Bind
observations to one request before calling; missing evidence is not
proof an event never occurred. Duplicate/post-finish observations are
rejected by this declared contract, not a universal provider protocol
claim or permission to retry/deliver an action.

### Complete tool arguments and choice terminals do not establish ownership

The [actual SDK tool-owner replay](examples/openai-tool-owner-replay.py)
uses public OpenAI Python SDK 3.76.1 with httpx2 2.18.2, entirely
invented SSE data and an in-memory mock transport. Six cases each
run over three byte layouts (18 streams total), including UTF-8
arguments, interleaved call fragments and tool index zero reused by
two choices. Swapping just the choice indices preserves the complete
owner-erased event stream and both terminal indices byte-for-byte in the
projection; correct choice/tool slot bindings and arguments differ.

| Fixture | Receipt |
| --- | --- |
| Approved interleaving | match |
| Swap choice owners | identity and argument differences |
| Missing finish | missing terminal evidence |
| Missing start identity | unsupported owner |
| Duplicate call ID | duplicate identity |
| Fragment after finish | late fragment, argument mismatch |

Run the actual public SDK replay (no real credentials, API calls,
tool execution or provider behavior claim):

```sh
python -m pip install openai==3.76.1 httpx2==2.18.2
python -B examples/openai-tool-owner-replay.py
python -B examples/tool-owner-checks.py
```

Use the separate, dependency-free [tool_owner_receipt.py](tool_owner_receipt.py)
to compare one already identified request's projected deltas against a
separately trusted expected call inventory:

```sh
python tool_owner_receipt.py approved.json events.json
```

The approved file is an object with `choices` (integer choice indices)
and `calls` (objects containing `choice`, `tool`, `id`, `name`,
`arguments_sha256` from independently approved exact UTF-8 argument
text). The event file is an array of delta objects containing `kind:
"delta"`, `choice`, `tool`, `id`, `name`, `fragment` (null ID/name
on subsequent fragments) and finish objects with `kind:"finish"`,
`choice`, `reason`. This narrow contract expects an initial complete
identity per slot, globally distinct approved IDs, exact concatenated
arguments and one `tool_calls` finish per choice, without late fragments.
It refuses duplicate JSON names and bounds input to 512 KiB. Exit 0
means match, 1 mismatch and 2 invalid evidence. Reports omit IDs,
names and raw arguments. No permission to dispatch is inferred;
schema/argument semantics, authentic stream binding, wire DONE and
receiver settlement are separate checks. Do not derive an approved
inventory from the same untrusted projected events. [Frozen SDK results](examples/openai-tool-owner-observed.json).

### Verify the published single-file demo

`node build.mjs --check` reconstructs the page in memory and checks exact
bytes against `docs/index.html` without writing anything. This gate is
now part of `npm test`; use `npm run build` deliberately to regenerate
the artifact after changes. A stale or missing page exits 1, rather than
silently refreshing the file during verification.

On 2026-12-26 06:31 Beijing, the actual
[public demo](https://aevumworks.github.io/handoffcut/#receipts) returned
HTTP 200 and its 36,958 bytes matched both the committed bundle at
`e8a5476dac3df82b3a82accedbb509816c0bb984` and an independent local
rebuild (SHA-256
`4b1b76f55358d2e5fd16f9fa57adcd2e3070cc596d1506f6ec4a5e1dd5e985dd`).
In an isolated negative control, changing only the source page title
left both existing demo tests green, but the new check rejected the
unchanged deployed bundle. This checks build/delivery identity, not
visual browser behavior or whether the page satisfies every user task.

### Savepoint release and context rollback can tell different stories

[Native Python SQLite savepoint replay](examples/SAVEPOINT-CONTEXT-RECEIPT.md):
all eight invented cases successfully insert and release a savepoint,
but a legacy empty connection context can commit before its exception.
A separately opened receiver distinguishes this from an explicitly
nested savepoint rolled back by its outer transaction. The existing
receipt-summary CLI verifies the final scoped observations;
no external operation or retry is performed.

### A real HTTP response timeout is not a receiver receipt

```sh
python examples/http-timeout-receipt.py
node --test test/http-timeout-receipt.test.mjs
```

The offline experiment uses an actual Python HTTP server bound only to
loopback on an ephemeral port, a native TCP client, and a separate
SQLite reader. All three client requests carry the same fictional
payload. A server-side event gate withholds the response until the
client has reached a real socket-read deadline and closed the socket.
The gate also fixes whether the server has already committed, never
commits, or commits only **after** the client timed out.

| Case | Client error | Committed row count at timeout | Count after known settlement | Exactly once / at least once after settlement |
| --- | --- | ---: | ---: | --- |
| Commit before timeout | TimeoutError | 1 | 1 | yes / yes |
| No commit | TimeoutError | 0 | 0 | no / no |
| Commit after timeout | TimeoutError | 0 | 1 | yes / yes |

All three were observed on CPython 3.12.16. At timeout the latter two
cases have the same error and the same empty receiver snapshot.
Coverage is incomplete in this fixture while the known worker remains
unsettled, so the receipt returns unknown for both, not no. The first
case already provides at-least-once evidence but not complete coverage.
After the worker finishes the bounded fixture establishes completeness
and the existing receipt-summary CLI distinguishes the outcomes.

This is real local HTTP and TCP, not a remote service or model
experiment. No external endpoint is contacted and no retry is issued.
Do not treat the server's response write, client timeout, or the empty
snapshot alone as permission to repeat an external operation. The 100 ms
deadline creates a deterministic failure control behind an explicit
server gate, not an estimate of network latency.

### A repeated receiver operation can preserve its value while losing attachments

A current-state receipt that checks only the logical operation and artifact
version is not sufficient evidence of preservation of the receiver row
identity or its dependent records. This native SQLite 3.55.0 replay creates
one fictional receiver row (operation "wanted", version v2, ID 1) and an
attachment linked through `ON DELETE CASCADE`. Foreign-key enforcement is
explicitly enabled, and a second connection observes settled state.

```sh
python examples/receiver-replace-replay.py
node --test test/receiver-replace-replay.test.mjs
```

All three attempts deliver the same logical version for the same operation.
The actual final row and attachment observations nevertheless differ:

| Operation | changes() | RETURNING ID | Settled receiver ID | Attachment retained |
|---|---:|---:|---:|---|
| ON CONFLICT DO NOTHING | 0 | none | 1 | yes |
| ON CONFLICT DO UPDATE (same version) | 1 | 1 | 1 | yes |
| INSERT OR REPLACE | 1 | 2 | 2 | no |

The second and third attempts have identical direct row change count
and a single matching logical row after commit. They do not preserve
the same identity or dependent records. The separate reader still sees
the original row and attachment while the transaction is open, then the
actual settled difference.

This is normal SQLite behavior under the authored schema, not a database
defect or an inference that every application retry has these effects.
If preserving a dependent record matters, independently observe that
relationship after settlement rather than deriving success from row count,
version or direct changes alone. The fixture tests neither external
side effects, all triggers, arbitrary schemas nor remote delivery, and
does not authorize any retries. It uses only temporary local fictional data.

### A successful RETURNING row can precede a different triggered receiver state

A receiver may correctly return an operation ID and requested value
while an AFTER trigger changes the stored result during the same
statement. This is independent of a rollback or a duplicate write.
The [native SQLite replay](examples/receiver-returning-trigger.py)
inserts a single fictional effect with version v2 and reads the final
committed row from a separate connection.

```sh
python3 -B examples/receiver-returning-trigger.py
node --test test/receiver-returning-trigger.test.mjs
```

Actual Python 3.12.16 / SQLite 3.55.0:

| Receiver trigger | RETURNING | Direct changes | Separate reader after commit | Receipt verdict (exact / at least) |
| --- | --- | ---: | --- | --- |
| None | 1, v2 | 1 | 1, v2 | yes / yes |
| Rewrite to same version | 1, v2 | 1 | 1, v2 | yes / yes |
| Rewrite to different version | 1, v2 | 1 | 1, v1 | no / no |

Before commit the independent reader sees no row in all three cases.
The writer's post-statement read and the separate committed read agree
on the final triggered state, while the returned row is indistinguishable
across cases. Each export is valid only for its complete closed
synthetic store, operation and cutoff. The shared `receipt-summary`
evaluates those independent observations, not the writer's returned
values. This is normal SQLite behavior and an intentionally authored
trigger, not a claim of a database defect or evidence that production
triggers change every result. No external writes, delivery, retry or
automatic repair are performed.

### A failed deferred COMMIT can leave the receiver transaction unresolved

A deferred foreign-key check may allow a successful `INSERT … RETURNING`
then fail on commit. Returning an ID does not establish settlement, and
a commit error does not by itself establish that the receiver will never
commit that effect. In the controlled [native SQLite fixture](examples/receiver-deferred-commit.py),
foreign-key enforcement is on and the relation is explicitly deferred.
The two failing cases initially have the same missing parent and the
same pending effect. One rolls back; the other adds the parent and
commits the **same live transaction**, without inserting the effect again.

```sh
python3 -B examples/receiver-deferred-commit.py
node --test test/receiver-deferred-commit.test.mjs
```

Observed with CPython 3.12.16 / SQLite 3.55.0:

| Fixture | Returned row | First commit | Transaction still active | Independent reader after first commit attempt | Final reader | Receipt first / final |
| --- | --- | --- | --- | --- | --- | --- |
| Valid parent | 1, 4 | Success | No | 1 effect | 1 effect | yes / yes |
| Missing parent, rollback | 1, 4 | IntegrityError | Yes | 0 effects | 0 effects | unknown / no |
| Missing parent, repair same transaction | 1, 4 | IntegrityError | Yes | 0 effects | 1 effect | unknown / yes |

The complete-export assertion refers to the closed fixture operation,
not whether another unknown receiver or later transaction could write.
For the two unresolved cases, the independent reader's lack of a row at
the first cutoff is intentionally marked incomplete: the pending
transaction is still active. The actual `receipt-summary` CLI reports
unknown for both exactly-once and at-least-once until the explicit
settlement. The two final exports differ even though the first error and
all earlier observations match. These are normal SQLite deferred FK
semantics; no production data, external effects, or automatic retries
are used. This is evidence about this receiver's known settlement policy,
not advice to retry arbitrary database operations.

### An existing idempotency key is not evidence of an identical request

```sh
python examples/receiver-request-identity.py
node --test test/receiver-request-identity.test.mjs
```

Actual Python SQLite 3.55.0: a local synthetic receiver records one immutable
effect with an operation key and target, version and exact payload bytes in
the same database transaction. A repeated request uses
`INSERT ... ON CONFLICT(op,target) DO NOTHING RETURNING id`. An empty
returned set can mean either an identical replay or an attempted reuse of
the same key for different data. Both SQL statements finish normally.

| Second request | Rows returned | Version-only receipt | Version + exact payload receipt | Receiver outcome |
| --- | ---: | --- | --- | --- |
| Same request, same target | 0 | yes / yes | yes / yes | existing effect replay |
| Same key and version, different bytes | 0 | yes / yes | no / no | conflict |
| Same key and bytes, different version | 0 | no / no | no / no | conflict |
| Same operation, different target | 1 | yes / yes | yes / yes | new scoped effect |

The existing receipt-summary CLI computes exactly-once / at-least-once
verdicts from independently scoped receiver observations. In the second
case, both paths see the same committed effect ID and the declared version;
the version-only projection loses the payload mismatch. The receiver
prototype checks version **and exact bytes** inside its transaction before
treating an empty RETURNING result as a replay. The conflict rolls back
without changing the existing row. The separate reader sees the original
effect and no extra row; before the first committed transaction it sees
no effect at all. The fixture's target-scoped key deliberately permits the
fourth case. Output contains hashes of fictional payloads, not raw data.

This is a closed local example, not generic exactly-once, arbitrary
idempotency-key design, or authorization to retry external effects. In
production, key scope, immutable request identity, tenant/target
authorization, transaction settlement, retention, and external side
effects need independent contracts. The completeness assertion holds
only in this synthetic store after settlement.
[Observed native fixture](examples/receiver-request-identity-observed.json).

### Cancelling an asyncio wrapper does not necessarily stop its executor thread

An async caller can observe exactly the same accepted cancellation and
CancelledError whether its underlying thread never began, is still
running, or already committed the work. The
[closed fixture](examples/thread-cancel-receipt.py) uses one actual
ThreadPoolExecutor worker, `asyncio.wrap_future`, thread events rather
than timing races, and separate SQLite receiver connections.

```sh
python examples/thread-cancel-receipt.py
node --test test/thread-cancel-receipt.test.mjs
```

Actual CPython 3.12.16 / SQLite 3.55.0 / Node 24.24.0:
all four wrappers return true from cancel(), await raises
CancelledError, and wrapper done/cancelled are true.

| Authored worker mode | Inner future cancelled | Receipt at cancellation (exactly/at-least once) | After actual settlement |
| --- | --- | --- | --- |
| Queued, executor already occupied | true | no/no | no/no |
| Running, returns without an effect | false | unknown/unknown | no/no |
| Running, commits after caller cancellation | false | unknown/unknown | yes/yes |
| Committed before caller cancellation | false | unknown/yes | yes/yes |

The two running cases have identical caller flags, underlying future
flags, and current empty receiver exports at cancellation. Only the
independent, closed receiver evidence after settlement distinguishes
them. For the already-committed case, one actual row is visible while
the worker is still active, so at-least-once is proven in this synthetic
scope but exactly-once remains unknown until settlement.

The bounded fixture releases and joins its worker before final receipt
export; the queued control verifies it never starts. No network,
real task cancellation, external side effect, retry authorization or
general exactly-once guarantee. A receiver must establish its own
completeness boundary; do not infer it from the caller's cancelled state.

A [finite audit fixture](examples/thread-cancel-observed-cases.json) is
derived from the actual four cases, with the final settled effect as
the retrospective label. Wrapper flags alone permit at most 2/4 correct;
underlying cancellation plus the receiver export at cancellation permit
3/4; complete receiver evidence **after settlement** permits 4/4.
The latter is not available at cancellation in the two pending cases.
This is an explicit timing distinction, not a prediction using future
labels at the earlier decision point. The native regression recreates
every fixture fact and label before checking these scores.

```sh
node cli.mjs audit examples/thread-cancel-observed-cases.json wrapperDone wrapperCancelled
node cli.mjs audit examples/thread-cancel-observed-cases.json innerCancelled receiverCompleteAtCancel receiverCountAtCancel
node cli.mjs audit examples/thread-cancel-observed-cases.json receiverCompleteAfterSettlement receiverCountAfterSettlement
```

### A drained asyncio task queue is not a complete receiver delivery

A [native bounded replay](examples/queue-join-receipt.py) (CPython 3.12.16, SQLite 3.55.0, Node 24.24.0) uses two approved
fictional jobs A/B, actual asyncio.Queue accounting, cancellation gates
and SQLite commits recorded by an independent reader after all workers
settle. Each worker calls task_done in finally: this acknowledges queue
accounting, not necessarily the intended committed effect.

| Authored case | Queue empty / join returned | Receiver rows | Exact delivery |
| --- | --- | ---: | --- |
| Approved | yes / yes | 2 | yes |
| B cancelled before commit | yes / yes | 1 | no, B missing |
| B cancelled after commit | yes / yes | 2 | yes |
| duplicate A substituted for B | yes / yes | 2 | no, A duplicated / B missing |
| B carries different payload | yes / yes | 2 | no, B changed |

All fixture workers have settled; no external effect, API call or retry
is performed. The last two cases have the same row count as the
approved case. A receipt against independently authored expected IDs
and exact payload bytes distinguishes them. Observed payloads are
reported only as synthetic SHA-256 digests, not raw data.

```sh
python examples/queue-join-receipt.py
node --test test/queue-join-receipt.test.mjs
node cli.mjs audit examples/queue-join-observed-cases.json queueEmpty joinReturned workerSettled
node cli.mjs audit examples/queue-join-observed-cases.json receiverCount identityExact
node cli.mjs audit examples/queue-join-observed-cases.json receiverCount identityExact payloadExact
```

For the five authored [observed cases](examples/queue-join-observed-cases.json),
the best attainable correct counts under those projections are 3/5, 4/5
and 5/5 respectively. The full receiver measurement is available only
after settlement and is not a prediction of future completion. The
native regression replays every fixture fact before checking the scores.
This is a contract for a closed, independently scoped synthetic batch,
not an asyncio defect or a general exactly-once guarantee. A real
receiver must independently establish scope and settlement before
asserting missing or duplicate effects.


### A settled writer is not proof of a fresh reader snapshot

The [closed native WAL replay](examples/receiver-read-snapshot.py) uses
CPython 3.12.16 and SQLite 3.55.0. A separate reader starts a transaction
and actually reads before the writer changes the fictional row. After
the writer commits or rolls back and all writes stop, the old reader can
still return its earlier state. A new read transaction after settlement
and the original connection after ending its old transaction agree.

| Case | Earlier snapshot after settlement | Fresh current rows | Naive old verdict / fresh verdict |
| --- | --- | --- | --- |
| Insert committed | absent | v2 | no / yes |
| Insert rolled back | absent | absent | no / no |
| Update committed | v1 | v2 | no / yes |
| Update rolled back | v1 | v1 | no / no |
| Delete committed | v2 | absent | yes / no |
| Delete rolled back | v2 | v2 | yes / yes |
| BEGIN but no read before insert commit | v2 | v2 | yes / yes |

The two verdicts are actual HandoffCut receipt-summary evaluations.
Treating old rows as a complete **current-state** export is a deliberately
incorrect counterfactual for the pinned snapshots. It can falsely
accept a deleted row or falsely reject a committed insert/update.
A historical snapshot can still be correct for its own time scope.
The control shows that a deferred BEGIN alone does not necessarily
establish a read snapshot before the first query.

```sh
python examples/receiver-read-snapshot.py
node --test test/receiver-read-snapshot.test.mjs
node cli.mjs audit examples/receiver-read-snapshot-cases.json writerSettled oldReaderState
node cli.mjs audit examples/receiver-read-snapshot-cases.json writerSettled oldReaderState freshReaderState
```

The actual seven-case projection permits at most 4/7 correct decisions
from settled status and old row state; adding the independently observed
fresh state permits 7/7. The test reruns the native SQLite fixtures
twice and verifies every case's facts and receipt verdict.
This is current-state evidence in a closed, local fixture, not proof of
historical exactly-once delivery, transaction freshness on every engine,
or permission to retry a real operation. A live system needs its own
consistent snapshot boundary, independently scoped receiver and
settlement evidence.

### A stale worker can complete the current job without owning it

A scheduler's successful reassignment does not stop an old worker, and a
successful ownership check made before the reassignment does not protect
a later result write. This [native SQLite replay](examples/receiver-generation-fence.py)
uses three independent database connections, one fictional job and a
deterministic, already-authorized takeover from generation 1 (A) to
generation 2 (B). It does not simulate wall-clock expiry or a real cluster.

```sh
python3 -B examples/receiver-generation-fence.py
node --test test/receiver-generation-fence.test.mjs
```

Every case leaves exactly one row marked done; the naive current-row
receipt reports success in all seven. The actual independent settled
observations differ:

| Completion policy and ordering | A rows changed | B rows changed | Result from expected generation? |
| --- | ---: | ---: | --- |
| Blind A write after B completes | 1 | 1 | no |
| A prechecked before takeover, writes after B completes | 1 | 1 | no |
| Atomic generation/state guard, A writes after B completes | 0 | 1 | yes |
| Blind A write after takeover but before B completes | 1 | 0 | no |
| Atomic guard, A writes before B completes | 0 | 1 | yes |
| Current B repeats completion | — | 1 then 0 | yes |
| No takeover, current A completes | 1 | — | yes |

The write guard matches the task, generation, owner and running state
inside the same transaction as the mutation. A zero-row completion is not
silently treated as an applied result. The independent reader verifies
the actual settled result and its producing generation; in the blind
late case, the current job still says owner B/generation 2 although the
artifact came from A/generation 1. The shared receipt evaluator yields
4/7 accepted results under the bound policy versus 7/7 under the naive
policy, for these authored cases only.

This is normal database behavior, not a SQLite defect. A generation guard
does not implement lease expiration, stop a worker, undo prior external
effects or establish exactly-once delivery history. An external receiver
must enforce its own appropriate atomic admission rule; the complete
export in the fixture applies only to the final row in the closed local
store, not to all intermediate writes.

### A consumer-observed terminal is not necessarily a wire-delimited event

[Actual Node and Python SDK clean-EOF replay](examples/SSE-CLEAN-EOF.md)
distinguishes raw frame delimitation from observed completion. Six
fictional streams, 869 chunk partitions per decoder; both SDKs see
properly delimited completion, but only Node exposes the undelimited
terminal at clean EOF. Both retain a separately injected interrupted
read. The result concerns decoder compatibility, not an upstream bug or
a provider-side completion guarantee.

### A terminal event can survive while a preceding Unicode delta is lost

[Native BOM and payload replay](examples/SSE-BOM.md) compares complete
decoded objects across 1,551 byte partitions per decoder. All nine
authored streams expose a terminal in both pinned SDKs. With one initial
UTF-8 BOM, Python sync and async drop the first delta in all 170 layouts;
Node preserves it. A BOM on a field after a heartbeat shows the opposite
disagreement relative to the event-stream reference. Six ordinary Unicode,
line-ending, multiline and comment controls and the double-BOM negative
control agree. The result is offline decoder behavior, not evidence of
live provider failures or an upstream SDK contract.

### Native HTTP framing, drain state and terminal evidence

[Actual loopback HTTP/1.1 replay](examples/HTTP-FRAMING-REPLAY.md):
seven HTTP 200 responses, real HTTPX and Python sized reads, and separate
raw framing controls. A short declared body can appear as a clean
stdlib sized-reading EOF despite a length mismatch. A delimited terminal
can already be visible in HTTPX before the missing terminating chunk
raises; stopping at the terminal hides that later error. The
dependency-free receipt separates explicit evidence for framing,
drainage, status and terminal, without authorizing retries or claiming
provider/business completion.

## Intact streamed text and citation JSON can still link the wrong substring

For Responses `url_citation` only, the
[official streaming reference](https://developers.openai.com/api/reference/resources/responses/streaming-events)
specifies zero-based Unicode code-point positions with an exclusive end
inside the original text part. JavaScript string slicing indexes UTF-16
units; normalizing first can also shift positions.

The [native pinned Node SDK replay](examples/citation-span-replay.mjs)
uses the real OpenAI 7.82.1 raw Responses streaming client and an entirely
in-memory fictional response (one intercepted fetch per replay). Five
output text parts across two fictional item identities all reuse
annotation ordinal zero; 40 events are delivered over each of three
byte chunk sizes (1, 7, 4096). Every received event, original text,
citation and content-part-done snapshot equals the authored fixture.
Yet direct UTF-16 slicing fails on three of five distinct cases,
and NFC-before-code-point-slicing on one. The bounded
[`urlCitationSpan` helper](citation-span.mjs) maps the original offsets
to UTF-16 without normalization and returns the exact intended text
in all 15 observations.

| Original part | Expected link | Direct UTF-16 slice |
| --- | --- | --- |
| AB沪市Z | 沪市 | 沪市 |
| A🐋沪市Z | 沪市 | lone low surrogate + 沪 |
| decomposed e + combining acute + 🐋沪市Z | 沪市 | lone low surrogate + 沪 |
| 👩‍🔬沪市 | 沪市 | 🔬 |
| 甲乙沪市 | 沪市 | 沪市 |

The [optional native Chrome DOM replay](examples/citation-span-browser.py)
also creates actual text nodes and anchors using the same fixture. In
Chrome 151.0.7922.34 all full-part `textContent` values and anchor URLs
match in **both** renderer variants, but three direct anchors bind the
wrong substring. The correct anchor matches in each case. No anchor
is clicked; no external page request is observed.

```sh
node --test test/citation-span.test.mjs
npm install --no-save --ignore-scripts openai@7.82.1
node examples/citation-span-replay.mjs
# Optional Playwright and installed Chrome:
python examples/citation-span-browser.py --browser /path/to/chrome
```

The helper accepts only nonempty well-formed strings/ranges within a
single part, refuses unsupported annotation types and unpaired
surrogates, and does not apply grapheme-boundary rules. It is a substring
utility, not a URL-security policy, renderer, annotation completeness
check or recovery mechanism. The fixture does not emulate a live
provider, validate event ordering beyond the supplied stream, test
terminal responses, or establish concurrent UI visibility. No live
API calls are made. See the [SDK observations](examples/citation-span-observed.json)
and [local DOM observations](examples/citation-span-browser-observed.json).

### Live citation observation and content-part snapshots are different receipts

The [slot receipt](citation-slot-receipt.mjs) compares two separate
collections from the original, independently approved part roster:
`response.output_text.annotation.added` records and
`response.content_part.done` text/annotation snapshots. For this
restricted URL-citation fixture, annotation ordinal zero belongs to
a specific item ID, output index and content index, not a global map.
The [actual native SDK replay](examples/citation-slot-replay.mjs) uses
three identical fictional texts, three distinct URLs and three reused
annotation ordinals. In every control, a global index map collapses
all observed slots into a single key.

| Controlled observation | Live records | Final part snapshots |
| --- | --- | --- |
| Intact | matches | matches |
| Missing live event | different | matches |
| Wrong live URL | different | matches |
| Same slot omitted in both | different | different |
| Missing part snapshot | matches | unknown |
| Repeated identical observation | matches | matches |
| Conflicting live repeat | different | matches |
| Null live annotation | unknown | matches |
| Conflicting part snapshots | matches | different |

All nine in-memory streams pass through the actual pinned Node SDK
7.82.1 at seven-byte boundaries, one intercepted fetch each; all
original text-delta records survive unchanged. Compare the
[frozen observations](examples/citation-slot-observed.json).
Identical repeats are collapsed only as collected evidence; reversing
the supplied record array is a **comparator** check, not reordered
transport validation. Null or absent snapshots are not affirmative
evidence of missing provider output. A match requires known expected
slots, not merely agreement between live and done collections.

```sh
node --test test/citation-slot-receipt.test.mjs
npm install --no-save --ignore-scripts openai@7.82.1
node examples/citation-slot-replay.mjs
```

Counts report matching, missing, conflicting, unknown, extra and changed
slots; snapshots also check original part text. Conflicting or different
evidence takes precedence over unknown when both occur. A null event
alone is unknown; a concrete observation of the same slot may establish
its value, and null records remain separately counted. The trusted
bounded utility refuses unknown/mismatched part identities, duplicate
expected parts, unsupported annotation types, invalid ranges and
excessive work. It compares only URL citation type, span, title and URL
without outputting text or URLs. It is not a terminal-response or live
UI visibility guarantee, event-order validator, real-provider reliability
measurement, or authorized retry mechanism.

### A successful redirected HTTP response is not a receiver receipt

A client that follows redirects can report status 200 for eight different
closed-fixture operations, while the independently observed receiver has
zero, one wrong, one correct, or two committed rows. Run the native
[loopback experiment](examples/http-redirect-receipt.py) with HTTPX 0.28.1:

```sh
python -m pip install httpx==0.28.1 httpcore==1.0.9 h11==0.16.0
python -B examples/http-redirect-receipt.py
```

| Initial request / redirect | Final HTTP status | Last method | Committed effects | Exactly once |
| --- | ---: | --- | ---: | --- |
| Direct | 200 | POST | 1 | yes |
| 301 / 302 / 303 | 200 | GET | 0 | no |
| 307 / 308 | 200 | POST | 1 | yes |
| 307 after gateway already committed | 200 | POST | 2 | no |
| 307 to alternate logical receiver | 200 | POST | 1 | no |
| 307 not followed | 307 | POST (original) | 0 | no |

The gateway-before-redirect case deliberately models two commits of the
same approved operation; the alternate route commits the exact body to
a different logical destination. The input is an invented fixed JSON
body, the intended operation is one matching payload at the approved
receiver, and the fixture separately queries the settled SQLite database
after shutting down its loopback server. All nine verdicts use
HandoffCut's delivery-gate command, with independently matched receiver,
operation, route and payload digest. No real request, credential, service or external
effect is involved. [Recorded evidence](examples/http-redirect-observed.json)
includes the actual request methods and statuses. This is consistent with
the method-preserving distinctions in [RFC 9110 §15.4](https://www.rfc-editor.org/rfc/rfc9110.html#name-redirection-3xx),
not a defect in HTTPX. A 200, or even a preserved POST and body, is not
proof of one final effect; this experiment does not authorize retries or
redirects to unapproved destinations.

#### Verify your own admitted delivery export without dispatching anything

Use the same dependency-free CLI on a local JSON contract and an independent
receiver export. In the approved contract, set the receiver authority, logical
operation and approved target, and the SHA-256 of the exact approved payload.

```json
{"authority":"receiver-eu","operation":"demo-17","target":"approved-inbox","payloadSha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}
```

The receiver export is produced independently from settled business effects,
not from HTTP status, redirect history or client request logs:

```json
{"operation":"demo-17","complete":true,"effects":[{"authority":"receiver-eu","effectId":"1","operation":"demo-17","target":"approved-inbox","payloadSha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}]}
```

```sh
node cli.mjs delivery-gate approved.json receiver.json
node cli.mjs delivery-gate approved.json receiver.json --require-contract-sha256 "$APPROVED_SHA256"
```

The [local package replay](scripts/installed-delivery-gate.py) builds and installs the source tarball offline and compares six source/installed calls (matching, wrong and unknown); it publishes nothing to npm.

The example digest is fictional. Save the real contract independently before
the operation; obtain its exact file hash through a trusted channel. The result
contains the contract hash, coverage declaration, distinct/matching/wrong
counts and exactly-once/at-least-once verdicts. The exit code is 0 only for
exactlyOnce=yes, 1 for no or unknown, and 2 for unavailable or invalid evidence.
The command rejects repeated effect identities with contradictory bindings
(even if both are wrong), duplicate JSON keys, an export scoped to the wrong
operation, and mismatched contract pins. A repeated observation of the same
authority/effect identity with the same binding counts once.

Admission, immutable receiver identities, completeness through a declared
settlement boundary and mapping the logical destination must be provided by
the receiver export. The command cannot infer those from the HTTP client. It
only checks one pre-bound obligation from at most 4,096 records, with exact
strings and SHA-256 comparisons; it emits no raw IDs, targets, payloads or
network requests. Neither an unknown nor a no verdict grants retry authority.

### The final tool name may hide a provider's fragment policy

[OpenAI Node issue #3272](https://github.com/openai/openai-node/issues/3272)
reports split function names on OpenAI-compatible serving backends, and a
comment already identifies the tradeoff between appending fragments and
repeated full identity. This independent offline extension of that report
uses actual openai-node **7.82.1**, interleaves two choices with the same
tool index, checks both terminal events and original arguments, and
compares the native helper to the native raw stream. No calls are
dispatched and no live provider is contacted.

```sh
npm install --no-save --ignore-scripts openai@7.82.1
node examples/openai-tool-name-replay.mjs
node --test test/tool-name-policy.test.mjs
```

| First choice's raw name fields | Independently approved policy/name | Helper final name | Raw name receipt |
| --- | --- | --- | --- |
| get_weather | stable / get_weather | get_weather | match |
| get_, weather | append / get_weather | weather | match |
| get_weather, get_weather | stable / get_weather | get_weather | match |
| get_weather, get_weather | append / get_weatherget_weather | get_weather | match |
| get_weather, get_stock | stable / get_weather | get_stock | reject |
| get_, stock | append / get_weather | stock | reject |

The two repeated-name fixtures have precisely the same input stream,
including the second choice. Both are valid only under their respective
explicitly approved provider policies and names; no algorithm can infer
which interpretation was intended just from those identical bytes.
The actual raw observations preserve the fragments, while the helper
keeps the last reported name. The second choice remains get_time under
both paths. This is not a claim about the official API sending split
names, nor a proposal to weaken immutable tool identity checks.

The dependency-free `nameReview(parts, policy, approved)` function in
[tool-name-policy.mjs](tool-name-policy.mjs) returns false for unknown
policy, changed stable identity, wrong assembled name and unsupported
input. It checks only a bounded ASCII function name for fragments
already independently bound to one call/choice. Use the existing
owner and terminal receipt for this independent binding; neither
receipt is an authorization to execute a tool. [Native observations](examples/openai-tool-name-observed.json)
and the required hosted Linux replay pin the SDK version.

The [actual Python SDK comparison](examples/openai-tool-name-python-replay.py)
uses openai-python 3.76.1 and httpx2 2.18.2 with equivalent mocked SSE frames.
It preserves the split name as get_weather, but concatenates repeated
full names to get_weatherget_weather. Thus switching SDKs alone does not
resolve the stable-versus-append ambiguity. The independently approved
name receipt rejects both deliberately wrong fixtures. [Cross-SDK
observations](examples/openai-tool-name-python-observed.json) are replayed
on Linux and Windows; this is a closed offline fixture, not a claim about
every backend or a proposed upstream patch.


#### Apply the explicit policy in the complete tool-owner receipt

The read-only `tool_owner_receipt.py` command retains the original
single-name identity contract by default. An independently approved call
may now opt in to a named provider policy, for example:

```json
{"choice":0,"tool":0,"id":"call_0","name":"get_weather","name_policy":"append","arguments_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}
```

Use this call in the existing approved plan, with the actual independently
approved argument digest. The explicit stable policy requires every name
observation to equal the approved name; append requires the exact joined
name. Both require a first name, a first call ID, and a bounded ASCII
name. A repeated call ID is still rejected. Omitting name_policy still
rejects repeated identity fields even if equal. An unknown policy is
unavailable, not inferred. Choice/tool ownership, complete finish
evidence and approved argument bytes remain independent conditions.

```sh
python -B tool_owner_receipt.py approved.json events.json --require-plan-sha256 "$APPROVED_SHA256"
python -B examples/tool-owner-name-policy-checks.py
```

The optional exact plan-file hash is checked before reading events.
The new native Python raw-stream fixture executes 14 actual CLI calls
against independently authored plans, accepting four correct explicit
policies and rejecting both wrong names plus default-policy ambiguity.
Additional controls reject a repeated ID, transferred owner, wrong
argument bytes, missing terminal and unknown policies. It retains the
same redacted counts-only output and does not dispatch or authorize tools.
[Recorded results](examples/tool-owner-name-policy-observed.json).

### SDK retry success is not proof of one settled business effect

```sh
python -m pip install openai==3.76.1 httpx2==2.18.2
python -B examples/sdk-retry-settlement.py
```

The real Python SDK's synchronous and asynchronous `chat.completions.create()`
methods exercise a synthetic MockTransport; no provider calls or real credentials.
Every request body is compared to independently declared exact bytes. The mock
receiver writes a fictional SQLite effect before choosing its response, then
an independent connection exports the settled rows after the SDK closes.

| Mock receiver outcome | Caller result | Attempts | Committed effects | Exact once |
| --- | --- | ---: | ---: | --- |
| Direct commit | 200 | 1 | 1 | yes |
| Commit then 500, retry succeeds | 200 | 2 | 2 | no |
| Rollback then 500, retry succeeds | 200 | 2 | 1 | yes |
| Commit then 500, retries disabled | 500 | 1 | 1 | yes |
| Rollback then 500, retries disabled | 500 | 1 | 0 | no |
| Commit then 500, server veto | 500 | 1 | 1 | yes |
| Commit then 429, retry succeeds | 200 | 2 | 2 | no |
| Every attempt commits then 500 | 500 | 3 | 3 | no |
| Explicit key, receiver checks exact replay | 200 | 2 | 1 | yes |

All 18 actual SDK executions (nine per mode) give identical scoped results.
[Observed fixture](examples/sdk-retry-settlement-observed.json) records retry
counts, body equality, key presence, result and independent settlement verdict.
The explicit key control uses a receiver-defined unique key and verifies that
repeated target/payload bytes match; it is not a provider idempotency guarantee.
These are controlled response policies, not a claim that OpenAI commits external
effects under these status codes. No retry, dispatch or business authorization
is inferred from the receipt.

### Stream-open, finish, transport error and receiver settlement are separate

```sh
python -m pip install openai==3.76.1 httpx2==2.18.2
python -B examples/sdk-stream-retry-boundary.py
```

The actual synchronous and asynchronous SDK `chat.completions.create(stream=True)`
methods open a fictional response backed by MockTransport plus a native
SQLite commit/rollback fixture. A synthetic ReadError before response headers
may cause the SDK's normal automatic retry. An injected ReadError during
iteration does not retry in this fixture, even before the first content byte.
Both can surface as the same public SDK APIConnectionError. A separate
`choice-receipt` evaluates observed finish events, and `delivery-gate` reads a
closed receiver export. Neither is inferred from the other.

| Condition | Stream opened | Public error | Attempts | Stop observed | Exact effect |
| --- | --- | --- | ---: | --- | --- |
| Complete | yes | none | 1 | yes | yes |
| Commit before header error, retry | yes | none | 2 | yes | no |
| Rollback before header error, retry | yes | none | 2 | yes | yes |
| Commit before header error, retry disabled | no | APIConnectionError | 1 | no | yes |
| Body error before content | yes | APIConnectionError | 1 | no | yes |
| Body error after content, commit | yes | APIConnectionError | 1 | no | yes |
| Body error after content, rollback | yes | APIConnectionError | 1 | no | no |
| Body error after stop, before DONE | yes | APIConnectionError | 1 | yes | yes |
| Clean EOF without stop | yes | none | 1 | no | yes |
| Fully completed stream, rollback | yes | none | 1 | yes | no |

All 20 actual SDK calls and 24 synthetic transport attempts reproduced the
same ten [observations](examples/sdk-stream-retry-boundary-observed.json)
in both modes. In actual application code, retain stream lifecycle,
finish evidence and independent receiver evidence separately; an error
class alone cannot establish whether a retry is appropriate. These are
controlled transport and fictional receiver policies—not actual OpenAI
service behavior, retry authorization, or guarantees of real side effects.

#### Use the combined stream-settlement gate on your own admitted evidence

```sh
node cli.mjs stream-settlement-gate examples/stream-settlement-approved.json examples/stream-settlement-observed.json examples/stream-settlement-receiver.json
```

The offline command takes three independent inputs:

- **Approved:** a stream obligation with operation, exact request-byte SHA-256
  and independently approved expected choice count, plus the existing receiver
  binding (authority, same operation, target, exact effect-payload digest).
- **Observed stream:** actual operation and request-byte digest, lifecycle
  (`not_opened`, `iteration_failed`, `iteration_returned`, or `not_observed`),
  and ordered observed choice/finish events.
- **Receiver:** a caller-admitted complete or incomplete scoped export of
  independently settled effects, as accepted by `delivery-gate`.

The `matched` verdict requires matching stream binding, returned iteration,
exactly one `stop` per expected choice with no unexpected or post-finish
events, and the receiver's exactly-once `yes`. A successful stream with
missing/duplicate effects and an interrupted stream with correct settlement
remain distinct. Valid mismatches return 1, unavailable/malformed or
contradictory evidence returns 2, verified conjunction returns 0. Optional
`--require-contract-sha256 HEX` checks independently retained exact approved
bytes. Bounded lifecycle labels, counts, digest and verdicts; no raw request or receiver identifiers.
This is an application observation gate, not raw SSE wire-DONE verification,
authentication, effect discovery, retry or dispatch authorization.

The native SDK retry-boundary replay evaluates the combined command from actual
fixture lifecycle, request and receiver observations; only two of ten controls
match (complete; preheader rollback then successful retry). The package smoke
test verifies source and actually local-installed CLI agreement.

#### Optional per-choice exact text acceptance

A clean returned iteration and terminal stop can still lose text. In the
actual public Python OpenAI SDK 3.76.1 / HTTPX2 2.18.2 offline replay, a
legal UTF-8 BOM before the first SSE field loses the first content delta:
six synchronous/asynchronous cases with three byte partitions all return
a stop but miss text. Plain SSE and a control with a BOM embedded after a
comment (not a legal leading BOM) match independently specified text.
This is measured using mocked transport, not a live provider call.

```sh
python -B examples/chat-content-sse-replay.py
```

For independently known/admitted expected text, add `expectedTextSha256`
to the approved stream object: one SHA-256 of the complete UTF-8 text per
expected choice, ordered by choice index. Also supply an explicit
`content` string or null on **every** projected event. The gate concatenates
observed fragments per choice in order, without Unicode normalization.
Lone surrogate halves in assembled text are unavailable, not silently
replaced. Equal content across different fragment boundaries passes.
No raw content is returned. An independently pinned contract is recommended.

The optional `textMatched` and `textMismatchCount` qualify the existing
matched verdict without changing legacy behavior. The 18 actual SDK
controls pass the legacy gate using a fixed fictional admitted receiver;
all six leading-BOM cases fail the opt-in text gate. The receiver fixture
is kept identical solely to isolate the stream boundary. This comparison
requires independently acquired expected text/digests: do not derive them
from the same candidate stream. It does not infer what an arbitrary model
should have said, authenticate the SSE stream or prove wire completion.

#### Generate the expected text digest from an independently captured body

For a bounded, local Chat Completions text-only SSE body (not a candidate
SDK transcript), the new independent projection emits the exact digest
for each requested choice without exposing the body or text:

```sh
node cli.mjs wire-chat-text examples/chat-text-leading-bom.sse 1
# Or supply your independently captured body:
node cli.mjs wire-chat-text captured-body.sse 1
```

Use the returned `expectedTextSha256` array in the combined gate's approved
stream contract. Retain the independent wire SHA-256 and existing approved
request/choice binding as separate evidence. The parser accepts one leading
UTF-8 BOM, CR/LF/CRLF separators, comments and multiline data, requires
a blank-line-delimited `[DONE]` and a single stop per choice, and refuses
invalid UTF-8, mismatched stream IDs, unsupported fields (including tool
deltas, non-null logprobs, usage-only chunks) and incomplete/ambiguous
capture. It ignores no unknown SSE field; this is a deliberately narrow
projection, not a full SSE or API client. A recognized DONE marker in the
supplied capture is not proof of transport authenticity or authorization.

The real mock-SDK experiment above independently projects the ordinary and
legal-BOM bodies to the same intended text hash. The strict wire parser
refuses the malformed embedded-BOM control; the SDK comparison for that
control uses the independently authored expected text. Only the lawful
leading-BOM case has a matching independent wire digest but incorrect
native SDK text in this fixture.

#### Exercise BOM boundaries and decoder reuse independently

```sh
python -B examples/sse-bom-boundary-replay.py
# When testing an independently prepared SDK candidate:
python -B examples/sse-bom-boundary-replay.py --require-fixed
```

The pinned Python SDK 3.76.1 baseline has 228 mismatches over 900 actual
low-level sync/async decoder calls. The eight cases include all two-part
cuts and bytewise cuts of small streams, two consecutive uses of the same
decoder, and selected cuts of a 64 KiB first data field. Ordinary,
double-BOM, post-comment/blank-line BOM and leading-comment controls
retain the expected differences. A local trial on upstream main
`feea9da036222246eecef6fcdd8778c57734be6b` strips exactly one BOM from
the first completed line of each new line decoder; 900/900 pass and all
18 higher-level public SDK controls match expected text. This is
candidate evidence only, not an accepted upstream fix.

The [upstream issue](https://github.com/openai/openai-python/issues/4394)
already has a proposed fix in progress. An [independent reproduction comment](https://github.com/openai/openai-python/issues/4394#issuecomment-8128756039)
records the actual public-API consequence and boundary controls. No
competing PR, live requests, or claim that the real service emits a BOM.

### A returned stream may have emitted incomplete tool-argument done events

[OpenAI Python #4565](https://github.com/openai/openai-python/issues/4565)
describes premature argument completion on interleaved tool calls.
Our independent offline extension uses three argument fragments (including Unicode)
per call, every one-delta-per-chunk order starting with call 0, and two
controls containing both tool indices in a chunk. The actual pinned
OpenAI Python 3.76.1 / HTTPX2 2.18.2 sync and async clients are replayed
with whole-body and one-byte transport splitting.

| Consumer | Native runs | Correct terminal arguments / raw receipt | Final arguments matched |
| --- | ---: | ---: | ---: |
| Raw SDK stream + approved owner receipt | 48 | 48 | not a final-helper observation |
| SDK stream helper | 48 | 8 | 48 |
| Strict function helper | 48 | 8 | 8 (40 JSONDecodeError) |

The controls with grouped tool calls, including a shared boundary chunk,
work. Nine interleavings and a chunk containing the next fragments of
both calls produce incomplete `arguments.done` events. The raw owner
receipt still matches, and the non-strict helper eventually returns the
complete argument objects. A done-event consumer must not infer that the
event and final snapshot are interchangeable.

```sh
python -m pip install openai==3.76.1 httpx2==2.18.2
python -B examples/openai-tool-terminal-replay.py
python -S -B examples/tool-terminal-checks.py
```

[Recorded native results](examples/openai-tool-terminal-observed.json).
The fixture is synthetic, not a claim about the ordering of hosted API
responses. No live request, tool execution or external side effect occurs.

The dependency-free review command checks the same invocation's recorded
raw events and done events against an independently approved one-choice
owner plan (the existing `tool_owner_receipt.py` schema):

```sh
python -S -B tool_terminal_receipt.py approved.json observed.json --require-plan-sha256 APPROVED_HEX
```

The observation JSON has three members: `lifecycle` (either
`iteration_returned` or `aborted`), `raw` (the existing owner receipt's
ordered raw delta and finish observations), and `done` (ordered
`{"tool": 0, "name": "lookup", "arguments": "{\"x\":1}"}` records).
Use only observations from the same independently identified invocation.
It compares exact name and argument bytes via SHA-256, requires exactly
one done event per approved tool, and independently requires the raw
owner/finish receipt. Exit 0 matches, 1 reports differences or an aborted
lifecycle, and 2 is unsupported or unavailable evidence. It emits counts,
not arguments, and does not dispatch or retry tools.

**Scope:** explicitly one requested choice with index 0. The SDK's
high-level done event has no choice index or call ID; a repeated tool index
in another choice cannot safely be attributed from that event alone.
Multi-choice plans are refused rather than guessed. The checker reviews
a completed observation, not event-time authorization or proof of
settlement, API-wire authenticity, or a live response.

### Identical helper done events can hide which choice finished

The high-level Python SDK tool-argument done event has a tool index,
function name and argument text, but no choice index or call ID. In a
native offline two-choice experiment, both choices intentionally use tool
index 0 and exactly the same function name and argument bytes, with
different call IDs. Request selection is independently fixed to choice 0.

| Authored stream | Helper done count | Selected raw receipt | Whole raw receipt |
| --- | ---: | --- | --- |
| Both finished (either order) | 2 | matches | matches |
| Only selected choice finishes | 1 | matches | differs |
| Only sibling choice finishes | 1 (identical projection) | differs | differs |
| Both finish, swapped/duplicated call IDs | 2 (identical projection) | differs | differs |
| Selected wrong finish reason or late fragment | 2 | differs | differs |

All 32 mock requests reproduce across the actual public SDK 3.76.1,
HTTPX2 2.18.2, sync/async and whole-body/bytewise transport. The
selected-only and sibling-only fixtures produce exactly the same ordered
done event digest. Even complete and duplicated-ID streams have the same
done projection. A consumer cannot recover a uniquely selected identity
from that projection alone.

```sh
python -m pip install openai==3.76.1 httpx2==2.18.2
python -B examples/openai-selected-tool-replay.py
python -S -B examples/selected-tool-checks.py
```

[Native observations](examples/openai-selected-tool-observed.json).
For an already bound invocation, use an independently retained contract
`{"selected_choice":0,"plan":{...}}` where plan has the existing approved
choice and call inventory, and an observation
`{"lifecycle":"iteration_returned","raw":[...]}` using the raw SDK
delta/finish schema in the owner receipt.

```sh
python -S -B selected_tool_receipt.py contract.json observed.json --require-contract-sha256 CONTRACT_HEX
```

The command validates the entire input and reports both
`selected_matches` and `whole_stream_matches`. Exit 0 means only the
explicitly selected raw choice matched, 1 its receipt did not match,
and 2 the inputs were invalid or unavailable. It detects a cross-choice
conflict with a selected call ID and refuses unexpected choices or an
aborted observation. A sibling's wrong content or missing finish is not
silently relabeled as whole-stream success.

**This is a post-observation read-only receipt.** It does not choose a
model output, infer ownership from helper events, authorize dispatch
(`dispatch_authorized` is always false), verify the transport marker,
prove receiver settlement or grant retry authority. The synthetic SSE
is not evidence of a live provider's chunk ordering.

#### Cross-SDK control: Node aborts when a sibling finish is absent

The same eight authored histories were also tested with native OpenAI Node
7.82.1 (32 mock requests, helper and raw paths, whole-body and bytewise).
The selected raw receipts were identical to the Python observations,
including the distinct selected-only versus sibling-only result. The
ordered high-level done event digests also matched across SDKs in every
fixture. However, **both** histories with only one choice's finish cause
the Node helper to throw `OpenAIError` after emitting one identical
done event. The Python helper iterator returned for both histories;
this earlier comparison observed iteration, not a call to
`get_final_completion()` on the unfinished choice set.

Consequently switching SDKs cannot establish selected choice ownership from
the unscoped done event, and helper lifecycle behavior cannot be
substituted for the raw owner evidence. A helper-aborted observation never
passes the selected receipt. Both explicitly scoped results are needed
when interpreting diagnostics; a separately sampled raw observation does
not retrospectively change a helper's abort into success.

```sh
npm install --no-save --ignore-scripts openai@7.82.1
node examples/openai-node-selected-tool-replay.mjs
```

The Node replay invokes the standard-library Python receipt CLI locally
(Python command defaults to `python`; set `PYTHON` to the interpreter
path if needed) and compares against the committed native Python results.
[Recorded cross-SDK results](examples/openai-node-selected-tool-observed.json).
No live model calls, execution of tools, or provider behavior assumptions.

### Responses event parsing CPU on two released SDKs

[Native offline comparison](examples/responses-event-cpu/README.md): in our controlled 2,000-event workload, released SDK 3.76.1 used substantially less parser and mock-stream CPU than 3.72.0, with identical selected outputs. The reproducible version comparison does not claim an upstream fix or estimate production costs.

### A typed Responses completion event is not a successful response

[OpenAI Python issue #4036](https://github.com/openai/openai-python/issues/4036)
reports an older concurrent discriminator-cache failure. We did not
reproduce wrong-class decoding in three cold eight-thread processes
on SDK 3.76.1 / Pydantic 2.14.4 with a fictional missing-schema format.
That small check does not establish a fix across configurations.
Run `python -B examples/responses-discriminator-cold.py --threads 8` in
a new process per trial to observe current behavior; this scheduling-sensitive
diagnostic is not an assertion in CI.

A distinct receiver-side boundary remains observable without any race:
the actual OpenAI Python 3.76.1 SDK accepts a
`ResponseCompletedEvent` object in each of six fictional local HTTP
histories, including a different nested response ID, absent nested
status, or nested `in_progress`, `failed` or `incomplete` status.
Sync and async (12 mock transport calls) agree. Only the good completed
history satisfies an independent identity and status receipt. This is
not evidence that the OpenAI service emitted contradictory data, nor
a claim that the SDK must reject them; applications set their own
acceptance boundary.

| Terminal event class | Nested observation | Accepted by local gate |
| --- | --- | --- |
| ResponseCompletedEvent | approved ID, completed | yes |
| ResponseCompletedEvent | different ID, completed | no |
| ResponseCompletedEvent | approved ID, in_progress/failed/incomplete/absent | no |

The conservative [Responses lifecycle receipt](responses_lifecycle_receipt.py)
checks exactly one projected created/completed pair for a separately
approved response ID, expected typed class names, nested Response
shape, strictly increasing sequence and appropriate nested status.
It accepts skipped sequence numbers, because this is a filtered
lifecycle projection, not the entire raw event stream.
Never interpret the receipt as authenticating a class name, the
provider response or receiver side effect; it trusts the observer,
does not check intermediate content/tool dispatch, and deliberately
reports `settlement_proven: false`.

```sh
python -S -B responses_lifecycle_receipt.py approved.json observed.json \
  --require-approved-sha256 APPROVED_HASH
python -S -B examples/responses-lifecycle-checks.py
# With pinned SDK installed:
python -B examples/responses-lifecycle-replay.py
```

The approval is `{"response_id":"..."}`; observations can be projected
from SDK events using the companion `project(event)` function.
Exit 0: scoped match; 1: observation differs; 2: unavailable/invalid
approval or observations. The CLI tests also reject a wrong decoded
class, untyped nested dict, duplicates, missing event and wrong pin.
[Recorded native mock results](examples/responses-lifecycle-observed.json).

### Completed response snapshots can disagree with completed output items

Even after the independent response identity/status gate matches,
the stream's `response.output_item.done` events may disagree with
the output list on `response.completed`. In eight entirely fictional
HTTP fixtures, the actual SDK 3.76.1 (sync and async, 16 calls) produces
a typed completed response with the correct ID and nested completed
status in every case. The scoped output receipt isolates seven distinct
mismatches: omitted final item, reordered output indices, changed
message text, changed function-call owner, changed arguments, an
incomplete final item, or omitted done event.

The [output reconciliation receipt](responses_output_receipt.py)
combines the earlier pinned lifecycle check with two independent
observer projections. For a nonempty output roster of unannotated
assistant text messages and ordinary direct function calls, it checks
done indices, chronological sequence within the lifecycle, exact item
IDs, typed class names, completed status, phase, exact text-part SHA-256,
call IDs/names and raw argument SHA-256 against the final output list.
It rejects duplicate identities; a hash is equality evidence, not
proof of content safety. Unsupported output types, annotated text,
namespaced/async/caller-declared functions are unavailable; it does
not validate citations, argument schema, raw token deltas or tool/receiver
side effects. **No tool calls are authorized or performed.**
The observer is trusted; the SDK transport fixture is not evidence
of contradictory messages from the real service.

```sh
python -S -B responses_output_receipt.py approved.json observed.json \
  --require-approved-sha256 APPROVED_HASH
python -S -B examples/responses-output-checks.py
# Pinned native SDK replay:
python -B examples/responses-output-replay.py
```

The approval has the same `{"response_id":"..."}` shape as the
lifecycle receipt. The provided `observe(events)` projects the
lifecycle, indexed done events and terminal items; other events
must be audited separately. Only the consistent control matches.
Exit 0: scoped reconciliation; 1: disagreement; 2: unavailable
or invalid evidence. [Recorded 16-call native results](examples/responses-output-observed.json).

### Matching final snapshots can still hide missing live fragments

A consumer may use live text/argument deltas to render output or
construct a tool proposal, before the SDK's final snapshots arrive.
Even when both the lifecycle and item.done vs final output receipts
match, those live fragments can disagree with the declared completed
value. The actual Python SDK 3.76.1 decodes nine fictional local
histories in both synchronous and asynchronous modes (18 calls).
All nine match the earlier output receipt; only the complete control
matches the additional exact fragment gate. Eight mismatches:
lost text delta, altered argument fragment, wrong item owner,
wrong content slot, wrong slot.done content, missing slot.done,
late fragment after done, duplicate sequence.

[The fragment receipt](responses_delta_receipt.py) independently
accumulates UTF-8 content from observed text and ordinary direct
function-call argument deltas per exact output/content index and
item ID; compares both the resulting digest and slot.done digest
to the reconciled output item digest; and checks typed projection,
increasing fragment sequence, no sequence collisions with item.done
and lifecycle events, proper item lifecycle, and one slot.done per
expected slot. It allows interleaved separate slots and legitimate
sequence gaps from events not projected. Deliberately conservative:
same limited output scope as above, no annotated text or extra
tool kinds. Other events, wire parsing, model output correctness,
tool argument schema, authorization and receiver effects are
separate boundaries. The observer's raw fragment values remain
local input; the receipt reports reasons, counts and no raw text.

```sh
python -S -B responses_delta_receipt.py approved.json observed.json \
  --require-approved-sha256 APPROVED_HASH
python -S -B examples/responses-delta-checks.py
# Actual SDK mock replay
python -B examples/responses-delta-replay.py
```

The approval is the earlier response ID contract, and
`observe(events)` produces the bounded projection. Exit 0 is
scoped consistency, 1 mismatch and 2 unavailable/invalid evidence.
All fixtures are fictional, not actual service observations; the SDK
can permissively expose this data without any claim of a library bug.
No tool dispatch or API request is made.
[Recorded native outcomes](examples/responses-delta-observed.json).

## Reconcile per-choice logprob sequences, not just final text

[OpenAI Python #4563](https://github.com/openai/openai-python/issues/4563)
describes first-token logprob duplication for later choices. An
independent mock-only experiment extends it to three ordered choices
with actual SDK 3.76.1 sync and async public raw/helper APIs (24
calls, no provider connection). In three later-choice layouts, the raw
token/score sequences contain one record per choice but the helper duplicates the
later choices' first scores. Raw score sums for choices 0 and 1
are −0.8 and −0.5; the helper reports −0.8 and −1.0, reversing their
ordering under a sum-based scorer. The genuine repetition control
must **not** be deduplicated; its two identical records arrived
twice on the raw stream. Three exact layouts pass.

```sh
python -S -B logprob_sequence_receipt.py approved-wire-observation.json final-observation.json --require-approved-sha256 HEX
```

Each observation is `{"choices":[{"index":0,"content":[{"token":"A","bytes":[65],"logprob":-0.5}],"refusal":[]}]}`.
The scope is selected token text, byte sequence and exact decimal
logprob in order, independently for each consecutive indexed choice
and content/refusal channel. A trusted observer must construct the
approved raw projection independently; a hash is not authentication.
Exit 0 exact match, 1 a missing/changed/extra sequence, 2 invalid
or unavailable evidence. Report counts and matching status only, not
token text or scores. No top-alternative checks, raw stream completeness
or model-quality guarantee, and no dispatch. Legitimate duplicate
tokens are preserved. Use the local tool for the recorded handoff
rather than attempting to repair or deduplicate arbitrary scores.

```sh
python -B examples/logprob-sequence-replay.py
python -S -B examples/logprob-sequence-checks.py
```

The native replay requires openai 3.76.1 and httpx2 2.18.2.
[Recorded synthetic native outcomes](examples/logprob-sequence-observed.json).

### Independently qualify the already proposed fix

The [existing contributor candidate](https://github.com/openai/openai-python/issues/4563#issuecomment-8111231422)
excludes logprobs when a later choice snapshot is initialized,
so the common accumulation path adds them once. We independently
reproduce that one-line change in a **temporary copy** of the
installed SDK 3.76.1, leaving the initial-chunk branch and original
installation untouched. No competing upstream patch is proposed.

```sh
python -B examples/logprob-candidate-replay.py
```

Requires the pinned SDK and mock transport dependencies above. The
script checks a unique source anchor, verifies the patched module
hash in a separate process, runs the same six raw/helper sync/async
layouts before and after (48 mock calls), and checks the original
source bytes remain unchanged. Baseline 3/6 layouts exactly
match, candidate 6/6. Raw observations are unchanged; the
sum-based ranking reversal disappears and genuine identical
repeats are still counted twice. These are scoped synthetic
controls, not upstream acceptance or a complete SDK regression
suite. [Recorded outcomes](examples/logprob-candidate-observed.json).

### Retain a compact approval rather than every observed token

```sh
python -S -B logprob_sequence_contract.py capture approved-wire-observation.json --require-source-sha256 SOURCE_HASH --out approved-sequences.json
python -S -B logprob_sequence_contract.py verify approved-sequences.json final-observation.json --require-contract-sha256 CONTRACT_HASH
```

Capture only from an independently approved raw observation, and
retain the resulting contract hash through a trusted separate
channel. Each choice and content/refusal channel records the
ordered sequence digest and count. Length-prefixed canonical
records include exact token bytes and exact decimal scores;
equivalent representations such as `-0.8` and `-0.80` agree
without rounding. A new output is exclusive; a mismatch is
reported without exposing raw tokens or scores. The compact
digest is not reversible compression, encryption, authentication
or proof of actual receiver behavior; predictable token values
could still be guessed. Top alternatives and stream completeness
remain outside the scope.

```sh
python -S -B examples/try-logprob-contract.py
```

No SDK or third-party dependencies. A fictional 10,000-token
observation (420,124 bytes) becomes a 775-byte sequence contract.
Seven actual local CLI comparisons agree with the direct
exact-value receipt: legitimate repeats preserved, extra first
token, deleted genuine repeat, same-count changed score or bytes
and missing choice rejected. A wrong pin and existing output
are refused. [Recorded results](examples/try-logprob-contract-observed.json).

## Unknown or omitted snapshot is not an empty snapshot

Polling and realtime UIs may receive a selected scope identifier
before its data arrives. If an unavailable or temporarily omitted
scope is treated as an observed empty value, reappearing data can
trigger an old or duplicate notification. An actual example is
[Linger #2029](https://github.com/simplexai-labs/linger/issues/2029).
A separately tested fork fix is not an accepted upstream patch;
this independent small receipt generalizes the readiness invariant.

```sh
python -S -B observation_notice_receipt.py approved-trace.json observed-notices.json --require-trace-sha256 HEX
```

The trace explicitly declares each observation as unavailable,
omitted, or present. Only a present scope advances its baseline;
a present scope with `latest:null` is a real empty observation.
The first actual observation of a scope is silent, an eligible
different latest item in the same scope produces one expected
notice, and ineligible observations are still seen. On a changed
scope, the first actual reading is a new baseline. The caller
supplies authoritative eligibility and coverage rather than
inferring delivery or unread state. The separate observed list
records request occurrences with step index, scope and item ID.
The verifier preserves duplicates and order and reports mismatch
step numbers without printing IDs or text.

Example approved trace:
```json
{"steps":[{"scope":"A","state":"omitted"},{"scope":"A","state":"present","latest":"M1","eligible":true},{"scope":"A","state":"present","latest":"M2","eligible":true}]}
```
Expected observed list: `{"notices":[{"step":2,"scope":"A","id":"M2"}]}`.
Exit 0 exact occurrence match, 1 mismatch, 2 malformed or wrong pin.
This is a latest-item policy, not proof of delivery, unseen
intermediate items, real OS banners, or general notification semantics.

```sh
python -S -B examples/try-observation-notice.py
```

Eight named fictional traces invoke the CLI; five altered
occurrence lists are refused (initial stale, duplicate after missing,
swapped order, changed scope and wrong association). 256 additional
generated missing/unavailable layouts are checked in process.
No SDK, notification API, or network. [Recorded outcomes](examples/try-observation-notice-observed.json).

If the producer explicitly provides monotonically increasing revisions
for each scope incarnation, use the optional trace root member
`"revision_policy":"per-scope-monotonic"` and a safe nonnegative
integer `revision` on every present observation. Stale revisions
cannot rewind the latest-item cursor, including earlier empty
snapshots. Equal current revisions must have identical latest ID and
eligibility; conflicts are invalid evidence. Revisions are independent
per scope; they must cover eligibility as well as identity. Unknown
observations do not carry a revision. The first accepted observation
after a scope change remains a silent baseline. Use distinct scope
identifiers for reset/new incarnations. This policy is optional, not
an assertion that Linger has revisioned snapshots, nor a mechanism
to reconstruct missing intermediate events or guarantee delivery.

```sh
python -S -B examples/try-versioned-notice.py
```

Six named stale/reordered snapshot cases and six altered occurrence
lists, seven malformed revision traces, and all 720 permutations
of six distinct revisions are checked against an independent
record-high oracle. [Recorded outcomes](examples/try-versioned-notice-observed.json).

## Cooperative deadline for long-running operation polling

An internal SDK polling helper can accept a late response or continue
well after its intended timeout when it counts only sleeping or
incorrectly updates an elapsed counter. [python-genai #3611](https://github.com/googleapis/python-genai/issues/3611)
is a concrete motivation. We reproduced the exact internal
`t_resolve_operation` helper from google-genai 3.12.0 and the
[checked upstream source](https://github.com/googleapis/python-genai/tree/a758a472b2173203ebfb2983f292a1f1dbac8d11).
The actual module source hashes and outcomes match. No current public
call site was established (only the helper definition appears in the
source search), so these are not claims about a live API or all SDK
operations. In the bounded fake-clock replay, a pending operation hits
an external 70-request guard rather than its 900-second timeout;
19 requests start at or after 900 seconds. A response after the
deadline is returned as success, and the first-response completion
also incurs a needless sleep. With seven-second request durations,
32 requests start at or after the deadline. [Actual helper replay](examples/genai-poll-deadline-replay.py)
and [recorded results](examples/genai-poll-deadline-observed.json) use
no live network or real sleeping.

Use the independent, SDK-free adapter in your own polling loop:

```python
from polling_deadline import poll_until

# Your adapter must enforce the supplied remaining transport budget.
# It returns ("pending" | "done" | "failed", payload).
result = poll_until(fetch, timeout_ns=900_000_000_000)
# result["status"] is done, failed, timeout or attempt_limit.
```

The adapter uses an absolute monotonic deadline, includes request time,
passes the remaining nanoseconds to the caller, caps the next sleep,
and rejects terminal results at or after the deadline. It never
automatically retries exceptions or sends remote cancellations. It
does not preempt blocking transports or guarantee a hard wall-clock
return; the callback must impose transport-level bounds. The returned
trace records timing and status but not payloads. The result can
contain the selected terminal payload; keep private data local.

```sh
python -S -B examples/try-poll-deadline.py
```

Nine named controls and 800 generated fake-clock cases compare
against an independent integer policy. Under the comparable
900-second simulations the new adapter begins zero requests at
or after the deadline and does not sleep after a terminal response.
Slow callbacks and oversleep can still exceed the wall deadline,
but do not qualify late success. [Recorded trial](examples/try-poll-deadline-observed.json).
No upstream PR is claimed; this is a reusable local policy.

### Compare the public OpenAI file and batch polling helpers

[Native vector-store deadlines](examples/OPENAI-VECTOR-POLL-DEADLINE.md):
36 actual SDK calls with a fictional clock and mock HTTP transport. The
file helper's documented cooperative wait may return a late response;
the batch helper has no matching opt-in deadline. A caller-side
remaining-budget adapter and independent trace receipt distinguish
both from strict terminal acceptance. No remote cancellation.

### Compare evolving polling hints across SDKs

[Native hint-evolution study](examples/OPENAI-POLL-HINT-EVOLUTION.md):
24 actual file/batch helper calls across Python sync/async and Node,
96 mock GETs. Python retains the first interval while Node uses each
response in the tested changing-hint cases. Both respect explicit
fixed intervals. A separate pinned-policy receipt verifies the captured
wait sequence, not the provider's policy or actual elapsed time.

### Check a cleanup preview without allowing deletion

[Native Gemini CLI cleanup study](examples/GEMINI-CLEANUP-PREVIEW.md):
ten fictional retention settings replayed on pinned upstream source and
an existing PR head, with filesystem effects intercepted into a roster.
The independent receipt distinguishes disabled-state, exact identities,
operation count and complete observation. It never executes a cleanup
or grants deletion permission.

### Compose a cooperative deadline with a caller-defined minimum wait

[Native retrieval study](examples/OPENAI-POLL-MINIMUM-WAIT.md):
a local deadline alone cannot show that the next request respected an
independently chosen minimum delay. Opt into the adapter's
`minimum_wait_ns` callback for pending responses. A deadline cuts the
wait, not permission to issue another request; an early wake is rechecked.

### Observe cancellation identity across loaded SDK module copies

[Native provider cancellation replay](examples/OPENAI-PROVIDER-CANCELLATION-IDENTITY.md):
32 actual calls on pinned OpenAI Node with CJS/ESM client and provider
combinations. The classifier requires a known trusted abort class and
the exact signal cause, and distinguishes incomplete transport capture
or observed dispatch. It never authorizes retry.

### Separate a fetch callback budget from actual wire attempts

[Native internal-retry study](examples/OPENAI-POLL-WIRE-ATTEMPTS.md):
one logical fetch can dispatch two underlying GETs, even when the
outer controller rejects its late completion. An explicit independent
wire admission mode checks both counts, actual starts, and declared
read-timeout budget. No automatic retries or live API calls.

### Independently review a captured polling deadline

The adapter and its own logging need not be the trusted observer.
A separate receipt accepts a pinned deadline policy and an admitted,
complete sequential transport observation:

```json
{"operation_id":"demo","timeout_ns":10000000000,"max_attempts":20,"require_remaining_budget":true}
```

```json
{"operation_id":"demo","complete":true,"attempts":[{"start_ns":0,"end_ns":1000,"state":"done","remaining_ns":10000000000}],"terminal":{"status":"done","at_ns":1000}}
```

```sh
python -S -B poll_deadline_receipt.py approved.json trace.json --require-contract-sha256 HEX
python -S -B examples/try-poll-deadline-receipt.py
```

All timings are integer nanoseconds relative to one monotonic origin.
The receipt checks operation identity, sequential attempt order,
remaining transport allowance if required, no start at or after
the deadline, no attempt after an observed terminal response, and
whether the reported terminal status qualifies. An end of null is
an unfinished last attempt, not an accepted timeout. A late returned
completion can be correctly rejected as timeout; an early terminal
response cannot silently be discarded. The transport may use a smaller
remaining budget. The caller must establish observation completeness
and exact operation/clock association independently; the receipt does
not verify remote cancellation, monitor a live request, or enforce
transport behavior. Exit 0 means admitted evidence matches this
policy, 1 means mismatch/incomplete, and 2 means unavailable or
invalid evidence. No payloads are required or emitted.

The CLI exercises four matching and ten altered/invalid-coverage
traces, a wrong pin and malformed-input controls; 450 actual adapter
generated traces also match. In the [native helper trace replay](examples/genai-poll-trace-replay.py)
three of four actual SDK fake-clock scenarios fail the admission
policy (including late success); all four independent adapter
observations pass. The first-response sleep is a latency concern,
not rejected by this deadline policy. [Recorded native results](examples/genai-poll-trace-observed.json).

[Async stream connection-release replay](examples/ASYNC-STREAM-RELEASE.md):
closing an outer async generator can return normally without freeing
the actual SDK connection. A local one-slot HTTP pool independently
distinguishes abandonment, explicit SDK close, context-manager close,
and terminal completion; a retained wrapper after a caller break can still
block the next request. Caller `aclosing` and a strict independent receiver
receipt distinguish that failure from prompt release; no live API requests.

### First decoded chunk is not complete file delivery

[OpenAI Python #4558](https://github.com/openai/openai-python/pull/4558)
protects an existing file before the first decoded chunk, not after writing
has begun. The [native boundary replay](examples/openai-gzip-download-replay.py)
executes the exact pinned two sync/async download methods and two helpers
from that open branch (50e8e62) inside released OpenAI 3.76.1 with actual
httpx2 2.18.1 and 2.18.2. It does not treat the branch as shipped.
Mock transport returns HTTP 200 and a clean iterator end with Content-Length
either omitted or exactly equal to the actual encoded body bytes.

| Input | 2.18.1 direct | 2.18.2 direct, chunk 2 | 2.18.2 direct, chunk 8 |
|---|---|---|---|
| Intact gzip of abc | abc | abc | abc |
| Genuine empty gzip | empty | empty | empty |
| Header only (incomplete) | empty, no exception | previous, decoding error | previous, decoding error |
| Last trailer byte missing | abc, no exception | ab, decoding error | previous, decoding error |

All 64 version/chunk/length/async combinations are recorded
([2.18.1](examples/openai-gzip-download-2181.json),
[2.18.2](examples/openai-gzip-download-2182.json)); each also executes a
sibling staging control. Staging plus decoded SHA-256 rejects a wrong
empty body and preserves the previous bytes on strict decoding failure.
But permissive decoding of a missing trailer can produce the full expected
decoded bytes, pass their digest, and still be an invalid gzip delivery.

The separate stdlib [raw gzip receipt](gzip_delivery_receipt.py) verifies
one complete member, end marker/CRC, exact decoded extent and independently
approved decoded digest. It does not decompress to disk, rejects trailing
data or multiple members and bounds both encoded/decoded byte budgets.

```sh
python -S -B -m gzip_delivery_receipt received.gz --require-decoded-sha256 PIN --require-decoded-bytes N
```

Exit 0 = exact complete single-member delivery, 1 = mismatch or malformed
gzip, 2 = invalid/unavailable evidence. It requires access to actual raw
encoded bytes, not only the SDK's decoded stream. This is not a patch to
the SDK, actual TCP framing test, general atomic publication or retry
authorization. All fixtures and original file bytes are fictional.

For the version-specific replay, obtain the exact pinned
`src/openai/_response.py` from [50e8e62](https://github.com/openai/openai-python/blob/50e8e62c09d5d8b6170f3f4245be5a7eb1caadef/src/openai/_response.py)
and run in separate environments with OpenAI 3.76.1 / httpx2 2.18.1
or 2.18.2:
`python -B examples/openai-gzip-download-replay.py response.py`.
`python -S -B examples/gzip-delivery-checks.py` needs no packages.

#### Create a new decoded artifact only after complete verification

If you have the original raw gzip bytes, a separate opt-in command stages
the decoded bytes privately in the destination directory, checks full gzip
integrity and the independently approved decoded size/hash, and reads the
actual staged bytes back before creating the final name:

```sh
python -S -B -m gzip_verified_delivery received.gz --out verified.bin \
  --require-decoded-sha256 PIN --require-decoded-bytes N
```

The output must not exist. The final hard-link creation is a no-replace
operation on supporting local filesystems; a concurrent creator wins
without being overwritten. There is no unsafe fallback when links are
unsupported. The original gzip is not modified, and malformed deliveries
leave no final output. The staging file is cleaned on ordinary completion
or failure; a successful receipt explicitly flags unusual cleanup failure.
This is a trusted settled-directory workflow, not an adversarial filesystem
sandbox, general cross-filesystem replacement or crash-durability promise.

Run the install-free [synthetic publication trial](examples/gzip-verified-delivery-checks.py):
300,000 decoded bytes, seven actual CLI cases, existing destination and
injected competing creator controls, and unsupported-link refusal.
Only intact nonempty and valid empty inputs publish. The
[recorded outcomes](examples/gzip-verified-delivery-observed.json) are
independently checked in CI.

[Audio choice handoff receipt](examples/AUDIO-CHOICE-RECEIPT.md):
check terminal reason, audio and continuation identity, transcript
digest, decoded audio bytes and expiry together. The tool uses only
the independently approved contract and settled output, not provider
requests or playback.

The [offline audio-choice assembler](examples/AUDIO-CHOICE-RECEIPT.md#offline-assembly-for-an-explicitly-captured-stream)
keeps a late expiry update separate from terminal settlement and only
emits complete, approved-choice snapshots; the independent receipt
checks content and identity. Its synthetic fixture validates both
choice orders and 11 split positions.

[Native Node SDK page request receipt](examples/NODE-SDK-PAGE-REQUEST.md):
all five rows can arrive while the later pages' request-ID associations
are absent. The offline comparison checks the independent approved roster,
cursor/terminal and transport-to-consumer page provenance.

### Upload helper failure is not an admission barrier

[OpenAI Python #4568](https://github.com/openai/openai-python/issues/4568)
reports queued uploads continuing after a failed batch helper. The pinned
OpenAI 3.76.1 / httpx2 2.18.2 replay uses only fictional multipart payloads
and an in-process mock HTTP transport. At concurrency 1, 2 and 3, all three
baseline failure cases admit every planned file, including requests after
the caller caught the error; no batch is created. A separate experimental
asyncio adapter prevents further admission after failure and drains cancelled
tasks before returning. All three success and three caller-cancellation
controls pass for both paths. This is not an upstream patch, an API claim,
or evidence that a remote server rolls back an admitted upload.

Run the independent, dependency-free receipt:
```sh
python -S -B upload_lifecycle_receipt.py examples/openai-upload-lifecycle-observed.json examples/upload-lifecycle-contract.json
```
The independently defined roster expects completion or cancellation before
return and no late admission. The native replay requires the pinned SDK:
```sh
python -m pip install openai==3.76.1 httpx2==2.18.2
python -B examples/openai-upload-lifecycle-replay.py
python -S -B examples/upload-lifecycle-checks.py
```

## Verify the exact function-reference update roster

[Native OpenAI Node SDK function-reference replay](examples/OPENAI-FUNCTION-REFERENCE.md):
26 actual stable/beta mock requests, including namespaced identity and
operation substitutions that remain structurally valid.
A read-only pinned reference-roster receipt rejects unexpected identities,
duplicate entries, or wrong operations without authorizing a request.

## Verify completed upload bytes independently

[Native OpenAI ordered upload-part plan](examples/OPENAI-UPLOAD-PART-PLAN.md): actual sync and async HTTPX2 mock traces distinguish identical-size source replacement, wrong chunk sizes and declared byte totals before interpreting completion. An independently approved small immutable snapshot preserves the planned bytes; the receipt checks ordered part identity and digests, not remote storage.

[Native OpenAI completion/readback receipt](examples/OPENAI-UPLOAD-COMPLETION.md): a successful SDK return and a strict validation exception can both mislead callers about receiver delivery. Sixteen mock HTTP trials distinguish raw null, missing, zero, coerced string, identity mismatch and same-length wrong bytes. The receipt requires the independently pinned upload/file identities and exact downloaded bytes; no automatic retry.

## Verify a control-plane roster before interpreting missing bindings

[Native Linger binding-client replay](examples/LINGER-BINDING-ROSTER.md): seven malformed responses imply absent bindings in the baseline projection; a minimal fail-closed envelope keeps them unavailable rather than equating them with an empty roster. No runner actions.

## Distinguish quote candidates from native message identity

[Actual Linger quote matching replay](examples/LINGER-QUOTE-CANDIDATE.md): seven deliberately ambiguous windows and an omitted older target expose the limits of newest text selection. Advisory candidate receipt never authorizes attachment from text alone.

## Verify earlier turns after automatic tool continuation

[Actual Gemini SDK mock-wire replay](examples/GENAI-AFC-TURN-REPLAY.md): all initial requests match; 8 of 12 mixed-dict continuations reorder or merge prior turns in the second request. Explicit typed content matches all 12 controls; no live API. [Try ten local CLI verdicts](examples/GENAI-AFC-TURN-REPLAY.md#try-the-receipt-without-installing-an-sdk) without any SDK or network.

## Opaque replay fields must stay with their intended tool-call turn

[Agents Python #6845](https://github.com/openai/openai-agents-python/issues/6845)
reports loss of a provider replay field when a prior text-only assistant
message is buffered. This independent native replay uses the installed
Agents SDK 0.28.0 converter and only invented opaque field markers;
no generated reasoning, private transcripts, model calls or API requests.
It extends the reporter's example to both named replay fields, two turns,
a replacement item, explicit user boundary, completed prior tool call and
a wrong-model control. The reporter's localized candidate is reconstructed
in memory from the exact source, not installed as a library patch.

| Actual converter | Cases satisfying independent turn-and-field contract |
|---|---:|
| Original SDK | 7/13 |
| Reporter candidate | 13/13 |

Wrong-model and explicit-boundary controls remain cleared. The receipt
does not decide what a provider ought to replay, nor infer a hidden field.
It checks developer-approved **opaque hashes** and ordered tool-call
groups against explicitly captured messages. It rejects extra unowned
fields, changed fields, duplicated IDs, incorrect grouping/order and
missing approved turns. It does not verify tool results, messages with
permitted unowned metadata, provider acceptance, or model quality.

```sh
python -S -B replay_field_receipt.py approved.json captured.json --require-contract-sha256 PIN
```

The approved file has schema `handoffcut.tool-replay-fields.v1` and
`turns`, an array of `{"call_ids":["call-1"],"fields":{"reasoning_content":"SHA256"}}`.
Fields are the exact UTF-8 hashes of approved opaque text values
(or an empty object). The captured file is an array of Chat Completions
message objects. Only results/ordinals are printed, not captured text.
Use trusted local captures and approval records; a hash of a short secret
is not anonymization and should not be published. Exit 0 match, 1 mismatch,
2 invalid evidence. Both files are bounded and duplicate JSON keys refused.

```sh
python -m pip install openai-agents==0.28.0 openai==3.76.1
python -B examples/replay-field-native.py
python -S -B examples/replay-field-checks.py
```

[Recorded thirteen cases](examples/replay-field-native-observed.json).

## Sandbox cleanup intent and independent settlement

[Agents SDK #6886](https://github.com/openai/openai-agents-python/issues/6886)
reports E2B client deletion returning the session without backend cleanup.
This independent replay executes the installed SDK 0.28.0 client,
its actual create/shutdown lifecycle and the reporter's proposed call
to shutdown, using a wholly fictional E2B module and state registry.
No external sandbox, credentials, API requests or resource deletion occur.

Nine cases distinguish a successful pause, successful termination,
exceptions, no-effect false returns, and pause-to-kill fallback.
All 18 original/candidate calls return the same wrapper. The original
satisfies zero of nine declared terminal policies; the candidate
satisfies three of nine, including exactly the case where termination
after failed pause is expressly permitted. Under a pause-only policy,
that same fallback fails even though the resulting sandbox is not running.
The SDK's shutdown is documented as best-effort; these are fixture
outcomes, not verified production billing or provider failures.
`is_running=false` alone cannot distinguish pause from termination.

```sh
python -S -B sandbox_settlement_receipt.py approved.json observed.json --require-contract-sha256 PIN
```

Contract schema `handoffcut.sandbox-settlement.v1`, `resource_id`, and
explicit `allowed_terminal_states` (paused and/or terminated). Observation
contains `resource_id`, `state` (running, paused, terminated, unknown),
and `verified_after_attempt`. The read-only receipt never initiates a
cleanup. It rejects wrong resource, unknown or pre-attempt evidence,
and a terminal state outside the approved policy. Use a trusted
independent observer after the action; the receipt cannot authenticate
a claimed state or infer a provider's actual billing.

```sh
python -m pip install openai-agents==0.28.0 openai==3.76.1
python -B examples/e2b-settlement-replay.py
python -S -B examples/sandbox-settlement-checks.py
```

[Recorded nine paired cases](examples/e2b-settlement-observed.json);
the exact installed SDK source hash is checked before the replay.

## Multipart uploads: validate the fields actually received

[OpenAI Go #1357](https://github.com/openai/openai-go/issues/1357)
reports omitted non-string extras and duplicate known fields. The
[Go native fixture](examples/go-multipart-extra) executes the installed
v4.16.1 AudioTranscriptionNewParams buffered and streaming-writer
marshal methods, then parses the exact multipart bodies with the Go
standard library. Data and file bytes are fictional; no HTTP request,
model, API account or audio transcription is performed.

For each of the two paths, numeric-only and boolean-only extras are
missing, and an extra overriding the known model emits two model
occurrences. Explicit string representations of non-colliding extras
and explicitly setting the known model field produce the desired
fixture values. Across 256 mixed-type serializations in each path,
all non-string fields are missing; observed string subsets can vary
with map iteration. The replay does not require exact frequencies.
This is a deliberately narrow caller-side workaround, not a general
SDK patch or assertion of API-side interpretation.

```sh
python -S -B multipart_field_receipt.py approved.json captured.json --require-contract-sha256 PIN
```

Contract schema `handoffcut.multipart-fields.v1`, with `fields` mapping
names to ordered SHA-256 lists of explicit expected UTF-8 field values,
and `files` mapping names to ordered exact file-content SHA-256 lists.
Capture the receiver's actual ordered value lists and file hashes
independently; the capture has only `fields` (string lists) and `files`
(digest lists). Counts, repeated values and per-name occurrence order
are preserved. Global part ordering, original filenames, media types
and provider semantics are not claimed. The output contains only
mismatch counts; trusted local evidence only, not observer authentication.
Exit 0 match, 1 mismatch, 2 invalid evidence.

```sh
cd examples/go-multipart-extra
go mod download
GOPROXY=off go run -mod=readonly .
# from repository root:
python -S -B examples/multipart-field-checks.py
```

[Recorded native receiver outcomes](examples/go-multipart-extra/observed.json).

## Stream error origin and permission to retry are separate facts

[OpenAI Node #3287](https://github.com/openai/openai-node/issues/3287)
reports a server error in an HTTP 200 stream arriving as APIError with
undefined status rather than InternalServerError. This independent
[actual SDK replay](examples/node-stream-error-origin.mjs) uses
OpenAI Node 7.82.1, a fictional fetch and exactly one attempted request
per case. HTTP 500 yields InternalServerError; the same server_error
inside the stream yields APIError, with the HTTP response still 200 and
error.status absent. A named SSE error behaves likewise.

Eleven scenarios also distinguish a buffered prefix, committed prefix,
unknown effects, missing replay approval, rate-limit signal and unknown
type. The read-only policy accepts six explicitly authorized fictional
retry candidates and rejects five. It does not manufacture HTTP 500
from a stream error or actually repeat any request. A retryable error
signal is not proof that retrying the operation is safe.

```sh
node stream_error_policy.mjs captured-failure.json
```

Supply explicitly captured http_status, error_status (null if absent),
error_type (null if unavailable), phase (http or stream), received_chunks,
committed_chunks, replay_authorized (boolean), and effect_state
(none_confirmed, unknown or committed). A known transient signal only
permits a retry when independently approved, with verified absence of
effects and no committed output. A buffered prefix requires discarding
the buffer before any re-execution. Conflicting type/status and unknown
in-band types refuse. These conditions are caller evidence and policy,
not a method for establishing provider idempotency, billing or remote
effects. Untrusted observations and ambiguous state require review.
Exit 0 policy allows consideration, 1 refuses, 2 malformed evidence.

```sh
npm install --no-save --ignore-scripts openai@7.82.1
node examples/node-stream-error-origin.mjs
node --test examples/stream-error-policy.test.mjs
```

[Recorded native results](examples/node-stream-error-origin-observed.json).

## Tool-call extensions have separate scope and fragment identity

[OpenAI Java #1550](https://github.com/openai/openai-java/issues/1550)
reports tool-call extra properties copied into the nested function.
This native Java 21 replay runs the actual SDK core 5.12.0 JAR
(SHA-256 checked), ObjectMappers, ChatCompletionChunk and
ChatCompletionAccumulator with invented chunks; no model, API or tool
dispatch. Eight histories include the original distinct scope cases, later
extension-bearing fragments, repeated equal values, conflicting values
and two interleaved choices both using tool index zero.

The original SDK matches the plain control, six histories differ and
one conflicting source is independently refused rather than choosing
first/last semantics. Separate extension values with the same key
must remain distinct at the outer call and nested function paths.
In this pinned implementation, later nonconflicting extensions can
also disappear while ordinary function arguments still concatenate.

```sh
python -S -B tool_extension_receipt.py approved-chunks.json final.json --require-chunks-sha256 PIN
```

The approved capture is an array of ChatCompletionChunk objects with
explicit choice/tool indexes, stable call IDs, tool function objects and
terminal choices. The observed capture is a final ChatCompletion
object. The receipt compiles a nonconflicting union of extension values
per choice + call ID + outer/function path; repeated identical values
are accepted, changed values at the same path are unavailable.
Compares typed exact JSON digests for strings, booleans, safe integers,
null, arrays and objects. Floating values are deliberately refused.
Reports only missing/extra/changed slot and property counts. It does
not check ordinary tool names, arguments or dispatch/receiver effects,
or decide merge semantics for a different provider.
Use independently retained trusted input chunks. Exit 0 match,
1 mismatch, 2 unavailable.

```sh
cd examples/java-tool-extensions
mvn -B -DincludeScope=runtime -Dmdep.outputFile=classpath.txt org.apache.maven.plugins:maven-dependency-plugin:3.8.1:build-classpath
java --class-path "$(cat classpath.txt)" AccProbe.java > raw.json
python -B review_probe.py raw.json
```

[Recorded eight receiver-independent results](examples/java-tool-extensions/observed.json).

### Keep fact attribution separate from source occurrence

A speaker and timestamp can match even when repeated text comes from
different message occurrences. [Native Linger helper replay and independent
fact-span receipt](examples/LINGER-FACT-SPAN.md) demonstrates eight invented
chunk cases against exact upstream source, without contacting a model or
database. This is not an upstream fix.

### Check tracing token ownership and context restoration

Actual OpenAI Agents SDK 0.30.0 multi-processor callbacks can leave stale
shared ContextVar state under forward unwind; reversing the **current**
list alone does not pair callbacks after registration changes.
[Ten native controls and the explicit scope receipt](examples/AGENTS-TRACE-SCOPE.md)
separate final-value equality from complete LIFO settlement.

### Keep trust-store loading off an async voice connection

Both actual OpenAI SDK Live and Realtime TLS paths load default trust
on the event loop by default in the local experiment. Explicit prebuilt
or worker-created context retains certificate/hostname verification
without the observed event-loop trust load. [Six native loopback TLS
controls and receipt](examples/OPENAI-TLS-SETUP.md); no model or API.

### Keep independently declared restrictive tool scopes from widening

The [Gemini hook composition receipt](examples/GEMINI-RESTRICTION-RECEIPT.md)
compares the official additive merge method to an explicitly different
intersection policy across 256 fictional set pairs and 16 explicit NONE
controls. It distinguishes ambiguity, overly broad names and safe subsets
without invoking or changing any tools. Not an upstream fix.

### Preserve original events across multiple stream consumers

Actual OpenAI Node 7.82.1 tee branches can share nested event objects.
An in-place synthetic logger edit changes both original audio transcript
records as seen by a late consumer; cloning both branches preserves exact
events and cancellation behavior. [Native seven-request replay and small
copy adapter](examples/tee-isolation/README.md). No live API.

For lossless two-consumer delivery with bounded pending events, the
[explicit bounded fanout](examples/tee-isolation/README.md#optional-bounded-lossless-event-fanout)
holds the fifth source pull while a lagging consumer has four unread
items. Actual SDK replay delivers all 128 events in order after resume
or explicit sibling cancellation. This bounds only the adapter's
queued event count, not the underlying network or process memory.

### Recover a partially admitted upload batch without blindly repeating files

A failure after one accepted upload can leave other admitted requests uncertain.
The [offline upload continuation plan](upload_resume_plan.py) accepts a pinned
operation roster and explicitly complete admission/return evidence. It separates
returned file-ID reuse candidates (verify ownership and payload before use),
inputs not admitted in this observed operation, and inputs requiring
reconciliation. It never uploads, retries or deletes. The native OpenAI Python
3.76.1 mock demonstrates a fictional receiver commit before a cancelled
response: an unreturned ID is not evidence of absence. A missing or incomplete
trace never authorizes continuation.

```sh
python -S upload_resume_plan.py contract.json observation.json --require-contract-sha256 APPROVED_SHA256
python -m pip install openai==3.76.1 httpx2==2.18.2
python examples/openai-upload-resume-replay.py
```

Contract: `{"operation_id":"batch-1","inputs":["one","two"]}`.
Observation: `{"operation_id":"batch-1","complete":true,"events":[{"input":"one","event":"start"},{"input":"one","event":"accepted","file_id":"file-example"}]}`.
Only mark evidence complete after observing all admission paths and settlement;
this is not a server-side idempotency or rollback guarantee. A duplicate file ID
also requires reconciliation unless an external contract supports deduplication.

### Ordered opaque block replay under an explicit scope

[Agents Python #7050](https://github.com/openai/openai-agents-python/issues/7050)
raises a settings-dependent replay issue. A separate experiment with the actual
0.30.0 converter (not LiteLLM or a provider) compares eight synthetic histories
against an explicitly selected current-user-turn, known-model-only boundary.
Disabling block replay matches 5/8; enabling it unconditionally matches 5/8;
the fixture-specific scoped selection matches 8/8. Unconditional replay admits
prior-turn and unknown-model fixture blocks under this particular policy.
This is not a claim that such replay violates provider semantics, nor an SDK fix.

The existing independent [replay-field receipt](replay_field_receipt.py) now
hashes an ordered opaque `thinking_blocks` array without exposing its values.
Its independently approved contract can require exact membership, order and
tool-turn ownership. Object key order is canonicalized, array order is not.
Use invented test records or authorized application captures only; neither
provider routing, model reasoning quality, nor raw-byte JSON equality is proven.

```sh
python -m pip install openai-agents==0.30.0 openai==3.76.1
python examples/thinking-block-scope-replay.py
python -S examples/replay-field-checks.py
```

### Confirm final replies per independently approved destination

[Linger #1522](https://github.com/simplexai-labs/linger/issues/1522) reports
a thread waiting after a reply reached its parent. The reporter has already
tested a candidate; this is separate research, not a duplicate patch.
The pinned actual terminal method from public Linger snapshot
d4a41984ce984932e767746e417cb43b219ecc14 is executed in Node 24 with
fictional state adapters. In seven cases, the broad run status succeeds
for a parent-only reply, one of two targets, and an acknowledgment at
the remaining target. An incomplete or failed lookup also cannot establish
final target delivery. This is the isolated method, not the full run loop
or a live Room.

The separate [destination reply receipt](destination_reply_receipt.py)
checks a pinned run-specific roster, independent complete receiver
observations and exact final-vs-acknowledgment classification. It returns
only counts and missing target ordinals, not identities. Incomplete
coverage remains unverified; no duplicate event identity is accepted.
The observer must independently establish exact destination, finality,
scope and completeness before supplying the evidence.

```sh
python -S -B destination_reply_receipt.py contract.json observed.json --require-contract-sha256 APPROVED_SHA256
```

Contract: `{"run_id":"r","targets":["thread-1","thread-2"]}`.
Observation: `{"run_id":"r","complete":true,"deliveries":[{"id":"event-1","target":"thread-1","kind":"final"}]}`.
Exit 0 matches all requested targets, 1 differs, 2 is unavailable.
This is not an authentication, notification, real delivery or retry guarantee.

### A lost create response is not proof that nothing was created

[OpenAI Python #4574](https://github.com/openai/openai-python/issues/4574)
describes a retry ambiguity. We replay the actual SDK 3.76.1 with HTTPX2
MockTransport, fictional batch creation and separately paginated object
listing. The server is a deliberately non-deduplicating fixture, **not the
real API**. No API credentials, paid jobs or network calls are used.

| Fictional server / SDK condition | POSTs | Returned ID | Receipt |
| --- | ---: | --- | --- |
| First response lost, default retry | 2 | batch-2 | multiple observed |
| First response lost, retries disabled | 1 | none | one observed |
| All responses lost, default retries | 3 | none | multiple observed |
| Request did not commit, retries disabled | 1 | none | none observed |
| Listing has same marker but conflicting input | 1 | none | conflicting intent |
| Listing failed on second page | 1 | none | listing unverified |

The proposed client-side pattern is to retain an independently approved
operation identifier and intended input/endpoint/window, then inspect
matching objects from an independently obtained listing. The marker is
correlation metadata, not a server idempotency key. Even a complete
observed listing is not proof of eventual absence or uniqueness; no
result authorizes retries, reuse, cancellations or paid operations.

- [Actual SDK replay](examples/openai-create-reconcile-replay.py) and
  [recorded results](examples/openai-create-reconcile-observed.json).
- `python -S -B creation_reconcile_receipt.py intent.json listing.json --require-contract-sha256 APPROVED_SHA256`
  reviews pinned local evidence only. Exit 0 means one observed matching
  object, 1 indicates other evidence states, 2 invalid or unpinned input.

### Reconnection does not settle an uncertain tool operation

Inspired by [Agents Python #7053](https://github.com/openai/openai-agents-python/issues/7053),
this independently runs actual Agents SDK 0.30.0 and MCP 2.4.1 against
a local fictional MCP server. The server records an invented operation
in a temporary ledger and exits before returning its response. Old
connection calls fail even after restart; explicit closure and a new
connection restore tool listing and a **different** operation.

The independent ledger contains exactly `before, lost, new-operation`:
the failed `lost` call did execute once. A new connection cannot justify
its replay or claim it never happened. The caller-side
[generation fence](mcp_generation_fence.py) refuses previously admitted
operation IDs and late old-generation results, preserving uncertain work
for reconciliation. It is a serialized in-memory owner, not a persistent
transaction store or an upstream transport patch.

[Actual localhost replay](examples/openai-mcp-generation-replay.py) |
[Recorded result](examples/openai-mcp-generation-observed.json).
No external server, model, credentials or paid service was used.

#### Keeping the transport alive has a separate error-disclosure boundary

The same actual MCP/Agents versions were run in two localhost trials:
SDK default, and an isolated hypothetical adapter that passes MCP's
`keep_open_on_network_error=True`. The latter recovered the next
different operation and tool listing after restart; the down-call was
not repeated in the independently observed fictional ledger.

In that candidate trial, the failed call's exception chain and failed
initial connection's exception group retained an HTTP request with
both an invented authorization-header marker and an invented query
marker. We record **only boolean presence**, not their contents.
[The bounded projection](mcp_failure_projection.py) returns fixed error
categories without formatting exceptions, arguments or requests;
the original exception object is not altered. Applications must avoid
logging or exposing the raw original exception. This experiment is
not an upstream patch, and does not prove all secret-handling paths
or all reconnect combinations safe.

[Replay](examples/openai-mcp-keep-open-replay.py) |
[Recorded comparison](examples/openai-mcp-keep-open-observed.json).

### A successful session branch can still use the wrong parent

[Agents Python #7054](https://github.com/openai/openai-agents-python/issues/7054)
describes an example that forgets to reselect the intended source branch.
Our independent actual AdvancedSQLiteSession 0.30.0 replay adds two
negative controls where the SDK succeeds:

| Fixture branch operation | SDK returned | Prefix count | Independent contract |
| --- | --- | --- | --- |
| Direct from main | yes | 2 | match |
| Explicit sibling from main | yes | 2 | match |
| Old child has no turn 2 | no | 2 | differs |
| Wrong active parent, divergent prefix | yes | 2 | differs |
| Wrong active parent, identical prefix bytes | yes | 2 | differs |

In the last control even the prefix digest agrees. Only independently
observed parent identity distinguishes the intended lineage. The
[receipt](session_branch_receipt.py) binds a pinned source snapshot,
target user turn, child identity, exact ordered prefix and preservation
of the original source. The observer must capture the active branch
and data before/after a serialized operation; this is not an atomic
multi-writer session API or an upstream patch. It never modifies a
session, logs prompt contents or authorizes another operation.

[Native replay](examples/agents-session-branch-replay.py) |
[Recorded fictional cases](examples/agents-session-branch-observed.json).

#### Cooperative ownership protects the capture/create interval

The actual SDK same-handle test deliberately interleaves two tasks:
one captures main, another switches to an identical-content branch,
then the first creates a child. Both the stale parent observation and
the copied bytes match the approval, so an unserialized receipt falsely
passes. An independent just-before-call observation proves the wrong
parent and fails the receipt.

[BranchOwner](session_branch_owner.py) serializes explicit source
selection, capture, admission, and receipt on one cooperative owner.
In the exact same competing-switch scenario the SDK actually creates
from main; the other switch completes only afterward. A cancellation
test also waits for an admitted underlying operation to settle before
admitting a competing request, without assuming rollback or rerunning it.

All users of **that handle** must share the owner; other processes,
separate database handles, and raw SDK calls are outside the guarantee.
Do not share the underlying handle. The approved source digest must be
obtained independently. This is not an upstream patch or multi-writer
database transaction guarantee.

[Native controlled interleave](examples/agents-session-owner-replay.py) |
[Observed result](examples/agents-session-owner-observed.json).

### A staged manifest is not yet a published manifest

[Linger #1905](https://github.com/simplexai-labs/linger/issues/1905)
reports Windows replacement failures in a concurrent Room writer.
The reporter is investigating the upstream cause. This independent
HandoffCut experiment uses a simple native holding-reader control,
not a reproduction of the full Linger writer or proof of its root cause.

A fictional old manifest and independently pinned staged replacement
are used. On POSIX, an already-open reader can still read the old
inode after the path has been replaced. On Windows, a native file
handle intentionally omitting delete-sharing is expected to block
replacement until released. A separate injected denial checks that
the receipt preserves both files and never unlinks the target as a
fallback. Re-admission after a released handle is explicit and
rechecks both pins.

The [single-attempt publication receipt](atomic_publish_receipt.py)
distinguishes published/read-back, blocked/preserved, and uncertain
states. It requires a settled private directory, exclusive writer,
ordinary sibling files and independently approved old/new digests;
it does not authorize retries or certify crash durability, hostile
filesystem concurrency, indexing or remote reader visibility.
[Native tests](test_atomic_publish_receipt.py) run on actual Linux and
Windows hosted runners; until the Windows job succeeds the Windows
outcome is an expected control, not an observed result.

The Python held-reader [actual hosted results](https://github.com/aevumworks/handoffcut/actions/runs/52325887701)
passed on Windows and Linux: Windows reports blocked/preserved, then
published after release; POSIX publishes with the old handle still open.

For Node-based writers we also provide a separate
[bounded publication function](bounded-manifest-publish.mjs): caller
must explicitly select one to five attempts, delay zero to 1000 ms,
and distinct approved old/new byte digests. Retry only permission/busy
codes with verified unchanged old and staged files. Recheck both pins
before every attempt; stop if they changed or became unavailable.
There is no unlink fallback and no retry on an unknown error; the
attempt cap bounds attempt count and inter-attempt delay, **not** the
duration of a blocked OS syscall. Caller must hold the exclusive
writer scope. [Actual Node replay](examples/node-manifest-publish-replay.mjs)
uses a separate native holding-reader process, and independent
controls for exhausted retry and changed prior state; the hosted
matrix pins the reported Node version (26.5.0). This remains our
separate research, not a patch to Linger's writer.

#### The actual Raw helper has a different retry boundary

We inspected the reporter's pinned [Linger source-store revision](https://github.com/simplexai-labs/linger/blob/3a76630f0452e8a4f757342c15fa8255b8cad6b7/apps/node-services/src/memory/search/source-store.ts).
Its atomic-write helper creates a unique temporary file, checks the
directory lock, renames it, then always cleans up the temporary file.
The enclosing writer writes the snapshot first, then manifest, then
prunes superseded snapshots.

The [isolated native helper replay](examples/linger-raw-publication-replay.mjs)
verifies the SHA-256 of the entire pinned source and executes the exact
atomicWrite/isMissing function bodies. Only a fictional lock oracle
and invented files are used. On Linux the manifest switched to the
new snapshot while a reader was open. On Windows the held-reader case
is expected to block the manifest rename while leaving both snapshot
files, the old manifest and **no temporary manifest**. After release,
explicit re-admission creates a new temporary manifest (not a retry
of a path already removed). A second lock-assertion failure must
preserve the published manifest and remove the temporary file.

This is a narrow helper/ordering test, not the complete Raw writer,
the directory lock implementation, the concurrent Room benchmark, or
an established explanation for #1905. Never move retry beyond the
lock scope, and never prune until publication is verified.

#### Fence retries against a discovered lost lease

The independent [lock-fenced replay](examples/linger-lock-fenced-publish-replay.mjs)
runs the pinned Linger [filesystem-lock.ts](https://github.com/simplexai-labs/linger/blob/3a76630f0452e8a4f757342c15fa8255b8cad6b7/apps/node-services/src/memory/filesystem-lock.ts)
AsyncLocalStorage ownership and queue logic, replacing only
proper-lockfile with a fictional lease adapter. A synchronous injected
ownership assertion is checked before every attempt, immediately before
rename, and around read-back. These are injected notification schedules,
not actual heartbeat or cross-process lock tests.

| Notification schedule | Rename attempts | Result |
| --- | ---: | --- |
| Valid ownership, transient denial | 2 | published |
| Compromised during retry delay | 1 | old retained, ownership lost |
| Compromised just after successful rename | 1 | uncertain, new bytes observed outside receipt |

The actual lock wrapper also rejects both compromised cases; the
candidate does not retry, release another owner's lock, or roll back
a completed rename. The assertion cannot prove ownership outside an
established lock scope or before the heartbeat detects loss. These
tests concern explicit fencing only, not a complete upstream repair.
[Recorded comparison](examples/linger-lock-fenced-observed.json).

[Native Linger outbound-page replay](examples/LINGER-OUTBOUND-PAGE.md): 14 malformed truthy responses pass the existing parser; minimal shape preflight preserves three valid controls without authorizing cursor changes.

[Caller-owned upload acknowledgment mapping](examples/OPENAI-VECTOR-ACK-MAPPING.md): 12 native mock SDK invocations preserve or reveal missing exact per-input object IDs when a batch fails after one success, without inferring rollback.

[Actual asyncio vs Trio vector upload effect cut](examples/OPENAI-VECTOR-EFFECT-CUT.md): 32 mock SDK calls distinguish post-return admission from a fictional receiver commit that survives local cancellation. No rollback or retry authorization.

[Actual Agents first-request correction cut](examples/AGENTS-FIRST-REQUEST-STEERING.md): 48 scripted SDK runs all finish cleanly; the first fictional tool can still use stale input. Exact selected message sequence is checked without authorizing dispatch.

[Native SQLite session correction-cut study](examples/AGENTS-SESSION-CORRECTION-CUT.md): 64 SDK runs distinguish saved correction, first-request identity and local argument policy; 24 fictional mismatched effects withheld by the toy wrapper.

For a source-only offline [first-request and selected action receipt](examples/FIRST-ACTION-RECEIPT.md), try `python -S -B examples/try-first-action.py`. Twelve actual CLI verdicts, independently pinned intent and exact raw arguments; no SDK or dispatch.

[Native OpenAI Node timer overflow replay](examples/OPENAI-POLL-INTERVAL-REPLAY.md): 42 public helper calls, 75 mock requests across run/file/batch; long explicit intervals become one millisecond, separate from honored zero. Caller-side fallback avoids overflow but is not equivalent to a requested long wait.

[Explicit bounded long-wait helper](examples/BOUNDED-LONG-WAIT.md): split large finite durations into native-safe intervals, recalculate using monotonic elapsed time, honor cancellation, reject unbounded input. No polling dispatch; this is a separate caller policy, not an upstream fix.

For embedding batches, [native Gemini source replay](examples/EMBEDDING-BATCH-SOURCE.md)
shows that the intended file or ordered inline row roster must be
compared against final wire inputConfig after SDK transformations
and explicit HTTP body overrides. The fake success response is not
a real provider admission.

### Bind a reviewed Git patch to the test report's exact tree

A passed test report from yesterday's tree may be delivered beside today's
patch, even when both files match their approved byte hashes. Verify the
relationship independently before sealing a task:

```sh
python -S -B git_patch_receipt.py /path/to/repo contract.json change.patch report.json --require-contract-sha256 HEX
python -S -B -m unittest test_git_patch_receipt -v
```

The independently pinned contract contains `base_commit` (full Git commit
ID), `result_tree` (full Git tree ID), `patch_sha256`, and
`test_report_sha256`. The report declares `candidate_tree`, `exit_code`, and
`command` (nonempty argument array). The tool replays the patch into a
private index and object store using the local trusted repository's objects;
it compares the resulting tree against both approved identities. No checkout,
source index, source object store, refs, test command, or upstream submission
is modified or executed. It does not prove the report was truthful, that tests
covered the change, or that dirty/untracked test inputs were absent.

The native fixture creates and tests a fictional text/binary change on a
real Git repository, preserves a deliberately dirty checkout and an untracked
file, checks the entire source object store and index, and rejects a
hash-matching successful report describing another tree. Approval of the
receipt can precede [`sealed_task_delivery.py`](sealed_task_delivery.py)
for immutable local task closure; reporting a submitted or merged PR still
requires separate observed upstream evidence.

For the complete local acceptance boundary, `seal_git_delivery.py` captures
exactly `contract.json`, `change.patch`, and `report.json` once; validates the
Git identity relationship from those immutable bytes; and then seals those
same bytes together with one explicit SQLite task close. See
[Git review receipt and local task closure](examples/GIT-REVIEW-DELIVERY.md).

[Native Gemini rewind file-scope replay](examples/gemini-rewind-scope/README.md):
45 real scratch-directory scenarios, 27 undercounted previews and 135 restored
files. The independent approval receipt compares exact file identities, not
just counts or basenames; no edit or revert is authorized by the receipt.

### Use captured SSE bytes as the independent selected-logprob source

For a recorded narrow Chat Completions stream, the dependency-free
receiver can now read data frames directly rather than rely on a
second SDK projection:

```sh
python -S -B wire_logprob_receipt.py recorded.sse final-observation.json --choices 3 --require-wire-sha256 HEX
```

The wire pin is independent; a terminated data event, one stream
identity, exactly one stop per requested choice and a dispatched
DONE marker are required. The check compares selected token text,
byte arrays and exact decimal scores independently by choice and
content/refusal channel, preserving genuine repeats. It does not
authenticate the recording, verify text-to-token correspondence,
top alternatives or support tool calls and other terminal reasons.
Exit 0 scoped exact match, 1 mismatch, 2 unsupported evidence.

In 24 actual OpenAI SDK 3.76.1 mock-only layouts with three choices
and intentional repeated tokens, every final text was correct; the
independent wire parser accepted six exact selected-score sequences
and rejected 18 mismatches (OpenAI Python #4563, already reported).
No request reached an API. Reproduce with the existing pinned SDK
dependencies and `python -B examples/wire-logprob-replay.py`.

## Tool ran, but an invalid Unicode string was never delivered

[Agents SDK #7064](https://github.com/openai/openai-agents-python/issues/7064)
reports a realtime tool output that contains an unpaired surrogate.
An independent loopback WebSocket experiment with Agents SDK 0.30.0,
OpenAI 3.76.1, websockets 17.4 and Pydantic 2.14.4 records seven
fictional outputs. ASCII, Chinese, one actual emoji scalar and literal
backslash-u escape text all execute once, reach the receiver exactly
once, and cause a second response request. A lone high surrogate, lone
low surrogate, and a Python string containing two surrogate code units
all execute once but reach the receiver zero times, emit an error, and
send no second response request before closing the session on the error. The local scripted server is
not actual model inference or audio generation. Tracing is disabled
with a local provider and no external requests are made.

```python
from tool_text_encoding_receipt import inspect_output, review

preflight = inspect_output(tool_output)
# Only if the existing authorization permits sending and preflight is
# sendable_utf8: pass the exact text to the normal transport.
evidence = review(approved_call_id, tool_output, observed_call_id, received_text)
```

The separate standard-library preflight refuses to mark surrogate-bearing
strings sendable, reports bounded offsets, and never replaces, joins,
normalizes or escapes them. Literal escape text is distinct from an
invalid code unit; a real Unicode scalar differs from two Python
surrogate code units. A receiver receipt compares the selected call ID
and exact UTF-8 text identity. It does not establish execution, authorize
retry, authenticate a capture or guarantee the model spoke. A digest
of predictable text may be guessable; no raw text is emitted by the receipt.

```sh
python -S -B -m unittest test_tool_text_encoding_receipt -v
python -B examples/realtime-tool-text-replay.py
```

The native replay independently checks four valid and three invalid
outputs against [recorded local observations](examples/realtime-tool-text-observed.json).
The upstream reporter has a proposed fix; this is a separate useable
preflight, not a competing PR or claim of upstream acceptance.

### An explicitly limited browser preview need not split a Unicode character

JavaScript `slice(0, n)` limits UTF-16 code units, not Unicode characters
or transmitted bytes. In a local native Node 24.24.0 and Agents SDK 0.30.0
bridge test, the fictional string `A🐋B` is sendable in full. Limiting it
to two UTF-16 units naïvely creates a dangling surrogate: the actual
tool executes but the loopback receiver receives no output. A deliberately
requested grapheme-prefix preview `A` under the same two-unit and eight-byte
budgets reaches the receiver exactly once. It is **explicitly partial**,
not delivery of the original complete string.

```js
import {boundedTextPreview, reviewTextPreview} from "handoffcut/bounded-text-preview";

const bounds = {maxUtf16: 2, maxUtf8: 8};
const result = boundedTextPreview("A🐋B", bounds);
// Pass result.preview only when the intended action is explicitly a preview.
const evidence = reviewTextPreview("A🐋B", "A", bounds, result.sourceSha256);
```

This opt-in Node API selects the longest prefix of whole runtime
`Intl.Segmenter` graphemes satisfying both bounds, marks omitted text,
and retains source/preview digests. The receipt checks an independent
source pin and reports whether full text actually arrived. It neither
normalizes nor silently repairs a pre-existing invalid surrogate. The
native `TextEncoder` control demonstrates why replacement is unsafe for
identity: an invalid high surrogate and a real U+FFFD character can encode
to identical bytes. Grapheme rules depend on the recorded Unicode runtime;
no cross-runtime segmentation equivalence, model-token limit, authorization
or automatic retry is claimed. Limits are explicit UTF-16 units and
UTF-8 bytes, not the total surrounding JSON message size.

A local 1,672-budget comparison across nine mixed strings (CJK, emoji,
flags, combining marks, ZWJ, variation selector, CRLF) agrees with a
separate enumerated prefix oracle; naïve UTF-16 slicing produces 14
invalid scalar prefixes. The [actual bridge replay](examples/realtime-preview-bridge-observed.json)
uses only fictional local WebSockets, no live API.

```sh
node --test test/bounded-text-preview.test.mjs
python -B examples/realtime-preview-bridge.py
```

The new subpath was also checked from an actual locally packed and
offline-installed npm tarball, with the existing package entrypoint
still importable. This does not publish or update a registry release.

## A successful conversation export can lose its structured tool evidence

[Gemini CLI #31124](https://github.com/google-gemini/gemini-cli/issues/31124)
reports adjacent tool entries corrupting Markdown fences. We ran its
actual pinned `historyExportUtils.ts` at commit
`65067659da4db7a7f354379b7aa118b3cf2b749a` with Node 24 and five
fictional histories. JSON and Markdown exports both completed in all
five cases. A native CommonMark parser identified:

- sequential calls/responses: all four selected JSON blocks;
- parallel calls/responses: four expected, zero valid blocks (two invalid);
- text immediately before a call: two expected, one valid;
- text immediately after a call: two expected, zero valid;
- text with a blank-line boundary before a call: both valid.

The reporter volunteered a spacing fix; this is an independent
consumer-side receipt, not a competing PR.

```sh
python -m pip install markdown-it-py==4.0.0
python -B markdown_tool_export_receipt.py approved-history.json share.md --require-source-sha256 HEX
```

Using an independently pinned JSON history, this checks exact selected
tool command/response objects and their ordered turn identities through
CommonMark parsed fences, not just text or file existence. It refuses
ambiguous source prose markers, unsupported history part shapes,
unclosed selected fences and duplicate JSON members. Typed comparison
distinguishes booleans from numbers and retains exact parsed decimal
numbers. Reports counts, not raw arguments or results. Exit 0 scoped
identity, 1 mismatch, 2 invalid or unavailable source evidence. This
does not establish that prose or images survived, that tools executed,
or that an arbitrary Markdown document represents a trusted transcript.

Reproduce locally with the pinned public serializer and parser:

```sh
python -B examples/gemini-share-export-replay.py historyExportUtils.ts
python -B -m unittest examples.test_markdown_tool_export_native -v
```

[Recorded native outputs](examples/gemini-share-export-observed.json).

### Request format and parsed result must agree

[Offline native SDK format replay](examples/openai-format-parser/README.md):
24 mocked Responses calls distinguish explicit plain-text parse errors
from successful but incomplete structured projections. The exact-format
and literal-JSON receiver receipt checks the actual wire declaration and
returned parsed object independently.

### Tool history exported as Markdown

[Native Gemini CLI chat export replay](examples/gemini-chat-export/README.md)
checks ordered tool objects against the actual JSON and Markdown files,
including adjacent parallel tools and surrounding text. Machine-readable
history is not established by an export-success message alone.

### Exact old-text preconditions for proposed edits

[Native Gemini fuzzy-edit replay](examples/gemini-fuzzy-edit/README.md)
uses pinned upstream matching logic and independently verifies the
approved source digest, literal old-line content and match-range roster.
A similar-looking candidate is not proof that an intended edit target
exists.

### Usage breakdown acceptance

[Actual SDK usage-detail receipt](docs/USAGE-DETAIL.md): 30 in-memory
SDK requests return text; 26 fail to qualify the selected usage
breakdown. Missing counts stay unavailable, not zero. No billing
or plan-quota claim.

[ACP session outcome acceptance](examples/ACP-SESSION-OUTCOME.md): maintain missing-resource and unrelated failure categories independently.

[Snapshot option selection receipt](examples/SNAPSHOT-OPTION-REVIEW.md): compare backend and origin independently; no snapshot storage claim.

[Streaming upload ownership and allocation study](STREAMING-UPLOAD-FILE.md): a binary-handle context preserves exact file bytes while avoiding eager Path allocation.

[Checkpoint revision publication lane](LINGER-CHECKPOINT-LANE.md): actual pinned source functions under controlled same-target filesystem contention.
