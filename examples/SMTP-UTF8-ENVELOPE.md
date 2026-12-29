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
