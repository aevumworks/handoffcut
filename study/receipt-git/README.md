# When a Git snapshot cannot prove how often a version was published

**Question:** Can a fresh observer determine whether a specific artifact version
became visible once or twice from its latest branch state and stored Git objects?

Here an effect means one committed change of the fixture's designated ref to a
commit containing the expected artifact bytes. This is a history of a local ref,
not a count of Git commands, network deliveries, or deployments. Two commits can
contain the same artifact version. We use two commits with the same tree and
blob but different messages and seed both objects before observing any effects.

| World | Mutations of the designated ref | Committed transitions | Receiver reflog |
| --- | --- | ---: | ---: |
| A | Absent → final | 1 | 1 |
| B | Absent → scratch → final | 2 | 2 |
| C | Same as B, with reflog disabled | 2 | absent |

All three finish at the **same exact ref OID**, with the same artifact blob,
the same reachable graph, and even the same inventory of all Git objects.
A copy of the same latest observation is returned twice in each case. An ordinary
clone made after the effects records the clone event, not the receiver's earlier
transitions. Thus any deterministic decision using just these observations must
give the same answer in A and B, although their truths differ.

For ground truth in the fixture, a receiver-side [reference-transaction
hook](https://git-scm.com/docs/githooks#_reference_transaction) logs the
committed phase of native `git update-ref` in an independent file. HandoffCut
does not read that file. It receives either the duplicated latest observation
(incomplete) or the reflog entries of A and B (complete **because the controlled
fixture recorded all transitions**). The actual receipt CLI returns
`unknown / unknown / unknown` on the three latest-only views, and
`yes / no` for A and B with complete receiver histories. An absent receiver
reflog still yields `unknown`, not zero transitions.

## Reproduce

With Git 2.56.1, Python 3.12 and Node.js 24 (the tested versions), on a POSIX
shell from the repo root:

```sh
python3 -B study/receipt-git/replay.py | diff -u study/receipt-git/expected.json -
```

The script creates only temporary repositories; no hosting or network is
needed. This is a controlled indistinguishability counterexample, not an estimate
of field failure rates. It does not establish reflog survival, audit-log integrity,
completeness on a hosted Git provider, or atomic recording across crashes. A
different case with intermediate commits linked into the reachable graph can
leave more evidence, but object presence or ancestry does not in itself prove
that a particular ref ever pointed at an object. Do not generally use a commit
OID as a transition ID: a ref can move away and later return. The OIDs used
here distinguish transitions only because this example never returns to one.
