"""Fictional raw body bytes and independently designated response outcomes."""
import json

def encode(x):
    return json.dumps(x,separators=(",",":")).encode()

def fixtures(kind):
    chat=kind=="chat"
    ident={"id":"fixture","object":"chat.completion" if chat else "response"}
    normal=dict(ident,choices=[{"message":{"role":"assistant","content":"fixture"},"finish_reason":"stop","index":0}]) if chat else dict(ident,status="completed",output=[{"type":"message","role":"assistant","content":[{"type":"output_text","text":"fixture","annotations":[]}]}],error=None)
    terminal=dict(ident,choices=[{"message":{"role":"assistant","content":"fixture"},"finish_reason":"length","index":0}]) if chat else dict(ident,status="failed",output=[],error={"code":"fixture","message":"fictional"})
    empty=dict(ident,choices=[]) if chat else dict(ident,status="completed",output=[],error=None)
    tool=dict(ident,choices=[{"message":{"role":"assistant","content":None,"tool_calls":[{"id":"fixture","type":"function","function":{"name":"fixture","arguments":"{}"}}]},"finish_reason":"tool_calls","index":0}]) if chat else dict(ident,status="completed",output=[{"type":"function_call","name":"fixture","arguments":"{}","call_id":"fixture","id":"fixture"}],error=None)
    return [
      ("empty_bytes",200,b"", "invalid_json"),
      ("whitespace",200,b"\n   ","invalid_json"),
      ("truncated",200,b'{"id":',"invalid_json"),
      ("envelope_error",200,encode({"error":{"message":"fictional","code":502}}),"provider_error"),
      ("empty_object",200,b"{}","invalid_envelope"),
      ("empty_list",200,b"[]","invalid_envelope"),
      ("http_error",429,encode({"error":{"message":"fictional"}}),"http_error"),
      ("success",200,encode(normal),"content_envelope"),
      ("terminal",200,encode(terminal),"terminal_incomplete" if chat else "terminal_failed"),
      ("empty_output",200,encode(empty),"empty_output"),
      ("tool",200,encode(tool),"tool_pending"),
    ]

