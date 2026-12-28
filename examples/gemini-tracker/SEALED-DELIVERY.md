# Seal the artifact, not a mutable file path

The [cross-library agent task delivery gate](https://github.com/aevumworks/aevumworks/tree/751a1e43f8073aa22bf6fa1dabacce37b7aedb43/examples/agent-task-delivery) verifies an external directory before an explicit version-bound graph close. It intentionally documents a residual cross-resource race: files might change between the final receipt and task commit.

[sealed_task_delivery.py](../../sealed_task_delivery.py) is a separate, bounded local SQLite prototype. It commits **the captured approved artifact bytes, the exact pinned manifest, and the task's closed state in one transaction**, rather than claiming an external file path still contains the approved content. A graph revision plus store ID plus canonical graph SHA-256 binds the manifest's explicit task-close authorization. The complete artifact list and exact SHA-256/size must be approved independently of the candidate. The producer cannot approve its own output merely by reporting success.

The stage is read only once into immutable byte snapshots and every captured payload is checked again before commit. Only the artifact bytes stored in SQLite constitute this prototype's delivery. It does not claim the external paths remained unchanged or were an atomic directory snapshot. A future independent inspector verifies stored bytes with the approved manifest pin; it does not re-read those external paths.

## Use a new fictional store

Python 3.10+, no dependencies. Provide an initial graph (same fixed-roster format as the [task graph prototype](SQLITE-TRANSACTION.md)).

```sh
python -S sealed_task_delivery.py init deliver.sqlite initial.json
python -S sealed_task_delivery.py read deliver.sqlite
```

Construct an independently approved manifest with the exact **expected** token fields from the intended state, one authorized task ID, and an exact flat file roster:

```json
{"expected":{"store_id":"INDEPENDENT_STORE_ID","revision":0,"sha256":"APPROVED_GRAPH_SHA256"},"task_id":"A","artifacts":[{"name":"report.json","size":17,"sha256":"APPROVED_FILE_SHA256"}]}
```

Retain the SHA-256 of that approved manifest separately. Then submit:

```sh
python -S sealed_task_delivery.py seal deliver.sqlite approved.json received --require-manifest-sha256 MANIFEST_SHA256
python -S sealed_task_delivery.py inspect deliver.sqlite A --require-manifest-sha256 MANIFEST_SHA256
```

Exit 0 means successful operation; 1 means stale token (no write), 2 invalid/unavailable. Stale authorization is not automatically retried. A task can close only if its dependencies are closed and it has no prior seal. The fixed-roster prototype does not add/reopen tasks or edit dependencies. It uses a separate schema from the graph-only prototype. Flat ordinary file names, max64 files, 8 MiB each, 32 MiB per delivery, 128 KiB manifest; only trusted local stages and databases created by this program. The tool is not a malicious input sandbox, content confidentiality system, ACL, signature, distributed store, backup mechanism or arbitrary external side-effect receipt. SQLite stores the bytes in plaintext; do not use sensitive files. An approval digest proves correspondence to the separately trusted manifest, not its origin or authority. Do not infer power-loss durability, filesystem attack resistance or third-party adoption from this test.

## Actual native controls

```sh
python -S -B -m unittest test_sealed_task_delivery -v
```

- Capture approved bytes, then change the external file: committed bytes remain the approved original, and the optimized CLI independently verifies the seal. Replacing stored payload bytes manually on the test database causes inspection to fail.
- Missing, extra, wrong payload, wrong pin and a close with open dependency are rejected without changing the graph.
- Induce a real SQLite failure during the graph update after seal and artifact insertion: both inserts roll back, with graph state unchanged.
- Six real two-process CLI races using the same approved revision: one transaction seals exactly one task and one stale writer is blocked each time. The other task remains open and no orphan artifact is stored.

This makes the accepted local deliverable explicit while leaving any real task authorization to the caller.
