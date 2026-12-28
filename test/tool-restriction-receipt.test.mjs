import {test} from 'node:test';
import assert from 'node:assert/strict';
import {restrictionReceipt} from '../tool-restriction-receipt.mjs';
const base=['A','B','C'],rules=[{mode:'AUTO',allowedFunctionNames:['A','B']},{mode:'AUTO',allowedFunctionNames:['B','C']}];
test('independent restrictions intersect, not union',()=>{
    const exact=restrictionReceipt(base,rules,{mode:'AUTO',allowedFunctionNames:['B']});
    assert.equal(exact.exact,true);
    const widened=restrictionReceipt(base,rules,{mode:'AUTO',allowedFunctionNames:['A','B','C']});
    assert.deepEqual(widened.excess,['A','C']);assert.equal(widened.withinApproved,false);
});
test('none is safe but subset is not exact; missing/empty list ambiguous',()=>{
    const narrow=restrictionReceipt(base,rules,{mode:'NONE',allowedFunctionNames:[]});
    assert.equal(narrow.withinApproved,true);assert.equal(narrow.exact,false);
    for(const observed of [{mode:'AUTO'},{mode:'ANY',allowedFunctionNames:[]},{mode:'NONE',allowedFunctionNames:['A']}])
        assert.equal(restrictionReceipt(base,rules,observed).ambiguous,true);
});
test('unknown or duplicate independently approved names refused',()=>{
    assert.throws(()=>restrictionReceipt(base,[{mode:'AUTO',allowedFunctionNames:['unknown']}],{mode:'NONE'}));
    assert.throws(()=>restrictionReceipt(base,[{mode:'AUTO',allowedFunctionNames:['A','A']}],{mode:'NONE'}));
    assert.throws(()=>restrictionReceipt(base,[{mode:'NONE',allowedFunctionNames:['A']}],{mode:'NONE'}));
});
