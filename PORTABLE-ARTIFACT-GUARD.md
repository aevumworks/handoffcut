# Confirm an ADK artifact actually survives storage and readback

[Google ADK #9150](https://github.com/google/adk-python/issues/9150)
reports that an in-memory artifact save can succeed for missing
inline bytes or a missing/empty file URI while a persistent backend
refuses the same input. A successful test save is insufficient.

A deliberately narrow, opt-in common storage profile accepts text
(including an explicit empty string), or **nonempty** inline bytes
with explicit nonblank MIME and optional display name. It rejects
missing data, references, ambiguous multiple payload fields and
unsupported fields before storage. It does not dereference file URIs,
check their permissions, validate MIME contents, or impose a global
artifact-service policy. Empty inline bytes are refused specifically
because of the observed storage/readback behavior below, not because
zero-byte files are universally invalid.

```python
from portable_artifact_guard import save_verified
receipt = await save_verified(
    service, artifact=part, app_name="app", user_id="u",
    session_id="s", filename="report.txt"
)
```

The helper compares the selected original kind, exact UTF-8/inline
byte SHA-256, byte length, MIME and display name against the artifact
loaded from the actual published version. It raises if they differ or
if no artifact is returned. A post-save readback failure is not a
rollback: a version may already exist; inspect it before retrying.
This assumes exclusive ordinary caller ownership of the input and a
stable storage backend; no cross-process transaction guarantee.
The code does not decide access scopes, version policy or retry policy.

## Actual native local storage observation

Google ADK 2.17.1 + google-genai 3.12.0, real
InMemoryArtifactService and FileArtifactService in a private temporary
directory. Eleven synthetic shapes per backend (22 actual native
saves and readbacks, plus guarded paths).

- Memory accepts missing inline bytes and missing/empty URI (three
  cases); file storage refuses them.
- **Both backends return version 0 and list that version for an
  explicit empty inline byte payload, but loading it returns None.**
  Explicit empty text does round-trip in both.
- Both accept mixed text/inline content in the tested input; their
  returned selected representation differs. The guard refuses ambiguity
  and unspecified binary MIME regardless of native permissiveness.
- All four selected portable cases per backend (text, empty text,
  inline bytes, named inline bytes) pass guarded actual readback;
  all other guarded candidates leave no new version.

[Actual captured receipts](portable-artifact-observed.json), no live
cloud storage, real user files, or model calls.

```sh
python -S -B -m unittest test_portable_artifact_guard
python -m pip install google-adk==2.17.1 google-genai==3.12.0
python -B portable_artifact_native.py
```
