"""Real offline ADK context filter vs independently batched windows."""
import asyncio
import hashlib
import itertools
import json
from importlib.metadata import version
from batch_context_window import select_invocations,review

def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def content_dump(contents):
    return [c.model_dump(mode="json",exclude_none=True) for c in contents]

async def replay():
    from google.adk.models.llm_request import LlmRequest
    from google.adk.plugins.context_filter_plugin import ContextFilterPlugin
    from google.genai import types
    rows=[]
    for profile,keep,batch in itertools.product(("text","tool"),(1,2,5),(1,2,3,5)):
        plugin=ContextFilterPlugin(num_invocations_to_keep=keep,remove_amount=batch)
        groups=[]
        observed=[];selected=[];native_starts=[];adapter_starts=[]
        ids=[str(n) for n in range(1,25)]
        for i in ids:
            groups.append([types.UserContent(f"q:{i}")])
            history=[item for group in groups for item in group]
            req=LlmRequest(contents=list(history))
            before=content_dump(history)
            await plugin.before_model_callback(callback_context=None,llm_request=req)
            def roster(contents):
                return [c.parts[0].text[2:] for c in contents if c.role=="user" and c.parts[0].text and c.parts[0].text.startswith("q:")]
            native=roster(req.contents)
            expected=select_invocations(groups,keep,batch)
            normalized=roster(expected)
            # Independent repeated dropping of whole groups as a reference.
            reference=list(groups)
            while len(reference)>=keep+batch:
                reference=reference[batch:]
            assert content_dump(expected)==content_dump([p for group in reference for p in group])
            assert len(reference)<=keep+batch-1
            native_reference=[p for group in groups[int(native[0])-1:] for p in group]
            assert content_dump(req.contents)==content_dump(native_reference)
            assert before==content_dump(history)
            native_starts.append(native[0]);adapter_starts.append(normalized[0])
            observed.append(native);selected.append(normalized)
            if profile=="tool" and int(i)%2==0:
                groups[-1].extend([
                    types.Content(role="model",parts=[types.Part.from_function_call(name="lookup",args={"id":i})]),
                    types.Content(role="user",parts=[types.Part.from_function_response(name="lookup",response={"id":i,"value":"invented"})])])
            groups[-1].append(types.ModelContent(f"a:{i}"))
        plan={"keep":keep,"batch":batch,"invocations":ids}
        native=review(plan,observed);adapter=review(plan,selected)
        assert adapter["matched"]
        changes=lambda starts:sum(a!=b for a,b in zip(starts,starts[1:]))
        rows.append({"profile":profile,"keep":keep,"batch":batch,"native_mismatches":native["mismatch_count"],"native_start_changes":changes(native_starts),"batch_start_changes":changes(adapter_starts),"native_retained_invocations":sum(map(len,observed)),"batch_retained_invocations":sum(map(len,selected)),"native_roster_sha":digest(observed),"batch_roster_sha":digest(selected)})
    return {"adk":version("google-adk"),"requests":sum(24 for _ in rows),"rows":rows}

if __name__=="__main__":
    print(json.dumps(asyncio.run(replay()),sort_keys=True,indent=2))
