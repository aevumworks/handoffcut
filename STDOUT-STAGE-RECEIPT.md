# Was stdout already visible before completion?

Agent progress can be delayed by a buffered producer, a receiver waiting
for a newline, or progress appearing only on stderr. The same final
successful stdout does not establish equivalent live visibility.

This is a **passive local evidence format**, not an agent launcher
or a terminal replacement. The synthetic native replay launches only
a disposable invented Python child. It observes actual stdout bytes,
complete newline boundaries and separate stderr events before a common
200 ms observation window closes. After the checkpoint the parent
releases the child via stdin, waits for process exit and drains stdout.

| Source fixture | Before checkpoint | Final stdout |
| --- | --- | --- |
| Flush complete line | raw and line observed | exact |
| Buffered print (declared write attempt) | no stdout observed | exact |
| Flush incomplete line | raw observed, no line | exact |
| Stderr progress only | no stdout, stderr progress | exact |

Three repeats per mode (12 actual child processes) yield identical
final stdout and the four distinct early-stage receipts. The 12
actual CLI evaluations of the captured events also match the
independently reconstructed receipt. [Recorded Linux Python
3.12 replay](stdout-stage-observed.json). These are causal controls
on invented processes, not a latency benchmark or Linger device
test. No claim is made that a general declared attempt without
observed bytes *must* be buffering; transport or scheduling can also
delay observation. Relevant real-world context:
[VS Code issue #302109](https://github.com/microsoft/vscode/issues/302109)
reports terminal output visibility problems, without establishing
the same root cause.

## Use a stable saved trace

```sh
python -S -B stdout_stage_receipt.py trace.json expected.bin --require-expected-sha256 APPROVED_SHA256
python -S -B -m unittest test_stdout_stage_receipt
python -S -B stdout_stage_replay.py
```

The input is a JSON array, in **receiver observation order**, of objects:
- `{"kind":"attempt"}`: explicitly declared producer stdout write attempt
- `{"kind":"stdout","data_hex":"424547494e0a"}`: actual raw bytes
- `{"kind":"stderr_progress"}`: separate observed progress
- `{"kind":"checkpoint"}`: the single independent observation boundary
- `{"kind":"stdout_eof"}`: terminal stdout receiver closure
- `{"kind":"exit","code":0}`: actual process result

Process exit may be observed before final stdout data; accepting
completion requires the independently approved delivered bytes,
observed EOF and zero exit, not necessarily a particular order of
exit versus EOF. Data after EOF, duplicate checkpoints/terminals
and malformed evidence are unavailable. Output includes counts,
hashes and stage/delivery verdicts, not raw private text. Pin the
expected bytes before capture. Exit 0 exact delivery, 1 mismatch,
2 invalid evidence; early-stage classification is reported separately
and does not imply a latency SLO. No network, account or API, and
the checker never launches a command or edits input.
