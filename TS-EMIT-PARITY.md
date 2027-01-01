# Incremental TypeScript emit parity

A compiler exit code of zero is not a delivery guarantee. If a type becomes
a runtime class (or the reverse), an outer barrel file can retain stale
JavaScript even though TypeScript reports success.

[TypeScript #65962](https://github.com/microsoft/TypeScript/issues/65962)
describes this class of incremental emit defect. We ran actual TypeScript
5.9.3 and 7.0.2 on 12 invented projects per version: CommonJS and ESM,
one/two/three re-export layers, promotion and demotion. All 24 initial,
incremental and clean compilation sequences returned success. In each
version, eight incremental builds differed from clean JavaScript and
eight runtime observations differed. Clean builds provide the reference.
The controlled runtime check imports only our invented fixtures.

## Read-only acceptance

The independent receipt compares an approved, deterministic **clean build**
JavaScript manifest with the delivered output directory. It checks every
.js/.mjs/.cjs file, reports missing/extra/changed paths, rejects symlink
entries, and never loads the code. The manifest must belong to the same
source and compiler configuration. Other output types, reproducibility of
non-deterministic generators, compiler metadata, and functional correctness
are not assessed.

```sh
python -S ts_emit_parity_receipt.py examples/ts-emit-parity/approved.json examples/ts-emit-parity/incremental --manifest-sha256 4afbaa54f7de084f83bf47305d06fe1bf31bc931378df87e3334d5f66996b9cd
```

Exit 1 for the captured incremental output; substitute `clean` for exit 0.
The actual difference is outer `barrel1.js`. Exit 2 means evidence is
invalid/unavailable. For your own deterministic build, generate a clean
manifest with the Python `snapshot(path)` helper and keep its digest
separate from the incremental output. No files are changed during review.

Reproduce both compilers with `python ts_emit_parity_native.py /path/to/tsc`.
