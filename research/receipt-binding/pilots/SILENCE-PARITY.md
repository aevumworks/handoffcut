# Paired intentional-silence development controls

```sh
python3 -B compare_silence.py | diff -u silence-dev-output.json -
(cd jsonl && python3 -B -m unittest -v test_decision_audit)
(cd sqlite && python3 -B -m unittest -v test_checked_silence)
```

The adapters store independent native records: SQLite rows and sealed file
journals. The driver aligns one synthetic obligation, allowed reason,
an inclusive logical cutoff and predeclared receiver/controller visibility.
Each adapter qualifies receiver evidence and uses a separate decision lane.
The expected labels in the driver are development test controls, not
held-out evidence.

A valid suppress decision plus complete empty receiver history is
intentional silence. In contrast, queued, foreign and late records do not
prove silence even when the observed receiver export is equally empty.
Missing coverage produces a distinct unknown; contradictory terminal
decisions cannot be used as evidence. A late physical effect does not
rewrite the earlier cutoff verdict.

The controllers and truth lanes are fixed and trusted by the fixture. This
is not proof of production log authenticity or wall-clock coverage; the
checks do not send or suppress actual messages. The fixed development
suite cannot establish real-world calibration or independent error rates.
