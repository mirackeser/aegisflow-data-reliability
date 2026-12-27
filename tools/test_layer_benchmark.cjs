// SPDX-License-Identifier: Apache-2.0
// The layer benchmark's counting, intervals and paired test, without a server.
'use strict';
const assert=require('node:assert/strict');
const B=require('./layer_benchmark.cjs');

// Wilson interval: known values, and honest bounds at 0/n and n/n.
const near=(a,b,eps=5e-4)=>assert.ok(Math.abs(a-b)<eps,a+' vs '+b);
{const [lo,hi]=B.wilson(0,90);near(lo,0);near(hi,0.0409);}
{const [lo,hi]=B.wilson(30,30);near(lo,0.8865);near(hi,1);}
{const [lo,hi]=B.wilson(50,100);near(lo,0.4038);near(hi,0.5962);}
assert.equal(B.wilson(0,0),null);

// Exact McNemar: two-sided binomial over the discordant pairs.
assert.deepEqual(B.mcnemar(0,0),{b:0,c:0,p:1});
near(B.mcnemar(5,0).p,0.0625,1e-12);
near(B.mcnemar(3,3).p,1,1e-12);
near(B.mcnemar(10,2).p,0.0386,5e-4);
assert.ok(B.mcnemar(71,0).p<1e-20);

// MCC: perfect, chance and undefined.
assert.equal(B.mcc(10,0,10,0),1);
assert.equal(B.mcc(5,5,5,5),0);
assert.equal(B.mcc(0,0,10,0),null);

// What each layer names, and the union.
const result={model:{findings:[{observation:{column:'temp_c',check:'distribution_shift'},also:[],supported:[{mechanism:'calibration_offset'}]}],
 inFile:[{column:'flow_lpm',check:'outlier'}]},segments:{columns:[{column:'temp_c',change:{evidence:'strong'},drift:{evidence:'weak'}},{column:'pressure_kpa',change:{evidence:'weak'}}]}};
const L=B.layersOf(result);
assert.deepEqual([...L.reference.keys()],['temp_c']);
assert.deepEqual([...L.reference.get('temp_c')].sort(),['distribution_shift','mech:calibration_offset']);
assert.deepEqual([...L.in_file.keys()],['flow_lpm']);
assert.deepEqual([...L.segments.keys()],['temp_c'],'only strong segment evidence counts');
assert.deepEqual([...L.all.keys()].sort(),['flow_lpm','temp_c']);
assert.deepEqual(B.scoreCase({column:'temp_c'},L),{reference:{hit:true,others:0},in_file:{hit:false,others:1},segments:{hit:true,others:0},all:{hit:true,others:1}});

// Summary over two planted cases and two unmodified files of three sensors.
const hit=(h,o=0)=>({hit:h,others:o});
const cases=[
 {truth:{kind:'offset'},layers:{reference:hit(false),in_file:hit(false),segments:hit(true),all:hit(true)},place:{at:150,off:0}},
 {truth:{kind:'spike'},layers:{reference:hit(false),in_file:hit(true,1),segments:hit(false),all:hit(true,1)},place:null}];
const clean=[{reference:0,in_file:1,segments:0,all:1},{reference:0,in_file:0,segments:0,all:0}];
const s=B.summarise(cases,clean,3,[100,200,300]);
assert.equal(s.by.offset.all.tp,1);assert.equal(s.by.spike.reference.fn,1);
assert.equal(s.pooled.all.tp,2);assert.equal(s.pooled.all.fp,2,'one other sensor in a planted file and one alarm on an unmodified file');
assert.equal(s.pooled.all.precision,0.5);assert.equal(s.pooled.all.recall,1);
assert.equal(s.pooled.all.tn,6+2*2-2,'negatives: 6 unmodified sensors and 2 unplanted sensors per planted file');
assert.deepEqual([s.alarms.in_file.named,s.alarms.in_file.checked,s.alarms.in_file.files],[1,6,1]);
assert.deepEqual(s.paired.reference,{b:2,c:0,p:0.5});
assert.deepEqual(s.location,{asked:1,placed:1,within:1,median:0,p95:0});
assert.equal(s.time.median_ms,200);
const md=B.markdown({kinds:['offset','spike'],summary:s});
assert.match(md,/\| offset \| 0\/1 \| 0\/1 \| 1\/1 \| 1\/1 \|/);
assert.match(md,/McNemar/);
// the published run used these eight kinds in this order; a kind added to the challenge page must not change its seeds
assert.deepEqual(B.KINDS,['offset','unit','noise','stuck','gap','scattered','spike','drift']);
assert.ok(B.KINDS.every(k=>require('../apps/local/challenge.js').CH_KINDS.includes(k)));
console.log('layer benchmark verified.');
