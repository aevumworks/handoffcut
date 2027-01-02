# Stage A2A text artifacts before handing them to a store

The [fixed chunk receipt](A2A-ARTIFACT-STREAM-RECEIPT.md) detects a wrong termination flag even if final text matches. This companion accepts arbitrary grouping of an independently approved flat text-part sequence and allows cross-artifact interleaving. It stages received text and emits an accepted snapshot only after EOF, not at the first last_chunk flag. Extra events after the last approved part fail. It checks complete part identity rather than merely concatenated text.

Try the dependency-free reader from a checkout:

```sh
python -S a2a_artifact_stage.py a2a-stage-demo/plan.json a2a-stage-demo/good.jsonl --sha256 6a09f48f1cf5a3221a08ddbfd78dcc73ef1b29c0755228876eb8c9ede758dfdb
python -S a2a_artifact_stage.py a2a-stage-demo/plan.json a2a-stage-demo/extra.jsonl --sha256 6a09f48f1cf5a3221a08ddbfd78dcc73ef1b29c0755228876eb8c9ede758dfdb
```

Exit 0: accepted complete snapshot. Exit 1: stream rejected, no snapshot. Exit 2: invalid plan or unavailable evidence. It does not write to a database, mutate files, or call any provider. A consumer can apply the accepted snapshot or events separately; the example native qualification does this only after successful staging. It does not implement atomic cross-store transactions or guarantee the later persistence operation. Live streams with arbitrary unknown text require another contract; this is for an approved single generation with explicit text parts, not a general A2A protocol validator. Input plan/stream bounded at 4 MiB, wire lines 64 KiB; empty strings are preserved as explicit parts.

Actual a2a-sdk 1.4.1 protobuf event + TaskManager.save_task_event + InMemoryTaskStore qualification: 94 fictional sequences, 74 valid (72 regroup/interleave variants), 20 contrary to the approved receipt. Valid sequences made 277 native saves and matched all final flat parts; bad sequences made zero native saves and left disposable stores empty. No real agent, network provider, or production store tested. Five new offline tests also validate late iterator failure, wrong source digest, truncated or extra event input, and a text-part boundary mismatch.
