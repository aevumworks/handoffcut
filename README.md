# HandoffCut

**What must survive an agent's context reset?** Two tasks both say “Resume”. One user paused the work. The other wants it finished. A reader seeing only that one word must get something wrong.

[**Open the interactive lab**](https://aevumworks.github.io/handoffcut/) · [v0.1.0 archive HTML](https://github.com/aevumworks/handoffcut/releases/download/v0.1.0/handoffcut.html) · [中文说明](README.zh-CN.md) · [Study and reproducibility](study/README.md)

HandoffCut finds histories that look identical but require incompatible actions. It gives you the conflicting records, computes the cheapest fields to retain, and builds a question tree for when you can retrieve facts on demand. The browser lab and CLI share the same solver. No model, server or package installation is required.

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

`unknown` means you need more receiver evidence. `no` means the contract does not hold given that evidence and your coverage assertion. Neither is a retry recommendation; `yes` does not grant authorization. The output contains only verdicts. Exit `0` means a valid verdict (including `no` or `unknown`); exit `2` means bad input. Use `-` to read JSON from stdin. The command accepts up to 1,500,000 UTF-8 bytes and 4,096 observations. Nothing is uploaded or delivered. [Definitions and trust boundary](study/receipt-summary/README.md).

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

The exact solver targets small contracts. It accepts up to 4,096 rows, 10 candidate fields and 64 choices per row. Joint search permits 16 interacting trials after forced losses and consistent groups are removed. Search can take exponential time. Split genuinely independent domains or reduce the candidate set. The browser limits imports to 1.5 MB.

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
and a 500,000-byte local JSON file. Accepted non-null finish reasons are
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
