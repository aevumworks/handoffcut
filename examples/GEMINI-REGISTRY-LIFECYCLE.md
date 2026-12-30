# Live registration ownership is not wrapper identity

[Gemini CLI #31172](https://github.com/google-gemini/gemini-cli/issues/31172)
already describes a registry cleanup problem. The isolated experiment
uses the actual `discoverInto` and `removeRegistries` methods from
[source d27a931](https://github.com/google-gemini/gemini-cli/tree/d27a9316881a8e3d9d63bdfc8576422b0cd0a9d1),
with stubbed discovery I/O and fictional registry objects. The pinned
source's create/finally callsites use different wrappers for the same
registry components. We compare fresh-wrapper cleanup and a retained
handle under a simulated two-server lifetime (25 completed agents and
two live registrations). No real MCP server, model, process, or actual
list-changed notification runs in this replay.

Fresh-wrapper cleanup leaves both first-round retired registrations,
50 after 25 rounds, and those same 50 after the live registrations
are explicitly released. The independently declared six refresh
checkpoints detect 102 unexpected entries in aggregate (not 102
distinct registrations). Retaining the exact registration handle
passes all six including empty final rosters.

## Run the pinned acceptance without Node or Gemini

```sh
python -S -B registry_lifecycle_receipt.py examples/registry-lifecycle-plan.json examples/registry-lifecycle-fresh_wrapper-capture.json --require-approved-sha256 a6b34b3cd3f366790c78b5855d5e890fd0a0a88bf1d42454cd4a80172be7eaa9
python -S -B registry_lifecycle_receipt.py examples/registry-lifecycle-plan.json examples/registry-lifecycle-same_handle-capture.json --require-approved-sha256 a6b34b3cd3f366790c78b5855d5e890fd0a0a88bf1d42454cd4a80172be7eaa9
```

The approved event order declares logical lease IDs, server, owner,
acquisition, release and refresh checkpoint. The receiver's independent
capture records exact lease IDs at each named checkpoint. An explicit
empty active list differs from a missing or unavailable observation.
Duplicate, stale, missing and wrong-server cases cannot be accepted
merely because counts agree. Retired lease identities cannot be reused
in this plan. Exit 0 exact roster match, 1 difference/unavailable,
2 invalid or stale plan. This verifies supplied observation, not the
authenticity of a real trace or a repair of an upstream service. No
action or cleanup is authorized.

The native replay uses Node 24 with actual source method extraction and
checks the three pinned source hashes. See the Offline handoff receipts
workflow step **Replay pinned registry methods with fictional registries only**
for exact source paths and commands. No upstream PR or issue submission.
