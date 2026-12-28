"""Actual Agents SDK multi-processor callbacks, no model or trace exporter."""
import contextvars
import hashlib
import importlib.metadata
import json
from pathlib import Path
import sys
from types import SimpleNamespace

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from trace_scope_receipt import review

def run():
    from agents.tracing.provider import SynchronousMultiTracingProcessor
    from agents.tracing import TracingProcessor
    import agents.tracing.provider as provider
    from contextvars import ContextVar
    cases = []
    def scenario(name, count, mode, *, mutation=None, nested=False):
        value = ContextVar("invented_scope_value",default="root")
        events = []
        class P(TracingProcessor):
            def __init__(self, name):
                self.name = name
                self.tokens = {}
            def start(self, id):
                before = value.get()
                self.tokens[id] = value.set(id+":"+self.name)
                events.append(dict(scope=id,processor=self.name,phase="start",before=before,after=value.get()))
            def end(self, id):
                before = value.get()
                t = self.tokens.pop(id,None)
                if t is None:
                    phase = "orphan"
                else:
                    phase = "end"
                    value.reset(t)
                events.append(dict(scope=id,processor=self.name,phase=phase,before=before,after=value.get()))
            def on_trace_start(self,x): self.start(x.trace_id)
            def on_trace_end(self,x): self.end(x.trace_id)
            def on_span_start(self,x): self.start(x.span_id)
            def on_span_end(self,x): self.end(x.span_id)
            def shutdown(self): pass
            def force_flush(self): pass
        multi=SynchronousMultiTracingProcessor()
        original=[P(chr(65+i)) for i in range(count)]
        multi.set_processors(original)
        trace=SimpleNamespace(trace_id="trace")
        span=SimpleNamespace(span_id="span")
        actual_starts=[["trace",p.name] for p in original]
        multi.on_trace_start(trace)
        if nested:
            actual_starts += [["span",p.name] for p in original]
            multi.on_span_start(span)
        if mutation=="remove":
            multi.remove_processor(original[0])
        if mutation=="add":
            multi.add_tracing_processor(P("C"))
        if mode=="reverse-current":
            multi.set_processors(list(reversed(multi.get_processors())))
        elif mode=="reverse-start-snapshot":
            multi.set_processors(list(reversed(original)))
        if nested:
            multi.on_span_end(span)
        multi.on_trace_end(trace)
        result=review(events,actual_starts)
        assert result["final_context"]==value.get()
        cases.append(dict(case=name,mode=mode,mutation=mutation,nested=nested,
                          receipt=result,events=events))
    scenario("one-stable",1,"current")
    scenario("two-stable",2,"current")
    scenario("three-stable",3,"current")
    scenario("two-nested",2,"current",nested=True)
    scenario("two-reversed",2,"reverse-current")
    scenario("two-nested-reversed",2,"reverse-current",nested=True)
    scenario("remove-mid-scope",2,"reverse-current",mutation="remove")
    scenario("add-mid-scope",2,"reverse-current",mutation="add")
    scenario("remove-snapshot",2,"reverse-start-snapshot",mutation="remove")
    scenario("add-snapshot",2,"reverse-start-snapshot",mutation="add")
    expected=[True,False,False,False,True,True,False,False,True,True]
    assert [x["receipt"]["matched"] for x in cases]==expected
    return {"sdk":importlib.metadata.version("openai-agents"),
            "provider_sha256":hashlib.sha256(Path(provider.__file__).read_bytes()).hexdigest(),
            "scope":"actual callback aggregator; invented context tokens, no exporter or model",
            "cases":cases}
if __name__=="__main__":
    print(json.dumps(run(),indent=2))
