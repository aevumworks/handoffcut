# Explicit current-turn tool text attachment

[Native ownership evidence](TOOL-PART-OWNER-RECEIPT.md) found that
tool-returned direct text can be appended to an artifact's content
instead of its function-response group. This small alternative uses
an explicit plan supplied by the caller, not last-content heuristics.

```python
from tool_part_attach import attach, attach_adk_request

# Independently obtained current invocation IDs and returned text.
plan = {"response_ids": ["chart-id", "artifact-id"],
        "texts": ["CHART-MARKER-01"]}
candidate = attach(plan, serialized_contents)
# Or in an ADK callback owning its LlmRequest:
receipt = attach_adk_request(plan, llm_request)
```

The pure function makes a copy, verifies the unique exact response group,
and attaches only if all approved direct texts are absent. Already
correct is idempotent. Existing partial, misplaced, duplicated, or
ambiguous material is refused, not silently moved/deleted. The ADK
wrapper changes only parts of the selected existing content and checks
the actual serialization, preserving content object identities.

This is current-turn only. The caller must already know the true
response IDs and texts, own the request without concurrent mutation, and
not run the competing multimodal attachment plugin. It is not an
automatic discovery mechanism, a session-retention plugin, or a general
media/identity repair.

Actual ADK 2.17.1 / google-genai 3.12.0, InMemoryRunner with an explicit
before-model callback and a local fake model. Three layouts (chart only,
load first, load last) all passed the independent ownership receipt;
every other content stayed equal, all content object identities were
preserved, and two consecutive attachments were idempotent. No remote
model call. The actual request snapshots are captured.

```sh
python -S -B -m unittest test_tool_part_attach test_tool_part_owner_receipt
python -m pip install google-adk==2.17.1 google-genai==3.12.0
python -B tool_part_attach_native.py
```
