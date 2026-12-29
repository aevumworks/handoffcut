/** Actual stable/beta SDK requests, injected fetch only. */
import {createRequire} from 'node:module';
import {createHash} from 'node:crypto';
import {spawnSync} from 'node:child_process';
import {mkdtempSync,writeFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import assert from 'node:assert/strict';
const require=createRequire(import.meta.url);
const OpenAI=require('openai').default;
const sdkVersion=require('openai/version').VERSION;
assert.equal(sdkVersion,'7.82.1');
const ref=(namespace,name='lookup')=>({type:'function',name,...(namespace===undefined?{}:{namespace})});
const alpha=ref('alpha'), beta=ref('beta'), root=ref(undefined);
const first={remove:[alpha],add:[{reference:beta}]};
const cases=[
  ['exact',first,first],
  ['namespace_missing',first,{remove:[root],add:[{reference:beta}]}],
  ['wrong_namespace',first,{remove:[beta],add:[{reference:beta}]}],
  ['wrong_name',first,{remove:[ref('alpha','other')],add:[{reference:beta}]}],
  ['operation_swapped',first,{add:[{reference:alpha}],remove:[beta]}],
  ['extra_definition',first,{remove:[{...alpha,parameters:{type:'object'},strict:true}],add:[{reference:beta}]}],
  ['namespace_null',first,{remove:[{...alpha,namespace:null}],add:[{reference:beta}]}],
  ['duplicate',first,{remove:[alpha,alpha],add:[{reference:beta}]}],
  ['missing_addition',first,{remove:[alpha]}],
  ['unapproved_addition',first,{remove:[alpha],add:[{reference:beta},{reference:ref('gamma')}]}],
  ['valid_unqualified',{remove:[root]},{remove:[root]}],
  ['ordered_roster',{remove:[alpha,beta]},{remove:[beta,alpha]}],
  ['field_order_only',{remove:[alpha]},{remove:[{namespace:'alpha',name:'lookup',type:'function'}]}],
];
const tmp=mkdtempSync(join(tmpdir(),'tool-reference-fixture-'));
const sha=x=>createHash('sha256').update(x).digest('hex');
const rows=[];
let captured;
const client=new OpenAI({apiKey:'fictional',baseURL:'https://fixture.invalid/v1/',maxRetries:0,
  fetch:async(input,init)=>{
    const request=new Request(input,init);
    assert.equal(new URL(request.url).hostname,'fixture.invalid');
    captured=(await request.json()).input[0].tools;
    return Response.json({id:'resp_fixture',object:'response',output:[]});
  }});
try{
  for(const [endpoint,api] of [['stable',client.responses],['beta',client.beta.responses]]){
    for(const [name,approved,tools] of cases){
      captured=undefined;
      await api.create({model:'fictional-model',input:[{type:'configuration_update',tools}]});
      assert.deepEqual(captured,tools);
      const pinBuffer=JSON.stringify(approved);
      const approval=join(tmp,'approved.json'),observed=join(tmp,'observed.json');
      writeFileSync(approval,pinBuffer);writeFileSync(observed,JSON.stringify(captured));
      const result=spawnSync(process.env.PYTHON??'python',['-S','-B','function_reference_receipt.py',approval,observed,
        '--require-approval-sha256',sha(pinBuffer)],{encoding:'utf8',timeout:15000});
      const receipt=JSON.parse(result.stdout);
      const expected=['exact','valid_unqualified','field_order_only'].includes(name);
      assert.equal(receipt.matched,expected);
      assert.equal(result.status,expected?0:1);
      rows.push({endpoint,case:name,approved,observed:captured,approvalSha256:sha(pinBuffer),...receipt});
    }
  }
  console.log(JSON.stringify({sdk:sdkVersion,live_requests:0,rows},null,2));
}finally{rmSync(tmp,{recursive:true,force:true});}
