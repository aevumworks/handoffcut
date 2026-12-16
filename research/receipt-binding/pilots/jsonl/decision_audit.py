"""Offline JSONL decision fixture. Source identity and completeness are supplied, not proven."""

import json
from pathlib import Path


_FIELDS = {"obligation", "source", "state", "reason", "tick", "receipt_id"}


def _object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON field")
    return obj


def _identifier(value):
    return isinstance(value, str) and bool(value.strip())


def _validate(row):
    if not isinstance(row, dict) or row.keys() != _FIELDS:
        raise ValueError("expected exactly the decision fields")
    if not all(_identifier(row[k]) for k in ("obligation", "source", "receipt_id")):
        raise ValueError("missing identifier")
    if row["state"] not in ("queued", "send", "suppress"):
        raise ValueError("invalid state")
    if (type(row["tick"]) is not int or row["tick"] < 0
            or not isinstance(row["reason"], str) or (row["state"] == "suppress" and not row["reason"])):
        raise ValueError("expected integer tick and string reason")
    for value in row.values():
        if isinstance(value, str):
            value.encode("utf-8")  # Reject unpaired surrogates in JSON escapes.


def write_log(path, rows):
    """Create a new fixture, validating rows before opening the file. Never overwrite."""
    lines = []
    for row in rows:
        _validate(row)
        lines.append(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    with Path(path).open("xb") as stream:
        stream.write("".join(lines).encode("utf-8"))


def _terminal(path, obligation, source, cutoff):
    seen = {}
    terminal = None
    with Path(path).open("rb") as stream:
        for line in stream:
            if not line.endswith(b"\n"):
                raise ValueError("torn record")
            row = json.loads(line.decode("utf-8"), object_pairs_hook=_object)
            _validate(row)
            if row["obligation"] != obligation or row["source"] != source or row["tick"] > cutoff:
                continue
            receipt = row["receipt_id"]
            if receipt in seen:
                if seen[receipt] != row:
                    raise ValueError("conflicting receipt")
                continue
            seen[receipt] = row
            if row["state"] != "queued":
                if terminal is not None:
                    raise ValueError("multiple terminal receipts")
                terminal = row
    return terminal


def decide(path, *, obligation, cutoff, source, authorized_reasons,
           effects_lower_bound, effects_complete, log_complete):
    """Classify one scope through cutoff (inclusive). An empty reason set forbids silence."""
    if not (_identifier(obligation) and _identifier(source) and type(cutoff) is int and cutoff >= 0
            and isinstance(authorized_reasons, (set, frozenset, list, tuple))
            and all(_identifier(reason) for reason in authorized_reasons)
            and type(effects_lower_bound) is int and effects_lower_bound >= 0
            and type(effects_complete) is bool and type(log_complete) is bool):
        return {"status": "invalid_evidence"}
    try:
        terminal = _terminal(path, obligation, source, cutoff)
    except (ValueError, TypeError, RecursionError):
        return {"status": "invalid_evidence"}
    except OSError:
        return {"status": "error"}

    if effects_lower_bound > 0 or not authorized_reasons:
        silence = "not_intentional_silence"
    elif terminal is None:
        silence = "not_intentional_silence" if log_complete else "unknown"
    elif terminal["state"] != "suppress" or terminal["reason"] not in authorized_reasons:
        silence = "not_intentional_silence"
    elif effects_complete and log_complete:
        silence = "intentional_silence"
    else:
        silence = "unknown"
    return {"status": "ok", "silence": silence}
