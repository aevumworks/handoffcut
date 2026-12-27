"""Reproduce the exact leading-BOM boundary; no network/credentials."""
import argparse
import asyncio
import json
from collections import Counter

import openai
from openai._streaming import SSEDecoder

BOM = b"\xef\xbb\xbf"
CASES = [
    ("ordinary", b"data: first\n\ndata: last\n\n", ["first", "last"]),
    ("leading", BOM+b"data: first\n\ndata: last\n\n", ["first", "last"]),
    ("leading_comment", BOM+b": heartbeat\r\n\r\ndata: last\r\n\r\n", ["last"]),
    ("double", BOM+BOM+b"data: first\n\ndata: last\n\n", ["last"]),
    ("after_comment", b": heartbeat\n\n"+BOM+b"data: first\n\ndata: last\n\n", ["last"]),
    ("leading_blank", b"\n"+BOM+b"data: first\n\ndata: last\n\n", ["last"]),
    ("content_bom", BOM+b"data: "+BOM+b"inside\n\n", ["\ufeffinside"]),
    ("large", BOM+b"data: "+b"x"*65536+b"\n\n", ["x"*65536]),
]


async def chunks(parts):
    for part in parts:
        yield part


def partitions(name, body):
    if name == "large":
        # Selected cuts exercise the first BOM and the 64-KiB fast path.
        return [[body]] + [[body[:i], body[i:]] for i in (1, 2, 3, 65536)]
    return [[body[:i], body[i:]] for i in range(len(body)+1)] + [[bytes([v]) for v in body]]


async def replay():
    totals = Counter()
    mismatches = Counter()
    by_case = {}
    for name, body, expected in CASES:
        result = {"sync_calls": 0, "async_calls": 0, "sync_mismatches": 0, "async_mismatches": 0}
        for parts in partitions(name, body):
            # Each pair uses the actual decoder twice, testing reset scope.
            decoder, async_decoder = SSEDecoder(), SSEDecoder()
            for _ in range(2):
                s = [e.data for e in decoder.iter_bytes(iter(parts))]
                a = [e.data async for e in async_decoder.aiter_bytes(chunks(parts))]
                for mode, actual in (("sync", s), ("async", a)):
                    result[mode+"_calls"] += 1
                    result[mode+"_mismatches"] += int(actual != expected)
                    totals[mode] += 1
                    mismatches[mode] += int(actual != expected)
        by_case[name] = result
    return {"sdk": openai.__version__, "native_decoder_calls": sum(totals.values()),
            "mismatches": sum(mismatches.values()), "by_case": by_case,
            "live_requests": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-fixed", action="store_true",
                        help="return 1 if any exact fixture text differs (for testing a candidate)")
    args = parser.parse_args()
    report = asyncio.run(replay())
    print(json.dumps(report, indent=2, sort_keys=True))
    return int(args.require_fixed and report["mismatches"] != 0)


if __name__ == "__main__":
    raise SystemExit(main())
