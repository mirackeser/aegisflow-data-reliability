// Tests for tools/fault_size_curve.cjs and the parts of tools/real_data_fault_trial.cjs it reuses. No server needed.
'use strict';
const assert=require('assert'),path=require('path');
const C=require(path.join(__dirname,'fault_size_curve.cjs'));
const T=require(path.join(__dirname,'real_data_fault_trial.cjs'));

// Wilson intervals agree with check_evaluation.wilson (values from the Python function).
assert.deepStrictEqual(C.wilson(2,40),[0.0138,0.165]);
assert.deepStrictEqual(C.wilson(0,20),[0,0.1611]);
assert.deepStrictEqual(C.wilson(20,20),[0.8389,1]);
assert.strictEqual(C.wilson(0,0),null);

// A small window: ts plus the 13 columns, column 1 with values 0..99.
const rows=Array.from({length:100},(_,i)=>[`2026-01-01T${String(i%24).padStart(2,'0')}:00`,...Array.from({length:13},(_,c)=>c?'1':String(i))]);
const st=T.stats(rows,1);

// Spikes: the same places at every size, and the planted jump scales with the size.
const small=C.plantAt('spike',rows,1,3,7),large=C.plantAt('spike',rows,1,10,7);
assert.deepStrictEqual(small.records,large.records);
for(const r of small.records){
 const base=Number(rows[r-1][1]);
 assert.ok(Math.abs(Number(small.rows[r-1][1])-base-3*st.std)<0.01);
 assert.ok(Math.abs(Number(large.rows[r-1][1])-base-10*st.std)<0.01);
}
// Offsets are added from the middle on, unit errors multiply from the middle on; the input is not changed.
const off=C.plantAt('offset',rows,1,0.5,1);
assert.strictEqual(off.rows[49][1],'49');
assert.ok(Math.abs(Number(off.rows[50][1])-(50+0.5*st.std))<0.01);
assert.strictEqual(C.plantAt('unit',rows,1,1.5,1).rows[60][1],'90');
assert.strictEqual(rows[60][1],'60');
// The default sizes are the trial's own: 10 sd spikes, 2 sd offsets, a factor 10.
assert.ok(Math.abs(Number(T.FAULTS.unit(rows,1,st).rows[60][1])-600)<1e-9);

// Seeds differ per window and kind.
assert.notStrictEqual(C.seedOf(1,0),C.seedOf(1,1));
assert.notStrictEqual(C.seedOf(1,0),C.seedOf(2,0));

// The curve's sizes include each kind's trial size, so a point of the curve repeats the trial's setting.
assert.ok(C.SIZES.spike.includes(10)&&C.SIZES.offset.includes(2)&&C.SIZES.unit.includes(10));

// summarise counts per kind and size.
const sum=C.summarise([{kind:'spike',size:3,hit:true,inProblems:false},{kind:'spike',size:3,hit:false,inProblems:false},
 {kind:'spike',size:5,hit:true,inProblems:true}]);
assert.deepStrictEqual(sum.spike['3'],{planted:2,found:1,in_problems:0,found_wilson95:C.wilson(1,2),in_problems_wilson95:C.wilson(0,2)});
assert.strictEqual(sum.spike['5'].in_problems,1);

// verdict: a new check on the planted column is found; only a change card is not under "Problems".
const card=(check,column,change)=>({observation:{check,column},supported:change?[]:[{mechanism:'calibration_offset'}]});
const model=cards=>({findings:cards,inFile:[]});
const before=T.keys(model([]));
assert.deepStrictEqual(T.verdict('offset',before,model([card('distribution_shift','T_C',true)]),'T_C'),{hit:true,inProblems:false});
assert.deepStrictEqual(T.verdict('offset',before,model([card('distribution_shift','T_C',false)]),'T_C'),{hit:true,inProblems:true});
assert.deepStrictEqual(T.verdict('offset',before,model([card('distribution_shift','AH',false)]),'T_C'),{hit:false,inProblems:false});

console.log('fault_size_curve: all tests passed');
