// SPDX-License-Identifier: Apache-2.0
// The sensor twin's wording, headline and what-if (twin.js) on records like aegisflow_dr.twin returns.
const assert=require('assert');
global.language='tr';
const {STRINGS,t,tt}=require('./strings.js');
Object.assign(global,{t,tt,locale:()=>'tr-TR',N:n=>Number(n).toLocaleString('tr-TR'),snName:c=>c});
const T=require('./twin.js');
const level=(mean,min,max)=>({mean,min,max});
const own=(sensor,status,extra={})=>({sensor,status,inputs:['p'],explained:0.93,reference:level(40,30,50),usual_gap:1,limit:2,smallest_shift:1.7321,departures:[],points:[],...extra});
const dep=(mean_gap,rms_gap)=>[{first_record:181,last_record:400,mean_gap,rms_gap}];
// one sentence per state
assert.equal(T.twSentenceText(T.twSentence(own('t','agrees'))),t('tw.agrees',{list:'p',e:'93'}));
assert.equal(T.twSentence(own('t','not_judged')).key,'tw.not_judged');
const high=T.twSentence(own('t','departs',{departures:dep(3,3.2)}),'t');
assert.equal(high.key,'tw.departs.high');
assert.equal(T.twSentenceText(high),'181–400. kayıtlar: p sensörlerine göre olması gerekenden ortalama 3 yüksek. Tipik fark 3,2, izin verilen 2.');
assert.equal(T.twSentence(own('t','departs',{departures:dep(-3,3.2)}),null).key,'tw.departs.low');
// a mean near zero is a swing, not an offset, and its size is the typical gap
const swing=T.twSentence(own('t','departs',{departures:dep(-0.1,3.2)}));
assert.deepEqual([swing.key,swing.params.gap],['tw.departs',3.2]);
// a sensor that departs only because the odd one out feeds its twin says so
assert.equal(T.twSentence(own('c','departs',{departures:dep(1,1.1)}),'t').key,'tw.departs.high.fed');
for(const reason of ['no_related_sensor','too_few_records','no_window','not_explained'])
 assert.ok(!/\{|undefined|null/.test(T.twSentenceText(T.twSentence({sensor:'h',status:'no_twin',reason,explained:reason==='not_explained'?-0.2:null}))),reason);
assert.ok(T.twSentenceText(T.twSentence({sensor:'h',status:'no_twin',reason:'not_explained',explained:-0.2})).includes('%0'));
// the headline
const twin=(sensors,isolated=null)=>({sensors,isolated,effects:[],records:400,cut:0});
const none={sensor:'h',status:'no_twin',reason:'no_related_sensor',explained:null,reference:level(5,4,6)};
const gone=s=>own(s,'departs',{departures:dep(1,1)});
for(const [value,key,list] of [[twin([gone('t'),gone('c')],'t'),'isolated',['t']],[twin([gone('t'),gone('c')]),'unclear',['t','c']],[twin([gone('t'),own('c','agrees')]),'single',['t']],
 [twin([own('c','agrees'),none]),'agrees',[]],[twin([own('c','not_judged'),none]),'not_judged',[]],[twin([none]),'none',[]]]){
 const head=T.twHead(value);
 assert.deepEqual([head.key,head.list],['tw.head.'+key,list]);
 assert.ok(STRINGS[head.key]&&STRINGS[head.key+'.chip'],head.key);
}
// what if: a slope times the step, only inside the references, ends in order, and what cannot be answered is named
const world={sensors:[own('t','agrees'),own('p','agrees',{reference:level(300,200,400)}),none],isolated:null,effects:[{from:'t',to:'p',slope:-5,low:-5.5,high:-4.5},{from:'p',to:'t',slope:-0.18,low:-0.2,high:-0.16}]};
const got=T.twWhatIf(world,'t',44);
assert.deepEqual(got.others,[{sensor:'p',mean:300,expected:280,low:278,high:282}]);
assert.deepEqual([got.step,got.unrelated,got.seen],[4,['h'],true]);
assert.equal(T.twWhatIf(world,'t',41).seen,false);
assert.deepEqual(T.twWhatIf(world,'t',38).others[0],{sensor:'p',mean:300,expected:310,low:309,high:311});
for(const bad of [29.9,50.1,NaN,'44',null])assert.equal(T.twWhatIf(world,'t',bad),null);
assert.equal(T.twWhatIf(world,'x',44),null);
const lone=T.twWhatIf(world,'h',5.5);
assert.deepEqual([lone.others,lone.smallest,lone.seen],[[],null,null]);
// the drawn line breaks where the twin has no expected value
assert.deepEqual(T.twRuns([[1,1,1],[2,1,null],[3,1,2],[4,1,2]]).map(r=>r.map(p=>p[0])),[[1],[3,4]]);
assert.deepEqual(T.twRuns([]),[]);
assert.deepEqual([297.1962,2.9672,0.90021,-12.345,0].map(T.twNum),['297,2','2,97','0,9002','-12,35','0']);
assert.deepEqual(Object.keys(T.TW_TONE).sort(),['agrees','departs','no_twin','not_judged']);
for(const state of Object.keys(T.TW_TONE))assert.ok(STRINGS['tw.state.'+state]);
// the page around it: the sensor singled out is a change to review unless a card names it already, and a broken
// relation no longer says "cannot tell which" when the twin can
const S=require('./sensor.js'),W=require('./network.js');
const model={findings:[],inFile:[]};
assert.equal(S.saTwinOnly({twin:{isolated:'t'}},model,[]),'t');
assert.equal(S.saTwinOnly({twin:{isolated:'t'}},model,['t']),null);
assert.equal(S.saTwinOnly({twin:{isolated:'t'}},{findings:[{observation:{column:'t'}}],inFile:[]},[]),null);
assert.equal(S.saTwinOnly({twin:{isolated:'t'}},{findings:[],inFile:[{column:'t'}]},[]),null);
for(const r of [{},{twin:null},{twin:{isolated:null}}])assert.equal(S.saTwinOnly(r,model,[]),null);
assert.equal(S.saTwinOnly({summary:{twin:'t'}},model,[]),'t');  // reopened from the history
assert.equal(S.saTwinOnly({twin:{isolated:null},summary:{twin:'t'}},model,[]),null);
const V=require('./saved.js'),one=(summary,at)=>({id:at,file:at+'.csv',references:['r.csv'],saved_at:'2026-12-2'+at+'T08:00:00Z',summary:{state:'consistent',findings:0,problems:0,records:400,columns:[],...summary}});
const sum=V.svSummary([one({},'1'),one({twin:'t'},'2')]);
assert.deepEqual([sum.bad,sum.review,sum.ok,sum.reviews.open],[0,1,1,1]);
// level changes on sensors whose twin agrees are read as one process change; any other finding, or no twin, is not
const agreeing={twin:{isolated:null,sensors:[own('t','agrees'),own('p','agrees'),own('c','departs'),none]}};
const card=(column,check,also=[])=>({observation:{column,check},also});
assert.deepEqual(S.saTogether(agreeing,{findings:[card('t','distribution_shift',['level_shift']),card('p','distribution_shift')],inFile:[]}),['t','p']);
assert.deepEqual(S.saTogether(agreeing,{findings:[card('t','distribution_shift')],inFile:[{column:'t',check:'outlier'},{column:'p',check:'level_shift'}]}),['p']);
assert.deepEqual(S.saTogether(agreeing,{findings:[card('c','distribution_shift'),card('h','distribution_shift'),card('p','empty_rate_change'),card(null,'volume_change')],inFile:[]}),[]);
assert.deepEqual(S.saTogether({...agreeing,segments:{columns:[{column:'t',change:{evidence:'strong'},drift:{evidence:'step'}}]}},model),['t']);
assert.equal(S.saAllTogether(agreeing,{findings:[card('t','distribution_shift'),card('p','distribution_shift')],inFile:[]}),true);
assert.equal(S.saAllTogether(agreeing,{findings:[card('t','distribution_shift'),card('c','distribution_shift')],inFile:[]}),false);
assert.equal(S.saAllTogether(agreeing,model),false);
assert.deepEqual(S.saTogether({},{findings:[card('t','distribution_shift')],inFile:[]}),[]);  // reopened: no twin
const between={status:'between',category:'relationship',a:'t',b:'p',sensors:[],flagged:[]};
assert.equal(W.nwAttText(between,'t'),t('nw.att.twin',{a:'t'}));
assert.equal(W.nwAttText(between,'x'),t('nw.att.between'));
assert.equal(W.nwAttText(between),t('nw.att.between'));
console.log('sensor twin page logic verified.');
