"""Build one explicit parser selection for new literal-text Responses calls.

A deliberately restricted caller-side helper, not a general SDK wrapper.
"""
from copy import deepcopy
from response_format_receipt import canonical

# Only options that cannot replace the selected output format or history.
EXTRA_FIELDS={"metadata","store","temperature","top_p","max_output_tokens","user"}

def build(*,model,input_text,output_model,extra_body=None):
    if type(model) is not str or not model or type(input_text) is not str:
        raise ValueError("fresh model and literal input required")
    if output_model is not None and not isinstance(output_model,type):
        raise ValueError("explicit parser class or None required")
    if extra_body is not None:
        if type(extra_body) is not dict or set(extra_body)-EXTRA_FIELDS:
            raise ValueError("extra_body may not select format, input or history")
        canonical(extra_body) # detached ordinary JSON, no special merge sentinels
    args={"model":model,"input":input_text}
    if output_model is None:args["text"]={"format":{"type":"text"}}
    else:args["text_format"]=output_model
    if extra_body is not None:args["extra_body"]=deepcopy(extra_body)
    return args
