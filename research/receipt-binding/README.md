# One notification twice, or two notifications once?

A small **synthetic identification experiment**, not a live reliability benchmark.
The question is when a log can distinguish a repeated record from a repeated side
effect. It is *not* whether a human read a message.

Suppose the current run owes version v2 to a thread, not its parent room. Both
exports below say `done`. Everything except the last column agrees.

| World | Run | Destination | Version | Stage | Receiver effect IDs |
|---|---|---|---|---|---|
| A: one effect, duplicated log row | now | thread | v2 | settled | a, a |
| B: two distinct effects | now | thread | v2 | settled | a, b |

Erase the last column. A deterministic judge sees identical inputs, yet only A
satisfies an exactly-once contract. No better prompt recovers that missing bit.
Conversely **if the contract is simply “at least one reached the right place,”
both worlds pass**. A unique receipt ID is not necessary for that weaker question.

## Reproduce

Python 3.10+, standard library, offline. From this directory:

```sh
python3 -B study.py --check
python3 -B -m unittest -v
```

The first command regenerates three JSON files in memory and compares the bytes.
Use `--write` only to intentionally refresh the references. [results.json](results.json)
contains counts, [witnesses.json](witnesses.json) contains paired examples, and
[sensitivity.json](sensitivity.json) varies the goal. No model credentials, external
services, archive downloads or messages are involved.

## The contract and the model

At a fixed deadline the receiver ledger, not the task status, defines success:

1. Exactly one settled effect from this run at the intended destination and
   version, **and no other settled effects from this run**, is `delivered`.
2. Zero such run effects, plus explicit permission for silence and a recorded
   intentional suppression, is `intentional_silence`, **not** delivery.
3. Otherwise the contract is `unmet` at the deadline. This says nothing about a
   later retry. An observed log too weak to decide warrants `unknown`.

The binary closure target combines 1 and 2. Suppression records capture a
decision, not proof that nothing was sent: an independent worker may still act.
A matching effect satisfies 1 even when a suppression decision was logged.
The model is restricted to **one intended effect per run**. A batch workflow
needs per-obligation scoping before this rule applies.

The generator crosses three display states (done, waiting, error) with two
silence permissions and two suppression decisions. Each physical event has 16
possibilities: current/prior run × thread/parent × v2/v1 × settled/queued.
For each combination the ledger is empty, contains a single event, contains
a single event whose record is repeated, or contains two ordered distinct
events. This yields `3 × 2 × 2 × (1 + 16 + 16 + 16²) = 3,468` worlds.
States are crossed deliberately, not sampled from any population.

The oracle counts **physical** effects before duplication or masking; the
fixed evidence rule sees only the projected records. It checks known bad
effects and distinct receiver IDs first, then requires certified completeness
to infer that no other effects exist. A queue entry is not a settlement.
Unknown values are masked across *all* rows, without sorting on the hidden
attribute. There is no fitted decision tree and no hidden label or scenario
name in the rule's input. This study does not test a parser or an existing
library's generalization.

## Results and counterexamples

Complete, certified model ledger. Each count is a generated case, not a rate.

| Binary judge | False close | False rejection | Abstain |
|---|---:|---:|---:|
| Display says done | 883 | 546 | 0 |
| Any settled record | 1,920 | 243 | 0 |
| At least one settled match on run, destination and version | 84 | 507 | 0 |
| Evidence rule | 0 | 0 | 0 |

Of the 396 worlds with a match, **72** also had an off-target or wrong-version
settlement from this run; **12** more doubled the correct effect. Removing
these leaves 312 valid deliveries. The other 507 valid closures were permitted
silences. The ID example above occurs under 12 policy/status combinations:
these are **not** 12 independent discoveries. The complete-ledger result is a
specification check, not independent validation.

For each projection, group identical visible inputs. If a group has (p)
valid and (n) invalid worlds, a forced binary decision makes at least
`min(p, n)` mistakes on that group. Summing gives a *finite-list* lower bound.
A zero-error judge must abstain on every member of a mixed group. This result
does not assume the evidence rule is optimal.

| Projection of the same 3,468 worlds | Views in mixed groups | Minimum forced errors |
|---|---:|---:|
| Status only | 3,468 | 819 |
| Remove status (negative control) | 0 | 0 |
| Remove run | 1,092 | 462 |
| Remove destination | 624 | 312 |
| Remove version | 624 | 312 |
| Remove settlement stage | 1,092 | 462 |
| Remove receiver effect identity | 24 | 12 |
| Remove permission for silence | 1,014 | 507 |
| Remove recorded suppression | 1,014 | 507 |

Ablations establish necessity only **within this field vocabulary and support**.
A trustworthy count or another encoding might separate the same pair.

**Without completeness.** For each world, retain all rows or withhold the last
one and mark both exports uncertified. Empty exports therefore occur twice.
Among 6,936 projected views, 3,024 lie in mixed groups. The rule refutes
1,740 and abstains on 5,196; it confirms **none**. The zero false-close count
here is not a win by itself. Uncertainty can be costly. The pooled and
certificate-masked arms in the JSON concatenate the certified and uncertified
views; they are diagnostics, not extra independent observations.

## Limits, leakage and next step

- The oracle and rule encode the same authored contract. Correctness on these
  constructed worlds is not out-of-sample accuracy. The status control is
  uninformative by construction. Real status may be predictive.
- The receiver must distinguish logical effects, not just job IDs. An export
  marked complete must cover *all destinations* for this run through the
  deadline. Two negative tests deliberately corrupt these assumptions; each
  yields a false close. Do not infer completeness from successful file parsing.
- Bounded event count, binary attributes, trusted observations and simple
  deletion are conveniences. Missingness, redaction and retry chains in actual
  systems can differ. The evidence rule does not exploit the two-event cap.
  This code is a closed-domain experiment, not a production decision system.
- Public reports motivated the questions, not labels or frequency estimates:
  [thread routing](https://github.com/simplexai-labs/linger/issues/1522),
  [terminal vs displayed status](https://github.com/openclaw/openclaw/issues/219898),
  [suppression](https://github.com/NousResearch/hermes-agent/issues/94926),
  [stale state](https://github.com/NousResearch/hermes-agent/issues/134092).
  None qualifies as an independent holdout.

[Next study protocol](HOLDOUT.md). No public release, registration, user-log
access or real-world evaluation is implied by these files.

## Independent runnable controls

- `python3 -B receipt_join_experiment.py` compares unbound field matching,
  one exact matching row, and a trusted cross-record join on six designed
  examples. Removing the join keys makes two opposite outcomes identical.
- `python3 -B sqlite_witness.py` recreates three histories with real SQLite
  commit/rollback and no remote transport: all three producer traces say
  timeout → OK → done, but the receiver has 1, 2 and 1 committed effects.
  `sqlite_witness.json` records the expected output and five invariants.
- `adversarial/` contains a separate 12-case fixture and separate labels.
  These are design controls, not the independent 160-job holdout.

## Development negative control: masking and row order

Run this with the standard-library Python used by the study:

```sh
python3 -B masking_order.py
python3 -B -m unittest -v test_masking_order
```

The synthetic control asks whether discarding a field really makes it
unobservable. Keeping a fixed slot order or sorting **after** masking is
invariant under changes confined to the hidden field. Sorting the original
records first is a deliberately bad control: their relative position
continues to depend on a value the observer was not allowed to see.

On the same 3,468 synthetic views, hiding the run field forces at least 462
wrong answers for any deterministic binary decision rule when only the
allowed fields are visible. Pre-sorting on the full rows lowers the apparent
count to 237; that is spurious extra information. The included test changes
only a hidden field in 1,024 paired inputs. The safe controls produce identical
views; the deliberately bad control reveals 240 changes.

These are synthetic development controls, not held-out jobs or evidence
about a production pipeline. Apply the invariant to the actual adapter
before freezing any blinded analysis. Fixed slot order is appropriate only
if the slot itself is independent of the hidden field.

## Development score accounting

After a prediction table and the independent truth table are sealed and joined,
`score_accounting.py` can check the resulting compact accounting table. Try the
three-row synthetic example from this folder:

```sh
python3 -B score_accounting.py accounting-example.json
```

It reports separate receiver tables. In the sample, the known binary false
closure count is zero, but two records flip delivery and authorized silence.
The third row's truth is unknown. It changes the possible semantic error count
from exactly two to the inclusive range two through three. The tool does not
assume an unknown truth is negative, count abstention as success, or pool
different receivers.

Inputs are a JSON array of `id`, `receiver`, boolean `certified`, `truth`,
and `prediction`. Outcomes are `delivered`, `intentional_silence`, `unmet`,
and `unknown`. Use unique opaque IDs within each receiver. `unknown` in a
prediction is an abstention. The program does not verify certification,
sealed predictions, the join, or the sampling manifest. A missing job must
be accounted for externally; silently leaving rows out invalidates the
comparison. Exact ranges are sensitivity to unknown labels, not confidence
intervals. This is a development aid, not a frozen holdout scorer.

## Reconcile the scheduled set before scoring

`join_manifest.py` accepts four UTF-8 JSON arrays with common keys
`receiver` and `id`. The manifest has just those two keys. The other
three arrays add one field each: `prediction`, `truth`, or boolean
`certified`. Plan, predict, and attest independently. Duplicate IDs within
a receiver and rows outside the planned cohort are errors.

Try a two-job synthetic example from this folder. Use a fresh work directory
for the input files in a real study:

```sh
d=$(mktemp -d)
printf '%s\n' '[{"receiver":"demo","id":"a"},{"receiver":"demo","id":"b"}]' > "$d/plan.json"
printf '%s\n' '[{"receiver":"demo","id":"a","prediction":"delivered"}]' > "$d/pred.json"
python3 -B join_manifest.py seal "$d/plan.json" "$d/pred.json" > "$d/seal.json"
printf '%s\n' '[{"receiver":"demo","id":"a","truth":"delivered"},{"receiver":"demo","id":"b","truth":"unknown"}]' > "$d/truth.json"
printf '%s\n' '[{"receiver":"demo","id":"a","certified":true}]' > "$d/cert.json"
python3 -B join_manifest.py score "$d/plan.json" "$d/pred.json" "$d/truth.json" "$d/cert.json" --seal "$d/seal.json"
```

The coverage table keeps both scheduled jobs: one missing prediction, one
explicitly unknown truth, and one missing certification. Without separate
accounting those absences can be mistaken for abstention or exclusion.

An independent custodian must preserve the commitment before anyone sees
truth. It binds the manifest and predictions **bytes**, not their authors,
time of creation, authority, quality, or the validity of the other panels.
Recreating it after inspecting truth invalidates the blind comparison.
This synthetic CLI is a development aid, not a frozen protocol.

### Seal the eligibility table independently

The certification table chooses which jobs count in certified coverage.
Before truth and predictions are revealed, an independent certifier can run:

```sh
python3 -B join_manifest.py seal-certifications "$d/plan.json" "$d/cert.json" > "$d/cert-seal.json"
```

Use the resulting file with `score ... --certification-seal "$d/cert-seal.json"`.
Changing only the certifications file after that makes scoring fail, even if
all predictions still match. The previous unsealed development command remains
available and explicitly reports `certification_bytes_match_saved_seal: false`.
For a real blind study the custodian must preserve both commitments before
unblinding. A matching file is not evidence that the eligibility assertions
are true or that the underlying receiver exports were independently validated.

The output gives possible confirmation fractions for all jobs and separately
for the certified subset. For a fixed eligibility table, the endpoints cover
all assignments to unresolved ground truth. An undefined fraction is not
zero. These are logical bounds for this cohort, not confidence intervals.

## Runnable file-receiver qualification example

See [the independent JSONL fixture](jsonl-dev/README.md) for a version-aware
receipt export, a cutoff control and a rejection with unchanged row count.
No external services or formal holdout data are used.

### Check the exact per-job observation files

In the development workflow, a certified row may carry the lowercase
`export_sha256` output of the independent observer. Use
`seal-certifications PLAN CERTS --with-exports`, then supply the saved
certification seal and `--check-exports` to the existing `score` command.
For each certified job specify `--export RECEIVER ID FILE` once. Supply none
for uncertified or missing jobs. Use distinct receiver plus job IDs as the
keys, not file position. For example, a two-receiver batch can append:

```sh
python3 -B join_manifest.py score PLAN PREDICTIONS TRUTHS CERTS \
  --seal PREDICTION_SEAL --certification-seal CERTIFICATION_SEAL \
  --check-exports --export r1 shared r1.jsonl --export r2 shared r2.jsonl
```

If a required file is missing or its bytes differ, the command stops before
reading truth. Even reformatting valid JSON changes the bound bytes. The
counts cover only the exact files supplied here; the check does not tell
which file a separate prediction process actually saw. Use the custodian's
preserved commitments and independently validated observations. This is not
production or holdout certification. To run the end-to-end synthetic
example: `python3 -B -m unittest -v test_verify_exports`.
