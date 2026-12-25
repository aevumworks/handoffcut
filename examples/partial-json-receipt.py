"""Actual jiter partial parsing can equal final value before the JSON is complete."""
import importlib.metadata
import json

import jiter


def replay():
    fixtures = [
        {"city":"Seoul","qty":12,"note":"汉字"},
        {"value":1}, {"value":10}, {"value":True}, {"value":[1,2]}
    ]
    rows=[]
    for obj in fixtures:
        raw=json.dumps(obj,ensure_ascii=False,separators=(",",":")).encode("utf-8")
        for mode in (True,"trailing-strings"):
            same,valid,all_keys=[],[],[]
            for end in range(1,len(raw)):
                prefix=raw[:end]
                # Independent complete parser controls the syntax verdict.
                try:
                    json.loads(prefix)
                    valid.append(end)
                except (UnicodeError,ValueError):
                    pass
                try:
                    value=jiter.from_json(prefix,partial_mode=mode)
                except ValueError:
                    continue
                if value==obj:
                    same.append(end)
                if isinstance(value,dict) and value.keys()==obj.keys():
                    all_keys.append(end)
            if jiter.from_json(raw,partial_mode=mode)!=obj or json.loads(raw)!=obj:
                raise AssertionError("complete control disagrees")
            rows.append({"fixture":len(rows)//2,"bytes":len(raw),
                         "mode":"on" if mode is True else mode,
                         "proper_prefixes":len(raw)-1,
                         "proper_prefix_full_value_offsets":same,
                         "proper_prefix_all_key_offsets":all_keys,
                         "proper_prefix_complete_syntax_offsets":valid})
    # Conversely, complete syntax does not prove that an external stream
    # has reached its terminal event: the final whitespace may be outstanding.
    complete_but_nonterminal=b'{"value":1}'
    control={"strict_value_equals_final":json.loads(complete_but_nonterminal)==json.loads(complete_but_nonterminal+b" "),
             "terminal_event_observed":False}
    return {"jiter":importlib.metadata.version("jiter"),"rows":rows,"control":control}


if __name__ == "__main__":
    print(json.dumps(replay(),indent=2))
