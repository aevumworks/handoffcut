"""Preserve explicit Gemini Content boundaries in a mixed content list."""


def adapt(contents):
    """Use public Content validation only for clearly identified full-turn dicts.

    Part dictionaries, typed Content, strings and other SDK objects are
    passed through; this narrow adapter does not normalize other modalities.
    """
    from google.genai import types
    if not isinstance(contents,list) or not contents:
        raise ValueError("nonempty mixed content list required")
    can=[]
    for entry in contents:
        if isinstance(entry,dict) and ("role" in entry or "parts" in entry):
            if (set(entry)!={"role","parts"} or entry["role"] not in ("user","model")
                    or not isinstance(entry["parts"],list) or not entry["parts"]):
                raise ValueError("explicit full turn requires role and nonempty parts")
            can.append(types.Content.model_validate(entry))
        else:
            can.append(entry)
    return can


def accept(expected, actual):
    """Compare complete ordered role/part payloads, not flattened text or count."""
    if not isinstance(expected,list) or not isinstance(actual,list):
        raise ValueError("ordered lists required")
    def canonical(rows):
        import json
        for row in rows:
            if (not isinstance(row,dict) or set(row)!={"role","parts"}
                    or row["role"] not in ("user","model") or not isinstance(row["parts"],list)):
                raise ValueError("explicit turn roster required")
        # Preserve bool vs number, array order, string whitespace, and member types.
        return [json.dumps(row,sort_keys=True,ensure_ascii=False,allow_nan=False) for row in rows]
    left,right=canonical(expected),canonical(actual)
    return {"matched":left==right,"expected_count":len(left),"observed_count":len(right),
            "mismatched_positions":[i for i in range(max(len(left),len(right)))
                                    if i>=len(left) or i>=len(right) or left[i]!=right[i]]}


if __name__=="__main__":
    import argparse,hashlib,json
    from pathlib import Path
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("expected")
    parser.add_argument("expected_sha256")
    parser.add_argument("actual")
    args=parser.parse_args()
    try:
        approved=Path(args.expected).read_bytes()
        if hashlib.sha256(approved).hexdigest()!=args.expected_sha256:
            raise ValueError("approved turn roster digest mismatch")
        receipt=accept(json.loads(approved),json.loads(Path(args.actual).read_bytes()))
    except (ValueError,TypeError,OSError) as exc:
        parser.exit(2,f"Turn evidence unavailable: {exc}\n")
    print(json.dumps(receipt,sort_keys=True))
    raise SystemExit(int(not receipt["matched"]))
