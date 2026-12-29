"""Read-only preflight and receiver receipt for exact Unicode scalar tool text."""
import hashlib


MAX_CODEPOINTS=262144


def inspect_output(output):
    if not isinstance(output,str) or len(output)>MAX_CODEPOINTS:
        raise ValueError("bounded string tool output required")
    invalid=[]
    for i,ch in enumerate(output):
        if 0xd800<=ord(ch)<=0xdfff:
            invalid.append(i)
    if invalid:
        # Do not silently replace, join or escape code units. A literal
        # spelling of an escaped code unit is a distinct, valid string.
        return {"sendable_utf8":False,"codepoint_count":len(output),
                "surrogate_count":len(invalid),"first_surrogate_offsets":invalid[:16],
                "utf8_sha256":None,"utf8_bytes":None}
    raw=output.encode("utf-8","strict")
    return {"sendable_utf8":True,"codepoint_count":len(output),"surrogate_count":0,
            "first_surrogate_offsets":[],"utf8_sha256":hashlib.sha256(raw).hexdigest(),
            "utf8_bytes":len(raw)}


def review(expected_call, expected_output, observed_call, observed_output):
    if not isinstance(expected_call,str) or not expected_call or len(expected_call)>256:
        raise ValueError("expected call identity required")
    if not isinstance(observed_call,str) or not observed_call or len(observed_call)>256:
        raise ValueError("observed call identity required")
    expected=inspect_output(expected_output)
    observed=inspect_output(observed_output)
    same_call=expected_call==observed_call
    same_text=expected["sendable_utf8"] and observed["sendable_utf8"] and expected["utf8_sha256"]==observed["utf8_sha256"]
    return {"matched":same_call and same_text,"call_matches":same_call,
            "exact_utf8_matches":same_text,"expected":expected,"observed":observed,
            "scope":"observed_text_and_call_identity_only",
            "repaired":False,"replayed":False,"tool_execution_verified":False}
