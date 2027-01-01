# Offline scripted-agent trace initialization receipt

[OpenAI Agents Python issue #7174](https://github.com/openai/openai-agents-python/issues/7174) reports that an explicitly disabled trace still initializes the default exporter. The public 0.30.0 SDK wheel (OpenAI 3.67.0, httpx2 2.14.0, Pydantic 2.14.4, mcp 2.4.1) reproduced this locally.

Each of 18 separate synthetic child processes used ScriptedModel, one of `run_sync`, `run`, `run_streamed`, one of three tracing-disable mechanisms, and either no proxy fixture or a synthetic localhost SOCKS fixture without optional socksio. All nine no-proxy controls completed with one model call. All nine synthetic-proxy cases failed with ImportError before the model call. The real default exporter constructor was entered once in every case; interception counted zero socket connect, connect_ex or DNS attempts. No proxy service, API credentials, production model or real exporter delivery was used. This is not an assessment of real proxy connectivity or all tracing behavior.

A strict **offline-no-unused-exporter-init** smoke-test receipt distinguishes completed exactly-once, attempted network, and unnecessary exporter initialization. All three are independently evaluated rather than interpreting failure-free text as proof that tracing was inert.

```sh
python -B agents_offline_trace_receipt.py agents-offline-trace-0300-observed.json
```

The actual captured file returns exit 1 under this explicit fixture policy. Exit 0 requires all 18 declared fixtures and all three checks to pass, 1 identifies disagreement, 2 means absent/ambiguous evidence. Zero counted connections does not imply every possible network primitive was audited. No environment changes are applied to your machine or shell by the receipt. For reproducing locally, create an isolated test environment with the pinned SDK packages (without socksio) and run `python -B agents_offline_trace_native.py`; child environments use fictitious local settings only, and every fixture is isolated. The tool records counters and exception class, not proxy addresses or credential values. This is an offline test for future SDK fixes, not a change to provider or proxy behavior.

```sh
python -S -B -m unittest test_agents_offline_trace_receipt
```
