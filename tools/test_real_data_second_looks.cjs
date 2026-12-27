// Tests for tools/real_data_second_looks.cjs. No server and no data file needed.
'use strict';
const assert=require('assert'),path=require('path');
const L=require(path.join(__dirname,'real_data_second_looks.cjs'));

const shift=(column,supported=[{mechanism:'calibration_offset'}])=>({observation:{check:'distribution_shift',column},supported});
const result=(findings,extra={})=>({model:{findings,inFile:[]},segments:{columns:[]},...extra});
const twin=(isolated,...agrees)=>({isolated,sensors:agrees.map(sensor=>({sensor,status:'agrees'}))});

// Without other evidence the second looks change nothing.
let f=L.flags(result([shift('T_C'),shift('AH')]));
assert.deepStrictEqual([...f.problems].sort(),['AH','T_C']);
assert.deepStrictEqual([...f.second_looks].sort(),['AH','T_C']);
assert.strictEqual(f.named.size,0);

// A sensor that moved together with the others is spoken for; one the twin does not vouch for stays.
let r=result([shift('T_C'),shift('AH')],{twin:twin(null,'T_C')});
assert.deepStrictEqual(L.spokenFor(r).together,['T_C']);
assert.deepStrictEqual([...L.flags(r).second_looks],['AH']);

// The twin's odd sensor is added, also when no card names it.
f=L.flags(result([shift('T_C')],{twin:twin('CO_GT')}));
assert.deepStrictEqual([...f.second_looks].sort(),['CO_GT','T_C']);
assert.deepStrictEqual([...f.named],['CO_GT']);
assert.deepStrictEqual([...f.problems],['T_C']);

// The usual level of the hour and the references' own variation speak for a level finding too.
r=result([shift('T_C')],{profiles:{sensors:[{sensor:'T_C',status:'agrees',contexts:['hour']}]}});
assert.deepStrictEqual(L.spokenFor(r).usual_level,['T_C']);
r=result([shift('T_C')],{variation:{items:[{column:'T_C',status:'within_references'}]}});
assert.deepStrictEqual(L.spokenFor(r).own_variation,['T_C']);
assert.strictEqual(L.flags(r).second_looks.size,0);

// Another kind of finding on the same sensor is never spoken for.
r=result([shift('T_C')],{twin:twin(null,'T_C')});r.model.inFile=[{check:'constant',column:'T_C'}];
assert.deepStrictEqual([...L.flags(r).second_looks],['T_C']);

// Parts are merged, and a newly named sensor is counted apart from one already named without the fault.
const row=(window,kind,column,named,named_before,hit)=>({window,kind,column,named,named_before,found:Object.fromEntries(L.METHODS.map(m=>[m,hit]))});
const file=(window,named)=>({window,columns:Object.fromEntries(L.METHODS.map(m=>[m,window])),why:{together:['a'],usual_level:[],own_variation:[]},named,twins:2,all_together:false});
const text=L.markdown(L.merge([{references:1,unmodified:[file(1,null)],planted:[row(1,'spike','a','a',null,true)]},
 {references:1,unmodified:[file(2,'b')],planted:[row(2,'spike','b','b','b',true),row(2,'spike','a','c',null,false),row(2,'duplicate','a',null,null,true)]}]));
assert.ok(text.includes('2 unmodified windows, 4 planted faults'));
assert.ok(text.includes('| problems | 2 | 1 | 3/4 '));
assert.ok(text.includes('| problems | 2 | 2 | 0 | 3 |'));
assert.ok(text.includes('- together: 2 columns in 2 windows'));
assert.ok(text.includes('the twin names a sensor: 1'));
assert.ok(/faults on one sensor: 2\/3 .* named; newly named 2, of these the faulty sensor 1/.test(text));

console.log('real_data_second_looks: all tests passed');
