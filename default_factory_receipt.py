"""A small receipt for local, deterministic argument-default contracts."""
def review(expected, observed):
    """Compare schema property order, required fields, result and call count.

    This tests caller-provided expectations, not general schema equivalence.
    Rejection is a distinct expected outcome; only admitted calls may emit a result.
    """
    required_keys={"properties","required","status","output","handler_calls"}
    if set(expected)!=required_keys or set(observed)!=required_keys:
        raise ValueError("incomplete outcome receipt")
    for row in (expected,observed):
        props,req=row["properties"],row["required"]
        if (not isinstance(props,list) or not isinstance(req,list)
                or any(type(x) is not str for x in props+req)
                or len(props)!=len(set(props)) or len(req)!=len(set(req))
                or not set(req)<=set(props)
                or row["status"] not in ("returned","validation-error","factory-error")
                or type(row["handler_calls"]) is not int or row["handler_calls"]<0):
            raise ValueError("invalid outcome receipt")
        if row["status"]!="returned" and row["output"] is not None:
            raise ValueError("error outcome must not contain a returned value")
        if row["output"] is not None and type(row["output"]) is not str:
            raise ValueError("only text output supported")
    differences=[key for key in sorted(required_keys) if expected[key]!=observed[key]]
    return {"accepted":not differences,"differences":differences}
