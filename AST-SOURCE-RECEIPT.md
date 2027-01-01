# Parse-preserving source handoff, without executing code

An automated formatter, code generator or agent handoff can yield valid
Python with a different syntax tree. [CPython #165331](https://github.com/python/cpython/issues/165331)
reports a tuple in a `with` statement losing parentheses on
`ast.unparse`. This matters even for code that was intended only for
analysis and never run.

Two actual runtime replays, CPython 3.12.16 and 3.13.5, each used 56
invented syntax-only controls (sync/async with, seven expression forms,
with/without a binding target and one extra parenthesis pair).
Each runtime has eight unequal trees after native unparse/reparse.
In two of those cases, even the number of with-items stays exactly
one while the context expression changes from Tuple to Name.

```python
with ((ctx,)):
    pass
```

A native unparse may return `with (ctx,): pass` instead. These
examples are parse-only; no statement in any test source is executed.
The original example tuple is not asserted to be a usable runtime
context manager.

[Observed 3.12.16](ast-source-312-observed.json) ·
[Observed 3.13.5](ast-source-313-observed.json).

## Independently check a delivered source file

Use Python 3.10+ and a separately retained approved-file SHA-256:

```sh
python -S -B ast_source_receipt.py approved.py received.py --require-source-sha256 SHA256
python -S -B -m unittest test_ast_source_receipt
```

Both files are parsed as bytes using Python's own source encoding
handling and `type_comments=True`. The read-only receipt compares node
types, declared AST fields, ordered list lengths and exact scalar values
using this interpreter. It emits the first differing field path, node
types or lengths where applicable, not literal values or source text.
It does not compile or run the code. Exit 0: exact compared tree;
1: known tree difference; 2: missing, unparseable, invalid or changed
approved source evidence. Each input is bounded to 1 MiB.

Ordinary comments and formatting are not represented by the AST;
type comments are represented and checked, and type-ignore line
numbers are AST fields. Ordinary AST position attributes are not
compared. Matching trees are not a guarantee of identical runtime
behavior, successful compilation, source layout, comments, policy,
or cross-version parser behavior. Syntax errors are unavailable,
not successful matches. Use a separate byte receipt for exact source
delivery.

Native replays compare against independent `ast.dump` equality of
the parsed structures, with all cases pinned as JSON. Offline tests
also cover formatting-only changes, integer vs bool, changed argument
and body structure, type comments, invalid syntax, digest mismatch,
source encoding, a no-execution sentinel, and 100 nested positive/negative
pairs. The native replay command is `python -S -B ast_source_native.py`.

## Publish only an accepted transformation to a new file

The companion stage command verifies a separately supplied candidate, or
explicitly generates the interpreter's own `ast.unparse` result, then
publishes it only if the approved parse tree is unchanged:

```sh
python -S -B ast_source_stage.py approved.py formatted.py --candidate reviewed.py --require-source-sha256 SHA256
python -S -B ast_source_stage.py approved.py formatted.py --unparse --require-source-sha256 SHA256
```

For either invocation choose a new destination. Exit 0 publishes exactly
the verified candidate bytes; 1 rejects a known AST difference without
creating a file; 2 means evidence or publication is unavailable. The
source and external candidate are never altered. A same-directory
temporary file is verified again before no-clobber hard-link publication;
filesystems without the needed operation refuse rather than overwrite.
A competing file wins and is preserved. No code is executed.
Normal comments, formatting and encoding presentation can intentionally
change in unparse mode; use the byte receipt if exact textual custody
is required.

On each of the two pinned native runtime versions, the stage publishes
48 of the 56 actual unparse results and blocks the eight structural
mismatches. It also checks the fixed captured outputs, byte-identical
readback, bad pin, invalid syntax, existing destinations and a
deterministically simulated competing destination writer.
Tests use only new temporary files.

```sh
python -S -B -m unittest test_ast_source_receipt test_ast_source_stage
```

The native CI pins Ubuntu 24.04 because the official Python Actions
version roster provides both 3.12.16 and 3.13.5 for that runner, while
the latter version is unavailable on Ubuntu 26.04. The original
version-specific recordings and exact comparison are unchanged.
