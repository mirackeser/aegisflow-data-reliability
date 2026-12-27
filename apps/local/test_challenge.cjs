// SPDX-License-Identifier: Apache-2.0
// The challenge mode's pure core: seeded choice, fault planting and scoring against the analysis result.
const assert=require('node:assert/strict');
const C=require('./challenge.js');

// ---------- seeded choice ----------
const a=C.chRandom(7),b=C.chRandom(7);
for(let i=0;i<5;i++)assert.equal(a(),b());
assert.notEqual(C.chRandom(7)(),C.chRandom(8)());
for(let seed=1;seed<200;seed++){
 const f=C.chChoose({kind:'secret',column:'secret',size:'secret'},seed);
 assert.ok(C.CH_KINDS.includes(f.kind));assert.ok(C.CH_SENSORS.includes(f.column));assert.ok(C.CH_FAULTS[f.kind].sizes.includes(f.size));
 assert.ok(f.start>=C.CH_START_MIN&&f.start<=C.CH_START_MAX);assert.equal(f.seed,seed);
}
assert.deepEqual(new Set(Array.from({length:400},(_,i)=>C.chChoose({},i+1).kind)),new Set(C.CH_KINDS),'every kind can be drawn');
const chosen=C.chChoose({kind:'offset',column:'temp_c',size:'2'},3);
assert.equal(chosen.kind,'offset');assert.equal(chosen.column,'temp_c');assert.equal(chosen.size,2);
assert.ok(C.CH_FAULTS.offset.sizes.includes(C.chChoose({kind:'offset',size:'99'},3).size),'a size that is not offered is drawn instead');
assert.deepEqual(C.chChoose({kind:'gap'},11),C.chChoose({kind:'gap'},11),'the same seed replays the round');

// ---------- planting ----------
const header=['ts','temp_c','flow'];
const rows=Array.from({length:400},(_,i)=>['t'+i,(20+(i%7)*0.1).toFixed(3),String(5+(i%3))]);
const col=(rs,c=1)=>rs.map(r=>r[c]);
const num=(rs,c=1)=>rs.map(r=>Number(r[c]));
const at=(kind,size,start=201,column='temp_c')=>C.chInject(header,rows,{kind,size,start,column,seed:5},0.5);
assert.equal(C.chDigits(col(rows)),3);assert.equal(C.chDigits(['1','2']),0);assert.equal(C.chDigits(['1.1234567']),6);
assert.equal(C.chSd(['1','2','3','']),1);assert.equal(C.chSd(['x']),0);
// offset: every record from the start moves by size × sd; earlier records are untouched; the input is not changed
{const out=at('offset',2);
 for(let i=0;i<200;i++)assert.equal(out[i][1],rows[i][1]);
 for(let i=200;i<400;i++)assert.ok(Math.abs(Number(out[i][1])-Number(rows[i][1])-1)<1e-9);
 assert.equal(rows[250][1],(20+(250%7)*0.1).toFixed(3),'the original rows stay as they were');
 assert.deepEqual(col(out,2),col(rows,2),'other columns are untouched');}
{const out=at('unit',10);assert.ok(Math.abs(Number(out[300][1])-10*Number(rows[300][1]))<1e-6);assert.equal(out[199][1],rows[199][1]);}
{const out=at('stuck',1);assert.equal(new Set(col(out).slice(200)).size,1);assert.equal(out[399][1],out[200][1]);}
{const out=at('gap',40);assert.equal(col(out).filter(v=>v==='').length,40);assert.equal(out[200][1],'');assert.equal(out[239][1],'');assert.notEqual(out[240][1],'');}
{const out=at('gap',120,390);assert.equal(col(out).filter(v=>v==='').length,11,'an outage stops at the end of the file');}
{const out=at('scattered',80);assert.equal(col(out).filter(v=>v==='').length,80);}
{const out=at('spike',6),moved=out.map((r,i)=>Math.abs(Number(r[1])-Number(rows[i][1]))).filter(d=>d>1e-9);
 assert.equal(moved.length,6);for(const d of moved)assert.ok(Math.abs(d-C.CH_SPIKE_SD*0.5)<1e-6);}
{const out=at('drift',2);assert.ok(Math.abs(Number(out[399][1])-Number(rows[399][1])-1)<1e-9);
 assert.ok(Number(out[200][1])-Number(rows[200][1])<0.01);assert.equal(out[199][1],rows[199][1]);}
// intermittent: 20 records on, 20 off, from the start
{const out=at('intermittent',2),moved=num(out).map((v,i)=>+(v-Number(rows[i][1])).toFixed(6));
 assert.deepEqual([moved[199],moved[200],moved[219],moved[220],moved[239],moved[240]],[0,1,1,0,0,1]);assert.equal(moved.filter(v=>v).length,100);}
// replacement: one sd lower and a wider swing from the start
{const out=at('replacement',2),before=num(rows),m=before.reduce((x,y)=>x+y,0)/400;
 assert.equal(out[199][1],rows[199][1]);assert.ok(Math.abs(Number(out[300][1])-(m-0.5+2*(before[300]-m)))<0.001);}
{const out=at('offset_spike',2),moved=num(out).map((v,i)=>v-Number(rows[i][1])),spikes=moved.map((d,i)=>Math.abs(d-(i<200?0:1))).filter(d=>d>1e-6);
 assert.equal(spikes.length,C.CH_SPIKES);for(const d of spikes)assert.ok(Math.abs(d-C.CH_SPIKE_SD*0.5)<1e-6);}
{const empty=rows.map((r,i)=>i>=300?[r[0],'',r[2]]:r);for(const [kind,size] of [['intermittent',2],['replacement',2],['offset_spike',1]])
 assert.equal(C.chInject(header,empty,{kind,size,start:201,column:'temp_c',seed:1},0.5).filter(r=>r[1]==='').length,100,kind+' keeps empty values empty');}
{const out=at('noise',3),d=num(out).slice(200).map((v,i)=>v-Number(rows[200+i][1]));
 const sd=C.chSd(d.map(String));assert.ok(sd>0.9&&sd<1.9,'added noise has about sqrt(size²-1) × sd: '+sd);
 assert.deepEqual(num(out).slice(0,200),num(rows).slice(0,200));}
{const withEmpty=rows.map((r,i)=>i===300?[r[0],'',r[2]]:r);
 const out=C.chInject(header,withEmpty,{kind:'offset',size:1,start:201,column:'temp_c',seed:1},0.5);assert.equal(out[300][1],'','an empty value stays empty');}
assert.throws(()=>at('offset',1,201,'nope'),/ch.err.column/);
assert.throws(()=>at('bogus',1),/ch.err.kind/);
{const s=C.chSample(C.chRandom(1),10,4);assert.equal(s.length,4);assert.deepEqual(s,[...s].sort((x,y)=>x-y));assert.equal(new Set(s).size,4);
 assert.equal(C.chSample(C.chRandom(1),3,9).length,3);}
// the copy round-trips through CSV
{const text=C.chCsv(header,rows.slice(0,3)),back=C.chRows(text.replace(/\n/g,'\r\n'));
 assert.deepEqual(back.header,header);assert.deepEqual(back.rows,rows.slice(0,3));assert.ok(text.endsWith('\n'));}

// ---------- scoring ----------
const result=({cards=[],inFile=[],segments=[]})=>({model:{findings:cards.map(([column,check,mechanisms=[],also=[]])=>({observation:{column,check},also,
 supported:mechanisms.map(mechanism=>({mechanism}))})),inFile:inFile.map(([column,check])=>({column,check}))},segments:{columns:segments}});
const truth=(kind,column='temp_c',start=201,size=1)=>({kind,column,start,size});
{const s=C.chScore(truth('offset'),result({cards:[['temp_c','distribution_shift',['calibration_offset']]],segments:[{column:'temp_c',change:{evidence:'strong',record:203},drift:{evidence:'none'}}]}));
 assert.deepEqual(s.items,{found:true,sensor:true,explained:true,start:true});assert.equal(s.points,4);assert.equal(s.of,4);
 assert.deepEqual(s.place,{at:203,off:2});assert.deepEqual(s.said,['change','distribution_shift','mech:calibration_offset']);}
{const s=C.chScore(truth('offset'),result({cards:[['temp_c','distribution_shift',['noise_increase']],['flow','distribution_shift']],segments:[{column:'temp_c',change:{evidence:'strong',record:260},drift:{evidence:'none'}}]}));
 assert.deepEqual(s.items,{found:true,sensor:false,explained:false,start:false});assert.deepEqual(s.others,['flow']);assert.equal(s.points,1);assert.equal(s.place.off,59);}
{const s=C.chScore(truth('offset'),result({}));
 assert.deepEqual(s.items,{found:false,sensor:false,explained:false,start:false});assert.equal(s.place,null);assert.equal(s.points,0);assert.equal(s.of,4);}
{const s=C.chScore(truth('offset'),result({segments:[{column:'temp_c',change:{evidence:'weak',record:201},drift:{evidence:'none'}}]}));
 assert.equal(s.items.start,false,'only strong change point evidence counts');assert.equal(s.items.found,false);}
{const s=C.chScore(truth('stuck'),result({inFile:[['temp_c','flatline']],cards:[['temp_c','distribution_shift',['stuck_sensor']]]}));
 assert.equal(s.items.start,null,'the start is not asked for a stuck sensor');assert.equal(s.of,3);assert.equal(s.points,3);}
{const s=C.chScore(truth('spike'),result({inFile:[['temp_c','outlier']]}));assert.equal(s.items.explained,true);assert.equal(s.of,3);}
{const s=C.chScore(truth('spike'),result({cards:[['temp_c','level_shift',[],['outlier']]]}));assert.equal(s.items.explained,true,'a check folded into a card counts');}
{const s=C.chScore(truth('drift'),result({segments:[{column:'temp_c',change:null,drift:{evidence:'strong'}}]}));assert.deepEqual(s.items,{found:true,sensor:true,explained:true,start:null});}
{const s=C.chScore(truth('drift'),result({inFile:[['temp_c','outlier']]}));assert.equal(s.items.explained,false);}
// a fault with several right answers, and one that needs two
for(const [kind,card,right] of [['intermittent',['temp_c','level_shift'],true],['intermittent',['temp_c','distribution_shift',['noise_increase']],true],['intermittent',['temp_c','empty_rate_change'],false],
 ['replacement',['temp_c','distribution_shift'],true],['replacement',['temp_c','outlier'],false],
 ['offset_spike',['temp_c','distribution_shift',['calibration_offset'],['outlier']],true],['offset_spike',['temp_c','distribution_shift',['calibration_offset']],false],['offset_spike',['temp_c','outlier'],false]])
 assert.equal(C.chScore(truth(kind),result({cards:[card]})).items.explained,right,kind+' '+card);
assert.deepEqual(['intermittent','replacement','offset_spike'].map(k=>C.chScore(truth(k),result({})).of),[3,4,4]);
{const s=C.chScore(truth('gap','flow'),result({cards:[['flow','empty_rate_change',['field_outage']]]}));assert.equal(s.points,3);}
{const s=C.chScore(truth('unit'),result({cards:[['temp_c','distribution_shift',['unit_change']]]}));assert.equal(s.items.start,false);assert.equal(s.of,4);}
assert.deepEqual(C.chTally([{score:{items:{found:true},points:3,of:4}},{score:{items:{found:false},points:0,of:3}},{score:null}]),{rounds:2,found:1,points:3,of:7});
assert.deepEqual(C.chTally([]),{rounds:0,found:0,points:0,of:0});

// ---------- two faults ----------
for(let seed=1;seed<300;seed++){
 const first=C.chChoose({},seed),second=C.chSecond(first,seed);
 assert.notEqual(second.column,first.column,'the second fault is on another sensor');
 assert.ok(C.CH_FAULTS[second.kind].sizes.includes(second.size));
 assert.ok(second.start>=C.CH_START_MIN&&second.start<=C.CH_START_MAX);
 assert.deepEqual(C.chSecond(first,seed),second,'the same seed replays the second fault');
}
assert.deepEqual(new Set(Array.from({length:400},(_,i)=>C.chSecond({column:'temp_c'},i+1).kind)),new Set(C.CH_KINDS),'every kind can be the second fault');
// the same fault on two sensors: only the sensor and the seed differ
for(let seed=1;seed<100;seed++){const first=C.chChoose({},seed),other=C.chTwin(first,seed);
 assert.notEqual(other.column,first.column);assert.deepEqual([other.kind,other.size,other.start],[first.kind,first.size,first.start]);assert.deepEqual(C.chTwin(first,seed),other);}
{const t1={kind:'offset',size:2,start:201,column:'temp_c',seed:5},t2={kind:'gap',size:40,start:101,column:'flow',seed:6};
 const both=C.chPlant(header,rows,[t1,t2],[0.5,1]);
 assert.deepEqual(both,C.chInject(header,C.chInject(header,rows,t1,0.5),t2,1),'faults are planted in turn');
 assert.deepEqual(C.chPlant(header,rows,[t1],[0.5]),C.chInject(header,rows,t1,0.5));}
{const truths=[truth('offset'),truth('gap','flow',101,40)];
 const full=result({cards:[['temp_c','distribution_shift',['calibration_offset']],['flow','empty_rate_change',['field_outage']]],
  segments:[{column:'temp_c',change:{evidence:'strong',record:202},drift:{evidence:'none'}}]});
 const s=C.chScoreAll(truths,full);
 assert.deepEqual(s.faults.map(f=>f.items),[{found:true,explained:true,start:true},{found:true,explained:true,start:null}]);
 assert.deepEqual(s.items,{found:true,sensor:true});assert.deepEqual(s.others,[]);
 assert.equal(s.of,6,'offset asks three, the gap two, plus one sensor question');assert.equal(s.points,6);
 const half=C.chScoreAll(truths,result({cards:[['temp_c','distribution_shift',['noise_increase']],['pressure','distribution_shift']]}));
 assert.deepEqual(half.faults.map(f=>f.items),[{found:true,explained:false,start:false},{found:false,explained:false,start:null}]);
 assert.deepEqual(half.items,{found:false,sensor:false});assert.deepEqual(half.others,['pressure']);assert.equal(half.points,1);
 // with two planted sensors, naming the other planted one is not "another sensor"
 assert.deepEqual(C.chScore(truths[0],full,['temp_c','flow']).others,[]);assert.deepEqual(C.chScore(truths[0],full).others,['flow']);
 assert.deepEqual(C.chTally([{score:s},{score:half}]),{rounds:2,found:1,points:7,of:12});}
console.log('challenge mode verified: seeded choice, planting of 11 fault kinds, scoring, two-fault rounds.');
