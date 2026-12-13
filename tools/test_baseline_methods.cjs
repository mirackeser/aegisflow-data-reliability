// Tests for tools/baseline_methods.cjs. No server needed.
'use strict';
const assert=require('assert'),path=require('path');
const B=require(path.join(__dirname,'baseline_methods.cjs'));
const T=require(path.join(__dirname,'real_data_fault_trial.cjs'));

// Windows with the 13 trial columns; column 1 (CO_GT) set from a list, the others constant 1.
const win=vals=>vals.map((v,i)=>[`2026-01-01T${String(i%24).padStart(2,'0')}:00`,String(v),...Array(12).fill('1')]);
const ref=win([0,1,2,3,4,5,6,7,8,9]);

// Range: a value outside the reference's min..max flags the column; equal to the bounds does not; empty cells are skipped.
assert.deepStrictEqual([...B.rangeFlags(ref,win([0,9,5]))],[]);
assert.deepStrictEqual([...B.rangeFlags(ref,win([0,10]))],['CO_GT']);
assert.deepStrictEqual([...B.rangeFlags(ref,win(['',-1]))],['CO_GT']);
assert.deepStrictEqual([...B.rangeFlags(ref,win(['','']))],[]);

// Three sigma: reference mean 4.5, population sd about 2.87, so the band is about -4.1..13.1.
assert.deepStrictEqual([...B.threeSigmaFlags(ref,win([13,-4]))],[]);
assert.deepStrictEqual([...B.threeSigmaFlags(ref,win([13.2]))],['CO_GT']);
assert.ok(B.rangeFlags(ref,win([12])).has('CO_GT')&&!B.threeSigmaFlags(ref,win([12])).has('CO_GT'));

// AegisFlow flags: every card's column, or only problem cards (a change card has no supported mechanism and no 'severe').
const change={observation:{check:'distribution_shift',column:'T_C'},supported:[]};
const problem={observation:{check:'distribution_shift',column:'AH'},supported:[{mechanism:'calibration_offset'}]};
const dup={check:'duplicate_rows',column:null};
const model={findings:[change,problem],inFile:[dup]};
assert.deepStrictEqual([...B.aegisFlags(model,false)].sort(),['','AH','T_C']);
assert.deepStrictEqual([...B.aegisFlags(model,true)].sort(),['','AH']);

// Found: only a newly flagged planted column counts; for duplicates any newly flagged column.
assert.strictEqual(B.found('spike',new Set(),new Set(['T_C']),'T_C'),true);
assert.strictEqual(B.found('spike',new Set(['T_C']),new Set(['T_C']),'T_C'),false);
assert.strictEqual(B.found('spike',new Set(),new Set(['AH']),'T_C'),false);
assert.strictEqual(B.found('duplicate',new Set(['T_C']),new Set(['T_C','']),'x'),true);

// summarise: per kind and overall, and the load on unmodified pairs in columns flagged.
const row=(o)=>({range:false,three_sigma:false,aegisflow_any:false,aegisflow_problems:false,...o});
const s=B.summarise({spike:[row({range:true}),row({aegisflow_problems:true})],stuck:[row({})]},
 [{range:3,three_sigma:0,aegisflow_any:5,aegisflow_problems:1},{range:1,three_sigma:0,aegisflow_any:2,aegisflow_problems:0},
  {range:2,three_sigma:4,aegisflow_any:1,aegisflow_problems:0}]);
assert.deepStrictEqual(s.faults.range.spike,{planted:2,found:1});
assert.deepStrictEqual(s.faults.range.all.found,1);
assert.strictEqual(s.faults.aegisflow_problems.all.planted,3);
assert.deepStrictEqual(s.unmodified.range,{pairs:3,median_columns:2,max_columns:3,pairs_with_none:0,columns_flagged:6});
assert.strictEqual(s.unmodified.three_sigma.pairs_with_none,2);
assert.deepStrictEqual(B.METHODS,['range','three_sigma','aegisflow_any','aegisflow_problems']);
assert.strictEqual(T.NAMES[0],'CO_GT');

console.log('baseline_methods: all tests passed');
