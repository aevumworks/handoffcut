# A final successful run does not establish the correction reached the first tool

[Agents Python #7055](https://github.com/openai/openai-agents-python/issues/7055) asks about steering before versus after creating a streamed run. This distinct native experiment uses the public ScriptedModel responder to select a fictional draft color based on the actual first model-call user inputs, then invokes an actual local function tool. The scripted rule is not a real model quality claim. No provider requests, real effects or tracing exporter.

Agents SDK 0.30.0 and OpenAI 3.76.1 with six input-timing scenarios × eight repetitions = 48 native runs, 96 scripted model calls and 48 local list appends. All finish "done" with an empty pending queue. Before-run steer, before-run add and post-creation add initially contain only red and the fictional first draft uses red; correction blue reaches a later model call. Post-creation steer before inference and explicitly folded initial input both contain red,blue at the first call. Duplicating blue still chooses blue but differs from the exact intended roster.

The [first-request receipt](../first_request_receipt.py) compares a bounded exact selected user-message sequence and records only hashes/counts; four of six scenarios mismatch the independently declared red,blue sequence (3 missing correction at first call, 1 duplicate). It does not establish model comprehension, complete system/context/attachment identity, tool authorization or provider effects. It never authorizes dispatch. A completed queue or final response is not evidence that a previously authorized action used the correction. No upstream change and no duplicate issue or PR.

```sh
python -B examples/agents-first-request-steering-replay.py
python -S -B -m unittest test_first_request_receipt -v
```

[Observed sample and exact counts](agents-first-request-steering-observed.json).
