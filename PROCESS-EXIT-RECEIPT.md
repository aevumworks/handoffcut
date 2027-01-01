# Exit observation, wait return and output drain are separate evidence

[CPython #165349](https://github.com/python/cpython/issues/165349)
reports a newer 3.15 wait regression. It has an upstream PR.
Our experiment uses the available older 3.12.16 and 3.13.5 runtimes,
so it does not reproduce or make claims about the new 3.15 behavior.

On Linux, each runtime started 32 tiny invented local child processes
(exit 0/7, with/without pipes, four wait/communicate timeout modes,
two repetitions). Kernel waitid with WNOWAIT confirmed the child
had exited before any application wait or drain attempt; only the
local synthetic child was involved. 28/32 observations completed
their requested wait or drain in each runtime. Four already-exited
piped children per runtime had an initial communicate(0) timeout.
A subsequent bounded communicate verified the same child's exit
and, for piped children, both invented output markers in all cases.
No child was launched again to obtain those outputs.

The receipt does not initiate or control processes. It compares an
independently observed **normal exit code** with a supplied wait
result and separately declared output drain requirement/evidence.

```sh
python -S -B process_exit_receipt.py evidence.json
```

Evidence fields: expected_exit (0…255), wait_status (returned,
timeout or error), returned_exit (integer or null), drain_required
and drain_complete (booleans). Exit 0 means the requested evidence
matches, not that a nonzero child exit succeeded or that unrequested
output was drained. Exit 1 separates initial wait incomplete,
wrong exit code and required output incomplete; exit 2 rejects
invalid evidence. The tool does not schedule retries, infer kernel
state, or verify an arbitrary process's identity. Only trusted
observations about the same child should be supplied.

[3.12](process-exit-312-observed.json) · [3.13](process-exit-313-observed.json).
Replay on Linux with `python process_exit_native.py`.
