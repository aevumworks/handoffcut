"""Read-only diagnostic receipt for a trusted, parsed HTTP error body.

A singular error message and the body retained by an SDK exception are
different observations. This helper never decides whether to retry or
makes a request. Raw message strings are never included in a receipt.
"""


def diagnostic(body):
    if type(body) is dict:
        error=body.get("error",body)
        source="object"
    elif type(body) is list and len(body)==1 and type(body[0]) is dict and "error" in body[0]:
        error=body[0]["error"]
        source="single_wrapped_error"
    else:
        return "unavailable",None
    message=error.get("message") if type(error) is dict else None
    if type(message) is not str or not message:
        return "unavailable",None
    return source,message


def review(status,approved_body,observed_body,observed_status,exception_text):
    """Measure the pinned SDK surface profile without logging body contents."""
    if type(status) is not int or not 400<=status<=599 or type(observed_status) is not int or type(exception_text) is not str:
        raise ValueError("HTTP error status and explicit exception text required")
    source,message=diagnostic(approved_body)
    # OpenAI Python 3.76.1 intentionally strips a top-level error wrapper
    # for mapping bodies but retains the entire list for list bodies.
    expected_body=approved_body.get("error",approved_body) if type(approved_body) is dict else approved_body
    def same(a,b):
        if type(a) is not type(b):return False
        if type(a) is dict:
            return a.keys()==b.keys() and all(same(a[k],b[k]) for k in a)
        if type(a) is list:
            return len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
        return a==b
    expected_text=f"Error code: {status}"+(f" - {message}" if message is not None else "")
    return {"status_matches":status==observed_status,
            "sdk_body_profile_matches":same(expected_body,observed_body),
            "diagnostic_source":source,
            "message_available":message is not None,
            "display_matches":exception_text==expected_text,
            "status_only_display":exception_text==f"Error code: {status}"}
