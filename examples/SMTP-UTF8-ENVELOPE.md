# A new SMTP transaction must not inherit a previous message's UTF8 option

[CPython #165031](https://github.com/python/cpython/issues/165031) reports
that smtplib can preserve UTF8 command encoding after a previous message.
Our actual CPython 3.12.16 `SMTP.sendmail` replay injects an in-memory
fictional socket and scripted replies. No connection is opened and no
email is delivered. All addresses end in the reserved example.invalid.

96 second-message attempts vary previous/current SMTPUTF8 option,
no/RSET/fresh session boundary, ASCII sender/recipient, non-ASCII
sender/recipient, mixed recipients, and native/preflight mode.
All 30 approved transactions in each mode match literal command bytes.
Three native disallowed envelopes complete; ten further disallowed
attempts emit partial commands before raising; five reject with no
command writes. The explicit envelope preflight refuses all 18
disallowed cases before the first new command. A permissive local
fixture completion is not evidence a real SMTP provider would accept it.

`preflight(sender, recipients, smtputf8, server_supports)` requires
an explicit option and negotiated support for the current message,
not a previously retained command encoding. It checks only simple
literal envelope mailboxes with ASCII domains (no quoted local part,
IDNA transformation, address-list parsing, or special syntax), not
SMTP headers, message-body transport encoding, delivery, account
authentication, concurrent session safety or send authorization.
`review` checks the exact command-write boundaries in this fixture,
not arbitrary TCP packet boundaries. No live sending wrapper is provided.

```sh
python -S -B -m unittest test_smtp_envelope_receipt
python -S -B -m examples.smtp_utf8_replay --full
```

## Compare an admitted stored envelope trace without message bytes

Independently approve a JSON record with `sender`, ordered
`recipients`, `smtputf8` and `server_supports` (the last two literal
booleans), and retain its SHA-256. Supply a separate capture with
`plan_sha256`, `commands_hex` (one canonical lower-case hex string per
MAIL/RCPT/DATA command write, including CRLF) and a literal
`data_write_observed` boolean. This is a controlled command-boundary
fixture format, not raw SMTP wire parsing. No message body is needed.

```sh
python -S -B smtp_envelope_receipt.py approved.json observed.json --require-approved-sha256 APPROVED_SHA256
python -S -B -m examples.smtp_utf8_cli_replay
```

Exit 0 means matching captured commands and a recorded data write;
1 means missing/changed command or no observed data write; 2 means
invalid/ineligible approval or unavailable evidence. This does not
authenticate the captured data-write marker, prove message delivery,
set session state, or authorize sending. The verifier never opens a
network connection and does not echo addresses or message content.
The native fixture replay verifies seven subprocess decisions from
actual command writes: three approved passes, missing recipient and
missing data marker fail, wrong plan fingerprint and retained UTF8
without a current option are refused.
