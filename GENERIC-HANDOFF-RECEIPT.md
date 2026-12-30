# A validated subclass can lose fields in two different handoff stages

[Pydantic #14568](https://github.com/pydantic/pydantic/issues/14568)
describes nested generic validation with different TypeVar identities.
A related but independent boundary is serialization: preserving the
original subclass object does not imply its subclass fields are included
in the outer model's ordinary dump.

Native Pydantic 2.13.4 and 2.14.4. The controlled fixture uses two primitive
bounds (int and str), three extra policies (ignore, allow, forbid), four
outer generic forms, and four synthetic subclass objects per combination.
Per release, 96 actual model validations:

| Outer form | Cases | Rejected | Same instance | Runtime fields preserved | Ordinary dump preserves fields |
|---|---:|---:|---:|---:|---:|
| Shared type variable | 24 | 0 | 24 | 24 | 0 |
| Separate type variable | 24 | 8 | 0 | 8 | 8 |
| Shared explicitly parameterized | 24 | 0 | 24 | 24 | 0 |
| Separate explicitly parameterized | 24 | 0 | 24 | 24 | 0 |

In the separate unparameterized case, eight ignore-policy objects lose
the two subclass fields silently, eight forbid-policy cases reject,
and eight allow-policy cases preserve field values but replace the
instance. Across both releases this is 16 silent runtime field losses
and 16 rejections; all other approved fields survive runtime validation.
Ordinary serialization preserves the entire synthetic approved field
roster in only 16/192 trials, even though 160 preserve it at runtime.
Ordinary annotation-based serialization is an intentional Pydantic
boundary; this is not a claim that it is an upstream bug.

The diagnostic `serialize_as_any=True` exposes the surviving fields in
all 160 cases, but can also disclose extra subclass fields that a caller
did not authorize. Do **not** enable it indiscriminately. An explicit
approved projection of the already observed synthetic field map passes
the same 160 cases, refuses missing fields, and never adds unapproved
keys. It cannot recover fields already lost or authorize a disclosure.
A caller must independently decide the approved output roster.

```sh
python -S -B -m unittest test_generic_handoff_receipt
python -B generic_handoff_replay.py
```

First command needs no package. Second runs the actual installed
Pydantic release without network or model calls. This is a controlled
model-handoff receipt, not a universal generics or serialization fix.
