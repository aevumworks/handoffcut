/** Copy each delivered plain SSE event before handing it to a consumer. */
export function isolateEvents(iterable) {
    const source=iterable[Symbol.asyncIterator]();
    let closed=false;
    let cleanup;
    const branch={
        [Symbol.asyncIterator](){return this;},
        async next(){
            if(closed)return {done:true,value:undefined};
            let step;
            try{step=await source.next();}
            catch(error){
                try{await branch.return();}catch{}
                throw error;
            }
            if(step.done){closed=true;return {done:true,value:undefined};}
            if(closed)return {done:true,value:undefined};
            try{return {done:false,value:structuredClone(step.value)};}
            catch(error){
                try{await branch.return();}catch{}
                throw error;
            }
        },
        async return(){
            if(!cleanup){
                closed=true;
                cleanup=Promise.resolve().then(()=>source.return?.());
            }
            await cleanup;
            return {done:true,value:undefined};
        }
    };
    return branch;
}

export function isolatedTee(stream){
    const [left,right]=stream.tee();
    return [isolateEvents(left),isolateEvents(right)];
}
