# A cleanup result can disagree with its policy

Gemini CLI [issue #31133](https://github.com/google-gemini/gemini-cli/issues/31133)
reports a retention validation gap. We independently replayed the actual
baseline source and the other contributor's [open PR #31134](https://github.com/google-gemini/gemini-cli/pull/31134)
rather than filing a duplicate. The preview checker below is separate
from that upstream patch.

The source is pinned to baseline commit 65067659da4db7a7f354379b7aa118b3cf2b749a
and PR head 277e702a4ae0066d4a3cf14c60c6911ca338bf3f. Node 24 imports the
exact verified bytes. The test-local import hook replaces only the
source's filesystem and Gemini dependencies with fictional fixtures;
unlink, recursive removal and associated artifact cleanup append events
to a list and never touch files. The fixture storage constructor refuses
real storage access. No login, actual session, user path, API or deletion.

| Retention configuration | Baseline tool-output actions | PR head |
| --- | ---: | ---: |
| Disabled | 0 | 0 |
| Age below minimum | 3 | 0 |
| Count zero | 3 | 0 |
| Negative count | 0 (failed) | 0 |
| Malformed age plus count | 2 | 0 |
| No method | 0 (not disabled) | 0 |
| Valid age | 2 | 2 |
| Valid count | 1 | 1 |
| Valid explicitly lower minimum | 3 | 3 |
| Invalid minimum, default floor | 3 | 0 |

The three valid settings preserve the exact fictional action rosters.
An independent policy gate accepts 4/10 baseline and 10/10 PR-head
previews. It detects 11 unapproved **simulated requests** in the
baseline, not deleted real files. It also rejects disabled-state
mismatches when the roster happens to be empty, a failed-operation
report, and a matching count with wrong identity. Eighty injected
scope, completeness, extra-action and reported-count controls fail.
No claim about merge, release, other retention policies, or actual
filesystem safety.

## Reproduce

From complete development source, use Node 24 to retrieve the pinned
public source into a disposable directory, then run:

```sh
curl -fL https://raw.githubusercontent.com/google-gemini/gemini-cli/65067659da4db7a7f354379b7aa118b3cf2b749a/packages/cli/src/utils/sessionCleanup.ts -o baseline.ts
curl -fL https://raw.githubusercontent.com/google-gemini/gemini-cli/277e702a4ae0066d4a3cf14c60c6911ca338bf3f/packages/cli/src/utils/sessionCleanup.ts -o upstream.ts
node examples/gemini-cleanup-preview/replay.mjs baseline baseline.ts
node examples/gemini-cleanup-preview/replay.mjs upstream upstream.ts
python -S -B examples/gemini-cleanup-preview/check.py
```

The replay verifies the SHA-256 before importing and loads the already
verified source bytes. The last command needs no Node or upstream
source: it reviews the [recorded baseline](gemini-cleanup-preview/baseline-observed.json)
and [PR-head](gemini-cleanup-preview/upstream-observed.json) fictional captures.
The replay invokes the actual cleanup functions against the entirely
synthetic filesystem; no real cleanup effect occurs.

## Read-only receipt

The independently pinned policy declares a scope, disabled flag, and
exact approved action roster, with opaque identities, not paths:

```json
{"scope_id":"fictional-report","disabled":true,"approved_actions":[]}
```

The admitted trace declares the same scope, observation completeness,
observed disabled flag, action roster, failed count and reported count
in the **same unit** as roster entries:

```json
{"scope_id":"fictional-report","complete":true,"disabled":true,"actions":[],"failed":0,"reported_count":0}
```

```sh
python -S -B cleanup_preview_receipt.py policy.json trace.json --require-policy-sha256 HEX
```

Exit 0 means admitted evidence matches; 1 means mismatch; 2 indicates
invalid or unavailable input. The receipt verifies no actual
filesystem identity, capture completeness, policy authorization or
permission to delete. It will never execute a plan.
