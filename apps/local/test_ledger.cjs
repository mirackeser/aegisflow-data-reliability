// SPDX-License-Identifier: Apache-2.0
// The sealed record book's page logic: one sentence for the whole book, worst first, and the state of each analysis.
const assert=require('node:assert/strict');
const L=require('./ledger.js');
const ok={intact:true,broken_at:null,entries:7,counts:{sealed:3,changed:0,unsealed:0},missing:[],rejected_on_load:false,
 analyses:[{id:'an-1',state:'sealed'},{id:'an-2',state:'changed'}]};
assert.equal(L.lgState(null),null);
assert.deepEqual(L.lgState(ok),{tone:'ok',key:'lg.s.ok',params:{n:7,sealed:3,unsealed:0}});
assert.equal(L.lgState({...ok,counts:{sealed:2,changed:0,unsealed:1}}).key,'lg.s.ok.unsealed');
assert.deepEqual(L.lgState({...ok,rejected_on_load:true}),{tone:'warn',key:'lg.s.rejected',params:{}});
assert.deepEqual(L.lgState({...ok,missing:['an-9'],rejected_on_load:true}),{tone:'warn',key:'lg.s.missing',params:{n:1}});
assert.deepEqual(L.lgState({...ok,counts:{sealed:2,changed:1,unsealed:0},missing:['an-9']}),{tone:'bad',key:'lg.s.changed',params:{n:1}});
assert.deepEqual(L.lgState({...ok,intact:false,broken_at:4,counts:{sealed:0,changed:2,unsealed:0}}),{tone:'bad',key:'lg.s.broken',params:{seq:4}},'a broken chain comes first');
assert.equal(L.lgShort('a'.repeat(60)+'bcde'),'aaaaaaaaaaaa…bcde');assert.equal(L.lgShort(null),'—');
assert.equal(L.lgOf(ok,'an-2'),'changed');assert.equal(L.lgOf(ok,'an-3'),null);assert.equal(L.lgOf(null,'an-1'),null);
console.log('sealed record book page logic verified.');
