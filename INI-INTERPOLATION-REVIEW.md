# Review an existing INI without evaluating a model or editing the file

The [configuration assignment adapter](INTERPOLATION-OFFSETS.md)
preserves offsets when setting individual values. This read-only
whole-file checker uses actual configparser to read a pinned UTF-8
INI and review every effective DEFAULT/section option under an
explicit basic or extended interpolation profile. It distinguishes
invalid original raw-value syntax from a lookup failure (missing
references or interpolation depth) without printing the raw or
resolved values. Offsets refer to the effective raw value, not the
original file's byte or line locations. Inherited defaults can appear
in multiple section reports.

```sh
python -S -B ini_interpolation_review.py settings.ini --mode basic --source-sha256 APPROVED_DIGEST
```

Exit 0 all effective selected options resolve; 1 syntax/lookup
differences; 2 unavailable/malformed/stale input. Only Python
configparser's default option syntax, UTF-8, up to 1 MiB and 4,096
effective options; no environment variable expansion, custom
interpolation semantics or external includes. Never writes the file.
The tests cover literal marker names, inherited defaults, missing
references, cross-section references, cycles, and original offsets.

```sh
python -S -B -m unittest test_ini_interpolation_review test_interpolation_scan
```
