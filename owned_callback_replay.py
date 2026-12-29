"""Actual CPython asyncio callback lifetime with explicit cyclic-GC control."""
import asyncio,gc,json,sys,weakref
from owned_callback_receipt import invoke,review

class Payload:
    def __init__(self,size):self.buffer=bytearray(size)

def fail(payload):raise ValueError('synthetic callback failure')

async def trial(mode,count,size):
    loop=asyncio.get_running_loop();refs=[];native_errors=[];out=[]
    previous=loop.get_exception_handler()
    loop.set_exception_handler(lambda _l,c:native_errors.append(type(c['exception']).__name__))
    try:
        for i in range(count):
            payload=Payload(size);refs.append(weakref.ref(payload))
            if mode=='native':loop.call_soon(fail,payload)
            else:loop.call_soon(invoke,'worker',str(i),fail,out.append,payload)
            del payload
        # A scheduler barrier, not a timing-based sleep or timeout.
        await asyncio.sleep(0);await asyncio.sleep(0)
        before=sum(r() is not None for r in refs)
        if mode=='native':assert native_errors==['ValueError']*count and not out
        else:
            expected=[{'owner':'worker','call_id':str(i),'status':'error','error_type':'ValueError'} for i in range(count)]
            assert review(expected,out)['matched'] and not native_errors
        gc.collect();after=sum(r() is not None for r in refs)
        return {'mode':mode,'callbacks':count,'payload_bytes_each':size,'reported_errors':len(native_errors)+len(out),'live_before_collection':before,'live_after_collection':after,'retained_payload_bytes_before':before*size}
    finally:loop.set_exception_handler(previous)

def replay():
    enabled=gc.isenabled();gc.disable();rows=[]
    try:
        for count in (1,4,16,64):
            for size in (1024,131072,524288):
                for mode in ('native','owned'):
                    gc.collect();row=asyncio.run(trial(mode,count,size));rows.append(row)
        return {'python':sys.version.split()[0],'automatic_cyclic_gc':'disabled_for_isolated_replay','trials':rows}
    finally:
        gc.collect()
        if enabled:gc.enable()
if __name__=='__main__':print(json.dumps(replay(),sort_keys=True,indent=2))
