# Check claimed JSONL export coverage against a sealed fixture

From this directory, run the following with Python 3.10+:

```sh
python3 -B -m unittest -v
tmp=$(mktemp -d)
python3 -B demo.py "$tmp/fixture"
python3 -B qualify_export.py "$tmp/fixture/physical/b" "$tmp/fixture/exports/q06.jsonl" 17
python3 -B qualify_export.py "$tmp/fixture/physical/b" "$tmp/fixture/exports/q05.jsonl" 17 --history latest-only
```

The first checker command validates two physical IDs and marks history
complete, while the second validates one observed ID but **does not** mark
complete. Scope, history type, cutoff, operation and replay rule are supplied
by the checker/experiment owner independently of the untrusted export. The
checker inspects physical evidence through the separate oracle, rejects scopes
or timestamps the fixture cannot substantiate, and validates replay
multiplicity. `checked_distinct` is a lower bound whenever coverage does not
span both authorities' full history. An exported high-water mark is not a
proof of retained history. Relative order among distinct entries on a tied
latest tick is explicitly unverified; those views cannot support tie-order
claims.

The checker is specific to a **closed development harness with independent
access to both trusted physical journals**. It is neither a production
attestation nor part of the blinded scorer; do not send the physical ledger,
mutation labels or results to that scorer. A missing or torn journal is a
failed qualification, not zero deliveries. The thirteen valid development
views and adversarial checks are excluded from independent held-out work.
