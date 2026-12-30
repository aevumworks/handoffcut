# Redirect following is not a security-testing authorization boundary

A caller may approve one exact HTTPS origin, but an automatic redirect
can change the scheme, hostname or port. The HTTP client is behaving
as designed; this is **not a claimed HTTPX vulnerability**. A caller's
security policy must be independently enforced at the final request
boundary, rather than inferred from the first request.

This entirely local experiment uses only fictional .invalid names
and actual HTTPX MockTransport receivers. No DNS, socket, credentials,
third-party service, or real security testing is involved. Five redirect
statuses, seven destination profiles, synchronous and asynchronous clients,
and unguarded versus preflight-guarded routes yield 140 cases per release.

Actual HTTPX 0.28.1, 0.29.0 and HTTPX2 2.18.4: across 420 cases the
unguarded mock receives 120 requests outside the stipulated exact origin.
The strict check refuses all 120 before the mock receiver; all 90
same-origin guarded controls succeed. No denied request is sent to
a real network.

The helper is a conservative exact ASCII HTTPS-origin admission
predicate with default port only. It is not a general URL parser,
SSRF protection, production security scanner, or proof of permission.
It does not approve paths, methods, actions, test accounts, DNS,
IP addresses or any activity on a real site. An exact origin match is
only one necessary condition for an independently authorized action.
The fake receiver records the actual parsed request URL, not a guessed
redirect string.

```sh
python -S -B -m unittest test_redirect_scope_receipt
python -B redirect_scope_replay.py httpx
python -B redirect_scope_replay.py httpx2
```

The first command needs no package; the other commands only use the
selected local HTTP client and its mock transport. No real endpoint
should be substituted into this diagnostic.
