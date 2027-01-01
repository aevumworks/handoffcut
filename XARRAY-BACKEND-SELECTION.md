# Explicit xarray backend classes avoid unrelated plugin initialization

[xarray #12241](https://github.com/pydata/xarray/issues/12241) reports
unrelated third-party backend imports when selecting an installed engine
by name. The public [open_dataset API](https://docs.xarray.dev/en/stable/generated/xarray.open_dataset.html)
also accepts a known `BackendEntrypoint` subclass. This study compares
these two actual calls in fresh interpreters.

We made one, four, or eight invented backend distributions with
ordinary local entry-point metadata and harmless file-reading classes.
The selected backend read a small invented text file into a Dataset.
There was no installation of fixture distributions, no live service
or private data. Each experiment checked both the actual values and
row coordinates returned by xarray.

| Installed fixture entries | Name selects modules | Known class selects modules |
| --- | ---: | ---: |
| 1 | 1 | 1 |
| 4 | 4 | 1 |
| 8 | 8 | 1 |

Both xarray 2026.9.0 and 2026.12.0 (pandas 3.1.2, NumPy 2.5.5)
showed the same results in twelve fresh processes. These are counts
of imported **fixture** modules, not actual disk I/O, latency,
or a claim that every external backend behaves identically.
All twelve returned `value=[17,18]` and `row=[0,1]`.
No upstream change is claimed.

## Apply to an application with a known backend

When your application already knows its trusted installed backend
class, import that class normally and pass it as `engine` to
`xr.open_dataset`, instead of its entry-point name. The fixture in
the replay demonstrates this route. Do not automatically import a
class from untrusted text or metadata. This does not prevent that
class from importing its own legitimate dependencies.

For an install-free metadata check (assuming the named distribution
is already installed), specify the expected name, exact distribution
metadata spelling and entry point target:

```sh
python -B xarray_backend_selection.py fixture0 --distribution fixture0 --target fixture0:Backend
python -S -B -m unittest test_xarray_backend_selection
```

The first program reads only entry-point metadata visible to the
current Python interpreter; it does not call `load()` or import xarray,
and requires one matching observed entry. Exit 0 matches, 1 missing,
different or ambiguous, 2 unavailable. It does not authenticate a
package, validate its implementation, or certify that an import is safe.
The tests include an actual metadata-only subprocess with an invented
module that would raise an assertion if imported.

To replay the native fixture comparison in a clean disposable
environment (no other third-party xarray backends):

```sh
python -m pip install xarray==2026.12.0 pandas==3.1.2 numpy==2.5.5
python -B xarray_backend_selection_native.py
```

[2026.9.0 capture](xarray-backend-926-observed.json) ·
[2026.12.0 capture](xarray-backend-126-observed.json).
