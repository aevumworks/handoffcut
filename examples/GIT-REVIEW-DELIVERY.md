# Git review delivery without confusing local acceptance and a published PR

An agent can supply a patch and a successful report from another revision.
Even a complete byte manifest does not catch this if it independently approves
both unrelated files. This small trusted-local workflow combines two checks:

1. Independently pin the approved Git contract (exact base commit, result tree,
   patch hash, test-report hash). The report names the tree and exit code.
2. Independently approve a sealed task manifest containing the existing SQLite
   graph token, task ID, and exactly the three artifacts `contract.json`,
   `change.patch`, and `report.json` with their SHA-256 and byte sizes.
3. Capture those files once, replay the exact patch in a disposable Git index
   and object store, compare the result to the report's declared tree, and
   atomically store the captured bytes plus the closed task. Do not reread the
   mutable staging paths after acceptance.

Use an existing trusted local Git repository and a new fictional store:

```sh
python -S -B sealed_task_delivery.py init delivery.sqlite graph.json
python -S -B sealed_task_delivery.py read delivery.sqlite
python -S -B seal_git_delivery.py path/to/repo delivery.sqlite approved.json received --require-manifest-sha256 MANIFEST_HEX --require-contract-sha256 CONTRACT_HEX
python -S -B sealed_task_delivery.py inspect delivery.sqlite github-review --require-manifest-sha256 MANIFEST_HEX
```

The graph and manifest schema are in [the sealed-delivery guide](gemini-tracker/SEALED-DELIVERY.md).
The task ID in the last command must match the manifest. The stage contains
three ordinary files, no extras. Both pins come from the independent approval
process, not the received response. The gate does not generate approvals.
Exit 0 denotes local seal success; 1 stale graph token; 2 invalid/unavailable.
No automatic retry. The receipt says `test_execution: not_performed` and
`upstream_submission: not_performed` because it checks identity, not whether
a supplied report is truthful or a pull request actually exists.

## Native tests you can run locally

```sh
python -S -B -m unittest test_seal_git_delivery -v
```

- A real fictional Git patch and actual test process produce a successful
  report. Replace the stage's patch after capture. The SQLite store retains
  the original three approved files, and a new inspection process verifies them.
- A prior-tree report with exit 0 and independently matching artifact hashes is
  rejected; the task remains open and the artifact table stays empty.
- An optimized CLI rejects the wrong contract pin, then accepts the valid pair;
  stale revision is refused without a second seal.

This is bounded local SQLite storage (plaintext). It is not a malicious-input
sandbox, confidentiality system, signature, or distributed trust proof. Keep
**locally accepted**, **upstream submitted**, and **upstream merged** distinct.
