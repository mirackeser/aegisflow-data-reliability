// SPDX-License-Identifier: Apache-2.0
// History: the sensors offered for a trend, one sensor over time, and the trend sentence; plus the sensor page's saved
// summary and chart data.
const assert=require('node:assert/strict');
global.language='en';
const {STRINGS}=require('./strings.js');
const V=require('./saved.js');
const S=require('./sensor.js');

const analysis=(id,at,columns,state='inconsistent')=>({id,saved_at:at,file:id+'.csv',references:['r.csv'],summary:{state,findings:1,records:10,columns}});
const col=(name,mean,status='ok')=>({name,mean,status});
const list=[
 analysis('b','2026-12-02T10:00:00Z',[col('ts',null),col('temp',21,'changed'),col('flow',5)]),
 analysis('a','2026-12-01T10:00:00Z',[col('temp',20),col('flow',5)]),
 analysis('c','2026-12-03T10:00:00Z',[col('temp',22,'changed'),col('pressure',99,'skipped')])];

// The most often changed sensor first, then by name; columns without a numeric mean are not offered.
assert.deepEqual(V.svSensors(list).map(s=>[s.name,s.count,s.changed]),[['temp',3,2],['flow',2,0],['pressure',1,0]]);
assert.deepEqual(V.svSensors([]),[]);
// One sensor, oldest first.
assert.deepEqual(V.svTrend(list,'temp').map(p=>[p.id,p.mean,p.status]),[['a',20,'ok'],['b',21,'changed'],['c',22,'changed']]);
assert.deepEqual(V.svTrend(list,'ts'),[]);
// The sentence.
const pts=(...statuses)=>statuses.map((status,i)=>({at:String(i),mean:i,status}));
assert.deepEqual(V.svTrendText(pts('ok')),{key:'sv.trend.few',params:{}});
assert.deepEqual(V.svTrendText(pts('ok','ok')),{key:'sv.trend.steady',params:{n:2}});
assert.deepEqual(V.svTrendText(pts('changed','ok','changed')),{key:'sv.trend.now',params:{n:3,k:2}});
assert.deepEqual(V.svTrendText(pts('changed','ok')),{key:'sv.trend.before',params:{n:2,k:1}});
for(const key of ['sv.trend.few','sv.trend.steady','sv.trend.now','sv.trend.before','sv.status.ok','sv.status.changed','sv.status.skipped',
 'sv.state.inconsistent','sv.state.consistent','sv.state.consistent_partial'])assert.ok(STRINGS[key],key);

// The saved summary: per column its mean (numbers only) and the worst state any check gave it.
const table=S.saParseCsv('ts,temp,flow,label\n2026-01-01T00:00:00,1,,a\n2026-01-01T00:01:00,2,4,b\n2026-01-01T00:02:00,3,x,c\n');
const health={columns:[{name:'temp',schema:{state:'ok'},empty:{state:'ok'},distribution:{state:'changed'}},
 {name:'flow',schema:{state:'ok'},empty:{state:'ok'},distribution:{state:'skipped',reason:'too_few_values'}}]};
const summary=S.saSummary({state:'inconsistent',count:1,records:3},health,table,table.header);
assert.deepEqual(summary,{state:'inconsistent',findings:1,records:3,columns:[
 {name:'ts',mean:null,status:'ok',shift:null,change:null},{name:'temp',mean:2,status:'changed',shift:null,change:null},
 {name:'flow',mean:4,status:'skipped',shift:null,change:null},{name:'label',mean:null,status:'ok',shift:null,change:null}]});
// With references: the distance from the reference mean in reference standard deviations, and A20's strong change point.
{
 const ref=S.saParseCsv('ts,temp,flow,label\n2026-01-01T00:00:00,0,1,a\n2026-01-01T00:01:00,1,1,b\n2026-01-01T00:02:00,2,1,c\n');
 const segments={columns:[{column:'temp',change:{record:2,evidence:'strong'}},{column:'flow',change:{record:3,evidence:'uncertain'}}]};
 const cols=S.saSummary({state:'inconsistent',count:1,records:3},health,table,table.header,[ref],segments).columns;
 assert.deepEqual(cols.map(c=>[c.name,c.shift,c.change]),[['ts',null,null],['temp',Number((1/Math.sqrt(2/3)).toFixed(3)),2],['flow',null,null],['label',null,null]]);  // population sd of 0,1,2; flow: sd 0
}
assert.equal(S.saSummary({state:'consistent',count:0,records:1},{columns:[]},S.saParseCsv('v\n0.1234567891\n'),['v']).columns[0].mean,0.123457);

// Chart data is computed once and saved: downsampled series, empty runs, the reference band and the range.
const ref=S.saParseCsv('v\n10\n12\n11\n13\n');
const cur=S.saParseCsv('v,w\n10,1\n,1\n,1\n40,1\n11,1\n');  // a lone blank cell would be a skipped blank line
const series=S.saSeries('v',cur,[ref]);
assert.equal(series.curLen,5);assert.equal(series.refLen,4);
assert.deepEqual(series.runs,[[1,2]]);assert.equal(series.emptyCount,2);
assert.equal(series.curFull,true);assert.equal(series.refFull,true);
assert.equal(series.hi,40);assert.ok(series.lo<10);
assert.ok(Math.abs(series.outside-1/3)<1e-9);
assert.equal(S.saSeries('missing',cur,[ref]),null);
assert.equal(S.saSeries('v',S.saParseCsv('v,w\n,1\n'),[ref]),null);
assert.equal(S.saSeries('v',cur,[S.saParseCsv('w\n1\n')]),null);
assert.equal(S.saSeries('v',cur,[S.saParseCsv('v\nx\n')]).band,null);
// Only findings that draw a line chart get series.
const item=(check,column,source='baseline')=>({observation:{check,column,source},finding:source==='baseline'?{check,column}:null});
assert.deepEqual(S.saChartColumns({findings:[item('distribution_shift','a'),item('empty_rate_change','b'),item('distribution_shift','a'),
 item('volume_change',null),item('flatline','c','profile'),item('outlier','d','profile')]}),['a','b','c']);
// The CSV export: one mean column per sensor, quoting, and no formula injection.
const exported=V.svCsv([{saved_at:'2026-12-02T10:00:00Z',file:'=cmd.csv',references:['a, b.csv','c.csv'],
 summary:{state:'inconsistent',findings:2,records:10,columns:[col('temp',21,'changed'),col('flow',5),col('ts',null)]}}]).split('\r\n');
assert.equal(exported[0],'saved_at,file,references,state,findings,records,changed_sensors,review,review_note,mean:flow,mean:temp');
assert.equal(exported[1],"2026-12-02T10:00:00Z,'=cmd.csv,\"a, b.csv; c.csv\",inconsistent,2,10,temp,,,5,21");
const reviewed=V.svCsv([{saved_at:'2026-12-02T10:00:00Z',file:'f.csv',references:['r.csv'],review:{verdict:'false_alarm',note:'=Sensor, swapped',at:'x'},
 summary:{state:'inconsistent',findings:1,records:3,columns:[]}}]).split('\r\n');
assert.equal(reviewed[1],"2026-12-02T10:00:00Z,f.csv,r.csv,inconsistent,1,3,,false_alarm,\"'=Sensor, swapped\"");
assert.equal(exported[2],'');
// A4: a spreadsheet that splits cells at ";" (Turkish list separator) must not meet a formula there either: the part after
// every ";" is guarded like the start of a cell, in sensor names, file names, notes and the header.
{const semi=V.svCsv([{saved_at:'2026-12-06T10:00:00Z',file:'f.csv',references:['a.csv','=b.csv'],review:{verdict:'real',note:'ok;=1+1',at:'x'},
  summary:{state:'inconsistent',findings:2,records:3,columns:[col('=1+1',1,'changed'),col('+cmd',2,'changed'),col('x;@SUM(A1)',3),col(' -2',4)]}}]).split('\r\n');
 assert.equal(semi[0],"saved_at,file,references,state,findings,records,changed_sensors,review,review_note,mean: -2,mean:+cmd,mean:=1+1,mean:x;'@SUM(A1)");
 assert.equal(semi[1],"2026-12-06T10:00:00Z,f.csv,a.csv;' =b.csv,inconsistent,2,3,'=1+1;' +cmd,real,ok;'=1+1,4,2,1,3");
 assert.ok(semi.every(line=>!line.split(/[;,]/).some(part=>/^\s*[=+\-@]/.test(part))),'no part starts a formula');}
// Comparing two analyses: older first whatever the order given; findings by key; sensors by state, then by move.
const A=analysis('a','2026-12-01T10:00:00Z',[col('temp',20),col('flow',5),col('level',10),col('old',1)]);
const B=analysis('b','2026-12-02T10:00:00Z',[col('temp',24,'changed'),col('flow',5.1),col('level',12),col('new',3)]);
B.references=['r.csv'];A.references=['r.csv'];
const cmp=V.svCompare(B,A,[{key:'baseline|distribution_shift|temp'},{key:'baseline|empty_rate_change|flow'}],[{key:'baseline|empty_rate_change|flow'},{key:'profile|flatline|level'}]);
assert.equal(cmp.older.id,'a');assert.equal(cmp.newer.id,'b');
assert.deepEqual([cmp.added.map(i=>i.key),cmp.removed.map(i=>i.key),cmp.kept.map(i=>i.key)],
 [['baseline|distribution_shift|temp'],['profile|flatline|level'],['baseline|empty_rate_change|flow']]);
assert.deepEqual(cmp.sensors.map(s=>[s.name,s.stateChanged,s.notable]),
 [['temp',true,true],['new',true,true],['old',true,true],['level',false,true],['flow',false,false]]);
assert.ok(Math.abs(cmp.sensors.find(s=>s.name==='level').ratio-0.2)<1e-9);
assert.deepEqual(cmp.sentences.map(s=>[s.key,s.n]),[['sv.cmp.added',1],['sv.cmp.removed',1],['sv.cmp.kept',1]]);
assert.equal(cmp.sameRefs,true);
const clean=V.svCompare(A,{...B,references:['other.csv']});
assert.deepEqual(clean.sentences,[{key:'sv.cmp.clean',n:0}]);assert.equal(clean.sameRefs,false);
const zero=V.svCompare(analysis('z','2026-12-01T00:00:00Z',[col('v',0)]),analysis('y','2026-12-02T00:00:00Z',[col('v',2)]));
assert.deepEqual([zero.sensors[0].ratio,zero.sensors[0].notable],[null,true]);
for(const key of ['sv.cmp.added','sv.cmp.removed','sv.cmp.kept','sv.cmp.clean'])assert.ok(STRINGS[key],key);
// Periods: today is the local calendar day; 7 and 30 days count back from now.
const now=new Date('2026-12-10T12:00:00Z');
const timeline=[analysis('p1','2026-12-10T08:00:00Z',[col('temp',20)],'consistent'),analysis('p2','2026-12-06T08:00:00Z',[col('temp',24,'changed')]),
 analysis('p3','2026-11-20T08:00:00Z',[col('temp',25,'changed'),col('flow',4,'changed')]),analysis('p4','2026-10-01T08:00:00Z',[col('temp',20)],'consistent_partial')];
assert.deepEqual(V.svPeriod(timeline,'today',now).map(a=>a.id),['p1']);
assert.deepEqual(V.svPeriod(timeline,'7d',now).map(a=>a.id),['p1','p2']);
assert.deepEqual(V.svPeriod(timeline,'30d',now).map(a=>a.id),['p1','p2','p3']);
assert.equal(V.svPeriod(timeline,'all',now).length,4);
// The summary of a period.
const sum=V.svSummary(timeline);
assert.deepEqual([sum.count,sum.bad,sum.ok+sum.partial,sum.ok,sum.from,sum.to,sum.latest.id],[4,2,2,1,'2026-10-01T08:00:00Z','2026-12-10T08:00:00Z','p1']);
// At most three short lines (sixth review): counts with the verdicts, sensors changed most often, the latest one.
assert.deepEqual(sum.sentences.map(s=>s.key),['sv.sum.count','sv.sum.sensors','sv.sum.latest.consistent']);
assert.deepEqual(sum.sentences[0].params,{n:4,bad:2,review:0,clean:2});
assert.deepEqual(sum.sentences[0].extra,[{key:'sv.sum.reviews_none',params:{n:2}}]);
assert.deepEqual(sum.sentences[1].params.list,[['temp',2],['flow',1]]);
const cleanSum=V.svSummary(timeline.filter(a=>a.summary.state!=='inconsistent'));
assert.deepEqual(cleanSum.sentences.map(s=>s.key),['sv.sum.count','sv.sum.sensors_none','sv.sum.latest.consistent']);
assert.deepEqual([cleanSum.sentences[0].params,cleanSum.sentences[0].extra],[{n:2,bad:0,review:0,clean:2},[]]);
// Only the three sensors changed most often are named.
const many=['a','b','c','d','e'].map((c,i)=>analysis('m'+i,'2026-12-0'+(i+1)+'T08:00:00Z',[col(c,1,'changed'),col('z',2,'changed')]));
assert.equal(V.svSummary(many).sentences[1].params.list.length,3);
assert.ok(V.svSummary(many).sentences.length<=3);
assert.deepEqual(V.svSummary([]).sentences,[{key:'sv.sum.none',params:{}}]);
// The person's verdicts: counted in the summary; an inconsistent result without one is waiting for one.
assert.deepEqual(sum.reviews,{confirmed:0,false_alarm:0,checking:0,open:2});
const judged=timeline.map(a=>a.id==='p2'?{...a,review:{verdict:'false_alarm',note:'',at:'2026-12-07T08:00:00Z'}}:a);
assert.deepEqual(judged.filter(V.svAwaiting).map(a=>a.id),['p3']);
const jsum=V.svSummary(judged);
assert.deepEqual(jsum.sentences.map(s=>s.key),['sv.sum.count','sv.sum.sensors','sv.sum.latest.consistent']);
assert.deepEqual(jsum.sentences[0].extra,[{key:'sv.sum.reviews',params:{confirmed:0,false_alarm:1,checking:0,open:1}}]);
assert.deepEqual(V.svSummary(judged.filter(a=>a.id==='p2')).sentences[0].extra,[{key:'sv.sum.reviews',params:{confirmed:0,false_alarm:1,checking:0,open:0}}]);
for(const key of ['sv.sum.reviews','sv.sum.reviews_none','rv.title','rv.x','rv.your','rv.awaiting','rv.none','rv.print',
 ...V.SV_REVIEWS.flatMap(v=>['rv.'+v,'rv.'+v+'.x'])])assert.ok(STRINGS[key],key);
for(const key of ['sv.sum.count','sv.sum.sensors','sv.sum.sensors_none','sv.sum.none','sv.sum.latest.inconsistent',
 'sv.sum.latest.consistent','sv.sum.latest.consistent_partial',...V.SV_PERIODS.map(p=>'sv.period.'+p)])assert.ok(STRINGS[key],key);
console.log('history and saved-analysis core verified.');

// Final round: the history titles use the analysis page's words. Only changes never read as problems; problems and
// changes are counted apart; a file with no column in common with the reference gets the single mismatch message.
{
 const {t}=require('./strings.js');
 const with_=(id,at,summary)=>({id,saved_at:at,file:id+'.csv',references:['r.csv'],summary:{state:'inconsistent',records:10,columns:[],...summary}});
 // only the sensor twin singled a sensor out: one change to review, never "no inconsistency"
 assert.deepEqual(V.svStateText({state:'consistent',findings:0,problems:0,twin:'temp_c'}),{key:'sv.state.changes',params:{n:1}});
 // sensors that only their context profile showed apart count the same way, and one named by both counts once
 assert.deepEqual(V.svStateText({state:'consistent',findings:0,problems:0,twin:'temp_c',context:['temp_c','flow']}),{key:'sv.state.changes',params:{n:2}});
 assert.deepEqual(V.svStateText({state:'consistent',findings:0,problems:0,unfit:['pump','flow']}),{key:'sv.state.changes',params:{n:1}},'a group that no longer fits together is one change');
 assert.deepEqual(V.svStateText({state:'consistent',findings:0,problems:0,context:['flow']}),{key:'sv.state.changes',params:{n:1}});
 assert.deepEqual(V.svStateText({state:'inconsistent',findings:2,problems:2,twin:'temp_c'}),{key:'sv.state.inconsistent',params:{n:2}});
 assert.deepEqual(V.svStateText({state:'inconsistent',findings:2,problems:0}),{key:'sv.state.changes',params:{n:2}});
 assert.deepEqual(V.svStateText({state:'inconsistent',findings:5,problems:2}),{key:'sv.state.both',params:{p:2,c:3}});
 assert.deepEqual(V.svStateText({state:'inconsistent',findings:2,problems:2}),{key:'sv.state.inconsistent',params:{n:2}});
 assert.deepEqual(V.svStateText({state:'inconsistent',findings:2}),{key:'sv.state.inconsistent',params:{n:2}});  // saved before
 assert.deepEqual(V.svStateText({state:'inconsistent',findings:6,problems:6,mismatch:true}),{key:'sa.mismatch.title',params:{}});
 global.language='tr';
 assert.equal(t('sv.state.changes',{n:2}),'İncelenmesi gereken 2 değişim var');
 assert.equal(t('sv.state.both',{p:2,c:3}),'2 sorun · 3 incelenecek değişim');
 global.language='en';
 const runs=[with_('a','2026-12-01T08:00:00Z',{findings:2,problems:0}),with_('b','2026-12-02T08:00:00Z',{findings:3,problems:1}),
  with_('c','2026-12-03T08:00:00Z',{findings:1,problems:1})];
 const s=V.svSummary(runs);
 assert.deepEqual([s.sentences[0].key,s.sentences[0].params,s.bad,s.review],['sv.sum.count.review',{n:3,bad:2,review:1,clean:0},2,1]);
 assert.equal(V.svOnlyChanges(runs[0]),true);assert.equal(V.svOnlyChanges(runs[1]),false);
 assert.deepEqual([s.sentences[2].key,s.sentences[2].params.n],['sv.sum.latest.inconsistent',1]);
 const latest=(summary)=>V.svSummary([with_('z','2026-12-04T08:00:00Z',summary)]).sentences[2];
 assert.deepEqual([latest({findings:2,problems:0}).key,latest({findings:2,problems:0}).params.n],['sv.sum.latest.changes',2]);
 const mixed=latest({findings:5,problems:2});assert.deepEqual([mixed.key,mixed.params.p,mixed.params.c],['sv.sum.latest.both',2,3]);
 assert.equal(latest({findings:6,problems:6,mismatch:true}).key,'sv.sum.latest.mismatch');
 for(const key of ['sv.sum.latest.both','sv.sum.latest.mismatch','sv.sum.latest.changes','sv.sum.count.review'])assert.ok(STRINGS[key],key);
 global.language='tr';
 assert.equal(t('sv.sum.latest.both',{file:'f',at:'x',p:2,c:3}),'Son: f, x — 2 sorun · 3 incelenecek değişim');
 assert.ok(!/sorun/.test(t('sv.sum.latest.changes',{file:'f',at:'x',n:2})));
 global.language='en';
 console.log('history titles in the analysis page\'s words verified.');
}
{
 // A2 (buyer review): the history card's delete button was a 15 px wide text link at the card's edge; it is a 44 px target.
 const css=require('node:fs').readFileSync(require('node:path').join(__dirname,'style.css'),'utf8');
 const rule=css.match(/\.sv-actions \.text-button\{([^}]*)\}/);
 assert.ok(rule,'delete button rule');assert.match(rule[1],/min-width:44px/);assert.match(rule[1],/padding:8px 12px/);
 console.log('history delete button size verified.');
}
{
 // Final buyer review. A4: a file whose structure did not match the reference was a problem "waiting for your verdict" whose
 // changed sensors were its own columns. It is its own state: could not be compared, no verdict awaited, no sensors.
 const {t,STRINGS}=require('./strings.js');
 const at=(id,day,summary,refs=['r.csv'])=>({id,saved_at:'2026-12-0'+day+'T08:00:00Z',file:id+'.csv',references:refs,
  summary:{state:'inconsistent',findings:2,problems:2,records:10,columns:[{name:'temp',mean:20+Number(day),status:'changed'}],...summary}});
 const odd=at('m',3,{findings:3,problems:3,mismatch:true,columns:[{name:'zaman',mean:null,status:'changed'},
  {name:'x1',mean:4,status:'changed'},{name:'x2',mean:5,status:'changed'}]});
 const list=[at('a',1,{}),at('b',2,{state:'consistent',findings:0,problems:0}),odd];
 assert.deepEqual(list.map(V.svState),['inconsistent','consistent','not_compared']);
 assert.deepEqual(list.filter(V.svAwaiting).map(a=>a.id),['a']);
 assert.equal(V.svOnlyChanges({...odd,summary:{...odd.summary,problems:0}}),false);
 // Not a problem and not clean: counted on its own line, before the verdicts.
 const s=V.svSummary(list);
 assert.deepEqual([s.bad,s.ok,s.uncompared],[1,1,1]);
 assert.deepEqual(s.sentences[0].params,{n:3,bad:1,review:0,clean:1});
 assert.deepEqual(s.sentences[0].extra,[{key:'sv.sum.uncompared',params:{n:1}},{key:'sv.sum.reviews_none',params:{n:1}}]);
 assert.deepEqual(V.svSummary(list.slice(0,2)).sentences[0].extra,[{key:'sv.sum.reviews_none',params:{n:1}}]);
 // Its columns are not sensors: not offered, not drawn, not changed in the table.
 assert.deepEqual(V.svSensors(list).map(x=>x.name),['temp']);
 assert.deepEqual(V.svTrend([odd],'x1'),[]);
 const csv=V.svCsv([odd]).split('\r\n');
 assert.equal(csv[0],'saved_at,file,references,state,findings,records,changed_sensors,review,review_note');
 assert.equal(csv[1],'2026-12-03T08:00:00Z,m.csv,r.csv,not_compared,3,10,,,');
 for(const [key,en,tr] of [['sv.not_compared','Could not be compared','Karşılaştırılamadı'],['sv.sum.uncompared','{n} could not be compared','{n} tanesi karşılaştırılamadı']]){
  assert.deepEqual(STRINGS[key],[en,tr]);
 }
 // The card: an information mark and chip, no "waiting for your verdict", no changed sensors.
 const src=require('node:fs').readFileSync(require('node:path').join(__dirname,'saved.js'),'utf8');
 assert.match(src,/const changed=a\.summary\.mismatch\?\[\]:/);
 assert.match(src,/:a\.summary\.mismatch\?h\('p',\{class:'sv-review'\},chip\(t\('sv\.not_compared'\),'info'\)\):null,/);
 assert.match(src,/const SV_TONE=\{[^}]*not_compared:'info'\}/);
 console.log('uncompared history state verified.');

 // A3: the trend joined means checked against different references on one line. It draws the analyses against the
 // reference files used most often (on a tie, the ones used last) and says how many it leaves out.
 const mixed=[at('a',1,{}),at('b',2,{},['night.csv']),at('c',3,{}),at('d',4,{},['r.csv','night.csv'])];
 const all=V.svTrend(mixed,'temp');
 assert.deepEqual(all.map(p=>p.ref),['r.csv','night.csv','r.csv','r.csv, night.csv']);
 const most=V.svTrendRef(all);
 assert.deepEqual([most.points.map(p=>p.id),most.ref,most.others],[['a','c'],'r.csv',2]);
 // A one-off check against another reference last does not hide the usual line.
 const oneOff=V.svTrendRef(V.svTrend([...mixed,at('e',5,{},['once.csv'])],'temp'));
 assert.deepEqual([oneOff.ref,oneOff.others],['r.csv',3]);
 // A tie goes to the reference used last.
 const tie=V.svTrendRef(V.svTrend(mixed.slice(0,2),'temp'));
 assert.deepEqual([tie.points.map(p=>p.id),tie.ref,tie.others],[['b'],'night.csv',1]);
 assert.deepEqual(V.svTrendRef([]),{points:[],ref:null,others:0});
 assert.deepEqual(V.svTrendRef(V.svTrend([mixed[0],mixed[2]],'temp')).others,0);
 assert.match(src,/const \{points,ref,others\}=svTrendRef\(svTrend\(list,svSensor\)\),sentence=svTrendText\(points\);/);
 global.language='tr';
 assert.equal(t('sv.trend.ref.all',{ref:'r.csv'}),'r.csv referansıyla yapılan analizler.');
 assert.match(t('sv.trend.ref.some',{ref:'r.csv',n:'1'}),/^Yalnızca r\.csv referansıyla yapılan analizler çiziliyor; başka bir referansla yapılan 1 analiz/);
 assert.match(t('sv.trend.ref.some',{ref:'r.csv',n:'3'}),/başka referanslarla yapılan 3 analiz, ortalamaları karşılaştırılamayacağı için çizilmedi\.$/);
 global.language='en';
 assert.match(t('sv.trend.ref.some',{ref:'r.csv',n:'3'}),/^Only the analyses against the reference r\.csv are drawn; 3 against other references are left out/);
 console.log('trend against one reference verified.');

 // A5: the history card and the result say the same words for a clean result.
 for(const s of ['consistent','consistent_partial'])assert.deepEqual(STRINGS['sv.state.'+s],STRINGS['sa.verdict.'+s]);
 global.language='tr';
 assert.equal(t('sv.sum.latest.consistent',{file:'f',at:'x'}),'Son: f, x — tutarsızlık bulunmadı');
 assert.equal(t('sv.sum.latest.consistent_partial',{file:'f',at:'x'}),'Son: f, x — çalışan kontrollerde tutarsızlık yok (bazıları çalışamadı)');
 global.language='en';
 assert.equal(t('sv.sum.latest.consistent',{file:'f',at:'x'}),'Latest: f, x — no inconsistency found');
 console.log('one wording for a clean result verified.');
}

// Sensor health across analyses: one row per sensor over the main reference's analyses, and a slow drift across files.
{
 const SV=require('./saved.js');
 assert.deepEqual(SV.svCreep([0.1,0.35,0.6]),[0.1,0.35,0.6]);
 assert.deepEqual(SV.svCreep([-0.2,-0.5,-0.9]),[-0.2,-0.5,-0.9]);
 assert.equal(SV.svCreep([0.1,0.2,0.6]),null);    // one step under 0.2 sd
 assert.equal(SV.svCreep([0.1,0.3,0.45]),null);   // ends under 0.5 sd
 assert.equal(SV.svCreep([-0.3,0.4,0.9]),null);   // crosses the reference
 assert.equal(SV.svCreep([0.3,null,0.9]),null);   // an analysis without a shift
 assert.equal(SV.svCreep([0.4,0.9]),null);        // too few analyses
 const an=(i,ref,cols,extra={})=>({id:'an-'+i,saved_at:'2026-12-0'+i+'T10:00:00Z',file:'f'+i+'.csv',references:[ref],summary:{state:'consistent',findings:0,records:10,columns:cols,...extra}});
 const list=[an(1,'r.csv',[{name:'t',mean:20,status:'ok',shift:0.1},{name:'p',mean:5,status:'ok'}]),
  an(2,'r.csv',[{name:'t',mean:20.3,status:'ok',shift:0.4,change:null},{name:'p',mean:5,status:'changed',change:120}]),
  an(3,'r.csv',[{name:'t',mean:20.7,status:'changed',shift:0.8}]),
  an(4,'other.csv',[{name:'t',mean:1,status:'ok',shift:0}]),
  an(5,'r.csv',[{name:'t',mean:1,status:'ok'}],{mismatch:true})];
 const hl=SV.svHealth(list);
 assert.equal(hl.ref,'r.csv');assert.equal(hl.others,1);
 assert.deepEqual(hl.columns.map(c=>c.id),['an-1','an-2','an-3']);
 assert.deepEqual(hl.rows.map(r=>r.name),['t','p']);  // the drifting sensor first
 const [tr,pr]=hl.rows;
 assert.deepEqual(tr.creep,[0.1,0.4,0.8]);assert.equal(tr.changed,1);assert.equal(tr.lastChanged,'2026-12-03T10:00:00Z');
 assert.equal(pr.creep,null);assert.equal(pr.moved,1);assert.equal(pr.cells[2],null);assert.equal(pr.cells[0].shift,null);
 assert.deepEqual(SV.svHealth([]),{ref:null,others:0,columns:[],rows:[]});
 // Only the last 12 of the main reference's analyses are columns; older ones are left out, not counted as other references.
 const many=[...Array(14)].map((_,i)=>({...an(1,'r.csv',[{name:'t',mean:1,status:'ok',shift:0}]),id:'an-m'+i,saved_at:'2026-11-'+String(10+i)+'T00:00:00Z'}));
 const big=SV.svHealth([...many,an(4,'other.csv',[{name:'t',mean:1,status:'ok'}])]);
 assert.deepEqual([big.columns.length,big.others,big.columns[0].id],[12,1,'an-m2']);
 console.log('sensor health across analyses verified');
}
// ---------- search over the saved analyses ----------
{const S=require('./saved.js');
 const a={file:'Hat_3_Şubat.csv',references:['ocak_referans.csv'],summary:{state:'inconsistent',findings:2,columns:[{name:'basınç_kpa'},{name:'temp_c'}]},review:{verdict:'confirmed',note:'Valf takıldı'}};
 const b={file:'healthy.csv',references:['reference.csv'],summary:{state:'consistent',findings:0,columns:[{name:'flow_lpm'}]},review:null};
 assert.equal(S.svFold('İŞ Işık Şubat'),'is isik subat');
 for(const q of ['','subat','hat 3','basinc','ocak','valf','takildi','sorun','problem','confirmed'])assert.ok(S.svMatches(a,q),q);
 for(const q of ['temiz','flow','hat 4'])assert.ok(!S.svMatches(a,q),q);
 assert.ok(S.svMatches(b,'temiz flow'));assert.ok(!S.svMatches(b,'sorun'));
 assert.ok(S.svMatches({file:'x.csv',references:[],summary:{mismatch:true,columns:[]}},'karsilastirilamadi'),'a file that could not be compared');
 console.log('saved analysis search verified.');}
// ---------- sensor state machine ----------
{const S=require('./saved.js'),L=x=>S.svLifecycle(x);
 assert.deepEqual(L([]),{state:'healthy',path:[]});
 assert.deepEqual(L(['ok','ok']).path,['healthy','healthy']);
 assert.deepEqual(L(['changed','ok']).path,['degraded','healthy'],'one change and back');
 assert.deepEqual(L(['changed','changed','changed','ok','ok']).path,['degraded','quarantined','quarantined','recovering','healthy']);
 assert.deepEqual(L(['changed','changed','ok','changed']).path,['degraded','quarantined','recovering','quarantined'],'a relapse goes straight back to quarantine');
 assert.deepEqual(L(['changed','unknown','changed']).path,['degraded','degraded','quarantined'],'other statuses keep the state');
 for(const [from,next] of Object.entries(S.SV_LIFE))for(const to of Object.values(next))assert.ok(to in S.SV_LIFE,from+' -> '+to);
 console.log('sensor state machine verified.');}
// ---------- where the distances are heading ----------
{const S=require('./saved.js'),{t}=require('./strings.js');
 const c=(file,shift)=>shift===undefined?null:{file,shift};
 const health={rows:[{name:'t',cells:[c('a',0.1),c('b',0.4),c('b',0.4),c('b',0.5),null,c('c',null),c('d',0.4)]},{name:'p',cells:[c('a',null)]}]};
 assert.deepEqual(S.svFcSeries(health),{t:[0.1,0.4,0.5,0.4]},'the same file with the same distance counts once; missing distances are left out');
 const p=(state,extra={})=>({state,next:['past','reaches','beyond'].includes(state)?[0,1,2]:null,limit:2,steps:null,earliest:null,latest:null,...extra});
 const split=S.svFcSplit({sensors:{z:p('none'),b:p('beyond'),r3:p('reaches',{steps:3}),r1:p('reaches',{steps:1}),x:p('past'),a:p('none'),j:p('jump')}});
 assert.deepEqual(split.projected.map(v=>v.name),['x','r1','r3','b']);
 assert.deepEqual(split.quiet,[{state:'jump',names:['j']},{state:'none',names:['a','z']}]);
 assert.deepEqual(S.svFcText(p('reaches',{steps:3,earliest:2,latest:4})),{key:'sv.fc.reaches',params:{limit:2,n:3,from:2,to:4}});
 assert.equal(S.svFcText(p('reaches',{steps:4,earliest:3})).key,'sv.fc.reaches.open');
 assert.equal(S.svFcText(p('reaches',{steps:1,earliest:1,latest:1})).key,'sv.fc.reaches.exact');
 for(const s of ['past','beyond'])assert.equal(S.svFcText(p(s)).key,'sv.fc.'+s);
 // Every text the panel can ask for exists in both languages, and none of them promises a date or a remaining life.
 for(const lang of ['en','tr']){global.language=lang;
  for(const key of ['past','beyond','reaches','reaches.exact','reaches.open','chip.past','chip.reaches','chip.beyond','quiet.few','quiet.none','quiet.jump'])assert.notEqual(t('sv.fc.'+key),'sv.fc.'+key,lang+' '+key);}
 global.language='en';
 assert.equal(t('sv.fc.reaches.exact',{limit:'2',n:'1'}),'If the trend goes on like this, it reaches 2 reference standard deviations in about 1 analysis.');
 global.language='tr';
 assert.match(t('sv.fc.x'),/kalan ömrünü tahmin etmez/);global.language='en';
 console.log('trend projection texts verified.');}
// Reading a chart point by point: the nearest point to the pointer, and where the arrow keys go.
{const {ctNearest,ctStep}=require('./charts.js'),pts=[{x:10},{x:50},{x:90}];
 assert.deepEqual([ctNearest(pts,-5),ctNearest(pts,31),ctNearest(pts,29),ctNearest(pts,500),ctNearest([],5)],[0,1,0,2,-1]);
 assert.deepEqual([ctStep(-1,'ArrowRight',3),ctStep(2,'ArrowRight',3),ctStep(-1,'ArrowLeft',3),ctStep(0,'ArrowLeft',3),ctStep(1,'Home',3),ctStep(1,'End',3),ctStep(1,'a',3),ctStep(-1,'End',0)],
  [0,2,2,0,0,2,null,null]);
 for(const key of ['ct.label','ct.hint','ct.analysis','ct.next','ct.record','ct.when','ct.file','ct.mean','ct.shift','ct.state','ct.projected','ct.range','ct.band','ct.diff','ct.not_judged','ct.inside','ct.outside'])
  assert.ok(STRINGS[key]?.length===2&&STRINGS[key].every(Boolean),key);
 // The page says why seven analyses of three different files are too few.
 assert.match(STRINGS['sv.fc.quiet.few'][1],/farklı analizden az.*bir kez sayılır/);assert.match(STRINGS['sv.fc.quiet.few'][0],/different analyses.*counts once/);}
// Reading a drawing mark by mark: the mark under the pointer, else the nearest one in reach, the smaller one first.
{const {ctHit}=require('./charts.js'),b=(left,top,right,bottom,extra={})=>({left,top,right,bottom,on:false,...extra});
 assert.equal(ctHit([b(0,0,10,10),b(40,0,50,10)],37,5),1);
 assert.equal(ctHit([b(0,0,10,10),b(40,0,50,10)],25,5),-1,'too far from both');
 assert.equal(ctHit([b(0,0,100,100),b(40,40,60,60)],50,50),1,'the smaller mark in front');
 assert.equal(ctHit([b(0,0,100,100,{near:false})],50,50),-1,'a slanted line counts only when the pointer is on it');
 assert.equal(ctHit([b(0,0,100,100,{near:false,on:true})],50,50),0);
 assert.equal(ctHit([],1,1),-1);
 const fs=require('node:fs'),read=f=>fs.readFileSync(__dirname+'/'+f,'utf8');
 // Every chart of every screen answers the pointer.
 for(const [file,n] of [['network.js',2],['baseline.js',1],['sensor.js',2],['saved.js',3],['quality.js',1],['context.js',1],['twin.js',1],['command.js',1],['incident.js',1],['report.js',1]])
  assert.equal((read(file).match(/ct(Chart|Marks)\(/g)||[]).length,n,file);
 for(const file of ['network.js','baseline.js','sensor.js','saved.js','quality.js','command.js','incident.js','charts.js'])
  for(const [,key] of read(file).matchAll(/'(ct\.[a-z_.]+)'/g))if(!key.endsWith('.'))assert.ok(STRINGS[key]?.length===2&&STRINGS[key].every(Boolean),file+' '+key);}
// The two drawings of nested markup hand their marks to ctMarks itself, not to the element inside it.
{const read=f=>require('node:fs').readFileSync(__dirname+'/'+f,'utf8'),src=read('saved.js'),from=src.indexOf('ctMarks(');
 let depth=0,args=1,i=from+'ctMarks'.length,quote=null;
 for(;;i++){const ch=src[i];if(quote){if(ch===quote)quote=null;continue;}
  if(ch==="'"||ch==='`')quote=ch;else if('([{'.includes(ch))depth++;else if(')]}'.includes(ch)){if(!--depth)break;}else if(ch===','&&depth===1)args++;}
 assert.equal(args,2,'svHealthPanel passes the table and its marks');}
