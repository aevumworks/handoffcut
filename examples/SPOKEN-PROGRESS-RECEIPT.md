# A generated progress report is not proof of an early spoken update

A live agent may produce a working report while another task is active,
yet its audio could be queued, delayed until task completion, or omitted.
A count of generated reports or audio requests cannot establish that an
independently verified finding reached the audio output before the final
report.

For a closed, fictional trial:

```sh
python examples/spoken-progress-receipt.py examples/spoken-progress-trace.json
```

The sample returns `yes`: the finding is verified at 4 ms, the working
report at 6 ms, and playback onset at 7 ms. A separate task finishes at
10 ms and the final report arrives at 11 ms. These tiny times are
synthetic, not measured model latency.

| Controlled variant of the same trial | Receipt |
| --- | --- |
| Verified report, playback while other task active | yes |
| Audio queued, no playback, complete trace | no |
| Playback after completion | no |
| Playback of unrelated report ID | no |
| Equal timestamp at completion boundary | unknown |
| No independently aligned clock or incomplete negative trace | unknown |

For your own redacted local trial, give the same fields as the example.
Use one common independently aligned monotonic millisecond clock.
`progress_opt_in` is the observed boolean setting or null if unknown;
it is recorded, not inferred. Supply a unique task/finding/report ID in
scope, a trusted verification event, a correlated working report, and
`audio_started` only from independently observed output playback onset.
Do not substitute synthesis, queueing, a server send or an audio-start
request. A separate task must be observed to start before playback and
finish afterward. The receipt requires a strict timestamp chain from
verification to report to playback to final report and reports relative
intervals. Tied times cannot prove strict temporal order.

`complete` and `clock_aligned` are external evidence assertions,
not derived from file shape. Set complete only with independent full
coverage for this trial, including missing or delayed speech. Without
coverage, lack of a witness is unknown. A positive witness does not
prove that the output was intelligible or heard by a human, that a report
was substantively correct, or that any other report was delivered once.
The evaluator reads one local trace and neither calls models nor plays
audio. Exit 0 returns a verdict; exit 2 means malformed/unavailable input.
This is not a test of any real production model or voice agent.

For a before/after evaluation, fix the actual spoken request, Live model,
coordinator model and task before running both versions. Capture independent
playback and tool/event evidence and compare multiple complete trials
under the same rubric. Report the unknown trials separately rather than
counting them as successful or failed. A fictional trace cannot establish
an improvement in actual model behavior.

```sh
python -m unittest discover -s examples -p test_spoken_progress_receipt.py -v
```

## Optional independently bounded timestamp evidence

Even timestamps on an aligned timebase can have uncertainty. Each event
can now carry either its existing exact `"ms": 770`, or an inclusive
integer interval `"earliest_ms": 767, "latest_ms": 773` (not both).
Use only externally justified bounds on the same monotonic timeline,
not guessed tolerances or point estimates treated as guarantees.

For a required strict edge A before B, the latest possible A must be
strictly smaller than the earliest possible B. The source task start
edge remains weak (start no later than verification), as in the exact
evaluator. If a linked witness is not guaranteed, the evaluator checks
whether all its weak edges, including both sides of playback, could
still be satisfied together. If so, return `unknown`; if none could be
satisfied and the trace is complete, aligned and has final evidence,
return `no`. Equal endpoints remain unknown rather than proof of an
early update. A positive interval witness returns inclusive relative
difference bounds, not fabricated exact gaps; exact-only traces retain
their original output shape.

With all other edges incontrovertibly ordered, the following are
illustrations on invented times:

| Playback interval, ms | Other completion interval, ms | Verdict |
| --- | --- | --- |
| 767–773 | 772–776 | unknown |
| 767–773 | 808–812 | yes (35–45 ms separation) |
| 818–822 | 808–812 | no |

The first case would look early using point estimates 770 and 774, but
the possible times overlap. An independent finite integer-enumeration
oracle checked 16,384 interval assignments for the weak-chain
feasibility calculation and also tested overall verdicts on valid
fully linked traces. This is arithmetic verification, not a recording
or a measurement of production speech. Bounds assume independent
interval information; if some timestamps are correlated, this check
does not exploit those correlations. Without independently established
output playback evidence, clock alignment and appropriate coverage,
do not claim audible progress or compare model performance.

An approximate audio-output clock correspondence (for example,
[Web Audio output timestamps](https://www.w3.org/TR/webaudio/#dom-audiocontext-getoutputtimestamp)
when relevant to the actual client) is not itself proof that matching
speech reached a listener or that the report was intelligible. Observe
the matching output on the actual route; distinguish estimation from
measured bounds and keep unknown trials separate.
