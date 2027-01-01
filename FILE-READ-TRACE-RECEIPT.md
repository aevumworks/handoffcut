# A test double can return all bytes at the wrong read boundary

[CPython #165314](https://github.com/python/cpython/issues/165314)
reports that `mock_open().readline(size)` may ignore the requested size.
That can make an ordinary file-consumer test exercise a different
sequence of returned chunks than the actual file API.

Native CPython 3.12.16 and 3.13.5 each ran 60 independent scenarios:
six invented text payloads (including multibyte Unicode, CRLF,
no terminal newline and empty content), text versus bytes mode, and
five mixed `read`/`readline` schedules. A temporary actual local file
and the matching `StringIO(newline="")` or `BytesIO` reference
agreed across all 120 scenarios. The native `mock_open` differed
on 35 of 60 scenarios in each version (17 text, 18 binary).

For example, an ordinary `readline(0)` returns no data and leaves
the next call unchanged; the tested mock can give a full line and
change subsequent returns. Comparing only concatenated output or
a total byte count cannot establish equivalent application-visible
read boundaries.

[Recorded Python 3.12](file-read-trace-312-observed.json) ·
[Recorded Python 3.13](file-read-trace-313-observed.json).

## Check a captured ordered trace

Supply the approved decoded text (`newline=""`) or canonical lowercase
hex bytes, plus the ordered requested read sizes. For example:

```json
{"mode":"text","data":"alpha\nbeta\n","operations":[["readline",2],["read",-1]]}
```

The observed result is the ordered return-value list
`["al","pha\nbeta\n"]`. In byte mode each returned chunk is
lowercase hex, including an empty string for no bytes. Sizes count
characters in text mode and bytes in binary mode. Supported operations
are `read` and `readline` with size 0 through 1 MiB or -1 (unbounded).

```sh
python -S -B file_read_trace_receipt.py plan.json actual.json --require-plan-sha256 SHA256
python -S -B -m unittest test_file_read_trace_receipt
```

The independent reference uses a cursor and direct bounded slicing;
text CR, LF and CRLF boundaries are modeled, binary uses LF only.
The report separates the first mismatched return from total units
and call-count equality. The source plan SHA-256 must be retained
independently. Exit 0 matches, 1 differs, 2 invalid/unavailable.
No source files are changed or application code executed by the receipt.
The caller must capture actual return values independently. Bounds:
1 MiB data, 4 MiB JSON per input, 4,096 calls. This is not a general
file mock: no seek, write, decoder state, universal-newline translation,
OS buffering or scheduling, and no claim about other versions.

The native replay `python -S -B file_read_trace_native.py` reruns the
actual mock, real file and memory reference. Separately, on each tested
runtime, 1,200 seeded native memory oracle comparisons verify the
independent cursor model. The fixed native captures preserve the
distinction between count/terminal content and exact boundaries.

## Capture the actual requested method and size

Return-only receipts cannot distinguish a changed request that happens
to return the same content, such as `readline(0)` versus
`readline(99)` after EOF. Use the limited recording wrapper around a
real handle or the explicit native memory fixture; independently
approve the caller's intended operation roster.

```python
from file_read_call_receipt import RecordedReader, review_calls

plan = {"mode":"text","data":"x",
        "operations":[["read",1],["readline",0],["read",-1]]}
with RecordedReader.memory(plan) as reader:
    reader.read(1)
    reader.readline(0)
    reader.read()
assert review_calls(plan, reader.events)["matched"]
```

The actual call records contain method, size, status, and each returned
value (lowercase hex in byte mode). They are not inferred from the
approved plan. The comparator identifies method, requested size,
returned value, underlying error, or call-count difference even if
all observed returns are identical.

For a persisted event list:
```sh
python -S -B file_read_call_receipt.py plan.json events.json --require-plan-sha256 SHA256
python -S -B -m unittest test_file_read_call_receipt
```

The wrapper delegates reads to native StringIO/BytesIO or a supplied
handle, can close it, and records only the two supported read methods.
It is not a general `open()` mock; do not use it for testing other
attributes, writes, seeking, decoder lifetime or concurrency. A caught
unsupported read size makes the whole trace unavailable rather than
silently erasing the operation. Underlying errors are recorded and
re-raised. The wrapper exposes the raw test values only to its caller;
keep any trace of sensitive data local.

The native wrapper tests replay all 60 actual temporary-file cases on
each pinned Python runtime. Memory and actual file call/value traces
match exactly; the tested mock differs in 35 cases per version.
Two extra controls change only the requested method or size after EOF:
the original return-only receipt accepts both, while the new call
receipt distinguishes both. A recorded underlying error and a caught
unsupported read are separate negative controls.
