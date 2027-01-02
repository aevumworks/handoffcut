# A2A text-artifact stream delivery receipt

For an application that approves a fixed single-generation text chunk roster, an identical final artifact is not proof that the stream settled correctly. Actual a2a-sdk 1.4.1 TaskManager.save_task_event + InMemoryTaskStore accepted five wrong last_chunk flag sequences with identical final text. Across 22 fictional sequences (two valid, 20 contrary to our approved contract), four of the latter raised native exceptions; 16 processed without exception. The independent receiver distinguished all 22.

This is a narrow application-level acceptance contract, not a claim that every sequence violates A2A or that the complete server/client lacks validation. It allows interleaving between artifacts but requires prescribed per-artifact order, explicit first/append and final-chunk flags, text part identity, task/context and final snapshot membership. Legitimate replacement generations and arbitrary non-text artifacts are not supported. No provider, external service, actual agent, or user data was used.

Run without dependencies from a checkout:

```sh
python -S a2a_artifact_stream_receipt.py a2a-stream-demo/plan.json a2a-stream-demo/good.json --sha256 ffb99b115059de1fec2db251aa95061ca93e4f291649dbe90f27950f28a06eb6
python -S a2a_artifact_stream_receipt.py a2a-stream-demo/plan.json a2a-stream-demo/wrong-last.json --sha256 ffb99b115059de1fec2db251aa95061ca93e4f291649dbe90f27950f28a06eb6
```

First exits 0, second 1 even though snapshot matches; malformed evidence exits 2. Independently pin the approved plan, not the producer output. For native verification install a2a-sdk==1.4.1 in an isolated Python environment, run python a2a_artifact_stream_native.py and compare against a2a-artifact-stream-observed.json.
