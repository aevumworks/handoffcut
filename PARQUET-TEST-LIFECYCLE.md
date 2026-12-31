# Python-module lifecycle is not native-registry lifecycle

A single successful test in a new process does not prove that the same test can run after another test's fixture teardown. This local experiment keeps actual Parquet round-trip data and dtype assertions constant, and compares how the test runner starts the process.

With pandas 2.2.3 / PyArrow 25.0.1 and pandas 3.1.2 / PyArrow 27.0.0 (pytest 9.2.0), each of five modes ran in a fresh subprocess. The data was a tiny synthetic dataframe with a monthly Period column and three integer values. Both successful test functions verified the actual result with pandas' frame equality check.

| Mode | Both tested combinations |
| --- | --- |
| Ordinary two-test run | 2 passed |
| pytester fixture, two tests in one invocation | first passed, second duplicate extension failure |
| pytester fixture, each test alone | 1 + 1 passed |
| pytester fixture, one public Parquet warm-up before fixture lifecycle | 2 passed |

There were ten actual pytest process invocations and sixteen test-case outcomes total, two of which failed due to the already-registered pandas.period extension. The independent receipt checks the complete explicit testcase roster, not exit code alone. No global extension registration was manually cleared, changed or bypassed. The warm-up is a bounded control for this test arrangement, not a general recommendation for production initialization.

Motivated by [pandas #73405](https://github.com/pandas-dev/pandas/issues/73405); no upstream patch was submitted.

```sh
python -S -B -m unittest test_parquet_lifecycle_receipt
python -m pip install pandas==3.1.2 pyarrow==27.0.0 pytest==9.2.0
python -B parquet_test_lifecycle_replay.py
```

All files and test processes are local temporary fixtures, no external data or services.
