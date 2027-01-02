"""Explicit current-turn text attachment, never infer ownership from last content."""
from copy import deepcopy
from tool_part_owner_receipt import review

def attach(plan,contents):
    """Return new candidate; already-correct result is idempotent.

    The caller must supply approved current-turn response IDs and texts.
    No deletion or relocation of existing text is attempted.
    """
    before=review(plan,contents)
    if before["owner"] is None:
        raise ValueError("missing or ambiguous response group")
    candidate=deepcopy(contents)
    if before["matched"]:
        return candidate
    if any(row["occurrences"] for row in before["parts"]):
        raise ValueError("existing partial, duplicate or differently owned text")
    target=candidate[before["owner"]]
    target["parts"].extend({"text":t} for t in plan["texts"])
    if not review(plan,candidate)["matched"]:
        raise ValueError("candidate receipt did not match")
    return candidate

def attach_adk_request(plan,request):
    """Mutate only the selected existing request content after full preflight.

    Call before sending and without the competing attachment plugin.
    Caller owns current invocation and request; no session retention.
    """
    from google.genai import types
    original=[c.model_dump(mode="json",exclude_none=True) for c in request.contents]
    before=review(plan,original)
    candidate=attach(plan,original)
    if before["matched"]:return before
    idx=before["owner"]
    # Preserve original content object identity (including transient tracking).
    new_parts=[types.Part.model_validate(p) for p in candidate[idx]["parts"][len(original[idx]["parts"]):]]
    original_parts=request.contents[idx].parts
    request.contents[idx].parts=list(original_parts)+new_parts
    after=review(plan,[c.model_dump(mode="json",exclude_none=True) for c in request.contents])
    if not after["matched"]:
        request.contents[idx].parts=original_parts
        raise ValueError("request receipt mismatch")
    return after
