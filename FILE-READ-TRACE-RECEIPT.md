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
