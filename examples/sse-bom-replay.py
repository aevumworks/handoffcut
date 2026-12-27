"""Compare complete JSON payloads from pinned native SSE decoders, offline."""
import asyncio
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess


def fixtures():
    delta = 'data: {"type":"response.output_text.delta","delta":"你好🌍\ufeff"}'
    terminal = ('data: {"type":"response.completed","response":'
                '{"id":"demo-1","status":"completed","output":[]}}')
    normal = delta + "\n\n" + terminal + "\n\n"
    bodies = {
        "lf_unicode": normal,
        "cr_only": normal.replace("\n", "\r"),
        "mixed_crlf_lf": delta + "\r\n\n" + terminal + "\r\n\n",
        "mixed_lf_crlf": delta + "\n\r\n" + terminal + "\n\r\n",
        "leading_bom": "\ufeff" + normal,
        "double_bom": "\ufeff\ufeff" + normal,
        "midstream_bom": ": heartbeat\n\n\ufeff" + normal,
        "multiline": delta + "\n\n" + terminal.replace(
            ',"response":', ',\ndata: "response":') + "\n\n",
        "comment": delta + "\n\n" + terminal + "\n: heartbeat\n\n",
    }
    expected = [json.loads(delta[6:]), json.loads(terminal[6:])]
    return [
        {"name": name, "wire": wire, "interrupted": False,
         "expected": expected[1:] if name in {"double_bom", "midstream_bom"} else expected}
        for name, wire in bodies.items()
    ]


def partitions(body):
    yield [body]
    for index in range(1, len(body)):
        yield [body[:index], body[index:]]
    yield [body[index:index + 1] for index in range(len(body))]


async def async_parts(parts):
    for part in parts:
        yield part


def canonical(items):
    return json.dumps(items, sort_keys=True, ensure_ascii=False)


def summarize(counter, expected):
    return [
        {"decoded": json.loads(key), "count": count,
         "matches_expected": key == canonical(expected)}
        for key, count in sorted(counter.items())
    ]


async def replay():
    from openai._streaming import SSEDecoder
    import openai

    source = fixtures()
    process = subprocess.run(
        ["node", str(Path(__file__).with_name("sse-bom-node.mjs"))],
        input=json.dumps(source), text=True, capture_output=True,
        timeout=120, check=True,
    )
    node = json.loads(process.stdout)
    output = {"scope": "synthetic_offline_sse_payload",
              "python_sdk": openai.__version__, "node_sdk": node["version"], "cases": {}}
    for case in source:
        name = case["name"]
        body = case["wire"].encode("utf-8")
        sync, async_, native_node = Counter(), Counter(), Counter()
        for parts in partitions(body):
            sync[canonical([
                json.loads(event.data) for event in SSEDecoder().iter_bytes(iter(parts))
                if event.data
            ])] += 1
            async_[canonical([
                json.loads(event.data)
                async for event in SSEDecoder().aiter_bytes(async_parts(parts))
                if event.data
            ])] += 1
        for entry in node["fixtures"][name]["results"]:
            assert not entry["error"]
            native_node[canonical(entry["events"])] += entry["count"]
        count = len(body) + 1
        assert sum(sync.values()) == sum(async_.values()) == sum(native_node.values()) == count
        expected = case["expected"]
        output["cases"][name] = {
            "wire_sha256": hashlib.sha256(body).hexdigest(), "partitions": count,
            "expected": expected, "node": summarize(native_node, expected),
            "python_sync": summarize(sync, expected), "python_async": summarize(async_, expected),
        }
    return output


if __name__ == "__main__":
    print(json.dumps(asyncio.run(replay()), sort_keys=True, ensure_ascii=False, indent=2))
