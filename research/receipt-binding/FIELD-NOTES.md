# From upstream fixes to research questions

Date: 2026-12-15. These notes connect concrete observed failures to testable questions without claiming a shared root cause. The reported tests apply to the referenced proposed changes, not to all deployed versions.

| Upstream observation | Misleading or incomplete proxy | Independent check |
|---|---|---|
| [RSIGames-Play #25](https://github.com/Coolnextai/RSIGames-Play/pull/25): a timer request silently falls through to a plain read | The request is structurally valid; nothing registered a wake | Re-run the real local worker, with a stationary scene; check rejection and the next observed transition. |
| [RSIGames-Play #26](https://github.com/Coolnextai/RSIGames-Play/pull/26): a schedule call was rejected before execution | The turn ended normally; a call attempt is not execution | Check the execution-boundary event, and avoid replay when effects are unknown or a valid receipt exists. |
| [Linger #1522](https://github.com/simplexai-labs/linger/issues/1522): parent Room got a reply, but the target thread did not | There was a successful reply somewhere | Match the run, intended thread, and delivered version at the receiver. This is an upstream report, not our real account test. |
| [Linger #1532](https://github.com/simplexai-labs/linger/pull/1532): pending/reordered references can diverge from the editor | The text shows a matching title or placeholder | Assert the final draft and sent document IDs with concurrent edits and failures. |
| [Dask #12880](https://github.com/dask/dask/pull/12880): a four-worker pool ran four chunks on one process | A configured worker count is not observed concurrency | Count distinct worker PIDs and check equal outputs; benchmark under explicit workload assumptions. |
| [pytest-benchmark #337](https://github.com/ionelmc/pytest-benchmark/pull/337): a frozen timer stalled calibration | The clock under test also determines whether progress is possible | Use an independent monotonic deadline and check observable exit. |

The first three are the primary research thread: **a lifecycle signal does not establish the external obligation**. #1532 points to a related identity problem. Dask and pytest-benchmark are examples of how to design an independent check; they are not evidence that all projects share a delivery bug. [Quill #4852](https://github.com/slab/quill/pull/4852) and [NumberFlow #205](https://github.com/barvian/number-flow/pull/205) require geometry or visible rendering checks instead. Do not mix those metrics into this dataset.

## What this repository implements

1. Define the obligation before observing the results: run, destination, artifact revision, deadline, effects permitted.
2. Verify from observable receiver effects. Compare status-only, any settlement, one exact match, and a stricter evidence rule. Cross-record joins require explicit shared identity.
3. Emit minimally different counterexamples and keep the oracle separate from input. Return unknown when evidence cannot settle the contract. This branch never publishes, retries, or sends a real message on its own. Its examples are offline.
4. Falsify on independent data: use [the prospective holdout protocol](HOLDOUT.md). Report coverage and false closures together, including cases where a simpler check is adequate.

Next measurable engineering milestone: a documented JSONL input schema carrying distinct operation and effect IDs, plus adapters for two offline test transports developed without access to the development fixtures. Do not infer an exact-once result from an API or platform that cannot expose effect identity or coverage of the relevant destinations. The current executable files are experiments, not production adapters.
