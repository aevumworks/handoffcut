# A failed npm metadata edit can damage its input

[npm CLI issue #10564](https://github.com/npm/cli/issues/10564) reports
truncation when a write fails. Actual Node 24.24.0/npm 11.21.3 on Linux
was run with a per-child file-size limit of 4096 bytes, never filling a
disk. Every test used a disposable directory, fictional package data
and registry URLs under example.invalid, a temporary HOME and empty
global npm configuration, offline mode, and its own cache. No actual
registry credentials or real configuration were used.

Two commands (pkg set license=MIT, config set fetch-retries=5), small
and large data, unrestricted/4096-byte child file limit, and direct
versus staged paths give 16 actual commands. Both large direct edits
under the cap returned EFBIG/229 and left 4096-byte truncated originals.
The corresponding two staged edits also failed with a truncated candidate,
but the separately held originals retained every byte. All 12
unrestricted or small controls succeeded. Of these, the six staged
successful edits preserved their originals and met the independent
candidate contract. No candidate was published by the replay.

[Observed real results](npm-edit-candidate-observed.json).

## Read-only candidate acceptance before publication

The checker binds independently approved source bytes, current original
bytes, an uncommitted candidate and an explicitly pinned edit plan.
For example:

```json
{"kind":"package","key":"license","value":"MIT"}
```

The source JSON and candidate must parse without duplicate keys, and
the candidate must equal the entire original object with exactly the
approved top-level string field set (no type-coercing equality, no
unrelated field changes). For scope-registry fixtures it accepts
only simple HTTPS registry mappings and fetch-retries, deliberately
refusing other configuration syntax. Do not use this narrow parser
on credential-bearing or general .npmrc files.

```sh
python -S -B npm_edit_candidate_receipt.py approved.json current.json candidate.json plan.json \
  --producer-exit 0 --require-approved-sha256 <approved-source-digest> \
  --require-plan-sha256 <approved-plan-digest>
```

Exit 0 requires a successful producer, an unchanged original, a valid
candidate and exactly the approved semantic change; 1 means a candidate
is not ready; 2 means invalid/unavailable evidence. The gate does not
modify files, read credentials from an environment, prove provenance of
a supplied exit code, dispatch npm commands or authorize publication
or retries. The caller may separately authorize a pinned candidate
publication using the existing [atomic publication
receipt](../atomic_publish_receipt.py) in an exclusively owned, quiet
directory. That helper still has its own separate constraints.

```sh
python -S -B -m unittest test_npm_edit_candidate_receipt -v
# Native Linux reproduction (POSIX child-only RLIMIT_FSIZE):
python -B examples/npm-edit-candidate-replay.py
```

## A successful edit can also change an unrelated number

Three additional staged package edits use the same native npm and isolated
offline environment without a file-size cap. All exit zero and leave the
approved input intact. npm rewrites unrelated 9007199254740993 to
9007199254740992 and 1.00000000000000001 to 1; both candidates are rejected.
The exact 0.125 control is accepted.

The gate now parses every JSON number as a bounded exact decimal, including
integers, without converting through binary floating point. Mathematically
equal decimal spellings (1.00 and 1, for example) are equivalent, but
booleans and strings are not numbers. This is a semantic numeric check,
not preservation of whitespace, spelling, negative-zero representation,
or JavaScript runtime behavior. Tokens longer than 4096 characters or
absolute stored exponents above 100000 are outside the supported scope.
The original source and edit plan still require their exact byte digests.

## Emit an exact candidate instead of rewriting the whole object

If the requested operation is simply setting one top-level string
(name, version, description, or license), this dependency-free CLI can
produce a new candidate without running npm. It validates the entire
original JSON, locates only the root value using a JSON decoder, replaces
only that string token or inserts a missing member, and independently
checks the resulting object before creating an exclusive output file.

```sh
python -S -B npm_edit_candidate_receipt.py --emit-package approved.json plan.json candidate.json \
  --require-approved-sha256 <approved-source-digest> \
  --require-plan-sha256 <approved-plan-digest>
```

Unlike npm's whole-object rewrite, the three native precision controls now
also have an exact candidate that preserves every original byte except the
authorized edit. Tests cover escaped root keys, nested names, UTF-8,
CRLF, exponent spelling, empty objects, duplicate keys and refusal to
overwrite either the original or a pre-existing candidate. An already
equal string is left byte-identical. Existing non-string fields are
refused; this does not implement npm package validation, lifecycle
effects, arbitrary JSON paths, or general npm configuration editing.
Use a quiet, exclusively owned directory, and independently pin and
approve any later publication. A failed write may leave an incomplete
new candidate; never treat that as deliverable.
