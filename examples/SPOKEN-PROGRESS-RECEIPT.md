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
