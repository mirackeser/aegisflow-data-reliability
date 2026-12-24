// SPDX-License-Identifier: Apache-2.0
// The relation map and fault timeline: correlations, broken relations, sensor states, events and their order.
const assert=require('node:assert/strict');
const W=require('./network.js');

// ---------- correlation ----------
const line=Array.from({length:100},(_,i)=>i);
assert.ok(Math.abs(W.nwPearson(line,line.map(v=>2*v+1))-1)<1e-12);
assert.ok(Math.abs(W.nwPearson(line,line.map(v=>-v))+1)<1e-12);
assert.equal(W.nwPearson(line.slice(0,W.NW_MIN_PAIRS-1),line.slice(0,W.NW_MIN_PAIRS-1)),null,'too few pairs');
assert.equal(W.nwPearson(line,line.map(()=>5)),null,'a constant series has no correlation');
assert.ok(Math.abs(W.nwPearson([...line,null],[...line,7])-1)<1e-12,'records with an empty value are left out');

// ---------- relations ----------
const noise=i=>Math.sin(i*12.9898)*43758.5453%1;
const a=line.map(i=>Math.sin(i/5)),b=a.map((v,i)=>v+0.1*noise(i)),c=line.map(i=>noise(i*7+3));
const ref={a,b,c};
{const edges=W.nwCorrelations(['a','b','c'],[ref],{a,b,c});
 assert.equal(edges.length,1);assert.equal(edges[0].a,'a');assert.equal(edges[0].b,'b');assert.equal(edges[0].state,'kept');
 assert.ok(edges[0].ref>0.9&&edges[0].cur>0.9);}
{const lagged=[...b.slice(15),...b.slice(0,15)];
 const [edge]=W.nwCorrelations(['a','b'],[ref],{a,b:lagged});assert.equal(edge.state,'broken');assert.ok(edge.ref-edge.cur>=W.NW_BREAK);}
{const [edge]=W.nwCorrelations(['a','b'],[ref],{a,b:b.map(()=>null)});assert.equal(edge.state,'broken','a sensor that went empty breaks the relation');assert.equal(edge.cur,null);}
{const [edge]=W.nwCorrelations(['a','c'],[ref],{a,c:a.map(v=>v*3)});assert.equal(edge.state,'new');}
assert.deepEqual(W.nwCorrelations(['a','x'],[ref],{a}),[],'a sensor with no values has no relation');
{const half=(xs,k)=>xs.slice(0,k);
 const [edge]=W.nwCorrelations(['a','b'],[{a:half(a,50),b:half(b,50)},{a:a.slice(50),b:b.slice(50)}],{a,b});assert.equal(edge.state,'kept','reference files are pooled');}

// ---------- states, events and order ----------
const isChange=card=>card.change===true;
const model={findings:[{observation:{column:'a',check:'distribution_shift'},change:true},{observation:{column:'b',check:'empty_rate_change'}}],
 inFile:[{column:'a',check:'outlier',change:true},{column:'zz',check:'outlier'}]};
assert.deepEqual(W.nwStates(['a','b','c'],model,isChange),{a:'change',b:'problem',c:'ok'});
assert.deepEqual(W.nwStates(['a'],{findings:[],inFile:[{column:'a',check:'outlier',change:true},{column:'a',check:'flatline'}]},isChange),{a:'problem'});
const profile={findings:[{check:'flatline',column:'b',records:[240,241,242,260],count:21},{check:'outlier',column:'a',records:[],count:0},
 {check:'duplicate_rows',column:'a',records:[5]},{check:'level_shift',column:'zz',records:[3]},{check:'empty_rate',column:'c',records:[300,301]}]};
const segments={columns:[{column:'a',change:{evidence:'strong',record:201}},{column:'b',change:{evidence:'weak',record:100}},{column:'c',change:null},
 {column:'zz',change:{evidence:'strong',record:2}}]};
{const ev=W.nwEvents(['a','b','c'],profile,segments);
 assert.deepEqual(ev.map(e=>[e.column,e.record,e.kind]),[['a',201,'change'],['b',240,'flatline'],['c',300,'empty_rate']]);
 assert.equal(ev[1].last,260);assert.equal(ev[1].count,21);
 assert.deepEqual(W.nwOrder(ev),[{column:'a',record:201,kind:'change',after:0},{column:'b',record:240,kind:'flatline',after:39},{column:'c',record:300,kind:'empty_rate',after:99}]);}
assert.deepEqual(W.nwEvents(['a'],null,null),[]);assert.deepEqual(W.nwOrder([]),[]);
{const ev=W.nwEvents(['a','b'],{findings:[{check:'outlier',column:'b',records:[50]},{check:'level_shift',column:'a',records:[50]}]},null);
 assert.deepEqual(ev.map(e=>e.column+e.kind),['alevel_shift','boutlier'],'ties sort by sensor, then kind');}
// ---------- empty runs ----------
{const v=Array.from({length:60},(_,i)=>(i>=10&&i<18)||(i>=30&&i<37)||i>=52?null:i);
 assert.deepEqual(W.nwEmptyRuns(v),[{from:11,to:18},{from:53,to:60}],'runs of 8 or more, also at the end; 7 is too short');
 assert.deepEqual(W.nwEmptyRuns([]),[]);
 const ev=W.nwEvents(['a','b'],null,null,{a:v,b:[1,2]});
 assert.deepEqual(ev.map(e=>[e.column,e.record,e.last,e.count,e.kind]),[['a',11,18,8,'empty_run'],['a',53,60,8,'empty_run']]);}
// ---------- the whole model ----------
{const names=Array.from({length:14},(_,i)=>'s'+i);
 const m=W.nwModel({names,refColumns:[{}],curColumns:{},model:{findings:[],inFile:[]},profile:null,segments:null,records:400,isChange});
 assert.equal(m.names.length,W.NW_MAX);assert.equal(m.cut,2);assert.equal(m.records,400);assert.deepEqual(m.edges,[]);assert.deepEqual(m.order,[]);}
{const m=W.nwModel({names:['a','b','c'],refColumns:[ref],curColumns:{a,b,c},model,profile,segments,records:100,isChange});
 assert.equal(m.edges.length,1);assert.equal(m.order[0].column,'a');assert.equal(m.states.b,'problem');assert.equal(m.cut,0);}
console.log('relation map and fault timeline verified.');
