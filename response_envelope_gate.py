"""Opt-in, non-streaming SDK gate: inspect the HTTP body before normal parsing."""
from response_envelope_receipt import classify


def request_once(client, kind, **kwargs):
    """Return (receipt, parsed_object_or_None); does not retry or execute tools.

    Caller chooses a trusted SDK client, request and destination. The wrapper
    disables SDK retries for this request, not an outer caller's retry loop.
    It only admits the narrow completed-text envelope profile, not arbitrary
    model outputs. A successful receipt is not task correctness.
    """
    import openai
    if kind not in ("chat","responses") or kwargs.get("stream",False) is not False:
        raise ValueError("only explicit non-streaming chat or responses")
    single=client.with_options(max_retries=0)
    call=(single.chat.completions.with_raw_response.create if kind=="chat"
          else single.responses.with_raw_response.create)
    try:
        raw=call(**kwargs)
    except openai.APIStatusError:
        return {"outcome":"http_error","has_content_envelope":False},None
    except openai.OpenAIError:
        return {"outcome":"sdk_error","has_content_envelope":False},None
    try:
        verdict=classify(raw.status_code,raw.content,kind)
    except (ValueError,TypeError,RecursionError):
        return {"outcome":"invalid_evidence","has_content_envelope":False},None
    if not verdict["has_content_envelope"]:
        return verdict,None
    try:
        parsed=raw.parse()
    except (openai.OpenAIError,ValueError,TypeError,RecursionError):
        return {"outcome":"parse_error","has_content_envelope":False},None
    return verdict,parsed
