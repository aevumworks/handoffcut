# A cleaned-up task group does not establish remote rollback

[OpenAI Python #4568](https://github.com/openai/openai-python/issues/4568) reports queued uploads starting after an asyncio upload helper raises. The existing [upload lifecycle study](openai-upload-lifecycle-replay.py) already compares asyncio admission and cancellation. This distinct replay compares the actual SDK's asyncio and Trio paths and deliberately separates a fictional receiver's commit from its successful response.

OpenAI 3.76.1, httpx2 2.18.2, AnyIO 4.16.0, Trio 0.33.0. Four fictional uploads per call; two concurrency settings × two runtimes × eight repetitions = 32 actual SDK invocations. All request traffic uses injected MockTransport, no live API. The first response rejects. With concurrency two, a sibling records a fictional commit before rejection but waits to return a successful response.

- asyncio: after the caller catches BadRequestError, new transfers start and three other uploads eventually record commits; no vector batch is created.
- Trio: the nursery has joined when its ExceptionGroup reaches the caller; no additional transfers start or commit after return. At concurrency two, the sibling's already-recorded fictional commit remains even though its pending response is cancelled and no batch is created.
- At concurrency one, Trio has no recorded successful receiver effect in these controls. The exact number of tasks admitted before failure is an observation, not a scheduling guarantee.

Only the fictional receiver ledger establishes those commits. A cancelled local task or absence of a client response cannot establish whether a real provider committed anything. A missing ledger entry is not proof of absence. Attempt IDs here are observation ordinals, not provider object IDs. The local receipt separates post-return starts, post-return commits, cancelled-but-observed commits and started-without-observed-commit; it authorizes neither retry, cleanup, deletion nor reuse. No upstream patch or new PR; this is additional evidence beyond the existing issue.

```sh
python -B examples/openai-vector-effect-cut-replay.py
python -S -B -m unittest test_upload_effect_cut -v
```

[Recorded sample rows and invariant count](openai-vector-effect-cut-observed.json). The hosted test checks the invariant across repeated executions; it does not require identical task scheduling counts across runtimes or operating systems.
