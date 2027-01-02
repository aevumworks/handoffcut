# Separate exact task priorities from actual schedule quality

An exact or faster priority calculation does not guarantee a better
schedule. The existing [weighted DAG priority receipt](TASK-PRIORITY-RECEIPT.md)
measures exact scores and the cost of calculating them, not real worker
completion time. This additional tiny oracle does not run tasks or modify
Cargo, Airflow, Dask, or any actual scheduler.

For a bounded, nonpreemptive DAG with two identical workers, all roots
ready at time zero, positive integer durations and no other resource or
release constraints, compute the exact optimum makespan and verify an
observed trace. The event-state dynamic program enumerates eligible task
starts, including deliberate idling while another task runs, advances to
the next completion and memoizes remaining durations. Under these
assumptions an optimal left-shifted schedule exists with starts at zero
or completion events. The separate time-tick oracle allows starts on
every integer tick and tests 180 deterministic synthetic graphs with
one to six tasks and durations 1–4.

The two simulated policies below use the same five-task precedence graph
A→C,D and B→C, with E independent. Ties are resolved by task ID.
Unique uses own duration plus each unique descendant duration, not the
Cargo additional-self policy. Path uses the longest remaining path.

| Durations A/B/C/D/E | Unique downstream | Longest path | Exact optimum |
| --- | ---: | ---: | ---: |
| 1/3/2/2/4 | 7 | 6 | 6 |
| 1/5/3/2/5 | 8 | 9 | 8 |

Both winning schedules also attain the total-work lower bound. The
winner reverses when only durations change. This does not benchmark any
native scheduler, establish that either policy is generally better,
or change the measured priority calculation speedup. See
[recorded synthetic traces](small-schedule-observed.json).

## Review a small explicit schedule

Approve a pinned JSON plan with unique IDs, integer durations 1–16,
dependency IDs, and no cycles; maximum eight tasks. The two workers are
explicitly numbered 0 and 1. Each trace row gives `id`, `worker`,
`start` and `end` in the same integer time units. The receipt verifies
each task exactly once, task duration, precedence and worker nonoverlap,
computes optimum and reports the feasible makespan gap. Rejects other
resource models, preemption, arbitrary release times and uncertain
duration estimates; it does not execute or optimize a production job.

```sh
python -I -S small_schedule_receipt.py approved.json trace.json --plan-sha256 APPROVED_DIGEST
python -S -B small_schedule_example.py
python -S -B -m unittest test_small_schedule_receipt
```

Exit 0 feasible and optimal, 1 feasible but suboptimal or infeasible,
2 invalid/unavailable evidence. The trace is read-only and the plan
must be independently approved. No external system was benchmarked.

## Generate an exact simulated witness

```sh
python -I -S small_schedule_witness.py approved.json new-trace.json --plan-sha256 APPROVED_DIGEST
python -I -S small_schedule_receipt.py approved.json new-trace.json --plan-sha256 APPROVED_DIGEST
```

The producer reconstructs a deterministic minimizing transition sequence,
assigning free worker IDs in ascending order. It checks the resulting
trace and reopens the staged JSON before exclusive publication; it refuses
existing output paths. The verifier separately checks interval and graph
constraints and recomputes optimum. The 180 seeded small graphs also
compare every generated witness with the independent time-tick oracle.
The generated trace is a *simulation under the declared durations*, not
an observation of a running worker or a production scheduling guarantee.

## Portable example

[Download the standalone ZIP](small-schedule-kit.zip), extract, and run
`python -I -S small_schedule_demo.py`. Python 3.10+ only; no packages or
network access. Two fixed plan hashes, four greedy traces and two exact
witnesses are included. Replays the policy reversal and exclusive-output
refusal using actual command-line entry points.
