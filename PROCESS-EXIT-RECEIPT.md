# Exit observation, wait return and output drain are separate evidence

[CPython #165349](https://github.com/python/cpython/issues/165349)
reports a 3.15 wait regression. It has an upstream PR.
The same experiment now reproduces it on CPython 3.15.3,
in addition to the older 3.12.16 and 3.13.5 controls.

On Linux, each runtime started 32 tiny invented local child processes
(exit 0/7, with/without pipes, four wait/communicate timeout modes,
two repetitions). Kernel waitid with WNOWAIT confirmed the child
had exited before any application wait or drain attempt; only the
local synthetic child was involved.

| CPython | Initial wait/drain complete | Negative wait timeout | No-pipe communicate(0) timeout | Piped communicate(0) timeout |
|---|---:|---:|---:|---:|
| 3.12.16 | 28/32 | 0/8 | 0/4 | 4/4 |
| 3.13.5 | 28/32 | 0/8 | 0/4 | 4/4 |
| 3.15.3 | 16/32 | 8/8 | 4/4 | 4/4 |

A timeout here is not evidence the child is running: all 96 child
exits were observed independently before the API call. In 3.15.3,
12 additional initially incomplete observations reproduce the reported regression.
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

[3.12](process-exit-312-observed.json) · [3.13](process-exit-313-observed.json) · [3.15](process-exit-315-observed.json).
Replay on Linux with `python process_exit_native.py`.
