"""Replay nested field presence across real OpenAI SDK serialization boundaries."""
import json
from itertools import product
from openai.types.chat import ChatCompletionChunk

VALUES = [("absent", {}), ("null", {"value": None}),
          ("empty", {"value": ""}), ("text", {"value": "fixture"})]


def field(key, value):
    return {key: value["value"]} if "value" in value else {}


def classify():
    observations = {name: [] for name in ("ordinary_values", "model_dump", "exclude_none",
                                           "exclude_unset", "sdk_to_dict", "sdk_to_json")}
    exact = {name: 0 for name in observations if name != "ordinary_values"}
    selected = dict(exact)
    for (a, av), (b, bv) in product(VALUES, repeat=2):
        delta = field("content", av) | field("refusal", bv)
        body = {"id": "fixture", "created": 0, "model": "fixture",
                "object": "chat.completion.chunk",
                "choices": [{"index": 0, "delta": delta}]}
        obj = ChatCompletionChunk.model_validate(body)
        typed_delta = obj.choices[0].delta
        observations["ordinary_values"].append([typed_delta.content, typed_delta.refusal])
        APIs = {"model_dump": obj.model_dump(),
                "exclude_none": obj.model_dump(exclude_none=True),
                "exclude_unset": obj.model_dump(exclude_unset=True),
                "sdk_to_dict": obj.to_dict(),
                "sdk_to_json": json.loads(obj.to_json())}
        for name, serialized in APIs.items():
            observed = serialized["choices"][0]["delta"]
            observations[name].append(observed)
            reloaded = ChatCompletionChunk.model_validate(serialized).choices[0].delta
            # Values and original presence, not only values.
            if observed.keys() & {"content", "refusal"} == delta.keys() and all(observed[k] == v for k, v in delta.items()):
                selected[name] += 1
            if (reloaded.model_fields_set == set(delta) and
                {key: getattr(reloaded, key) for key in delta} == delta):
                exact[name] += 1
    return {"cases": 16,
            "distinct_observations": {key: len({json.dumps(v, sort_keys=True) for v in values})
                                      for key, values in observations.items()},
            "exact_presence_roundtrips": exact, "selected_presence_roundtrips": selected}


if __name__ == "__main__":
    result = classify()
    print(json.dumps(result, indent=2, sort_keys=True))
    expected = {"model_dump": 9, "exclude_none": 9, "exclude_unset": 16,
                "sdk_to_dict": 16, "sdk_to_json": 16}
    assert result["distinct_observations"] == {"ordinary_values": 9, **expected}
    assert result["selected_presence_roundtrips"] == expected
    assert result["exact_presence_roundtrips"] == {**expected, "model_dump": 0}
