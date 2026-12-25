"""Public SDK chat stream, synthetic in-memory transport; no API request leaves process."""
import asyncio
import json
import httpx2
import openai


def chunk(choices):
    obj={'id':'chatcmpl-fixture','object':'chat.completion.chunk','created':1,
         'model':'fixture','choices':choices}
    return ('data: '+json.dumps(obj,ensure_ascii=False)).encode('utf-8')


def fixtures():
    prefix=chunk([{'index':0,'delta':{'content':'图\u0085\u2028'},'finish_reason':None},
                  {'index':1,'delta':{'content':'😀'},'finish_reason':None}])+b'\r\n\r\n'
    end=lambda i: chunk([{'index':i,'delta':{},'finish_reason':'stop'}])
    a,b=end(0)+b'\n\n',end(1)+b'\n\n'
    done=b'data: [DONE]\n\n'
    return {'complete':(prefix+a+b+done,[0,1],True),
            'missing_choice':(prefix+a+done,[0],True),
            'truncated_final':(prefix+a+end(1)+b'\n',[0],False),
            'no_terminal':(prefix,[],False),
            'no_done':(prefix+a+b,[0,1],False)}


class SyncChunks(httpx2.SyncByteStream):
    def __init__(self,parts): self.parts=parts
    def __iter__(self): yield from self.parts


class AsyncChunks(httpx2.AsyncByteStream):
    def __init__(self,parts): self.parts=parts
    async def __aiter__(self):
        for p in self.parts: yield p


PARAMS={'model':'fixture','messages':[{'role':'user','content':'fictional fixture'}],
        'n':2,'stream':True}
CLIENT={'api_key':'offline-fixture','base_url':'https://fixture.invalid/v1','max_retries':0}


def observe(events):
    text={0:'',1:''}; endings={}; events_seen=[]
    for event in events:
        for choice in event.choices:
            events_seen.append({'index':choice.index,'finish_reason':choice.finish_reason})
            if choice.delta.content is not None:
                text[choice.index]+=choice.delta.content
            if choice.finish_reason is not None:
                endings[choice.index]=choice.finish_reason
    return {'text':[text[0],text[1]],'terminal_indices':sorted(endings),
            'all_requested_choices_have_finish_reason':set(endings)=={0,1},'events':events_seen}


def sync_read(parts):
    def handler(request):
        assert request.url.host=='fixture.invalid'
        assert json.loads(request.content)['n']==2
        return httpx2.Response(200,headers={'content-type':'text/event-stream'},stream=SyncChunks(parts))
    with openai.OpenAI(**CLIENT,http_client=httpx2.Client(transport=httpx2.MockTransport(handler))) as client:
        with client.chat.completions.create(**PARAMS) as stream:
            return observe(stream)


async def async_read(parts):
    async def handler(request):
        assert request.url.host=='fixture.invalid'
        assert json.loads(request.content)['n']==2
        return httpx2.Response(200,headers={'content-type':'text/event-stream'},stream=AsyncChunks(parts))
    http=httpx2.AsyncClient(transport=httpx2.MockTransport(handler))
    async with openai.AsyncOpenAI(**CLIENT,http_client=http) as client:
        async with await client.chat.completions.create(**PARAMS) as stream:
            return observe([event async for event in stream])


async def replay():
    out={}
    for label,(body,expected,fixture_done) in fixtures().items():
        # Whole body, irregular split, and each byte as its own chunk.
        layouts=[[body],[body[:9],body[9:175],body[175:]],
                 [body[i:i+1] for i in range(len(body))]]
        want={'text':['图\u0085\u2028','😀'],'terminal_indices':expected,
              'all_requested_choices_have_finish_reason':expected==[0,1],
              'events':[{'index':i,'finish_reason':None} for i in (0,1)] +
                       [{'index':i,'finish_reason':'stop'} for i in expected]}
        for parts in layouts:
            assert sync_read(parts)==want,label
            assert await async_read(parts)==want,label
        out[label]={**want,'fixture_contains_done_marker':fixture_done,'layouts_per_mode':len(layouts)}
    return {'openai':openai.__version__,'httpx2':httpx2.__version__,'cases':out}


if __name__=='__main__':
    print(json.dumps(asyncio.run(replay()),ensure_ascii=True,indent=2))
