# Preserve explicit test steps from hooks and fixtures

[Playwright #45223](https://github.com/microsoft/playwright/issues/45223)
reports that the ordinary JSON reporter can omit explicit steps from
hooks and fixtures. A green test and the presence of its body steps do
not establish that each declared lifecycle step is represented.

This offline experiment uses two passing local JavaScript tests with no
browser or external requests. Independently approve ordered user-step
paths (including nested step ancestors). Both Playwright 1.64.1 and
1.66.1 emit nine completed user-step events per run, but their standard
JSON reporters serialize only three events, omitting six hook/fixture
steps. The custom reporter retains all nine in their approved order.

```sh
python -S -B lifecycle_step_receipt.py plan.json report.json --plan-sha256 APPROVED_SHA256
```

The approved JSON is an object mapping unique test titles to ordered
arrays of nonempty title paths. A single project, unique titles, no
retry, and passing tests are required by this narrow adapter. Exit 0
exact match, 1 mismatch (missing/extra/order), 2 incomplete roster.
The alternative reporter `lifecycle_step_reporter.cjs` collects only
explicit `test.step` begin/end events, retaining nested user ancestors;
configure it alongside the JSON reporter and set `LEDGER` to a new file.
Review the ledger using the same CLI with `--events`. The reporter does
not assert that a step proves its internal business side effects.

```sh
npm install --prefix /tmp/pw @playwright/test@1.66.1 --ignore-scripts
python -B lifecycle_step_native.py /tmp/pw/node_modules/@playwright/test
python -S -B -m unittest test_lifecycle_step_receipt
```

[1.64.1](lifecycle-step-1641-observed.json), [1.66.1](lifecycle-step-1661-observed.json).

## Publish a ledger only after a completed successful run

A step-end callback is not by itself success evidence. The reporter now
withholds a ledger if the overall run or any selected test/explicit step
is unsuccessful, if a test is skipped, or if retry/duplicate ownership
makes identity ambiguous. It never overwrites an earlier ledger. A failed
publication is not a change to the test runner's exit code: consumers must
require the fresh ledger and review it against their independent plan.

The native publication experiment exercises six actual local scenarios
per release: a successful test, failed step, caught step failure, skipped
test, duplicate title, and attempted reuse of a preceding ledger. The
caught-error, skip and duplicate-title runs can exit successfully but do
not publish receipt evidence. The existing ledger retains its bytes even
when the next passing test changes the step title.

```sh
python -B lifecycle_step_publication_native.py /tmp/pw/node_modules/@playwright/test --output-dir new-evidence
```

This optional command creates a fresh directory containing a real passing
report, its completed-event sidecar and the independent one-step plan.
Compare either artifact with `lifecycle_step_receipt.py` (use `--events`
for the sidecar). Actual report host/timing fields are not persisted in
this repository; the published captures contain only decisions.

[1.64.1](lifecycle-publication-1641-observed.json),
[1.66.1](lifecycle-publication-1661-observed.json).
