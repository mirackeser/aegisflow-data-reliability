// SPDX-License-Identifier: Apache-2.0
// The context profile's wording and its place in the result (context.js, sensor.js, saved.js) on records like aegisflow_dr.profiles returns.
const assert=require('assert');
global.language='tr';
const {t,tt}=require('./strings.js');
Object.assign(global,{t,tt,locale:()=>'tr-TR',N:n=>Number(n).toLocaleString('tr-TR'),snName:c=>c,twNum:v=>Number(v).toLocaleString('tr-TR',{maximumFractionDigits:2})});
const C=require('./context.js');
const own=(sensor,status,extra={})=>({sensor,status,contexts:['hour'],limit:0.8,departures:[],unseen:{},slots:[],...extra});
const none={sensor:'f',status:'no_profile',reason:'no_pattern'};
const dep=(...gaps)=>gaps.map((gap,i)=>({first_record:100*i+1,last_record:100*i+60,gap}));
const text=s=>{const x=C.cxSentence(s);return t(x.key,x.params);};
// contexts and slots
assert.equal(C.cxAnd(['a']),'a');
assert.equal(C.cxAnd(['a','b','c']),'a, b ve c');
assert.equal(C.cxContext('mode:state'),'çalışma modu (state)');
assert.deepEqual([C.cxSlot('hour',7),C.cxSlot('hour',7,true),C.cxSlot('mode:state','run')],['07','07:00','run']);
assert.deepEqual([C.cxSlot('weekday',0,true),C.cxSlot('weekday',6,true),C.cxSlot('month',1,true),C.cxSlot('month',12,true)],['Pazartesi','Pazar','Ocak','Aralık']);
// one sentence per state; the largest departure is named
assert.equal(text(own('t','agrees',{contexts:['hour','weekday']})),'İzlediği bağlam: günün saati ve haftanın günü. Olağan seviyesinde kalıyor.');
assert.equal(text(own('t','departs',{departures:dep(0.9,-1.5)})),'İzlediği bağlam: günün saati. Yaklaşık 101–160. kayıtlar oradaki olağan seviyeden 1,5 düşük, izin verilen 0,8.');
assert.equal(C.cxSentence(own('t','departs',{departures:dep(0.9)})).key,'cx.departs.high');
assert.ok(!/\{|undefined/.test(text(own('t','not_judged'))));
// what the references do not show is named
assert.equal(C.cxUnseen(own('t','agrees')),null);
assert.equal(C.cxUnseen(own('t','agrees',{unseen:{weekday:[5,6],'mode:state':['boost']}})),t('cx.unseen',{list:'Cumartesi, Pazar, state = boost'}));
// headline
for(const [sensors,key,list] of [[[own('t','departs'),own('c','agrees'),none],'cx.head.departs',['t']],[[own('t','agrees'),own('c','not_judged')],'cx.head.agrees',[]],[[own('t','not_judged'),none],'cx.head.not_judged',[]]]){
 const head=C.cxHead({sensors});
 assert.deepEqual([head.key,head.list],[key,list]);
 assert.ok(t(key,{list:'t'})!==key&&t(key+'.chip',{list:'t'})!==key+'.chip');
}
// the result: a sensor that only its profile shows apart
const S=require('./sensor.js'),empty={findings:[],inFile:[]},card=(column,check,also=[])=>({observation:{column,check},also});
const gone={profiles:{sensors:[own('t','departs'),own('c','agrees'),none]}};
assert.deepEqual(S.saContextOnly(gone,empty,[]),['t']);
assert.deepEqual(S.saContextOnly(gone,empty,['t']),[]);  // a change point names it already
assert.deepEqual(S.saContextOnly(gone,{findings:[card('t','distribution_shift')],inFile:[]},[]),[]);
assert.deepEqual(S.saContextOnly(gone,{findings:[],inFile:[{column:'t'}]},[]),[]);
assert.deepEqual(S.saContextOnly({...gone,twin:{isolated:'t',sensors:[]}},empty,[]),[]);  // counted once, for the twin
assert.deepEqual(S.saContextOnly({summary:{context:['t']}},empty,[]),['t']);  // reopened from the history
assert.deepEqual(S.saContextOnly({},empty,[]),[]);
// level findings on a sensor that keeps its usual level, with the mode column that explains them
const run={profiles:{sensors:[own('c','agrees',{contexts:['mode:state']}),own('t','agrees'),own('x','departs')]}};
const longer={findings:[card('c','distribution_shift'),card('state','distribution_shift',['level_shift'])],inFile:[]};
assert.deepEqual(S.saSameContext(run,longer),{sensors:['c'],modes:['state']});
// ... and that column is then a change to review, whatever a probe reads into its two values; without the usual levels of
// the sensors that follow it, or beyond the references' range, it stays a problem
const modeCards=(severe=false)=>({findings:[card('c','distribution_shift'),{...card('state','distribution_shift'),severe,supported:[{mechanism:'stuck_sensor'}]}],inFile:[],count:2,problems:1,changes:1});
const place=(r,m)=>{S.saWithin({...r,model:m});return [m.problems,m.changes,S.saIsChange(m.findings[1])];};
assert.deepEqual(place(run,modeCards()),[0,2,true]);
assert.deepEqual(place(run,modeCards(true)),[1,1,false]);
// the machine ran all the time: the constant mode column is explained in the same way, a jump or a gap in it is not
const inside=check=>({findings:[],inFile:[{column:'state',check,also:[]}],count:1,problems:1,changes:0});
const still=(r,m)=>{S.saWithin({...r,model:m});return [m.problems,m.changes];};
assert.deepEqual(still(run,inside('constant_column')),[0,1]);
assert.deepEqual(still(run,inside('missing_values')),[1,0]);
assert.deepEqual(still({profiles:{sensors:[own('c','agrees',{contexts:['mode:state']}),own('t','departs',{contexts:['mode:state']})]}},inside('constant_column')),[1,0]);
assert.deepEqual(place({profiles:{sensors:[own('c','departs',{contexts:['mode:state']})]}},modeCards()),[1,1,false]);
assert.equal(S.saAllTogether(run,longer,['c','state']),true);
assert.equal(S.saAllTogether(run,{...longer,inFile:[{column:'x',check:'outlier'}]},['c','state']),false);
assert.deepEqual(S.saSameContext(run,{findings:[card('state','distribution_shift'),card('x','distribution_shift')],inFile:[]}),{sensors:[],modes:[]});
assert.deepEqual(S.saSameContext(run,{findings:[card('c','empty_rate_change')],inFile:[]}),{sensors:[],modes:[]});
assert.deepEqual(S.saSameContext({},longer),{sensors:[],modes:[]});
console.log('context profile page logic verified.');
