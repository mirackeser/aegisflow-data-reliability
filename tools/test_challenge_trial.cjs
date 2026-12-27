// Tests for tools/challenge_trial.cjs. No server needed.
'use strict';
const assert=require('assert'),path=require('path');
const T=require(path.join(__dirname,'challenge_trial.cjs'));
const round=(kind,items,points,of,others=[])=>({truth:{kind},score:{items,points,of,others}});
const s=T.summarise([
 round('offset',{found:true,sensor:true,explained:false,start:true},3,4),
 round('offset',{found:false,sensor:false,explained:false,start:false},0,4,['flow_lpm']),
 round('stuck',{found:true,sensor:true,explained:true,start:null},3,3)]);
assert.deepStrictEqual(s.by.offset.found,{k:1,n:2});assert.deepStrictEqual(s.by.offset.start,{k:1,n:2});
assert.strictEqual(s.by.offset.others,1);assert.strictEqual(s.by.offset.points,3);assert.strictEqual(s.by.offset.of,8);
assert.deepStrictEqual(s.by.stuck.start,{k:0,n:0},'a question not asked is not counted');
assert.deepStrictEqual(s.all.explained,{k:1,n:3});assert.strictEqual(s.all.rounds,3);assert.strictEqual(s.all.points,6);assert.strictEqual(s.all.others,1);
const md=T.markdown({summary:s});
assert.ok(md.includes('| offset | 2 | 1/2 (50%) | 1/2 (50%) | 0/2 (0%) | 1/2 (50%) | 3/8 |'));
assert.ok(md.includes('| stuck | 1 | 1/1 (100%) | 1/1 (100%) | 1/1 (100%) | not asked | 3/3 |'));
assert.ok(md.indexOf('offset')<md.indexOf('stuck')&&md.trim().endsWith('| 6/11 |'));
// two-fault rounds
const pair=(kinds,faults,found,sensor,points,of)=>({truths:kinds.map(kind=>({kind})),score:{faults:faults.map(items=>({items})),items:{found,sensor},points,of}});
const p=T.summarisePair([
 pair(['offset','gap'],[{found:true,explained:true,start:true},{found:true,explained:false,start:null}],true,true,5,6),
 pair(['offset','stuck'],[{found:false,explained:false,start:false},{found:true,explained:true,start:null}],false,false,2,6)]);
assert.strictEqual(p.by.offset.faults,2);assert.deepStrictEqual(p.by.offset.found,{k:1,n:2});assert.deepStrictEqual(p.by.gap.start,{k:0,n:0});
assert.deepStrictEqual(p.all.both,{k:1,n:2});assert.deepStrictEqual(p.all.sensor,{k:1,n:2});assert.deepStrictEqual(p.all.found,{k:3,n:4});
assert.deepStrictEqual(p.all.start,{k:1,n:2});assert.strictEqual(p.all.points,7);assert.strictEqual(p.all.of,12);
const pm=T.markdown({faults:2,summary:p});
assert.ok(pm.includes('| offset | 2 | 1/2 (50%) | 1/2 (50%) | 1/2 (50%) |'));assert.ok(pm.includes('| **all faults** | 4 | 3/4 (75%) |'));
assert.ok(pm.includes('Both faults found: 1/2 (50%).')&&pm.includes('Points: 7/12.'));
assert.strictEqual(T.markdown({faults:'same',summary:p}),pm,'rounds with one fault on two sensors use the same table');
assert.strictEqual(T.SEED,20261228);assert.strictEqual(T.ROUNDS,120);
console.log('challenge trial summary verified.');
