# Holdout readiness gate (the study is not frozen)

From the directory containing this file:

```sh
python3 -B -m unittest -v test_freeze_readiness
python3 -B freeze_readiness.py freeze-draft.json
```

The second command should exit **1** right now. It accounts for draft role
assignments, planned 2 × 80 allocation, exact artifact bytes, and missing
clock/isolation evidence; it never runs the experiment. The two existing
offline pilots are calibration material. Both use logical ticks, not an
independently verified 30-second physical acceptance cutoff, and do not
supply separately authored final case plans or a frozen blind scorer.

Remaining sequence:

1. Define versioned scope/cutoff and retained-history evidence, including a
   closed time boundary and a fair same-version replay control. Qualify each
   final transport against an independent physical oracle.
2. Have separate authors/operator/oracle/scorer attest roles and separation
   of evidence. An overlap auditor should have authority to flag development
   lineage, correlated scenarios and leakage. Mirrored cases count as
   executions over shared families, not independent scenario samples.
3. Seal the plan, adapters, scorer, isolation and clock/scope artifacts
   before collecting any 80 + 80 jobs. Pin an immutable commit; retain hashes
   of predictions and truth **before** joining, with deviations and attrition.
4. Report both decision coverage and errors by source, not just agreement.

An exit 0 means only that the recorded metadata is ready to be reviewed.
A hash is not proof of authenticity, meaningful independence, a closed
clock, sufficient statistical power, or a well-isolated experiment. Two
files with different bytes can still share the same development lineage.
No manifest content grants permission to collect live or private data.

Before opening data, also specify whether the stated minimum confirmation
coverage is evaluated separately by transport or jointly, and report both
regardless. Zero certified positive cases are inconclusive. A boundary test
with a controlled clock can check inclusion at the exact instant, but the
physical timing study needs a logged commit point or a bounded observation
interval around the cutoff. Treat overlapping intervals as unresolved,
not as an arbitrary success or failure.
