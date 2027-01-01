# Preserve nullable tool-result row identity in both projections

[MCP Python SDK #4224](https://github.com/modelcontextprotocol/python-sdk/issues/4224)
reports that structured list results preserve a null item but text-only
content may omit it. A text-only consumer cannot safely infer which input
slot was missing. This is ordinary data-contract behavior, not an
instruction to recover, invent or access missing personal data.

The independent receipt compares an approved ordered list of explicit
unique `id` and nullable string `value` against both the actual structured
result and one JSON record per text block. Null, the literal string `null`,
empty strings, Unicode and whitespace remain distinct. A raw positional
string list is not acceptable as a keyed roster, even if its count looks
plausible. Explicit order is part of this narrow contract.

```python
# Return this shape from a tool rather than only positional strings.
rows = [{'id': 'slot-0', 'value': 'alpha'},
        {'id': 'slot-1', 'value': None},
        {'id': 'slot-2', 'value': 'gamma'}]
```

Two actual local SDK releases (1.30.0 and 2.4.1) each ran seven invented
positional-list and keyed-list calls. All structured raw lists retained
their original values; six positional text lists per version were
shortened. All 14 keyed results retained every explicit ID and nullable
value in both projections. Tests use FastMCP's local direct receiver or the
2.x in-process client; no remote server, credentials, model or user data.

```sh
python -S -B nullable_tool_rows.py examples/nullable-tool-rows/approved.json examples/nullable-tool-rows/native-keyed.json --approved-sha256 b0783e03f653e22a93d0ae1615f4a9be5a9227bcea4f9b98b0ba20338d29c7a5
```

Exit 0 for actual native keyed capture; exit 1 for `synthetic-missing.json`
(a deliberately deleted keyed block, not a native keyed SDK failure); exit
2 for `native-positional.json`, which lacks the required explicit IDs.
Structured-content consumers can use the original structured results, but
this checker does not reconstruct missing text slots, infer unprovided
IDs, or assume that a declaration establishes what actually occurred.
Inputs are read-only.

```sh
python -S -B -m unittest test_nullable_tool_rows
python -B nullable_tool_rows_native.py
```

[1.30.0 capture](nullable-tool-130-observed.json), [2.4.1 capture](nullable-tool-241-observed.json).
