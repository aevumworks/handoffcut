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
