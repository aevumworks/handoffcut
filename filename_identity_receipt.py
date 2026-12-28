"""Encode POSIX filename bytes for a UTF-8 tool result without identity collisions.

Tokens represent bytes, not authorized paths. Never open files from model output
using this helper; an application must separately check its approved roster.
"""
import base64
import json
from itertools import islice


def display_name(raw):
    return raw.decode("utf-8", "surrogateescape").encode("utf-8", "backslashreplace").decode("utf-8")


def token(raw):
    if type(raw) is not bytes or not 1 <= len(raw) <= 255 or raw in (b".", b"..") or b"/" in raw or b"\0" in raw:
        raise ValueError("bounded single POSIX filename required")
    return base64.urlsafe_b64encode(raw).decode("ascii")


def encode_roster(names):
    names = list(islice(names,129))
    if not 1 <= len(names) <= 128:
        raise ValueError("roster budget")
    records = [{"id_b64": token(n), "display": display_name(n)} for n in names]
    if len({r["id_b64"] for r in records}) != len(records):
        raise ValueError("duplicate identity")
    return json.dumps({"format": "posix-filename-bytes-v1", "entries": records},
                      ensure_ascii=False, separators=(",", ":"))


def verify_roster(text, names):
    """Compare exact ordered identities against independently supplied byte names."""
    try:
        if type(text) is not str or len(text.encode("utf-8")) > 512*1024:
            return False
        def unique(pairs):
            out = {}
            for k, v in pairs:
                if k in out:
                    raise ValueError("duplicate key")
                out[k] = v
            return out
        actual = json.loads(text, object_pairs_hook=unique)
        return actual == json.loads(encode_roster(names))
    except (ValueError, UnicodeError, TypeError, RecursionError):
        return False
