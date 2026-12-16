# Versioned development comparison

```sh
python3 -B compare_versions.py | diff -u version-dev-output.json -
(cd sqlite && python3 -B -m unittest -v)
(cd jsonl && python3 -B -m unittest -v)
```

In seven deliberately matched controls, both separately implemented fixtures
agree with the preread control expectations for two predicates: one total
eligible physical effect, at the intended receiver with version v2; and at
least one correct v2 effect. The driver supplies semantic cases, each transport
commits its own native physical records; classifiers receive only qualified
observations. Full and compacted histories do not answer the same questions.
For example, a known wrong latest version refutes the strict contract, but
does not rule out an earlier correct version. A version gap is reported as
unknown when not otherwise decisive.

The JSONL physical oracle checks version tags separately from the exported
receipt. Changing a receipt's version after commit is a fixture integrity
failure, not an ordinary negative outcome. Version tags are synthetic metadata,
not hashes of real payloads. Old unversioned JSONL controls remain compatible.
These are development comparisons, not independent samples, a proof of genuine
distributed time coverage, or the planned holdout. Service-side intentional
suppression and scheduling are not modeled by this comparison.
