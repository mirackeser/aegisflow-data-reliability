// SPDX-License-Identifier: Apache-2.0
// The pre-flight check: column roles, shared and one-sided sensors, and the warnings tied to the engine's minimums.
const assert=require('node:assert/strict');
const P=require('./preflight.js');
const table=(header,rows)=>({header,rows});
const rows=n=>Array.from({length:n},(_,i)=>['2026-01-01T00:'+String(i%60).padStart(2,'0')+':00',String(20+i/10),String(i%3?'1.5':''),'x'+i]);
{const d=P.pfDescribe(table([' ts ','temp','flow','tag','blank'],rows(30).map(r=>[...r,''])));
 assert.equal(d.rows,30);assert.deepEqual(d.time,['ts']);assert.deepEqual(d.sensors,['temp','flow']);
 assert.deepEqual(d.columns.map(c=>c.role),['time','number','number','other','empty']);
 assert.equal(d.columns[2].empty,10,'blank cells are counted, the role uses the filled ones');}
{const d=P.pfDescribe(table(['v'],[['1e3'],['-.5'],['+2.'],['x']]));assert.equal(d.columns[0].role,'other','3 of 4 numbers is below 90%');}
assert.equal(P.pfDescribe(table(['v'],[['1'],['2']])).columns[0].role,'number');
const ref=P.pfDescribe(table(['ts','temp','flow','pressure'],rows(40).map(r=>[r[0],r[1],r[1],r[1]])));
{const cur=P.pfDescribe(table(['ts','temp','flow','new_sensor'],rows(40).map(r=>[r[0],r[1],r[1],r[1]])));
 const c=P.pfCompare([ref],cur);
 assert.deepEqual([c.common,c.onlyNew,c.onlyRef,c.ready],[['temp','flow'],['new_sensor'],['pressure'],true]);
 assert.deepEqual(c.warnings.map(w=>w.key),['only_ref','only_new']);}
{const other=P.pfDescribe(table(['time','a','b'],rows(40).map(r=>[r[0],r[1],r[1]])));
 const c=P.pfCompare([ref],other);assert.equal(c.ready,false);assert.deepEqual(c.warnings.map(w=>[w.key,w.tone]),[['none_common','bad']],'no shared sensor: no side lists');}
{const short=P.pfDescribe(table(['temp','flow'],rows(8).map(r=>[r[1],''])));
 const c=P.pfCompare([ref,P.pfDescribe(table(['temp'],[['1']]))],short);
 assert.deepEqual(c.warnings.map(w=>w.key),['ref_layouts','only_ref','empty','no_time','few_rows']);
 assert.equal(c.warnings.find(w=>w.key==='few_rows').params.n,P.PF_MIN_CHANGE);assert.equal(c.ready,true);}
{const c=P.pfCompare([ref],P.pfDescribe(table(['ts','temp'],rows(15).map(r=>[r[0],r[1]]))));
 assert.deepEqual(c.warnings.map(w=>w.key),['only_ref','few_rows']);
 const few=P.pfCompare([ref],P.pfDescribe(table(['ts','temp'],rows(5).map(r=>[r[0],r[1]]))));
 assert.deepEqual(few.warnings.map(w=>w.key),['only_ref','few_times','few_rows']);}
{const c=P.pfCompare([ref],P.pfDescribe(table(['ts','temp'],[])));assert.equal(c.ready,false);assert.ok(c.warnings.some(w=>w.key==='no_rows'));}
assert.equal(P.pfKey([{name:'a',size:1,lastModified:2}],{name:'b',size:3,lastModified:4}),'a:1:2|b:3:4');
assert.equal(P.pfKey([],null),'');
console.log('pre-flight check verified.');
