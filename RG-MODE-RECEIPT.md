# Search results are not a file inventory

A tool wrapper can inadvertently combine an inventory selector and a literal
search selector. [ripgrep #3698](https://github.com/BurntSushi/ripgrep/issues/3698)
describes order-dependent behavior of `--files` and `-l`. We checked actual
Linux release executables 15.2.0 and 16.0.0, both verified against upstream
archive checksums. Four authored disposable directory rosters (partial match,
all match, no match, empty) × six invocation styles × two versions = 48 calls.

Each version: eight inventory/list-then-inventory controls, four compiled
match controls and four compiled no-match controls returned the expected
roster; all four inventory-then-list calls without a pattern failed (status 2).
With a stale query, a subset or no-match fixture appeared to be an incomplete
inventory. In the all-match and empty fixtures, the unintended search returned
the same roster as inventory: output membership alone cannot prove mode.
Both versions behaved alike in this experiment; no older-version inference.

## Explicit, pinned mode

The compiler emits a JSON argument array, never a shell string, and uses one
mode selector. The receipt independently compares exact actual NUL-delimited
stdout and exit status with the approved roster. It refuses unknown native
status, invalid paths, malformed NUL framing and unknown plan fields.

```sh
python -S -B rg_mode_receipt.py rg-mode-demo/approved.json --require-plan-sha256 d098a98a6a65011b15925541002b19a29ec8bff1e634acd6e35b08ebabb3177f args
python -S -B rg_mode_receipt.py rg-mode-demo/approved.json --require-plan-sha256 d098a98a6a65011b15925541002b19a29ec8bff1e634acd6e35b08ebabb3177f review rg-mode-demo/inventory.nul --status 0
python -S -B rg_mode_receipt.py rg-mode-demo/approved.json --require-plan-sha256 d098a98a6a65011b15925541002b19a29ec8bff1e634acd6e35b08ebabb3177f review rg-mode-demo/stale-query.nul --status 0
```

Both files are actual native output from a four-file invented directory
(including a hidden file and a Unicode path); both commands returned 0,
but the second roster omitted two files. The review returns 0 for exact
roster/status, 1 for mismatch, 2 for unavailable. A valid zero-hit result has
status 1 and empty output, not a tooling error. Mode, expected_paths and
(for literal-match only) literal are explicit plan fields. The expected
paths must be independently approved, not copied from the result.

Compiled args select a literal text search or inventory of the explicitly
chosen working directory, including hidden/ignored files; no symlink
following or arbitrary flags are enabled. Do not run against unrelated
directories: choose the intended root explicitly when calling a trusted
ripgrep executable. This receipt itself only reads the plan and saved
stdout, never traverses files, runs commands, decodes file contents or
asserts general regex/ignore/symlink behavior. POSIX relative UTF-8 path
identity only; NUL framing safely distinguishes newline-containing names.

```sh
python -S -B -m unittest test_rg_mode_receipt
python -S -B rg_mode_native.py /absolute/path/to/rg
```

The native capture records every order-independent path roster and status;
CI verifies pinned official Linux archives and replays both.
