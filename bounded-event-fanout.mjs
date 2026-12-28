/** Two explicit, cooperative consumers; bounded retained event count, not byte/RSS. */
export function boundedEventFanout(iterable,{capacity=4}={}){
    if(!Number.isSafeInteger(capacity)||capacity<1||capacity>4096)throw new RangeError('capacity must be 1..4096');
    const source=iterable[Symbol.asyncIterator]();
    const states=Array.from({length:2},()=>({active:true,queue:[],pending:null,maxQueued:0}));
    let pulling=false,terminal=null,cleanup=null,sourcePulls=0,producedEvents=0;
    const done=()=>({done:true,value:undefined});
    function clean(){
        if(!cleanup)cleanup=Promise.resolve().then(()=>source.return?.());
        return cleanup;
    }
    function finish(error,failed=false){
        terminal={failed,error};
        for(const state of states){
            if(!state.pending)continue;
            const waiter=state.pending;state.pending=null;
            if(failed)waiter.reject(error);else waiter.resolve(done());
        }
    }
    function pump(){
        const active=states.filter(s=>s.active);
        if(pulling||terminal||!active.some(s=>s.pending)||
           active.some(s=>!s.pending&&s.queue.length>=capacity))return;
        pulling=true;
        void Promise.resolve().then(()=>{
            if(terminal||!states.some(s=>s.active))return done();
            sourcePulls++;
            return source.next();
        }).then(step=>{
            if(terminal)return;
            if(step.done){finish();return;}
            const targets=states.filter(s=>s.active);
            // Clone all copies before making any event visible to a consumer.
            const copies=targets.map(()=>structuredClone(step.value));
            producedEvents++;
            targets.forEach((s,i)=>{
                if(s.pending){
                    const p=s.pending;s.pending=null;p.resolve({done:false,value:copies[i]});
                }else{
                    s.queue.push(copies[i]);s.maxQueued=Math.max(s.maxQueued,s.queue.length);
                }
            });
        }).catch(error=>{
            if(!terminal)finish(error,true);
            void clean().catch(()=>{});
        }).finally(()=>{pulling=false;pump();});
    }
    function make(state){
        const branch={
            [Symbol.asyncIterator](){return this;},
            next(){
                if(!state.active)return Promise.resolve(done());
                if(state.pending)return Promise.reject(new Error('concurrent next on one branch is unsupported'));
                if(state.queue.length){
                    const value=state.queue.shift();pump();
                    return Promise.resolve({done:false,value});
                }
                if(terminal){
                    state.active=false;
                    return terminal.failed?Promise.reject(terminal.error):Promise.resolve(done());
                }
                const promise=new Promise((resolve,reject)=>{state.pending={resolve,reject};});
                pump();return promise;
            },
            async return(){
                if(state.active){
                    state.active=false;state.queue.length=0;
                    if(state.pending){state.pending.resolve(done());state.pending=null;}
                    if(!states.some(s=>s.active)&&!terminal){
                        finish();await clean();
                    }else pump();
                }else if(!states.some(s=>s.active)&&cleanup){
                    // Explicit repeated close can await existing cooperative cleanup.
                    await cleanup;
                }
                return done();
            }
        };
        return branch;
    }
    return {
        branches:states.map(make),
        snapshot:()=>({sourcePulls,producedEvents,inFlight:pulling,
            queued:states.map(s=>s.queue.length),maxQueued:states.map(s=>s.maxQueued),
            awaiting:states.map(s=>s.pending!==null),active:states.map(s=>s.active)})
    };
}
