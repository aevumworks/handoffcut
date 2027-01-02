# Warning scope: a failed setup is not a completed handoff

A task runner may temporarily collect warnings while importing a dependency or
processing one work item. If filter configuration raises during
`catch_warnings.__enter__`, Python cannot call its corresponding `__exit__`.
An unrelated next step can lose its warnings. See [CPython #165169](https://github.com/python/cpython/issues/165169)
for upstream tracking; this is a local workaround, not an upstream patch.

Use the dependency-free [warning_scope.py](warning_scope.py) helper when
using the ordinary public warnings module in a synchronous task:

```python
from warning_scope import configured_warnings

with configured_warnings(record=True, action="always") as messages:
    # Run one local task.
    ...
```

The helper enters an ordinary scope first, then calls public
`warnings.simplefilter` inside that scope. A configuration exception now
unwinds the entered scope, just like a body exception. Native exception types
are preserved; this is not an alternative filter validator.

## Native experiment

Each of six combinations (three invalid action/line parameters × recording
off/on) is executed in a fresh Python subprocess per approach. A separately
entered outer recording scope observes the next warning; filter object
identity is an additional observable, not a proof of contextual state.

| Runtime | Native filter identity changed | Native outer sentinels lost | Staged failures |
|---|---:|---:|---:|
| [3.12.16](examples/warning-scope/python312.json) | 6/6 | 0/6 | 0/6 |
| [3.13.5](examples/warning-scope/python313.json) | 6/6 | 0/6 | 0/6 |
| [3.15.3 global](examples/warning-scope/python315-global.json) | 6/6 | 3/6 | 0/6 |
| [3.15.3 context-aware](examples/warning-scope/python315-context.json) | 0/6 | 3/6 | 0/6 |

Linux, 48 actual child processes across four runtime configurations.
In context-aware mode the global filter attribute can remain identical even
when the next warning disappears. The outer warning observation catches
what that identity check misses. Valid recording/non-recording, normal and
exception exits, append ordering and error-type parity also have controls.

```sh
python -S -B -m unittest test_warning_scope -v
python -S -B examples/warning_scope_replay.py
# Python 3.15 only:
python3.15 -X context_aware_warnings=1 -S -B examples/warning_scope_replay.py
```

Run with normal assertion handling; some older CPython versions use assertions
to validate filter inputs. This helper does not promise thread isolation for
global-warning configurations, alter warning filters elsewhere, patch the
stdlib, support alternate warning modules, or guarantee delivery from other
logging systems. No model, service, or network access is involved.
