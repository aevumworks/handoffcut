"""Compare recorded Chat Completions SSE selected logprobs with a final projection."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from logprob_sequence_receipt import decode, qualify, read

LIMIT = 1024 * 1024


def wire(raw, n):
    if not 0 < len(raw) <= LIMIT or type(n) is not int or not 1 <= n <= 64:
        raise ValueError("bounded stream and explicit choice roster required")
    text = raw.decode("utf-8-sig")
    lines = re.split(r"\r\n|\r|\n", text)
    if lines[-1] != "":
        raise ValueError("unterminated line")
    choices = [{"index": i, "content": [], "refusal": []} for i in range(n)]
    data = []
    done = False
    stream_id = None
    terminal = set()
    count = 0
    for line in lines[:-1]:
        if line.startswith(":"):
            continue
        if line == "":
            if not data:
                continue
            event = "\n".join(data)
            data = []
            if done:
                raise ValueError("payload after DONE")
            if event == "[DONE]":
                done = True
                continue
            doc = decode(event.encode("utf-8"))
            if not isinstance(doc, dict) or doc.get("object") != "chat.completion.chunk" or not isinstance(doc.get("id"), str) or not doc["id"] or not isinstance(doc.get("choices"), list):
                raise ValueError("unsupported event")
            if stream_id is not None and doc["id"] != stream_id:
                raise ValueError("mixed streams")
            stream_id = doc["id"]
            if not doc["choices"] and not isinstance(doc.get("usage"), dict):
                raise ValueError("empty non-usage chunk")
            indexes = set()
            for c in doc["choices"]:
                if not isinstance(c, dict):
                    raise ValueError("choice object required")
                i = c.get("index")
                if type(i) is not int or not 0 <= i < n or i in terminal or i in indexes:
                    raise ValueError("invalid choice lifecycle")
                indexes.add(i)
                delta = c.get("delta")
                if not isinstance(delta, dict) or set(delta) - {"role", "content", "refusal"} or ("role" in delta and delta["role"] != "assistant") or any(delta.get(k) is not None and not isinstance(delta[k], str) for k in ("content", "refusal")):
                    raise ValueError("unsupported delta")
                if c.get("finish_reason") not in (None, "stop") or "finish_reason" not in c:
                    raise ValueError("unsupported terminal")
                lp = c.get("logprobs")
                if lp is not None:
                    if not isinstance(lp, dict) or set(lp) - {"content", "refusal"}:
                        raise ValueError("unsupported logprob channel")
                    for kind in ("content", "refusal"):
                        rows = lp.get(kind)
                        if rows is None:
                            continue
                        if not isinstance(rows, list):
                            raise ValueError("logprob list required")
                        for row in rows:
                            if not isinstance(row, dict) or not {"token", "bytes", "logprob"} <= set(row):
                                raise ValueError("selected record incomplete")
                            count += 1
                            if count > 20000:
                                raise ValueError("record budget")
                            choices[i][kind].append({k: row[k] for k in ("token", "bytes", "logprob")})
                if c["finish_reason"] == "stop":
                    terminal.add(i)
        else:
            if done or not (line.startswith("data:") or line == "data"):
                raise ValueError("unsupported SSE line")
            value = line[5:] if line.startswith("data:") else ""
            data.append(value[1:] if value.startswith(" ") else value)
    if data or not done or terminal != set(range(n)) or stream_id is None:
        raise ValueError("incomplete captured stream")
    return qualify({"choices": choices})


def review(raw, final, n, pin):
    if hashlib.sha256(raw).hexdigest() != pin:
        raise ValueError("wire snapshot pin mismatch")
    a, b = wire(raw, n), qualify(decode(final))
    result = []
    for i in sorted(a.keys() | b.keys()):
        for kind in ("content", "refusal"):
            x, y = a.get(i, {}).get(kind), b.get(i, {}).get(kind)
            result.append({"index": i, "channel": kind, "match": x == y,
                           "wire_count": len(x) if x is not None else None,
                           "final_count": len(y) if y is not None else None})
    return {"matches": all(x["match"] for x in result), "channels": result,
            "wire_sha256": pin, "final_sha256": hashlib.sha256(final).hexdigest(),
            "scope": "selected observed logprobs; no authentication or top alternatives"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("wire", type=Path)
    p.add_argument("final", type=Path)
    p.add_argument("--choices", type=int, required=True)
    p.add_argument("--require-wire-sha256", required=True)
    a = p.parse_args()
    try:
        result = review(read(a.wire), read(a.final), a.choices, a.require_wire_sha256)
    except (ValueError, OSError, ArithmeticError, RecursionError, TypeError):
        p.exit(2, "wire logprob evidence unavailable\n")
    print(json.dumps(result, sort_keys=True))
    return int(not result["matches"])


if __name__ == "__main__":
    raise SystemExit(main())
