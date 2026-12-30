"""Compare approved subclass fields before/after a model handoff and serialization."""
def assess(expected,observed,serialized,same_instance):
    if type(expected) is not dict or not expected or type(same_instance) is not bool:
        raise ValueError("explicit expected field map and instance observation required")
    if observed is not None and type(observed) is not dict or serialized is not None and type(serialized) is not dict:
        raise ValueError("observed fields must be object or unavailable")
    def exact(a,b):
        import json
        return json.dumps(a,sort_keys=True,allow_nan=False)==json.dumps(b,sort_keys=True,allow_nan=False)
    def present(record):
        return record is not None and all(k in record and exact(expected[k],record[k]) for k in expected)
    return {"runtime_preserved":present(observed),"wire_preserved":present(serialized),"same_instance":same_instance}

def approved_projection(observed,approved_fields):
    """Select only independently approved fields, refusing missing fields."""
    if type(observed) is not dict or type(approved_fields) not in (list,tuple) or not approved_fields or any(type(k) is not str or not k for k in approved_fields) or len(set(approved_fields))!=len(approved_fields):
        raise ValueError("explicit field roster required")
    if any(k not in observed for k in approved_fields):
        raise ValueError("approved field unavailable")
    return {k:observed[k] for k in approved_fields}
