# Check that a tool's advertised argument names actually bind

A generated input schema and the callback's argument mapping are distinct
handoff boundaries. A required field can be advertised under the intended
public name but still fail to bind to the actual handler.

This independent, offline receipt compares an explicitly approved property
roster, required-field roster and named local probe outcomes to captured
evidence. Property and probe ordering are immaterial; missing or extra
names, changed required membership, missing probes and different string
results are reported separately. Probe outcomes are limited to inert string
returns or rejection, with explicit IDs. The receipt does not invoke any
tool, connect to a server, grant authority, or validate general JSON Schema
constraints.

```sh
python -S -B tool_parameter_receipt.py approved.json observed.json --require-approved-sha256 APPROVED_SHA256
```

Exit 0 means the captured evidence matches, 1 means differences, 2
means unavailable or ambiguous evidence. The capture does not prove
the callback actually ran unless acquired through a trusted test.

## Offline native SDK observations

Inspired by [MCP Python SDK issue #4256](https://github.com/modelcontextprotocol/python-sdk/issues/4256).
The fictional handlers only return a fixed benign string. Four parameter
names (three Pydantic attribute collisions and one ordinary name), four
declaration styles, two local probes each. No HTTP server, model account,
external tools or real side effects.

| SDK | Complete schema + probe agreement | Wrong advertised name roster | Declared input accepted |
|---|---:|---:|---:|
| MCP 1.29.0 | 5/16 | 6/16 | 5/16 |
| MCP 2.4.1 | 10/16 | 6/16 | 10/16 |

Both used Pydantic 2.13.4. In 1.29.0, five additional cases advertise the
approved name but reject its actual probe; 2.4.1 passes those controls.
These are specific fixtures and versions, not an assessment of arbitrary
tools. The independent receipt accepts schema property order changes.

```sh
python -m pip install mcp==2.4.1 pydantic==2.13.4
python -B tool_parameter_native.py
python -S -B -m unittest test_tool_parameter_receipt
```

[1.29.0 capture](tool-parameter-mcp129.json) ·
[2.4.1 capture](tool-parameter-mcp241.json).
