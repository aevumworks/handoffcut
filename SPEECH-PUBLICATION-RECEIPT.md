# A failed speech response must not destroy the previous delivery

[OpenAI Python #4598](https://github.com/openai/openai-python/issues/4598)
describes local WAV publication after failed responses. This independent
replay executes the exact public example speech.py at commit
3b72e6a13e23e746405fd3fe0b30746cda2c5532, pinned by SHA-256 in the script,
against an entirely mocked Python client and connection. No SDK request,
model, speech recording or external network service is used. All test
WAVs use invented PCM bytes in temporary directories.

Eight terminal/reception cases: completed writes the expected two
samples. The seven cancellation, failure, incomplete, stream closure,
completed-without-audio, error and malformed base64 controls all replace
the previous valid WAV despite raising an error. Five leave one frame and two leave an empty WAV; the captured results
record status, frame count and both SHA-256 values.

The read-only receipt checks approved terminal status. For success, it
requires mono 24kHz signed 16-bit PCM WAV, exact declared frame count
and exact PCM SHA-256. For non-success, it requires the previous file's
exact byte SHA-256. It does not authenticate status or validate arbitrary
WAV chunks, all codecs, real network conditions, or audio quality.

```sh
python -S -B -m unittest test_speech_publication_receipt
# independently download the exact public example:
python -S -B speech_publication_replay.py speech.py
```

Plan has fields status, previous_sha256, pcm_sha256 (null on failure)
and frames (null on failure). Independently pin approved plan bytes:

```sh
python -S -B speech_publication_receipt.py plan.json delivered.wav --require-plan-sha256 APPROVED_SHA256
```

Exit 0 match, 1 mismatch, 2 unavailable. No file is modified.

## Publish a validated new WAV, without overwriting an existing one

The optional local stage adapter accepts an approved event list of
[["pcm","10002000"],["done","completed"]] (PCM hex chunks, then one
terminal event). It stages in the requested destination directory,
verifies the exact byte count, PCM digest, terminal status and reread
PCM receipt, and atomically creates a **new** output using a same-filesystem
hardlink. A pre-existing destination is refused even for success; it
never replaces the last good file. An error or iterator exception
removes its own temporary stage. A competing file created during
staging is preserved. No actual SDK connection is performed.

```sh
python -S -B speech_publication_stage.py events.json NEW.wav --require-events-sha256 APPROVED_EVENTS_SHA --pcm-sha256 APPROVED_PCM_SHA --frames 2
python -S -B -m unittest test_speech_publication_stage
```

Both independently approved digests are required. The adapter does not
authenticate events, imply that live API PCM has a known digest in
advance, guarantee crash durability, or support filesystems without
hardlinks. Test conditions use invented PCM only: all 17 two-chunk
split points recover identical exact 8-frame PCM, ten failure
controls publish nothing, and iterator failure plus a competing
destination are separately checked.
