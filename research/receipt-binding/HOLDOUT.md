# Protocol v1: can independent observers reconstruct receiver effects?

**Prospective, not yet run.** Freeze this protocol, the scorer, schema and
adapters in a dated immutable commit **before** collecting test data. Preserve
the exact hash, independent execution manifest and deviations. This file alone
is not an external preregistration.

## Question and hypotheses

For single-target deliveries at a fixed deadline, do the fields available to
an outside observer separate one duplicated record from two distinct effects?

- H1: At least one opposite-outcome pair in a separately authored transport
  becomes indistinguishable after removing receiver effect identity, but is
  distinguishable with identity. This is about **exactly once**, not basic reach.
- H2: An exact settled match alone can still falsely close a run containing
  another settled effect at the same or a different destination.
- H3: The conservative rule makes no false closures **and** confirms at least
  half of true deliveries on independently generated *certified* exports.
  One false closure falsifies the safety part. Absence of errors never proves
  unrestricted safety. No success is claimed on abstention alone.

## Sampling and separation of duties

1. Use two separately implemented, permissioned, offline test transports, e.g.
   a local queue consumer and a file sink. They must not import this generator,
   use its scenarios as a fixture corpus, or read its expected labels. No live
   user messages, remote sends or private logs. Authors receive the contract
   and interface, not benchmark outputs. Exclude public motivating issues,
   their related patches and all versions of the development fixtures.
2. A separate operator runs **80 independent jobs per transport**: 20 clean,
   20 with delivery/sink retry conditions, 20 with routing/version variation,
   20 with suppression/queue-state variation. The operator defines variations
   before execution, with fresh opaque identifiers and shuffled order.
   No replacement based on results. A job, not a frame, log line, variant or
   retry, is the sampling unit. Stop after 160 scheduled jobs or a documented
   infrastructure failure; publish attrition. This is a challenge set, not a
   prevalence or production-rate estimate.
3. Before execution, store the target run, destination, version, silence
   permission and fixed cutoff (30 s after the job's local monotonic start).
   Store independently recorded suppression decisions. At cutoff capture an
   independent receiver ledger of actual side effects across all test sinks.
   A copy of one serialised log line is **not** a second effect. Freeze truth
   by the deadline even if recovery occurs later.
4. A second observer extracts the visible fields without receiver-ledger
   labels. Keep the pre-cutoff export and an uncertified prefix. Use settled
   only for receiver acceptance, never producer enqueue. Certify an export
   only with receiver-side evidence of the covered authority and sink universe,
   reproducible boundaries at the declared cutoff, and retained committed-effect
   history across that scope from a documented initial baseline. A watermark
   over latest-only or compacted state does not certify history. Receiver
   effect IDs must be scoped to the immutable authority assigning them; a job
   ID or attempt ID is not an effect ID. Unknown scope or missing validation
   must not become evidence of absence. Keep clock and boundary metadata with
   the external audit, not in the scorer inputs.
   Do not expose timestamps, filenames, issue numbers, scenario names, retry
   counters or generation order to the scorer. Normalize IDs by equality
   within job, preserving target membership but hiding cross-job identities.
5. Independent reviewers derive contract labels from actual sink contents, not
   status texts or receipt labels. Record disagreement and unresolved truth;
   publish an accounting of excluded jobs. Store blinded predictions and hash
   them **before** joining with truth. Technical failures and unknown labels are
   reported, never silently treated as no delivery. If truth cannot be
   established on either transport, report the study as incomplete.

## Development-only adapter qualification, before freeze

Require both offline adapters to pass development examples with identical
latest exports but different committed histories; identical logged rows versus
different receiver effect IDs for the same version; omission of a sink; and
an additional effect just before, at, and just after the cutoff. Specify an
inclusive representation of the declared boundary and independently audit
the retained history and endpoint coverage. Check that H1's masked evidence
does not leak identity from order, flags, an attempt ID or derived unique
counts. Do not include these fixtures or variants in the held-out jobs.

Report conditional confirmation coverage by transport AND unconditional
coverage among all true positive jobs, with certification rates, so rejecting
all difficult observations cannot look like progress. An experimental bounded
summary may be compared only in a separately specified arm with auditable
adapter guarantees, not as a replacement for independent ledger truth.

## Analysis fixed before running

Report per transport and stratum: scheduled, executed, scorable, unknown truth,
certifiable, positives, negatives, false close, false rejection, abstentions
and true-delivery confirmations. Compare status, any settlement, exact match
and evidence rules on the **same jobs**. Separate `intentional_silence` from
delivered. Report H3 coverage on positive certified deliveries, not on all
closures; a transport with no eligible positives is inconclusive.

Run ablations on exactly the same jobs. For H1 require an exact collision on
all retained fields; do not count semantic similarity. A lack of collision
is inconclusive if the transport never exhibits either class. Keep raw class
counts and the number of distinct combinations; show only de-identified
witnesses. Compare alternative targets (at least once vs exactly once) as
sensitivity analyses. For paired differences in false closures use a stratified
paired job bootstrap (10,000 resamples within transport and stratum, seed
64185, percentile 95% intervals). Retain variants of a job together. These
intervals describe the challenge distribution only. Publish zero-event counts
and denominators; do not interpret a degenerate bootstrap interval as a bound
on population risk.

Do not tune on the holdout. Any adjusted rule is v2, requires a new freeze,
and needs fresh transports or execution data. A separate opt-in field study
would still be required for external validity.
