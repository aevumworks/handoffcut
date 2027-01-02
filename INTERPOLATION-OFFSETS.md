# Keep error offsets in the original configuration value

[CPython #165373](https://github.com/python/cpython/issues/165373)
reports that BasicInterpolation and ExtendedInterpolation validate a
mutated temporary string during assignment. A preceding escaped marker
or reference can shift the reported error position; legitimate option
names containing repeated interpolation markers can also be rejected.

This opt-in assignment validator scans the original value and
preserves the original Unicode character positions. It recognizes
escaped markers and the selected runtime reference syntax. It leaves
ordinary configparser lookup, option-name transformation, recursion
limits, missing references, section validation, and interpolation
resolution unchanged; acceptance of syntax is not a guarantee of
successful lookup. It does not rewrite or automatically update configs.

```python
import configparser
from interpolation_scan import BasicChecked

cp = configparser.ConfigParser(interpolation=BasicChecked())
cp.add_section("s")
cp.set("s", "%%", "ok")
cp.set("s", "ref", "%(%%)s")
assert cp.get("s", "ref") == "ok"
```

For extended interpolation use ExtendedChecked. A malformed assignment
reports the exact original zero-based Python character index (not UTF-8
byte position). A rejected assignment leaves the previous value intact.

## Actual CPython replay

Two actual native versions, CPython 3.12.16 and 3.13.5, each ran
38 invented assignment cases combining valid references to escaped-marker
names, Unicode prefixes, escaped markers, and malformed suffixes.
Each native assignment stream differs from the independent scanner
on 20 cases: four legitimate values falsely refused and sixteen
incorrect original offsets. The adapter accepts all selected syntactically
valid values, which resolve identically to the actual native
read_string/get path. Invalid controls report the predeclared original
positions. Local code only, no config files edited and no upstream patch.

[3.12 capture](interpolation-312-observed.json) ·
[3.13 capture](interpolation-313-observed.json)

```sh
python -S -B -m unittest test_interpolation_scan
python -S -B interpolation_native.py
```

For existing INI files: [read-only whole-file review](INI-INTERPOLATION-REVIEW.md).
