# Local CPU budget evidence

Before starting a CPU-bound local worker pool, inspect what the calling
thread can actually schedule on rather than assuming the machine's reported
logical CPU count is its allocation. This is a read-only Linux/stdlib utility.
It does not launch workers, alter affinity or cgroups, or inspect credentials.

```sh
python -S -B local_cpu_budget.py
python -S -B -m unittest test_local_cpu_budget -v
python -S -B local_cpu_budget_replay.py
```

If the applicable cgroup-v2 CPU quota files are known, pass each one with
`--cpu-max PATH` (including relevant ancestors). The program reads at most
129 bytes per supplied file and retains the original quota evidence. It does
not discover or certify a complete cgroup hierarchy. No supplied file means
unknown quota, not unlimited quota; an explicit `max` only describes that
entry. Errors in supplied evidence fail instead of silently treating it as
unlimited.

The visible nominal CPU-equivalent cap is the minimum of the calling
thread's affinity size and the finite quota/period fractions supplied by the
caller. Fractions are exact. This is a steady-state bandwidth planning
estimate for workers inheriting that affinity, not an instantaneous capacity,
a reservation, authorization, or a performance prediction. The optional
worker starting hint rounds up to at least one; start conservatively and
measure the actual workload. Shared ancestors, CPU weights, burst settings,
NUMA, other tasks and differently pinned threads are not modeled. There is
no GPU, memory, remote-host or Windows allocation inference.

## Native evidence

[Recorded Linux Python 3.12.16 replay](local-cpu-budget-observed.json):
four independent child affinity settings (1, 2, 4, 8 CPU IDs) actually
reported nine logical CPUs in each child. The default configured
ProcessPoolExecutor worker limit was nine in each case; no pool workers
were started. This observation uses the private _max_workers field for
diagnostic comparison only, not in the utility. The five separate quota
cases use invented input, not an observed cloud or customer quota.
The replay is host-dependent: CI checks semantic invariants, not equality
with this hardware-specific record.

References: [Python os.cpu_count and sched_getaffinity](https://docs.python.org/3.12/library/os.html#os.cpu_count);
[Linux cgroup v2 CPU controller](https://docs.kernel.org/6.14/admin-guide/cgroup-v2.html#cpu).
