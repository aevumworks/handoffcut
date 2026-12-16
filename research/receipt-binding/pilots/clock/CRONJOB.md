# CronJob: eligibility is not a storage receipt

**Source walkthrough only (Kubernetes v1.36.0).** No cluster was queried.
Suppose an external auditor asks whether the API store recorded a specific
Job by 30 seconds after its intended schedule. This is our hypothetical
cutoff, not a Kubernetes guarantee or a test of Pod execution.

1. The controller [samples time](https://github.com/kubernetes/kubernetes/blob/ecf6decece6a6de25a57aad9ba90b6ce580f6f78/pkg/controller/cronjob/cronjob_controllerv2.go#L427-L432), [checks the starting deadline](https://github.com/kubernetes/kubernetes/blob/ecf6decece6a6de25a57aad9ba90b6ce580f6f78/pkg/controller/cronjob/cronjob_controllerv2.go#L546-L554)
   and only later [requests Job creation](https://github.com/kubernetes/kubernetes/blob/ecf6decece6a6de25a57aad9ba90b6ce580f6f78/pkg/controller/cronjob/cronjob_controllerv2.go#L603-L609).
   Passing that check says nothing about how long the write takes.
2. The [Job template](https://github.com/kubernetes/kubernetes/blob/ecf6decece6a6de25a57aad9ba90b6ce580f6f78/pkg/controller/cronjob/utils.go#L245-L263) carries the [nominal schedule](https://github.com/kubernetes/kubernetes/blob/ecf6decece6a6de25a57aad9ba90b6ce580f6f78/staging/src/k8s.io/api/batch/v1/types.go#L25-L32)
   and even initializes `creationTimestamp` from it. But the [Job registry](https://github.com/kubernetes/kubernetes/blob/ecf6decece6a6de25a57aad9ba90b6ce580f6f78/pkg/registry/batch/job/storage/storage.go#L60-L73)
   uses the generic store, which [fills metadata before calling storage](https://github.com/kubernetes/kubernetes/blob/ecf6decece6a6de25a57aad9ba90b6ce580f6f78/staging/src/k8s.io/apiserver/pkg/registry/generic/registry/store.go#L487-L534).
   That [helper](https://github.com/kubernetes/kubernetes/blob/ecf6decece6a6de25a57aad9ba90b6ce580f6f78/staging/src/k8s.io/apiserver/pkg/registry/rest/meta.go#L38-L42) assigns server time and a UID **before**
   the write. Neither timestamp is a commit receipt.

Distinguish the intended occurrence ([owner UID](https://github.com/kubernetes/kubernetes/blob/ecf6decece6a6de25a57aad9ba90b6ce580f6f78/staging/src/k8s.io/apimachinery/pkg/apis/meta/v1/controller_ref.go#L59-L66) plus scheduled
instant) from the [Job UID](https://github.com/kubernetes/kubernetes/blob/ecf6decece6a6de25a57aad9ba90b6ce580f6f78/staging/src/k8s.io/apimachinery/pkg/apis/meta/v1/types.go#L171-L192) of an individual object.
A reused name is insufficient. A resource version is not a wall clock.

**Two compatible histories.** Assume one clock, fresh reads, a single
absent-to-present transition and no deletion or replacement. An absent read
starting at +29.8 s and a present read ending at +30.2 s permit writes
at +29.9 s and +30.1 s. The [local witness](CLOCK-WITNESS.md) therefore
leaves the cutoff unresolved. These are illustrative numbers, not observations.

For a real API GET, [unset resourceVersion and zero differ](https://github.com/kubernetes/website/blob/1de955ebabe7e17da1ebb4f582635491227f4157/content/en/docs/reference/using-api/api-concepts.md#L1593-L1597):
[zero allows stale results](https://github.com/kubernetes/website/blob/1de955ebabe7e17da1ebb4f582635491227f4157/content/en/docs/reference/using-api/api-concepts.md#L1642-L1657). Even a consistent read
does not align observer and schedule clocks. Without bounded clock error,
identity and visibility evidence, do not infer the deadline outcome.
