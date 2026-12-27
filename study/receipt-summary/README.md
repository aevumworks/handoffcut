# How much receiver evidence is enough?

The four-case demo reveals the full effect history. That is useful for inspection,
but it is **not the only way to support these decisions**. This development
prototype evaluates one alternative. It covers a single pre-bound operation,
target, artifact version and deadline. “Exactly once” here means one correct
settled effect and no other settled effect in the covered scope; “at least once”
means at least one correct settled effect, irrespective of the others.

An independently trustworthy receiver adapter supplies validated settled
effects and whether they match the obligation. Effects have stable, immutable
identities qualified by the authority that assigned them. Repeated observations
of the same identity must agree on their meaning. The reducer's states are:

| Observed settled effects | Stored state | Complete export: exact / at least | Incomplete export: exact / at least |
| --- | --- | --- | --- |
| None | Empty | No / No | Unknown / Unknown |
| One or more wrong effects, no known correct effect | Wrong | No / No | No / Unknown |
| One correct effect, no other known effect | One qualified ID | Yes / Yes | Unknown / Yes |
| At least one correct and at least one other distinct effect | Mixed | No / Yes | No / Yes |

Empty is neutral. Two wrong-only states merge as wrong. Two identical
one-effect states merge as one. All other pairs of nonempty states merge as
mixed. Mixed stays mixed. A repeated ID does not create a second effect; equal
IDs from distinct authorities do not collapse. The state uses at most one
qualified ID; this is a bound on retained fields, not fixed bytes or a claim
about the cost of adapter-side validation.

## Reproduce

```sh
node cli.mjs receipt-summary examples/receiver-export.json
node --test test/receipt-summary.test.mjs test/receipt-summary-cli.test.mjs
```

The CLI is an offline convenience for one pre-bound receiver export, not an
adapter. It rejects contradictory match bits for the same (authority, effect ID)
within one input. It also refuses repeated raw JSON object member names (even if values agree), so a parser cannot silently discard a conflicting coverage or match claim. It assumes incomplete coverage unless `complete: true` is
explicitly asserted. The CLI temporarily needs a map of observed identities for
that check; the constant-field bound applies to the reducer's retained state,
not the adapter, the input JSON or this command's working memory.

For an example of the mapping step, see the [SQLite fixture](../../examples/receiver-sqlite.py) and its [runnable walkthrough](../../README.md#map-receiver-rows-to-an-export-sqlite-example). It uses a controlled receiver ledger in memory, not a real provider or independent coverage proof.

The tests enumerate 64 subsets of a six-effect universe, compare complete
verdicts to an independent set oracle, check 4,096 pair merges including overlaps,
and compare partial verdicts to all completions in that universe. These are
deterministic development checks, not independent holdout jobs or deployment
measurements.

## Raw serialization boundary

Before the name check, the actual Node.js CLI accepted an export whose
raw JSON says both `"complete":false` and `"complete":true`, with a
single matching effect, and emitted a positive verdict. JSON.parse
retained only the final name. Repeating the `matches` member has the
same problem. The CLI now distinguishes repeated **member names in one
object** from repeated effect observations in separate objects. It
decodes escaped key spellings before checking and refuses ambiguous
objects with exit 2, no verdict or input text. Valid syntax is still
checked by the native JSON parser. This does not establish authenticity,
binding or completeness of an otherwise valid export.

## Trust boundary

Do not merge summaries across obligations, scope definitions, or cutoffs. The
reducer cannot detect inconsistent redefinitions of an effect ID, validate
commit status, establish the cut or certify coverage. The adapter must do that;
a claimed watermark in a latest-state export is not proof. If receiver history
is lost before a trustworthy summary is computed, this code cannot recover it.
No new observations, storage writes or retry requests are produced by the
reducer. The separate prospective held-out experiment has not run.

See also [the native Git counterexample](../receipt-git/README.md): even the full current object inventory can be identical after one or two ref publications.
