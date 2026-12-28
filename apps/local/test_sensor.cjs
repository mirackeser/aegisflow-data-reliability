// SPDX-License-Identifier: Apache-2.0
// The sensor analysis page's pure core: input checks, the result model, the advisory comment and the page brief.
const assert=require('node:assert/strict');
global.language='en';
const {STRINGS}=require('./strings.js');
const S=require('./sensor.js');

// ---------- input checks ----------
assert.equal(S.saProblem([],{size:10}),'sa.err.noref');
assert.equal(S.saProblem(Array(6).fill({size:10}),{size:10}),'sa.err.count');
assert.equal(S.saProblem([{size:10}],null),'sa.err.nofile');
assert.equal(S.saProblem([{size:10}],{size:S.SA_MAX_BYTES+1}),'sa.err.size');
assert.equal(S.saProblem([{size:0}],{size:10}),'sa.err.size');
assert.equal(S.saProblem([{size:10}],{size:S.SA_MAX_BYTES}),null);
assert.equal(S.saProblem(Array(5).fill({size:10}),{size:10}),null);
assert.deepEqual(S.SA_EXAMPLES.map(e=>e.key),['unit','offset','values','rows','healthy']);
assert.deepEqual(S.SA_EXAMPLES.map(e=>e.file),['unit_error.csv','calibration_offset.csv','missing_values.csv','missing_rows.csv','healthy.csv']);
assert.equal(S.SA_AS_OF,'2026-01-02T02:40:00');assert.equal(S.SA_BASELINE,'_analysis');

// ---------- result model ----------
const SHA=c=>c.repeat(64);
const cmp=(findings,skipped,records=400)=>({baseline_digest:SHA('b'),source_sha256:SHA('a'),as_of:'2026-01-02T02:40:00',records,findings,not_evaluated:skipped});
const rec=(observations,hypotheses)=>({observations,hypotheses});
const shift={check:'distribution_shift',column:'pressure_kpa',detail:{psi:5.9}};
const obsShift={id:'obs-1',source:'baseline',check:'distribution_shift',column:'pressure_kpa'};
const obsFlat={id:'obs-2',source:'profile',check:'flatline',column:'temp_c'};
const hyp=(id,mechanism,status,explains=['obs-1'])=>({id,mechanism,column:'pressure_kpa',status,explains,competitors:[]});
const supportedUnit=hyp('hyp-1','unit_change','supported'),openGenuine=hyp('hyp-2','genuine_change','open'),refutedNoise=hyp('hyp-3','noise_increase','refuted');
assert.equal(S.saModel(cmp([],[]),rec([],[])).state,'consistent');
// B4: no check time leaves only the optional freshness check undone: the result is clean, the check listed as optional.
{const o=S.saModel(cmp([],[{check:'freshness',column:'ts',reason:'no_as_of'}]),rec([],[]));
 assert.deepEqual([o.state,o.skipped,o.optional.map(n=>n.check)],['consistent',[],['freshness']]);}
assert.equal(S.saModel(cmp([],[{check:'distribution_shift',column:'temp',reason:'too_few_values'}]),rec([],[])).state,'consistent_partial');
assert.equal(S.saModel(cmp([],[{check:'freshness',column:'ts',reason:'no_as_of'},{check:'volume_change',reason:'x'}]),rec([],[])).state,'consistent_partial');
assert.equal(S.saOptional({check:'freshness',reason:'no_timestamp'}),false);
const m=S.saModel(cmp([shift],[]),rec([obsShift,obsFlat],[supportedUnit,openGenuine,refutedNoise]));
assert.deepEqual([m.state,m.count,m.records,m.asOf,m.sha,m.baselineDigest],['inconsistent',2,400,'2026-01-02T02:40:00',SHA('a'),SHA('b')]);
assert.deepEqual(m.findings[0].finding,shift);assert.equal(m.findings[1].finding,null);
assert.deepEqual(m.findings[0].supported.map(h=>h.mechanism),['unit_change']);
assert.equal(m.findings[0].open,1);assert.equal(m.findings[0].genuineOpen,true);
assert.deepEqual(m.findings[1].supported,[]);assert.equal(m.findings[1].genuineOpen,false);
assert.deepEqual(m.skipped,[]);

// ---------- the advisory comment ----------
const a23=(status,claims=[],error=null)=>({agent_id:'A23',selected:status!=='SKIPPED',result:{agent_id:'A23',status,error_code:error,claims,evidence_refs:[]}});
const done=(agents,verdicts=[])=>({run_id:'run-1',state:'finished',status:'completed',record:{run_id:'run-1',agents,judge:{verdicts}}});
const suggests=mechanisms=>a23('COMPLETED',[{text_key:'a23.suggested',params:{mechanisms}},{text_key:'a23.compared',params:{agreed:['unit_change'],model_only:mechanisms.filter(x=>x!=='unit_change'),rule_supported:['unit_change']}}]);
const advisory=[{agent:'A23',claim:0,verdict:'advisory'},{agent:'A23',claim:1,verdict:'advisory'}];
assert.equal(S.saComment({state:'running',record:null,run_id:'r'}).state,'running');
assert.equal(S.saComment({state:'error',record:null,run_id:'r'}).state,'error');
assert.equal(S.saComment(done([])).state,'not_asked');
assert.equal(S.saComment(done([a23('SKIPPED',[],'NOT_SELECTED')])).state,'not_asked');
// A23 skipped for another reason (a failed dependency, a budget stop) is not "nothing to explain".
const skipped=S.saComment(done([a23('SKIPPED',[],'DEPENDENCY_UNMET')]));
assert.deepEqual([skipped.state,skipped.code],['unavailable','DEPENDENCY_UNMET']);
const off=S.saComment(done([a23('FAILED',[],'MODEL_UNAVAILABLE')]));
assert.deepEqual([off.state,off.code],['unavailable','MODEL_UNAVAILABLE']);
const c=S.saComment(done([suggests(['unit_change','calibration_offset'])],advisory));
assert.deepEqual([c.state,c.mechanisms,c.verdict,c.agreed,c.modelOnly,c.runId],['done',['unit_change','calibration_offset'],'advisory',['unit_change'],['calibration_offset'],'run-1']);
// A run is shown only for the inputs of this analysis: file hash, reference digest and "as of" time.
const expect={sha:SHA('a'),baselineDigest:SHA('b'),asOf:'2026-01-02T02:40:00'};
const withInput=(input)=>({...done([suggests(['unit_change'])],advisory),input:{sha256:SHA('a'),baseline_digest:SHA('b'),as_of:'2026-01-02T02:40:00',...input}});
assert.equal(S.saComment(withInput({}),expect).state,'done');
for(const other of [{sha256:SHA('c')},{baseline_digest:SHA('c')},{as_of:null}])
 assert.equal(S.saComment(withInput(other),expect).state,'changed',JSON.stringify(other));
assert.equal(S.saComment(withInput({as_of:null}),{...expect,asOf:null}).state,'done');
assert.equal(S.saComment({state:'running',record:null,run_id:'r',input:{sha256:SHA('c')}},expect).state,'changed');
for(const state of ['running','done','not_asked','unavailable','error','busy','busy_end','timeout','changed']){
 assert.equal(S.saCommentKey({state}),'sa.ai.'+state);assert.equal(S.saCommentKey({state},2),state==='not_asked'?'sa.ai.not_asked_file':'sa.ai.'+state);assert.ok(STRINGS['sa.ai.'+state],`sa.ai.${state} is missing`);
}

// ---------- page brief ----------
const brief=S.saBrief;
const texts=[brief({connected:false}),brief({connected:true,model:null}),brief({connected:true,model:{state:'consistent',count:0}}),
 brief({connected:true,model:{state:'consistent_partial',count:0}}),brief({connected:true,model:{state:'inconsistent',count:3}})];
assert.equal(texts[0].happened.key,'sa.brief.connect');
assert.equal(new Set(texts.map(x=>x.happened.key)).size,5,'each situation has its own sentence');
assert.deepEqual(texts[4].happened.params,{n:3});
for(const x of texts)assert.ok(STRINGS[x.happened.key]&&STRINGS[x.next.key],`${x.happened.key} / ${x.next.key} missing`);
// ---------- CSV parsing and series, for drawing only ----------
{
 const t1=S.saParseCsv('﻿ts,a,"b,c"\r\n2026-01-01T00:00:00,1,"x ""q"""\r\n2026-01-01T00:01:00,, 3 \n\n');
 assert.deepEqual(t1.header,['ts','a','b,c']);
 assert.deepEqual(t1.rows,[['2026-01-01T00:00:00','1','x "q"'],['2026-01-01T00:01:00','',' 3 ']]);
 assert.deepEqual(S.saParseCsv('a\n1').rows,[['1']]);
 assert.deepEqual(S.saParseCsv('a,b\n"line\nbreak",2\n').rows,[['line\nbreak','2']]);
 assert.deepEqual(S.saParseCsv(''),{header:[],rows:[]});
 const t2={header:['x','y'],rows:[['1','a'],['','b'],[' 2.5 ','c'],['abc','d'],['  ','e'],['1e3','f']]};
 assert.deepEqual(S.saColumn(t2,'x'),{values:[1,null,2.5,null,null,1000],empties:[1,4]});
 assert.deepEqual(S.saColumn({header:['x'],rows:[[]]},'x'),{values:[null],empties:[0]});
 assert.equal(S.saColumn(t2,'missing'),null);
 assert.deepEqual(S.saStats([1,null,3]),{n:2,mean:2,sd:1});
 assert.deepEqual(S.saStats([null]),{n:0,mean:null,sd:null});
 assert.deepEqual(S.saDownsample([5,null,7],600),[{i:0,v:5},{i:2,v:7}]);
 const long=Array.from({length:1000},(_,i)=>i===500?999:i%2);
 const d=S.saDownsample(long,100);
 assert.ok(d.length<=100,'at most max points');assert.ok(d.some(p=>p.v===999),'a spike survives');
 assert.deepEqual(d.map(p=>p.i),[...d.map(p=>p.i)].sort((a,b)=>a-b),'index order');
 assert.deepEqual(S.saDownsample(Array(700).fill(null),100),[]);
}
// ---------- plain-language headlines ----------
{
 const ds=(bm,cm,bs,cs)=>({check:'distribution_shift',column:'p',detail:{baseline_mean:bm,current_mean:cm,baseline_sd:bs,current_sd:cs,psi:1,threshold:0.25}});
 assert.deepEqual(S.saHeadline(ds(100,999,1,10)),{key:'sa.h.scale',params:{column:'p',r:'10'}});
 assert.deepEqual(S.saHeadline(ds(100,0.1,1,0.001)),{key:'sa.h.scale_down',params:{column:'p',r:'1000'}});
 assert.equal(S.saHeadline(ds(20,23,2,2)).key,'sa.h.shift_up');assert.equal(S.saHeadline(ds(20,17,2,2)).key,'sa.h.shift_down');
 assert.deepEqual(S.saHeadline(ds(20,23,2,2)).params,{column:'p',k:'1.5'});
 assert.equal(S.saHeadline(ds(-5,40,1,1)).key,'sa.h.shift_up','opposite signs are not a scale');
 assert.equal(S.saHeadline(ds(20,20.1,1,3)).key,'sa.h.wider');assert.equal(S.saHeadline(ds(20,20.1,1,0.5)).key,'sa.h.narrower');
 assert.equal(S.saHeadline(ds(20,20.1,1,1.1)).key,'sa.h.shift');
 assert.equal(S.saHeadline(ds(20,20.1,0,0)).key,'sa.h.shift','no spread to compare with');
 assert.deepEqual(S.saHeadline({check:'empty_rate_change',column:'f',detail:{baseline:0,current:0.25}}),{key:'sa.h.empty',params:{column:'f',a:0,b:0.25}});
 assert.deepEqual(S.saHeadline({check:'volume_change',column:null,detail:{direction:'drop',current:160,baseline_min:400,baseline_max:400}}),
  {key:'sa.h.rows_drop',params:{n:160,lo:400,hi:400}});
 assert.equal(S.saHeadline({check:'volume_change',column:null,detail:{direction:'increase',current:900,baseline_min:400,baseline_max:400}}).key,'sa.h.rows_increase');
 assert.deepEqual(S.saHeadline({check:'sampling_interval_change',column:'ts',detail:{baseline_seconds:60,current_seconds:120}}),
  {key:'sa.h.interval',params:{column:'ts',a:60,b:120}});
 assert.deepEqual(S.saHeadline({check:'freshness',column:'ts',detail:{lag_seconds:1800,sla_seconds:600}}),{key:'sa.h.late',params:{column:'ts',lag:1800,sla:600}});
 for(const [check,key] of [['column_missing','sa.h.missing'],['column_added','sa.h.added']])
  assert.deepEqual(S.saHeadline({check,column:'c',detail:{}}),{key,params:{column:'c'}});
 assert.deepEqual(S.saHeadline({check:'role_change',column:'c',detail:{baseline:'numeric',current:'text'}}),{key:'sa.h.role',params:{column:'c',a:'numeric',b:'text'}});
 assert.deepEqual(S.saHeadline(null,{check:'flatline',column:'t'}),{key:'sa.h.profile.flatline',params:{column:'t'}});
 assert.deepEqual(S.saHeadline({check:'something_new',column:'c',detail:{}}),{key:'sa.h.other',params:{column:'c'}});
 for(const key of ['sa.h.scale','sa.h.scale_down','sa.h.shift_up','sa.h.shift_down','sa.h.wider','sa.h.narrower','sa.h.shift','sa.h.empty','sa.h.rows_drop','sa.h.rows_increase','sa.h.interval','sa.h.late','sa.h.missing','sa.h.added','sa.h.role','sa.h.other','sa.h.profile.flatline','sa.h.profile.duplicate_rows','sa.h.profile.timestamp_duplicate'])
  assert.ok(STRINGS[key],`${key} is missing`);
}
// ---------- health matrix ----------
{
 const comparison={findings:[{check:'distribution_shift',column:'p',detail:{}},{check:'column_missing',column:'q',detail:{}},{check:'column_added',column:'z',detail:{}},{check:'volume_change',column:null,detail:{}}],
  not_evaluated:[{check:'freshness',column:'ts',reason:'no_as_of'},{check:'distribution_shift',column:'r',reason:'too_few_values'}],
  measurements:{psi:{p:5,t:0.01}}};
 const hm=S.saHealth(comparison,['ts','t','p','q','r','label'],['ts','t','p','r','z','label']);
 const row=name=>hm.columns.find(c=>c.name===name);
 assert.deepEqual(hm.columns.map(c=>c.name),['ts','t','p','q','r','label','z']);
 assert.deepEqual([row('p').schema.state,row('p').empty.state,row('p').distribution.state],['ok','ok','changed']);
 assert.deepEqual([row('t').distribution.state,row('label').distribution.state],['ok','na']);
 assert.deepEqual([row('q').schema.state,row('q').empty.state,row('q').distribution.state],['changed','na','na']);
 assert.deepEqual([row('z').schema.state,row('z').empty.state,row('z').distribution.state],['changed','na','na']);
 assert.equal(row('q').schema.reason,'column_missing');assert.equal(row('z').schema.reason,'column_added');
 assert.deepEqual(row('r').distribution,{state:'skipped',reason:'too_few_values'});
 // B4: freshness without a check time is optional, not done, and is not counted as a check that could not run.
 assert.deepEqual([hm.file.volume.state,hm.file.sampling.state,hm.file.freshness.state],['changed','ok','optional']);
 assert.equal(hm.file.freshness.reason,'no_as_of');
 const cells=hm.columns.flatMap(c=>[c.schema,c.empty,c.distribution]).concat(Object.values(hm.file));
 assert.deepEqual(hm.counts,{ok:cells.filter(c=>c.state==='ok').length,changed:4,skipped:1,optional:1});
 const role={findings:[{check:'role_change',column:'t',detail:{}},{check:'empty_rate_change',column:'label',detail:{}},{check:'sampling_interval_change',column:'ts',detail:{}},{check:'freshness',column:'ts',detail:{}}],
  not_evaluated:[{check:'distribution_shift',column:'t',reason:'role_changed'}],measurements:{psi:{}}};
 const h2=S.saHealth(role,['t','label'],['t','label']);
 assert.equal(h2.columns[0].schema.state,'changed');assert.equal(h2.columns[0].schema.reason,'role_change');
 assert.equal(h2.columns[0].distribution.state,'skipped');assert.equal(h2.columns[1].empty.state,'changed');
 assert.deepEqual([h2.file.sampling.state,h2.file.freshness.state],['changed','changed']);
 const none=S.saHealth({findings:[],not_evaluated:[{check:'sampling_interval_change',column:'ts',reason:'too_few_intervals'}]},['a'],['a']);
 assert.equal(none.file.sampling.state,'skipped');assert.equal(none.columns[0].distribution.state,'na');
}
// ---------- the step strip ----------
{
 const keys=['files','compare','explain','ai','report'];
 const st=x=>S.saSteps(x).map(s=>s.state);
 assert.deepEqual(S.saSteps({}).map(s=>s.key),keys);
 assert.deepEqual(st({}),['active','todo','todo','todo','todo']);
 assert.deepEqual(st({busy:true}),['done','active','todo','todo','todo']);
 assert.deepEqual(st({result:{model:{state:'inconsistent'}},ai:{state:'running'}}),['done','done','done','active','todo']);
 assert.deepEqual(st({result:{model:{state:'inconsistent'}},ai:{state:'busy'}}),['done','done','done','active','todo']);
 assert.deepEqual(st({result:{model:{state:'inconsistent'}},ai:{state:'done'}}),['done','done','done','done','active']);
 assert.deepEqual(st({result:{model:{state:'inconsistent'}},ai:{state:'error'}}),['done','done','done','done','active']);
 assert.deepEqual(st({result:{model:{state:'consistent'}},ai:{state:'not_asked'}}),['done','done','done','done','active']);
 for(const k of keys)assert.ok(STRINGS['sa.step.'+k],`sa.step.${k} missing`);
}
// ---------- the five examples, as the engine reports them (baseline.compare on apps/local/examples) ----------
{
 const psi={temp_c:0.03,pressure_kpa:0.07,flow_lpm:0.03},header=['ts','temp_c','pressure_kpa','flow_lpm'];
 const real={
  unit:{findings:[{check:'distribution_shift',column:'pressure_kpa',detail:{psi:5.942988,threshold:0.25,baseline_mean:100.103538,current_mean:999.456725,baseline_sd:0.964568,current_sd:10.041886}}]},
  offset:{findings:[{check:'distribution_shift',column:'temp_c',detail:{psi:2.558852,threshold:0.25,baseline_mean:20.007662,current_mean:23.2281,baseline_sd:2.160145,current_sd:2.214235}}]},
  values:{findings:[{check:'empty_rate_change',column:'flow_lpm',detail:{baseline:0,current:0.25}}]},
  rows:{findings:[{check:'volume_change',column:null,detail:{baseline_min:400,baseline_max:400,current:160,direction:'drop'}}]},
  healthy:{findings:[]}};
 const headline={unit:{key:'sa.h.scale',params:{column:'pressure_kpa',r:'10'}},offset:{key:'sa.h.shift_up',params:{column:'temp_c',k:'1.5'}},
  values:{key:'sa.h.empty',params:{column:'flow_lpm',a:0,b:0.25}},rows:{key:'sa.h.rows_drop',params:{n:160,lo:400,hi:400}}};
 for(const [name,c] of Object.entries(real)){
  const hm=S.saHealth({...c,not_evaluated:[],measurements:{psi}},header,header);
  assert.deepEqual(hm.counts,{ok:14-c.findings.length,changed:c.findings.length,skipped:0,optional:0},name);
  if(c.findings.length)assert.deepEqual(S.saHeadline(c.findings[0]),headline[name],name);
 }
}
// The folder watcher's alert: only for an inconsistent result, with the first finding's headline.
{
 const finding={check:'distribution_shift',column:'temp',detail:{baseline_mean:20,current_mean:24,baseline_sd:1,current_sd:1}};
 const r={fileName:'a.csv',summary:{state:'inconsistent',findings:2},model:{findings:[{finding,observation:{check:'distribution_shift',column:'temp',source:'baseline'}}]}};
 assert.deepEqual(S.saAlert(r),{file:'a.csv',n:2,headline:{key:'sa.h.shift_up',params:{column:'temp',k:'4.0'}}});
 assert.equal(S.saAlert({...r,summary:{state:'consistent',findings:0}}),null);
 assert.equal(S.saAlert(null),null);
 assert.deepEqual(S.saAlert({...r,model:{findings:[]}}).headline,null);
}
// The sensor dictionary's display name.
assert.equal(S.saSensorName({TT1:{label:'Hat 1 sıcaklık',unit:'°C'}},'TT1'),'Hat 1 sıcaklık (°C)');
assert.equal(S.saSensorName({TT1:{label:'',unit:'bar'}},'TT1'),'TT1 (bar)');
assert.equal(S.saSensorName({TT1:{label:'Debi',unit:''}},'TT1'),'Debi');
assert.equal(S.saSensorName({},'x'),'x');assert.equal(S.saSensorName(null,'x'),'x');
assert.equal(S.saSensorName({},'constructor'),'constructor');
// How far a batch of new files is.
assert.deepEqual(S.saBatchCount([{state:'done',result:{summary:{state:'inconsistent'}}},{state:'done',result:null},{state:'done',result:{summary:{state:'consistent'}}},{state:'running'},{state:'waiting'}]),
 {total:5,done:3,bad:1,uncompared:0,failed:1});
assert.equal(S.SA_MAX_BATCH,20);
// The coverage line: the whole file, the checks that ran and each check that could not, with its reason.
assert.deepEqual(S.saCoverage({records:400,skipped:[{check:'freshness',reason:'NO_AS_OF'},{check:'distribution_shift',column:'v',reason:'TOO_FEW'}]},
 {counts:{ok:11,changed:2,skipped:2}}),
 {records:400,ran:13,skipped:[{check:'freshness',column:null,reason:'NO_AS_OF'},{check:'distribution_shift',column:'v',reason:'TOO_FEW'}],optional:[]});
assert.deepEqual(S.saCoverage({records:5,skipped:[]},{counts:{ok:14,changed:0,skipped:0}}),{records:5,ran:14,skipped:[],optional:[]});
assert.equal(S.SA_TOP,3);
// Problems inside the file count in the verdict: a clean comparison with a broken file is not "consistent".
{
 const comparison={findings:[],not_evaluated:[],records:400,as_of:null,source_sha256:'a',baseline_digest:'b'};
 const record={observations:[],hypotheses:[]};
 const profile={findings:[
  {check:'type_mismatch',column:'temp_c',count:20,records:[11,21],detail:{}},
  {check:'flatline',column:'p',count:9,records:[1],detail:{}},  // already an observation of the investigation
  {check:'timestamp_out_of_order',column:'ts',count:393,records:Array.from({length:30},(_,i)=>i+2),detail:{}}]};
 const clean=S.saModel(comparison,record);
 assert.equal(clean.state,'consistent');assert.equal(clean.count,0);assert.equal(S.saNextAction(clean),'sa.do.clean');
 const m=S.saModel(comparison,record,profile);
 assert.equal(m.state,'inconsistent');assert.equal(m.count,2);assert.equal(m.differences,0);
 assert.deepEqual(m.inFile.map(p=>p.check),['type_mismatch','timestamp_out_of_order']);
 assert.equal(m.inFile[1].records.length,20);
 assert.equal(S.saNextAction(m),'sa.do.type_mismatch');
 // an empty-value finding the comparison already flagged on the same column is not counted twice
 const flagged={observations:[{id:'obs-1',source:'baseline',check:'empty_rate_change',column:'flow'}],hypotheses:[]};
 assert.deepEqual(S.saInFile(flagged,{findings:[{check:'empty_rate',column:'flow',count:100,records:[]},{check:'empty_rate',column:'q',count:3}]}).map(p=>p.column),['q']);
 assert.equal(S.saNextAction(S.saModel({...comparison,not_evaluated:[{check:'freshness'}]},record)),'sa.do.clean_partial');
 assert.equal(S.saNextAction({findings:[{observation:{check:'volume_change'}}],inFile:[]}),'sa.do.volume_change');
 assert.equal(S.saNextAction({findings:[{observation:{check:'novel'}}],inFile:[]}),'sa.do.other');
 // physical limits from the sensor dictionary
 const table={header:['ts','flow ','temp'],rows:[['1','-2','20'],['2','5',''],['3','x','90'],['4','70','21'],['5','','']]};
 const hits=S.saLimitHits(table,{flow:{min:0,max:60},temp:{max:80},none:{min:0},blank:{label:'B'}});
 assert.deepEqual(hits,[{check:'physical_limit',column:'flow',count:2,records:[1,4],detail:{min:0,max:60,low:-2,high:70}},
  {check:'physical_limit',column:'temp',count:1,records:[3],detail:{min:null,max:80,low:90,high:90}}]);
 assert.deepEqual(S.saLimitHits(table,null),[]);
 const withHits=S.saModel(comparison,record,null,hits);
 assert.equal(withHits.count,2);assert.equal(S.saNextAction(withHits),'sa.do.physical_limit');
 for(const check of S.SA_DO)assert.ok(STRINGS['sa.do.'+check],check);
 // the expected sampling interval of a time column from the sensor card
 const minutes=(n,step,start=0)=>Array.from({length:n},(_,k)=>[new Date(Date.UTC(2026,0,1,0,0,(start+k*step))).toISOString(),'1']);
 const t60={header:['ts','v'],rows:minutes(10,60)},t120={header:['ts ','v'],rows:minutes(10,120)};
 assert.deepEqual(S.saTimeColumns({columns:[{name:'ts',role:'timestamp'},{name:'v',role:'numeric'}]}),['ts']);
 assert.deepEqual(S.saTimeColumns(null),[]);
 assert.deepEqual(S.saIntervalHits(t60,{ts:{interval:60}},['ts']),[]);
 // within the tolerance (10 %) is no problem; just outside it is
 assert.deepEqual(S.saIntervalHits(t60,{ts:{interval:66}},['ts']),[]);
 assert.equal(S.saIntervalHits(t60,{ts:{interval:54.5}},['ts']).length,1);
 const slow=S.saIntervalHits(t120,{ts:{interval:60}},['ts']);
 assert.deepEqual(slow,[{check:'expected_interval',column:'ts',count:9,records:[2,3,4,5,6,7,8,9,10],detail:{expected:60,median:120,steps:9}}]);
 // a few long gaps do not move the median: the profile's gap check covers them, not the sensor card
 const gappy={header:['ts','v'],rows:[...minutes(8,60),...minutes(3,60,3600)]};
 assert.deepEqual(S.saIntervalHits(gappy,{ts:{interval:60}},['ts']),[]);
 // unreadable, empty, repeated and backward timestamps are skipped; no card, no column or too few steps is no check
 const messy={header:['ts','v'],rows:[['x','1'],['','1'],...minutes(3,120),[minutes(1,0)[0][0],'1'],...minutes(2,120,240)]};
 assert.equal(S.saIntervalHits(messy,{ts:{interval:60}},['ts'])[0].detail.median,120);
 assert.deepEqual(S.saIntervalHits(t120,{ts:{label:'Time'}},['ts']),[]);
 assert.deepEqual(S.saIntervalHits(t120,{ts:{interval:60}},['other']),[]);
 assert.deepEqual(S.saIntervalHits({header:['ts'],rows:minutes(2,120)},{ts:{interval:60}},['ts']),[]);
 assert.deepEqual(S.saIntervalHits(t120,null,['ts']),[]);
 // a limit on a time column is not read as a limit, and the interval card counts as a problem with its own advice
 assert.deepEqual(S.saLimitHits(t120,{ts:{interval:60}}),[]);
 const withInterval=S.saModel(comparison,record,null,slow);
 assert.equal(withInterval.count,1);assert.equal(withInterval.problems,1);assert.equal(S.saNextAction(withInterval),'sa.do.expected_interval');
 for(const key of ['sa.if.expected_interval','sa.if.interval.name','sa.if.interval.x','sn.interval','sn.interval.for','sn.interval.bad'])assert.ok(STRINGS[key],key);
}
console.log('sensor analysis core verified.');
{
 // One problem seen by several checks is one card: same column, mostly the same records.
 const S=require('./sensor.js');
 const obs={id:'obs-1',source:'profile',check:'flatline',column:'flow'};
 const findings=[{observation:obs}];
 const profile={findings:[{check:'flatline',column:'flow',records:[10,11,12,13,14,15,16,17]}]};
 const kept=S.saGroup(findings,[
  {check:'level_shift',column:'flow',records:[10,11,12,13,14,15,16,17],count:8,detail:{}},
  {check:'physical_limit',column:'flow',records:[10,11,12,13,14,15,16,17],count:8,detail:{}},
  {check:'outlier',column:'flow',records:[200],count:1,detail:{}},
  {check:'outlier',column:'temp',records:[10,11],count:2,detail:{}}],profile);
 require('assert').deepEqual(findings[0].also,['level_shift','physical_limit']);
 require('assert').deepEqual(kept.map(k=>k.check+':'+k.column),['outlier:flow','outlier:temp']);
 // Without a host the in-file problems group among themselves.
 const alone=S.saGroup([],[{check:'level_shift',column:'flow',records:[1,2,3]},{check:'physical_limit',column:'flow',records:[2,3]}],null);
 require('assert').deepEqual(alone.map(k=>[k.check,k.also]),[['level_shift',['physical_limit']]]);
 console.log('grouping verified.');
}
{
 // Spikes and shifts count only when the new file has them clearly more often than the reference.
 const S=require('./sensor.js'),assert=require('assert');
 const rates=S.saRefRates([{records:100,findings:[{check:'outlier',column:'co',count:5},{check:'flatline',column:'co',count:9}]},
  {records:200,findings:[{check:'outlier',column:'co',count:4},{check:'level_shift',column:'t',count:2}]}]);
 assert.deepEqual(rates,{_peaks:true,_ranges:true,'outlier|co':0.05,'level_shift|t':0.01,'peak|outlier|co':0,'peak|level_shift|t':0,
  'count|outlier|co':5,'records|outlier|co':100,'count|level_shift|t':2,'records|level_shift|t':200}); // counts of the highest-rate file
 assert.equal(S.saUsual({check:'outlier',column:'co',count:10},100,rates),true);   // 0.10 <= 2*0.05+0.002
 assert.equal(S.saUsual({check:'outlier',column:'co',count:11},100,rates),false);
 assert.equal(S.saUsual({check:'outlier',column:'flow',count:1},1000,rates),true);  // 0.001 <= 0.002: noise level
 assert.equal(S.saUsual({check:'outlier',column:'flow',count:4},400,rates),false);  // the synthetic spikes still count
 assert.equal(S.saUsual({check:'type_mismatch',column:'co',count:1},100,rates),false);
 assert.equal(S.saUsual({check:'outlier',column:'co',count:1},100,null),false);      // no reference rates: as before
 assert.equal(S.saUsual({check:'outlier',column:'co',count:1},100,{'outlier|co':0.05}),true); // a view saved before peaks: rate only
 const comparison={findings:[],not_evaluated:[],records:{},as_of:null,source_sha256:'x',baseline_digest:'y'};
 const profile={records:100,findings:[{check:'outlier',column:'co',count:6,records:[1]},{check:'outlier',column:'t',count:3,records:[2]}]};
 const m=S.saModel(comparison,{observations:[],hypotheses:[]},profile,[],rates);
 assert.deepEqual([m.count,m.inFile.map(p=>p.column),m.usual.map(u=>u.column)],[1,['t'],['co']]);
 console.log('reference-relative spikes verified.');
}
{
 // Acceptance (fifth review, A1): the reference has 4 small flow spikes; the new file has 8 spikes of 500 on a flow of
 // about 5. Same frequency, a hundred times larger: they count, and the verdict says a problem was found.
 const S=require('./sensor.js'),assert=require('assert');
 const rates=S.saRefRates([{records:720,findings:[{check:'outlier',column:'flow',count:4,records:[50,200,400,600],detail:{peak:1.4}}]}]);
 const comparison={findings:[],not_evaluated:[],records:{},as_of:null,source_sha256:'x',baseline_digest:'y'};
 const big={records:720,findings:[{check:'outlier',column:'flow',count:8,records:[60,150,250,350,450,550,650,700],detail:{peak:495.1}}]};
 const m=S.saModel(comparison,{observations:[],hypotheses:[]},big,[],rates);
 assert.equal(m.state,'inconsistent');assert.equal(m.count,1);assert.deepEqual(m.usual,[]);
 const four={records:720,findings:[{check:'outlier',column:'flow',count:4,records:[60,150,250,350],detail:{peak:495.1}}]};
 assert.equal(S.saModel(comparison,{observations:[],hypotheses:[]},four,[],rates).state,'inconsistent');
 // The same small spikes as the reference stay uncounted, and the verdict sentence says so instead of "nothing found".
 const same={records:720,findings:[{check:'outlier',column:'flow',count:5,records:[1],detail:{peak:1.9}}]};
 const quiet=S.saModel(comparison,{observations:[],hypotheses:[]},same,[],rates);
 assert.deepEqual([quiet.state,quiet.usual.length],['consistent',1]);
 assert.equal(S.saVerdictKey(quiet),'sa.verdict.consistent.usual.x');
 assert.equal(S.saVerdictKey(S.saModel(comparison,{observations:[],hypotheses:[]},{records:720,findings:[]},[],rates)),'sa.verdict.consistent.x');
 // A reference with spikes is named, so the user can check it is healthy.
 assert.deepEqual(S.saDirtyRef(rates),['flow']);assert.deepEqual(S.saDirtyRef({_peaks:true,_ranges:true,'range|flow':3}),[]);
 console.log('large spikes against a reference with small ones verified.');
}
{
 // A dead analyser: a constant column and the same values below the minimum are one card.
 const S=require('./sensor.js'),assert=require('assert');
 const kept=S.saGroup([],[{check:'constant_column',column:'nmhc',records:[],count:0},
  {check:'physical_limit',column:'nmhc',records:Array.from({length:20},(_,i)=>i+1),count:720}],{records:720,findings:[]});
 assert.deepEqual(kept.map(k=>[k.check,k.also]),[['constant_column',['physical_limit']]]);
 console.log('constant column grouping verified.');
}
{
 // A run at the start of the file: the shift names the record just after it; still one card.
 const S=require('./sensor.js'),assert=require('assert');
 const findings=[{observation:{id:'o',source:'profile',check:'flatline',column:'flow'}}];
 const kept=S.saGroup(findings,[{check:'level_shift',column:'flow',records:[9],count:1},{check:'level_shift',column:'flow',records:[300],count:1}],
  {records:400,findings:[{check:'flatline',column:'flow',records:[1,2,3,4,5,6,7,8]}]});
 assert.deepEqual([findings[0].also,kept.map(k=>k.records)],[['level_shift'],[[300]]]);
 console.log('neighbouring records verified.');
}
{
 // Problems and changes to review (sixth review): definite checks stay problems; distribution and level changes and
 // spikes are changes to review, unless the same records break a definite check or a probe supports a fault mechanism.
 const S=require('./sensor.js'),assert=require('assert');
 const {t,tt}=require('./strings.js');
 Object.assign(global,{t,tt,locale:()=>language==='tr'?'tr-TR':'en-GB',N:n=>Number(n).toLocaleString(language==='tr'?'tr-TR':'en-GB')});
 const obs=(check,extra={})=>({observation:{check,column:'flow'},supported:[],also:[],...extra});
 // A broken declared rule is a problem; one the references break too, and an inferred relation, are not counted.
 const late={category:'temporal',kind:'responds',sensor:'pump',other:'flow',sign:'positive',rise:0.5,change:3,within:5,checked:5,broken:2,steps:[{record:101,moved:0.2,delay:13},{record:201,moved:0.1,delay:null}],references_broken:0};
 const opposite={category:'declared_relationship',kind:'moves_with',sensor:'flow',other:'temp',sign:'negative',intervals:[{},{}],windows_checked:9,references_agree:true};
 const hits=S.saRuleHits({findings:[late,{...late,references_broken:3},{category:'physical',kind:'rate',sensor:'temp',max_change:1.5,broken:4,checked:90,records:[12,13,20,40],references_broken:null},
  opposite,{...opposite,references_agree:false},{category:'relationship',a:'pump',b:'flow'}]});
 assert.deepEqual(hits.map(x=>[x.check,x.column,x.count,x.records]),[['process_rule','pump',2,[101,201]],['process_rule','temp',4,[12,13,20,40]],['process_rule','flow',2,[]]]);
 assert.deepEqual([S.saRuleHits(null),S.saRuleHits({findings:[]})],[[],[]]);
 assert.ok(hits.every(x=>!S.saIsChange(x)));
 const wasLanguage=language;global.language='tr';
 assert.equal(S.saInFileHeadline(hits[0]),'Kural: pump en az 0,5 yükselince flow en geç 5 kayıt içinde en az 3 artar. 5 denetimin 2 tanesinde bozuldu.');
 assert.equal(S.saInFileHeadline(hits[1]),'Kural: temp kayıt başına en fazla 1,5 değişir. 90 denetimin 4 tanesinde bozuldu.');
 assert.equal(S.saInFileHeadline(hits[2]),t('sa.if.process_rule.windows',{rule:S.snRuleText({column:'flow',rule:opposite})}));
 assert.equal(S.snRuleText({column:'flow',rule:{kind:'range',max:0.8,when:{column:'pump',below:0.5,settle:6}}}),'pump 0,5 altındayken (6 kayıt sonra) flow ≤ 0,8');
 assert.deepEqual([{min:4},{max:5},{min:4,max:5}].map(r=>S.snRangeText('flow',r)),['flow ≥ 4','flow ≤ 5','4 ≤ flow ≤ 5']);
 global.language=wasLanguage;
 assert.equal(S.saIsChange(obs('distribution_shift')),true);
 assert.equal(S.saIsChange({check:'outlier',column:'flow',also:[]}),true);
 assert.equal(S.saIsChange({check:'level_shift',column:'flow',also:['physical_limit']}),false);   // also out of limits
 assert.equal(S.saIsChange(obs('distribution_shift',{supported:[{mechanism:'unit_change'}]})),false); // unit error stays a problem
 assert.equal(S.saIsChange(obs('distribution_shift',{supported:[{mechanism:'genuine_change'}]})),true);
 for(const c of ['empty_rate','empty_rate_change','type_mismatch','duplicate_rows','physical_limit','constant_column','flatline','column_missing'])
  assert.equal(S.saIsChange({check:c,column:'flow',also:[]}),false,c);
 // The model counts both groups; nothing is dropped from the total.
 const comparison={findings:[{check:'distribution_shift'},{check:'empty_rate_change'}],not_evaluated:[],records:{},as_of:null,source_sha256:'x',baseline_digest:'y'};
 const record={observations:[{id:'o1',source:'baseline',check:'distribution_shift',column:'t'},{id:'o2',source:'baseline',check:'empty_rate_change',column:'co'}],hypotheses:[]};
 const profile={records:500,findings:[{check:'outlier',column:'no2',count:30,records:[1,2],detail:{peak:9}}]};
 const m=S.saModel(comparison,record,profile,[],null);
 assert.deepEqual([m.state,m.count,m.problems,m.changes],['inconsistent',3,1,2]);
 global.language='en';
 assert.equal(S.saTitle(m),'1 problem · 2 changes to review');
 const onlyChanges=S.saModel({...comparison,findings:[{check:'distribution_shift'}]},{observations:[record.observations[0]],hypotheses:[]},null,[],null);
 assert.equal(S.saTitle(onlyChanges),'1 change needs review');   // never "no definite problem" first (seventh review)
 global.language='tr';assert.equal(S.saTitle(onlyChanges),'İncelenmesi gereken 1 değişim var');global.language='en';
 assert.equal(S.saTitle({...onlyChanges,changes:3}),'3 changes need review');
 global.language='tr';
 assert.equal(S.saTitle(m),'1 sorun · 2 incelenecek değişim');
 global.language='en';
 // A dirty reference: 4 spikes in the reference, 8 of the same size in the new file. Left uncounted by the rule; the
 // screen gives both files' numbers and the title asks to check the reference.
 const rates=S.saRefRates([{records:720,findings:[{check:'outlier',column:'flow',count:4,records:[1],detail:{peak:3}}]}]);
 const eight={records:720,findings:[{check:'outlier',column:'flow',count:8,records:[2],detail:{peak:3.2}}]};
 const d=S.saModel({...comparison,findings:[]},{observations:[],hypotheses:[]},eight,[],rates);
 assert.deepEqual([d.state,d.usual.length],['consistent',1]);
 assert.equal(S.saTitle(d),'No inconsistency found · check the reference');
 assert.equal(S.saUsualText(d.usual[0]),'flow (Isolated jump): reference 4 in 720 records, new file 8 in 720 records; largest 3.2 against 3 in the reference');
 global.language='tr';
 assert.equal(S.saUsualText(d.usual[0]),'flow (Yalıtılmış sıçrama): referansta 720 kayıtta 4, yeni dosyada 720 kayıtta 8; en büyüğü 3,2, referansta 3');
 global.language='en';
 // No sentence claims "the same frequency": the rule allows up to twice the reference's rate.
 for(const k of ['sa.usual.rule','sa.verdict.consistent.usual.x','sa.verdict.consistent_partial.usual.x','sa.dirty'])
  assert.ok(!/about as often|as often and as large|same size and frequency/.test(t(k)),k);
 assert.match(t('sa.usual.rule'),/at most twice as often/);
 global.language='tr';
 for(const k of ['sa.usual.rule','sa.verdict.consistent.usual.x','sa.verdict.consistent_partial.usual.x','sa.dirty'])
  assert.ok(!/aynı sıklıkta|benzer sıklıkta|aynı büyüklük ve sıklık/.test(t(k)),k);
 global.language='en';
 // The reference check is asked once: the separate dirty-reference line is left out while the not-counted list shows.
 assert.deepEqual(S.saDirtyShown(d),[]);
 assert.deepEqual(S.saDirtyShown({usual:[],refRates:rates}),['flow']);
 // A view saved before reference counts were kept still reads.
 assert.match(S.saUsualText({check:'outlier',column:'flow',count:8,refCount:undefined}),/saved before/);
 // "What to do next" speaks about the first definite problem, not the first change.
 assert.equal(S.saNextAction(m),'sa.do.empty_rate_change');
 assert.equal(S.saNextAction(onlyChanges),'sa.do.distribution_shift');
 console.log('problems and changes to review verified.');
}

{
 // Severe changes (seventh review): a spike or level shift larger than the reference column's whole observed range
 // (max − min) is a problem, not a change to review. Threshold 1, measured on real data (see SA_SEVERE).
 const S=require('./sensor.js'),assert=require('assert');
 const {t,tt}=require('./strings.js');
 Object.assign(global,{t,tt,locale:()=>'en-GB',N:n=>Number(n).toLocaleString('en-GB')});global.language='en';
 assert.equal(S.SA_SEVERE,1);
 const ref={records:720,columns:[{name:'flow_lpm',role:'numeric',min:4.7,max:7.9},{name:'ts',role:'timestamp'}],
  findings:[{check:'outlier',column:'flow_lpm',count:4,records:[1],detail:{peak:2.9}}]};
 const rates=S.saRefRates([ref]);
 assert.ok(Math.abs(rates['range|flow_lpm']-3.2)<1e-9);assert.equal(rates._ranges,true);
 assert.ok(Math.abs(S.saSeverity({check:'outlier',column:'flow_lpm',detail:{peak:495}},rates)-495/3.2)<1e-9);
 assert.equal(S.saSeverity({check:'outlier',column:'flow_lpm',detail:{peak:495}},{...rates,_ranges:undefined}),null); // saved before ranges
 assert.equal(S.saSeverity({check:'outlier',column:'x',detail:{peak:1}},{_ranges:true,'range|x':0}),Infinity);   // constant reference
 const comparison={findings:[],not_evaluated:[],records:{},as_of:null,source_sha256:'x',baseline_digest:'y'},rec={observations:[],hypotheses:[]};
 // The acceptance case: 500 spikes on a flow of about 5 are under "Problems".
 const big=S.saModel(comparison,rec,{records:720,findings:[{check:'outlier',column:'flow_lpm',count:8,records:[60],detail:{peak:495}}]},[],rates);
 assert.deepEqual([big.problems,big.changes],[1,0]);assert.equal(big.inFile[0].severe,true);
 assert.equal(S.saTitle(big),'1 problem found');
 // A jump within the reference's range stays a change to review (0.94 was the largest spike on unmodified real data).
 const mild=S.saModel(comparison,rec,{records:720,findings:[{check:'level_shift',column:'flow_lpm',count:30,records:[9],detail:{peak:3.0}}]},[],rates);
 assert.deepEqual([mild.problems,mild.changes],[0,1]);
 // Larger than the reference's whole range is never left uncounted as "the reference has them too".
 const r2=S.saRefRates([{records:720,columns:[{name:'v',role:'numeric',min:0,max:10}],findings:[{check:'outlier',column:'v',count:4,records:[1],detail:{peak:8}}]}]);
 assert.equal(S.saUsual({check:'outlier',column:'v',count:4,detail:{peak:9}},720,r2),true);    // same rate, within the range
 assert.equal(S.saUsual({check:'outlier',column:'v',count:4,detail:{peak:12}},720,r2),false);  // ≤ 2× the reference's peak, but > its range
 // A severe group folded into another card makes that card a problem.
 const folded=S.saGroup([],[{check:'level_shift',column:'flow_lpm',records:[5,6],severe:false},{check:'outlier',column:'flow_lpm',records:[5,6],severe:true}],null);
 assert.deepEqual([folded.length,folded[0].severe,S.saIsChange(folded[0])],[1,true,false]);
 // The rule text names the range condition, in both languages.
 assert.match(t('sa.usual.rule'),/within the reference's whole range/);
 global.language='tr';assert.match(t('sa.usual.rule'),/referansın tüm aralığı içinde/);global.language='en';
 console.log('severe changes verified.');
}

{
 // Final round (fix/son-tur). Each block reproduces one review item.
 const S=require('./sensor.js'),assert=require('assert');
 const {t,tt,STRINGS}=require('./strings.js');
 Object.assign(global,{t,tt,locale:()=>'en-GB',N:n=>Number(n).toLocaleString('en-GB')});global.language='en';
 const both=(key,fn)=>{global.language='en';const en=fn(t(key));global.language='tr';const tr=fn(t(key));global.language='en';return [en,tr];};
 // A1: a distribution shift larger than the reference column's whole range is a problem. The review's case: temp about
 // 20 (range 3.4 in the reference), flow about 5 (range 6.2); the new file has the columns swapped.
 const ref={records:1000,columns:[{name:'ts',role:'timestamp'},{name:'temp',role:'numeric',min:18.3,max:21.7},{name:'flow',role:'numeric',min:1.9,max:8.1}],findings:[]};
 const rates=S.saRefRates([ref]);
 const shift=(column,from,to)=>({check:'distribution_shift',column,detail:{baseline_mean:from,current_mean:to,psi:9}});
 assert.ok(Math.abs(S.saShiftSeverity(shift('temp',20,5),rates)-15/3.4)<1e-9);
 assert.equal(S.saShiftSeverity(shift('temp',20,5),{...rates,_ranges:undefined}),null);      // saved before ranges
 assert.equal(S.saShiftSeverity({check:'distribution_shift',column:'temp',detail:{psi:9}},rates),null); // no means
 assert.equal(S.saShiftSeverity(shift('x',1,2),{_ranges:true,'range|x':0}),Infinity);          // constant reference
 assert.equal(S.saShiftSevere(shift('temp',20,5),rates),true);
 assert.equal(S.saShiftSevere(shift('temp',20,23.3),rates),false);   // 3.3 of a 3.4 range: still a change
 assert.equal(S.saShiftSevere({...shift('temp',20,5),check:'level_shift'},rates),false); // only distribution shifts
 const cmp=findings=>({findings,not_evaluated:[],records:1000,as_of:null,source_sha256:'x',baseline_digest:'y'});
 const obs=(i,column)=>({id:'obs-'+i,source:'baseline',check:'distribution_shift',column});
 const swap=S.saModel(cmp([shift('temp',20,5),shift('flow',5,20)]),{observations:[obs(1,'temp'),obs(2,'flow')],hypotheses:[]},null,[],rates);
 assert.deepEqual([swap.state,swap.problems,swap.changes],['inconsistent',2,0]);
 assert.equal(S.saTitle(swap),'2 problems found');
 const half=S.saModel(cmp([shift('temp',20,10)]),{observations:[obs(1,'temp')],hypotheses:[]},null,[],rates);
 assert.deepEqual([half.problems,half.changes],[1,0]);
 const mild=S.saModel(cmp([shift('temp',20,21)]),{observations:[obs(1,'temp')],hypotheses:[]},null,[],rates);
 assert.deepEqual([mild.problems,mild.changes],[0,1]);
 // A2: the changes panel's text says "within the range" only when every card's size was compared with it.
 assert.equal(S.saChangesKey(mild,mild.findings),'sa.changes.x');
 const old=S.saModel(cmp([shift('temp',20,21)]),{observations:[obs(1,'temp')],hypotheses:[]},null,[],{});
 assert.equal(S.saChangesKey(old,old.findings),'sa.changes.x.unknown');
 assert.equal(S.saChangesKey(mild,[{check:'outlier',column:'flow',detail:{peak:2}}]),'sa.changes.x');
 assert.equal(S.saChangesKey(mild,[{check:'outlier',column:'flow',detail:{}}]),'sa.changes.x.unknown');
 assert.deepEqual(both('sa.changes.x',x=>/whole range/.test(x)||/tüm aralığından büyük değil/.test(x)),[true,true]);
 assert.deepEqual(both('sa.changes.x.unknown',x=>/within|içinde/.test(x)),[false,false]);
 // A3: with only changes, neither the tile nor the summary text says "problem"; both use the title's number and words.
 assert.equal(S.saOnlyChanges(mild),true);assert.equal(S.saOnlyChanges(swap),false);
 const tile=S.saFindingsTile(mild);
 assert.deepEqual([tile.label,tile.value,tile.note.key],['sa.tile.changes',1,'sa.tile.changes.x']);
 assert.equal(S.saVerdictKey(mild),'sa.verdict.changes.x');
 const brief=S.saBrief({connected:true,model:mild});
 assert.deepEqual([brief.happened.key,brief.happened.params],['sa.brief.changes',{n:1}]);
 for(const key of ['sa.tile.changes','sa.tile.changes.x','sa.verdict.changes.x','sa.brief.changes','sa.brief.changes.one','sa.title.onlychanges'])
  assert.deepEqual(both(key,x=>/problem|sorun/i.test(x)),[false,false],key);
 global.language='tr';assert.equal(S.saTitle(mild),'İncelenmesi gereken 1 değişim var');assert.equal(t('sa.brief.changes',{n:1}),'İncelenmesi gereken 1 değişim var.');global.language='en';
 const mixedTile=S.saFindingsTile({...swap,changes:3});
 assert.deepEqual([mixedTile.label,mixedTile.value,mixedTile.note],['sa.tile.findings',2,{key:'sa.tile.findings.more',params:{n:3}}]);
 assert.deepEqual(S.saFindingsTile({state:'consistent',count:0,problems:0,changes:0}).note.key,'sa.tile.findings.none');
 // A change to review without a card (sensors that no longer fit together) is in the tile, as in the title.
 const beside=S.saFindingsTile({state:'consistent',count:0,problems:0,changes:0},1);
 assert.deepEqual([beside.label,beside.value,beside.tone],['sa.tile.changes',1,'warn']);
 // The summary line under the title counts findings, not problems, in both languages.
 assert.deepEqual(both('sa.split',x=>/problem|sorun/i.test(x)),[false,false]);
 // The saved summary carries the problems so the history can tell "only changes" apart.
 const sum=S.saSummary({...mild,records:1000},{columns:[]},S.saParseCsv('v\n1\n'),['v']);
 assert.deepEqual([sum.findings,sum.problems],[1,0]);
 // B5: the limits shown under the upload area are the engine's (the Python test checks them against the engine).
 assert.deepEqual(S.SA_LIMITS,{rows:100000,columns:40,csvBytes:5000000,fileBytes:S.SA_MAX_BYTES});
 // B6: repeated -999, -9999 and 9999 are named as possible error codes; a single one, or 999, is not.
 const table=S.saParseCsv('ts,temp,flow,p\n1,-999,5,999\n2,-999.0,9999,999\n3,20,9999,1000\n4,-9999,5,999\n');
 assert.deepEqual(S.saCodes(table),[{column:'temp',value:'-999',count:2},{column:'flow',value:'9999',count:2}]);
 assert.deepEqual(S.saCodesWithoutCard(S.saCodes(table),{findings:[{observation:{column:'temp'}}],inFile:[]}),[{column:'flow',value:'9999',count:2}]);
 assert.deepEqual(both('sa.code',x=>/possible error code|olası hata kodu/i.test(x)),[true,true]);
 // B7: a file with no data column in common with the reference gets one message; a shared time column does not count.
 const r=(refHeader,curHeader)=>({refHeader,curHeader,profile:{columns:curHeader.map(name=>({name,role:name==='ts'?'timestamp':'numeric'}))}});
 assert.equal(S.saNoCommon(r(['ts','temp','flow'],['a','b'])),true);
 assert.equal(S.saNoCommon(r(['ts','temp','flow'],['ts','a','b'])),true);
 assert.equal(S.saNoCommon(r(['ts','temp','flow'],['ts','temp','b'])),false);
 assert.equal(S.saNoCommon(r(['ts','temp'],['ts'])),false);
 const mb=S.saBrief({connected:true,model:swap,mismatch:true});
 assert.deepEqual([mb.happened.key,mb.next.key],['sa.brief.mismatch','sa.next.mismatch']);
 assert.deepEqual(both('sa.mismatch.title',x=>x),['The file\'s structure does not match the reference','Dosya yapısı referansla uyuşmuyor']);
 console.log('final-round review items verified.');
}

// ---------- closing round: paper version ----------
{
 // A2/B5: the browser's own print command gets the paper version too; the PDF button has already set it up.
 assert.equal(S.saPrintOnEvent('analyze',{},false),true);
 assert.equal(S.saPrintOnEvent('analyze',{},true),false);
 assert.equal(S.saPrintOnEvent('analyze',null,false),false);
 assert.equal(S.saPrintOnEvent('saved',{},false),false);
 const css=require('node:fs').readFileSync(require('node:path').join(__dirname,'style.css'),'utf8');
 const printBlock=screen=>{const at=css.indexOf('@media print{\n body[data-screen='+screen+']{');assert.ok(at>=0,screen);return css.slice(at,css.indexOf('\n}\n',at));};
 for(const screen of ['analyze','saved']){
  // No dark fill survives on paper, so black text stays readable with background graphics on; legend keys keep their colour.
  assert.match(printBlock(screen),new RegExp('#screen-'+screen+' \\*:not\\(\\.sa-key\\)\\{background-color:transparent!important;background-image:none!important'));
 }
 const analyze=printBlock('analyze');
 for(const hidden of ['.rv-form','.af-panel .af-flow','.af-panel .af-more','.af-panel .af-tip','.af-panel .af-notrun'])
  assert.ok(analyze.includes('body[data-screen=analyze] '+hidden+',')||analyze.includes('body[data-screen=analyze] '+hidden+'{display:none!important}'),hidden);
 // The table head keeps its tint: its rule outranks the blanket one.
 assert.match(analyze,/#screen-analyze \.sa-table thead th\{background-color:#eee!important/);
 console.log('closing-round paper version verified.');
}
{
 // A5 (buyer review): a four-problem result was about 4,300 px. A card folds its chart and likely explanation under one
 // line; printing opens the line, so the PDF keeps them; with nothing to fold there is no line.
 const saved=global.h;global.h=(tag,attrs,...kids)=>({tag,attrs,kids});
 try{
  const fold=S.saCardFold('sa.more',[null,'chart','best'],false);
  assert.deepEqual([fold.tag,fold.attrs,fold.kids[0].tag,fold.kids[0].attrs.text,fold.kids.slice(1)],
   ['details',{class:'sa-more',open:null},'summary','Chart and likely explanation',['chart','best']]);
  assert.equal(S.saCardFold('sa.more',['chart'],true).attrs.open,true);
  assert.equal(S.saCardFold('sa.chart',[null],false),null);
  assert.equal(S.saCardFold('sa.chart',['chart'],false).kids[0].attrs.text,'Chart');
 }finally{global.h=saved;}
 // Both card kinds use it: the reference card for its chart, explanation and technical details; the in-file card for its
 // chart, after what to do, which stays open.
 const src=require('node:fs').readFileSync(require('node:path').join(__dirname,'sensor.js'),'utf8');
 assert.match(src,/saCardFold\('sa\.more',\[saChart\(item,r\),saBest\(item,rec\),\n   h\('details',\{class:'sa-details'/);
 assert.match(src,/h\('p',\{class:'sa-do'\}[^\n]*\n  saCardFold\('sa\.chart',\[r&&p\.column&&SA_IF_CHART\.includes\(p\.check\)\?saLineChart\(p\.column,r\):null\],saPrinting\)\);/);
 // On paper the fold's line is hidden like the other folds' lines.
 const css=require('node:fs').readFileSync(require('node:path').join(__dirname,'style.css'),'utf8');
 assert.ok(css.includes('body[data-screen=analyze] .sa-more>summary{display:none!important}'));
 console.log('folded finding details verified.');
}
{
 // Final buyer review, A1: a recognised error code in the first record (9999 at records 1, 51, 101, ...) made "the signal
 // jumps to a new level" at record 2. Steps into or out of a code leave the level shift; one left with no step is dropped.
 const S=require('./sensor.js'),assert=require('assert');
 const {t,tt}=require('./strings.js');
 Object.assign(global,{t,tt,locale:()=>'en-GB',N:n=>Number(n).toLocaleString('en-GB')});global.language='en';
 const rows=['ts,flow'];for(let i=1;i<=120;i++)rows.push(i+','+((i-1)%50===0?'9999':'5'));
 const table=S.saParseCsv(rows.join('\n')+'\n');
 assert.deepEqual(Object.keys(S.saCodeRecords(table)),['flow']);
 assert.deepEqual([...S.saCodeRecords(table).flow],[1,51,101]);
 // A single code, or 999, is not a code; only the repeated value's records are listed.
 assert.deepEqual(S.saCodeRecords(S.saParseCsv('ts,a,b\n1,-999,999\n2,5,999\n3,-9999,5\n4,-9999,5\n')),{a:new Set([3,4])});
 const codes=new Set([1,51,101]);
 const a1={check:'level_shift',column:'flow',count:1,records:[2],detail:{method:'first_difference',shifts:[-9994],peak:9994}};
 assert.equal(S.saWithoutCodeSteps(a1,codes),null);
 // A real step elsewhere stays, with its own size.
 const mixed={check:'level_shift',column:'flow',count:3,records:[2,51,80],detail:{shifts:[-9994,9994,3],peak:9994}};
 assert.deepEqual(S.saWithoutCodeSteps(mixed,codes),{check:'level_shift',column:'flow',count:1,records:[80],detail:{shifts:[3],peak:3}});
 // More steps than listed: the largest unlisted step is unknown, so the engine's peak stays.
 const long={check:'level_shift',column:'flow',count:30,records:[2,80],detail:{shifts:[-9994,3],peak:9994}};
 assert.deepEqual([S.saWithoutCodeSteps(long,codes).count,S.saWithoutCodeSteps(long,codes).detail.peak],[29,9994]);
 // Nothing else changes: spikes keep naming the code's records; no codes or no code step leave the finding as it was.
 const spikes={check:'outlier',column:'flow',count:3,records:[1,51,101],detail:{peak:9994}};
 assert.equal(S.saWithoutCodeSteps(spikes,codes),spikes);
 assert.equal(S.saWithoutCodeSteps(a1,undefined),a1);
 assert.equal(S.saWithoutCodeSteps({...a1,records:[200]},codes).records[0],200);
 // End to end through the result model: before, the file got two problems (spikes and a level shift at record 2).
 const comparison={findings:[],not_evaluated:[],records:{},as_of:null,source_sha256:'x',baseline_digest:'y'},rec={observations:[],hypotheses:[]};
 const profile={records:120,columns:[{name:'flow',role:'numeric'}],findings:[{...spikes,records:[51,101],count:2},a1]};
 const before=S.saModel(comparison,rec,profile),after=S.saModel(comparison,rec,profile,[],null,S.saCodeRecords(table));
 assert.deepEqual(before.inFile.map(p=>p.check).sort(),['level_shift','outlier']);
 assert.deepEqual(after.inFile.map(p=>p.check),['outlier']);
 console.log('error-code steps verified.');
}
{
 // A2: a flat run of a recognised code gets advice about the code, not "check whether the sensor was stuck".
 const S=require('./sensor.js'),assert=require('assert');
 const flat=value=>({records:400,findings:[{check:'flatline',column:'flow',count:40,records:[300],detail:{runs:[{first:300,last:339,value}]}}]});
 assert.equal(S.saFlatCode(flat(-999),'flow'),true);
 assert.equal(S.saFlatCode(flat(-9999.0),'flow'),true);
 assert.equal(S.saFlatCode(flat(5),'flow'),false);
 assert.equal(S.saFlatCode(flat(-999),'temp'),false);
 assert.equal(S.saFlatCode(null,'flow'),false);
 // One run of a code and one of a real value: the sensor may still be stuck, so the usual advice stays.
 const both={findings:[{check:'flatline',column:'flow',detail:{runs:[{value:-999},{value:5}]}}]};
 assert.equal(S.saFlatCode(both,'flow'),false);
 const comparison={findings:[],not_evaluated:[],records:{},as_of:null,source_sha256:'x',baseline_digest:'y'};
 const rec={observations:[{id:'obs-1',source:'profile',check:'flatline',column:'flow'}],hypotheses:[]};
 assert.equal(S.saNextAction(S.saModel(comparison,rec,flat(-999))),'sa.do.flatline_code');
 assert.equal(S.saNextAction(S.saModel(comparison,rec,flat(5))),'sa.do.flatline');
 const {STRINGS}=require('./strings.js');
 assert.match(STRINGS['sa.do.flatline_code'][0],/"no reading".*remove these records from the analysis/);
 assert.match(STRINGS['sa.do.flatline_code'][1],/"ölçüm yok".*bu kayıtları analizden çıkar/);
 console.log('error-code flat run advice verified.');
}
{
 // A4: a file whose structure does not match the reference waits for no verdict: the review form is not shown for it.
 const src=require('node:fs').readFileSync(require('node:path').join(__dirname,'sensor.js'),'utf8');
 require('assert').match(src,/if\(!r\.savedId\|\|saPrinting&&!rv\|\|r\.summary\?\.mismatch&&!rv\)return h\('div',\{id:'sa-review',hidden:true\}\);/);
 console.log('no review form for an uncompared file verified.');
}
{
 // A4 in the batch and watch lists: a file whose structure did not match the reference read "7 problems found" there and
 // counted as a file with an inconsistency. It reads as the history has it and is counted apart.
 const S=require('./sensor.js'),assert=require('assert');
 const {t,tt}=require('./strings.js');
 Object.assign(global,{t,tt,locale:()=>'en-GB',N:n=>Number(n).toLocaleString('en-GB')});global.language='en';
 const odd={state:'inconsistent',findings:7,problems:7,mismatch:true},clean={state:'consistent',findings:0};
 assert.deepEqual([S.saListState(odd),S.saListState(clean),S.saListState(undefined)],['not_compared','consistent',undefined]);
 assert.equal(S.saListText(odd),'Could not be compared');
 assert.equal(S.saListText({state:'inconsistent',findings:7}),'7 problems found');
 assert.equal(S.saListText(clean),'No inconsistency found');
 assert.deepEqual(S.saBatchCount([{state:'done',result:{summary:clean}},{state:'done',result:{summary:odd}}]),{total:2,done:2,bad:0,uncompared:1,failed:0});
 const src=require('node:fs').readFileSync(require('node:path').join(__dirname,'sensor.js'),'utf8');
 assert.equal((src.match(/state\?saListText\((?:i\.result|r)\.summary\)/g)||[]).length,2);   // both lists
 assert.ok(src.includes("(c.uncompared?' '+t('sv.sum.uncompared',{n:N(c.uncompared)})+'.':'')"));
 console.log('uncompared file in the batch and watch lists verified.');
}
{// Change point and drift evidence (A20, aegisflow_dr.segments): only strong evidence is shown, as text beside the checks.
 const S=require('./sensor.js'),assert=require('assert');
 const {t,tt}=require('./strings.js');
 Object.assign(global,{t,tt,locale:()=>'en-GB',N:n=>Number(n).toLocaleString('en-GB'),when:iso=>iso});global.language='en';
 const side=(mean,a,b)=>({mean,sd:1,median:mean,records:[a,b],count:b-a+1});
 const change=(evidence,shape='step')=>({record:169,timestamp:'2026-01-01T02:48:00',before:side(20,1,168),after:side(22.5,169,336),
  mean_shift:2.5,mean_shift_sd:2.5,median_shift:2.5,sd_ratio:1,statistic:150,reference_ceiling:10,shape,evidence});
 const r={segments:{columns:[
  {column:'temp_c',values:336,order:'timestamps',seasonal_period:null,change:change('strong'),drift:{slope_per_record:0.01,total:3,total_sd:3,reference_ceiling_sd:0.4,evidence:'step'}},
  {column:'flow',values:336,order:'records',seasonal_period:null,change:change('within_reference','gradual'),drift:{slope_per_record:0.01,total:2,total_sd:2.2,reference_ceiling_sd:0.4,evidence:'strong'}},
  {column:'quiet',values:336,order:'records',seasonal_period:null,change:change('insufficient'),drift:{slope_per_record:0,total:0,total_sd:0.1,reference_ceiling_sd:0.4,evidence:'insufficient'}}]}};
 assert.equal(S.saStrongChange(r,'temp_c').record,169);
 assert.equal(S.saStrongChange(r,'flow'),null);
 assert.equal(S.saSegmentOf(r,'missing'),null);
 assert.deepEqual(S.saSegmentLines(r,'temp_c'),['The level changes at record 169 (2026-01-01T02:48:00): a step, +2.5 reference standard deviations.']);
 assert.deepEqual(S.saSegmentLines(r,'flow'),['Slow drift across the file: +2.2 reference standard deviations from start to end.']);
 assert.deepEqual(S.saSegmentLines(r,'quiet'),[]);
 assert.deepEqual(S.saSegmentLines({segments:null},'temp_c'),[]);  // an older server without the endpoint
 console.log('change point and drift evidence lines verified.');
}
{// What the distribution check finds on parts of the file (aegisflow_dr.counterfactual).
 const S=require('./sensor.js'),assert=require('assert');
 const part=(psi,passes)=>({values:200,psi,passes});
 const item=(column,outcome,before,after)=>({column,psi:1.2,split_record:201,split_timestamp:null,before,after,outcome});
 const r={counterfactual:{version:'counterfactual-v1',threshold:0.25,min_values:150,items:[
  item('a','from_split',part(0.05,true),part(2.004,false)),item('b','until_split',part(1.5,false),part(0.1,true)),
  item('c','throughout',part(1.5,false),part(2,false)),item('d','neither_part',part(0.2,true),part(0.2,true)),
  item('e','short_part',{values:49,psi:null,passes:null},part(0.3,false)),
  {column:'f',psi:0.9,split_record:null,split_timestamp:null,before:null,after:null,outcome:'no_change_point'}]}};
 assert.equal(S.saCounterLine(r,'a'),'Without records 201 onwards this check would pass: PSI 0.05 on records 1–200, 2.00 from record 201 on (threshold 0.25). The shift comes from those records.');
 assert.equal(S.saCounterLine(r,'b'),'Only records 1–200 differ: PSI 1.50 there and 0.10 from record 201 on (threshold 0.25). From record 201 on, this check would pass.');
 assert.match(S.saCounterLine(r,'c'),/^The whole file differs, not only the part after the change at record 201: PSI 1.50 before it and 2.00/);
 assert.match(S.saCounterLine(r,'d'),/^Each part passes on its own: PSI 0.20 before record 201/);
 assert.equal(S.saCounterLine(r,'e'),'The part before or after the change at record 201 is too short to check on its own (at least 150 values each).');
 assert.match(S.saCounterLine(r,'f'),/^This sensor has no clear change point inside the file/);
 assert.equal(S.saCounterLine(r,'g'),null);
 assert.equal(S.saCounterLine({counterfactual:null},'a'),null,'an older server without the record');
 const {STRINGS}=require('./strings.js');
 for(const o of ['from_split','until_split','throughout','neither_part','short_part','no_change_point','x'])
  assert.ok(STRINGS['sa.cf.'+o]&&STRINGS['sa.cf.'+o].every(s=>!/\{\w+\}/.test(s)||s.includes('{')),'sa.cf.'+o);
 // Turkish uses the same placeholders as English.
 for(const o of ['from_split','until_split','throughout','neither_part','short_part'])
  assert.deepEqual([...new Set(STRINGS['sa.cf.'+o][1].match(/\{\w+\}/g))].sort(),[...new Set(STRINGS['sa.cf.'+o][0].match(/\{\w+\}/g))].sort(),o);
 console.log('counterfactual lines verified.');
}
{// The references differ from each other as much as the new file does (aegisflow_dr.variation).
 const S=require('./sensor.js'),assert=require('assert');
 const own=(column,status)=>({column,psi:0.3412,between:[0.1,0.2,0.375],ceiling:0.375,status});
 const r={variation:{version:'variation-v1',margin:1.5,min_references:3,items:[own('h','within_references'),own('p','within_references'),own('t','above_references'),own('q','too_few_references')]}};
 assert.equal(S.saSpreadLine(r,'h'),'The reference files differ from each other about as much: PSI 0.34 here, up to 0.38 between a reference file and the others (limit 1.5 times that).');
 for(const column of ['t','q','x'])assert.equal(S.saSpreadLine(r,column),null,column);
 assert.equal(S.saSpreadLine({variation:null},'h'),null,'an older server without the record');
 // Only a lone distribution shift reads as usual variation: another check, a change point or a drift keeps it a change to look at.
 const card=(column,check,also=[])=>({observation:{column,check},also}),shift=c=>card(c,'distribution_shift');
 assert.deepEqual(S.saOwnSpread(r,{findings:[shift('h'),shift('p'),shift('t')],inFile:[]}),['h','p']);
 assert.deepEqual(S.saOwnSpread(r,{findings:[card('h','distribution_shift',['level_shift']),shift('p')],inFile:[{column:'p',check:'outlier'}]}),[]);
 const moved=(change,drift)=>({...r,segments:{columns:[{column:'h',change:{evidence:change},drift:{evidence:drift}}]}});
 assert.deepEqual(S.saOwnSpread(moved('strong','step'),{findings:[shift('h')],inFile:[]}),[]);
 assert.deepEqual(S.saOwnSpread(moved('insufficient','strong'),{findings:[shift('h')],inFile:[]}),[]);
 assert.deepEqual(S.saOwnSpread(moved('within_reference','insufficient'),{findings:[shift('h')],inFile:[]}),['h']);
 assert.deepEqual(S.saOwnSpread({},{findings:[shift('h')],inFile:[]}),[],'saved before the evidence was kept: no record');
 // Such a shift is listed under the changes to review, although a probe reads it as an offset. A shift beyond the references'
 // whole range, another supported mechanism and any further evidence keep it a problem.
 const full=(column,more={})=>({observation:{column,check:'distribution_shift'},also:[],severe:false,supported:[{mechanism:'calibration_offset'}],...more});
 const model=(...findings)=>({findings,inFile:[{column:'z',check:'flatline',also:[]}],count:findings.length+1,problems:findings.length+1,changes:0});
 const counts=(m,saved)=>{S.saWithin({...r,model:m},saved);return [m.problems,m.changes,m.findings.map(c=>S.saIsChange(c))];};
 assert.deepEqual(counts(model(full('h'),full('t'))),[2,1,[true,false]]);
 assert.deepEqual(counts(model(full('h',{severe:true}),full('p',{supported:[{mechanism:'unit_change'}]}))),[3,0,[false,false]]);
 assert.deepEqual(counts(model(full('h',{also:['level_shift']}))),[2,0,[false]]);
 // A reopened analysis keeps the numbers it was saved with.
 assert.deepEqual(counts(model(full('h')),1),[1,1,[true]]);
 assert.deepEqual(counts(model(full('h')),2),[2,0,[false]]);
 // Sensors that no longer fit together with none singled out: one change, unless something else names one of them.
 const twin=(isolated,...departs)=>({twin:{isolated,sensors:['a','b','c'].map(sensor=>({sensor,status:departs.includes(sensor)?'departs':'agrees'}))}}),none={findings:[],inFile:[]};
 assert.deepEqual(S.saTwinUnclear(twin(null,'a','b'),none,[]),['a','b']);
 for(const [x,m,moved] of [[twin('a','a','b'),none,[]],[twin(null,'a'),none,[]],[twin(null),none,[]],[twin(null,'a','b'),none,['b']],[twin(null,'a','b'),{findings:[shift('a')],inFile:[]},[]],[{},none,[]]])
  assert.deepEqual(S.saTwinUnclear(x,m,moved),[]);
 // A reopened analysis says what its history row says.
 assert.deepEqual(S.saTwinUnclear({...twin(null,'a','b'),reopened:true,summary:{}},none,[]),[]);
 assert.deepEqual(S.saTwinUnclear({reopened:true,summary:{unfit:['a','b']}},none,[]),['a','b']);
 // The references' range spans all files: two files at different levels cover more together than each alone.
 const file=(min,max)=>({columns:[{name:'h',role:'numeric',min,max}],findings:[],records:400});
 assert.equal(S.saRefRates([file(1,2),file(5,6.5)])['range|h'],5.5);
 assert.equal(S.saRefRates([file(1,2)])['range|h'],1);
 console.log('reference variation lines verified.');
}
{// Few references: said only next to findings, never for a clean result or a built-in example.
 const S=require('./sensor.js'),assert=require('assert'),r=(n,state,example)=>({refNames:Array(n).fill('r.csv'),model:{state},example});
 assert.equal(S.saFewRefs(r(1,'inconsistent'),false),true);assert.equal(S.saFewRefs(r(2,'consistent'),true),true);
 for(const [item,review] of [[r(3,'inconsistent'),false],[r(1,'consistent'),false],[r(1,'inconsistent',true),true]])assert.equal(S.saFewRefs(item,review),false);
 console.log('few references note verified.');
}
{// Sensors that went silent together (aegisflow_dr.outage): their cards become one unit, and only theirs.
 const S=require('./sensor.js'),assert=require('assert');
 const card=(column,check='empty_rate_change',also=[])=>({observation:{column,check},also}),event=(first_record,last_record,scope='some')=>({first_record,last_record,from:null,to:null,sensors:[],scope});
 const r={outage:{events:[event(11,40),event(60,1070)],groups:[{sensors:['a','b','c'],events:[0,1]},{sensors:['x','y'],events:[1]}]}};
 const a=card('a'),b=card('b','empty_rate_change',['empty_rate']),c=card('c','empty_rate_change',['flatline']),x=card('x'),shift=card('a','distribution_shift'),file={column:'d',check:'empty_rate',also:[]};
 const found=S.saOutages(r,{findings:[a,shift,b,c,x],inFile:[file]});
 assert.equal(found.length,1,'one card of the second group is not a shared outage on the page');
 assert.deepEqual(found[0].cards,[a,b],'a card with another check, another column or a shift stays apart');
 const units=S.saOutageUnits([x,a,file,b,c].map(item=>({item})),found);
 assert.deepEqual(units.map(u=>u.outage?u.cards.map(k=>k.item):u.item),[x,[a,b],file,c],'in the place of its first card, nothing lost');
 assert.equal(S.saOutageLine(found[0]),'a, b have no values in the same records: 11–40; 60–1,070.');
 assert.ok(S.saOutageLine({events:[event(1,9,'all'),event(1,9),event(1,9),event(1,9)],cards:[a,b]}).endsWith('1–9; 1–9; 1–9 ….'));
 for(const old of [undefined,{},{outage:null}])assert.deepEqual(S.saOutages(old,{findings:[a,b],inFile:[]}),[],'saved before the evidence was kept');
 assert.deepEqual(S.saEvidence({outage:r.outage}),{outage:r.outage});
 console.log('shared outage cards verified.');
}
{// Earlier judged analyses with findings like these (aegisflow_dr.cases): token names and the summary line.
 const S=require('./sensor.js'),assert=require('assert');
 assert.equal(S.saCaseToken('check:distribution_shift@temp_c'),'Distribution shift · temp_c');
 assert.equal(S.saCaseToken('mechanism:unit_change@*'),'Unit change');
 assert.equal(S.saCaseToken('check:not_a_check@p'),'not_a_check · p','an unknown name is shown as it is');
 assert.equal(S.saCaseToken('garbage'),'garbage');
 assert.deepEqual(S.saCasesLine(null),{key:'sa.cases.none',p:{}},'an older server without the record');
 assert.deepEqual(S.saCasesLine({searched:0,found:0}),{key:'sa.cases.none',p:{}});
 assert.deepEqual(S.saCasesLine({searched:4,found:0}),{key:'sa.cases.nomatch',p:{n:'4'}});
 const found=S.saCasesLine({searched:5,found:3,tally:{confirmed:2,false_alarm:1,checking:0}});
 assert.equal(t(found.key,found.p),'3 of the 5 analyses you judged had findings like these. Your verdicts on them: real problem 2, false alarm 1, being checked 0.');
 const {STRINGS}=require('./strings.js');
 for(const k of ['title','chip','chip.none','none','nomatch','found','score','shared','here','there','open','x']){
  assert.ok(STRINGS['sa.cases.'+k],'sa.cases.'+k);
  assert.deepEqual([...new Set(STRINGS['sa.cases.'+k][1].match(/\{\w+\}/g)||[])].sort(),[...new Set(STRINGS['sa.cases.'+k][0].match(/\{\w+\}/g)||[])].sort(),k);
 }
 console.log('earlier cases lines verified.');
}
{// A new reference set after a false alarm (aegisflow_dr.adaptive): which files, the default name, what is shown.
 const S=require('./sensor.js'),assert=require('assert');
 const r={refNames:['a.csv','b.csv','c.csv','d.csv','e.csv'],refsB64:['A','B','C','D','E'],fileName:'new.csv',body:{csv_b64:'N'},refSet:null,
  review:{verdict:'false_alarm'},reopened:false};
 assert.deepEqual(S.saUpdateFiles(r,'add').map(f=>f.name),['b.csv','c.csv','d.csv','e.csv','new.csv'],'at most five, the oldest drops out');
 assert.deepEqual(S.saUpdateFiles({...r,refNames:['a.csv'],refsB64:['A']},'add'),[{name:'a.csv',csv_b64:'A'},{name:'new.csv',csv_b64:'N'}]);
 assert.deepEqual(S.saUpdateFiles(r,'restart'),[{name:'new.csv',csv_b64:'N'}]);
 const day=new Date(2026,11,27,1,30);  // local time, as the person reads the date
 assert.equal(S.saUpdateName(r,day),'a · 2026-12-27');
 assert.equal(S.saUpdateName({...r,refSet:'Hat 1'},day),'Hat 1 · 2026-12-27');
 assert.equal(S.saUpdateName({...r,refSet:'x'.repeat(90)},day).length,80);
 assert.deepEqual(S.saUpdateSummary({probes:[{caught:true},{caught:false}],moves:[{column:'t',shift_sd:0.44},{column:'k',shift_sd:null},{column:'f',shift_sd:-0.004}]}),
  {caught:1,total:2,moves:[{column:'t',shift:0.4},{column:'f',shift:0}]},'rounded to one decimal, never -0');
 assert.ok(Object.is(S.saUpdateSummary({probes:[],moves:[{column:'f',shift_sd:-0.004}]}).moves[0].shift,0));
 assert.equal(S.saUpdateShown(r),true);
 for(const other of [{review:{verdict:'confirmed'}},{review:null},{refsB64:[]},{body:{}},{reopened:true}])
  assert.equal(S.saUpdateShown({...r,...other}),false,JSON.stringify(other));
 assert.equal(S.saUpdateShown(null),false);
 const {STRINGS}=require('./strings.js');
 const keys=Object.keys(STRINGS).filter(k=>k.startsWith('sa.up.'));
 assert.ok(keys.length>=20,keys.length);
 for(const k of keys)assert.deepEqual([...new Set(STRINGS[k][1].match(/\{\w+\}/g)||[])].sort(),[...new Set(STRINGS[k][0].match(/\{\w+\}/g)||[])].sort(),k);
 for(const reason of ['in_file_problems','large_move','probe_missed'])assert.ok(STRINGS['sa.up.reason.'+reason],reason);
 console.log('reference update proposal verified.');
}

// Strong change point evidence on a sensor without a card changes the next step; with a card it does not.
{
 const S2=require('./sensor.js');
 const seg={segments:{columns:[{column:'temp_c',change:{evidence:'strong'},drift:{evidence:'insufficient'}},
  {column:'flow_lpm',change:{evidence:'within_reference'},drift:{evidence:'insufficient'}}]}};
 const empty={findings:[],inFile:[],state:'consistent'};
 assert.deepEqual(S2.saSegmentOnlyColumns(seg,empty),['temp_c']);
 assert.equal(S2.saNextAction(empty,['temp_c']),'sa.do.segments');
 assert.equal(S2.saNextAction(empty,[]),'sa.do.clean');
 assert.deepEqual(S2.saSegmentOnlyColumns(seg,{findings:[{observation:{column:'temp_c'}}],inFile:[]}),[]);
 console.log('change point next step verified');
}

// The proposed correction panel reads A30's proposals, A31's trial, A32's check and A30's items for a person.
{
 const S3=require('./sensor.js');
 const record={approvals:[{items:[{agent:'A29',text_key:'a29.option',params:{}},{agent:'A30',text_key:'a30.correction',params:{column:'t',operation:'subtract',value:3,from_record:201}}]}],
  agents:[{agent_id:'A31',result:{claims:[{text_key:'a31.sandbox',params:{cleared:['t'],still_flagged:[]}}]}},
   {agent_id:'A32',result:{claims:[{text_key:'a32.regression',params:{passed:true,new_findings:0}}]}},
   {agent_id:'A30',result:{claims:[{text_key:'a30.manual',params:{column:'p',mechanism:'calibration_offset',reason:'gradual_change'}}]}}]};
 const got=S3.saFixItems(record,{'1':{decision:'approved'}});
 assert.deepEqual(got.items.map(i=>[i.index,i.decision]),[[1,'approved']]);
 assert.deepEqual(got.trial.cleared,['t']);assert.equal(got.regression.passed,true);
 assert.deepEqual(got.manual.map(m=>m.reason),['gradual_change']);
 assert.deepEqual(S3.saFixItems(null),{items:[],manual:[],trial:null,regression:null});
 assert.equal(S3.saFixItems(record).items[0].decision,null);
 console.log('proposed correction panel verified');
}

// Timing shifts between sensors come from A21's a21.lag claims.
{
 const S4=require('./sensor.js');
 const rec={agents:[{agent_id:'A21',result:{claims:[{text_key:'a21.cross_sensor',params:{}},{text_key:'a21.lag',params:{a:'x',b:'y',current_lag:5,reference_lag:0}}]}}]};
 assert.deepEqual(S4.saLagItems(rec).map(p=>p.current_lag),[5]);
 assert.deepEqual(S4.saLagItems(null),[]);
 console.log('timing shift items verified');
}

// ---------- rules between sensors ----------
{
 assert.deepEqual(S.snRuleKinds(),['at_most','range','rate','positive','negative','responds']);
 // The kinds with one sensor, an operating mode with a settling time, and a response in time.
 assert.deepEqual(S.snRuleFrom({sensor:'f',kind:'range',min:'',max:'0,8',when:'p',side:'below',above:'0,5',settle:'6'}),
  {column:'f',rule:{kind:'range',max:0.8,when:{column:'p',below:0.5,settle:6}}});
 assert.deepEqual(S.snRuleFrom({sensor:'f',kind:'range',min:'1',max:'4'}),{column:'f',rule:{kind:'range',min:1,max:4}});
 assert.deepEqual(S.snRuleFrom({sensor:'t',kind:'rate',rate:'1.5'}),{column:'t',rule:{kind:'rate',max_change:1.5}});
 assert.deepEqual(S.snRuleFrom({sensor:'p',kind:'responds',other:'f',dir:'negative',rise:'0,5',change:'3',within:'5'}),
  {column:'p',rule:{kind:'responds',other:'f',rise:0.5,sign:'negative',change:3,within:5}});
 for(const [f,error] of [[{kind:'range',min:'',max:''},'range'],[{kind:'range',min:'5',max:'4'},'range'],[{kind:'range',min:'x',max:'4'},'range'],
  [{kind:'range',max:'4',when:'f',above:'1'},'above'],[{kind:'range',max:'4',settle:'3'},'above'],[{kind:'range',max:'4',when:'p',above:'1',settle:'1.5'},'settle'],
  [{kind:'range',max:'4',when:'p',above:'1',settle:'x'},'settle'],[{kind:'rate',rate:''},'rate'],[{kind:'rate',rate:'-1'},'rate'],
  [{kind:'responds',other:'p',rise:'0',change:'3',within:'5'},'responds'],[{kind:'responds',other:'p',rise:'1',change:'x',within:'5'},'responds'],
  [{kind:'responds',other:'p',rise:'1',change:'3',within:'2.5'},'responds'],[{kind:'responds',other:'f',rise:'1',change:'3',within:'2'},'same']])
  assert.equal(S.snRuleFrom({sensor:'f',...f}).error,'sn.rule.bad.'+error,JSON.stringify(f));
 assert.deepEqual(S.snRuleFrom({sensor:'a',kind:'at_most',other:'b',tol:'',when:'',above:''}),{column:'a',rule:{kind:'at_most',other:'b',tolerance:0}});
 assert.deepEqual(S.snRuleFrom({sensor:'a',kind:'at_most',other:'b',tol:'0,5',when:'p',above:'1'}),
  {column:'a',rule:{kind:'at_most',other:'b',tolerance:0.5,when:{column:'p',above:1}}},'a decimal comma is a point');
 assert.deepEqual(S.snRuleFrom({sensor:'a',kind:'negative',other:'b'}),{column:'a',rule:{kind:'moves_with',other:'b',sign:'negative'}});
 assert.deepEqual(S.snRuleFrom({sensor:'a',kind:'positive',other:'b',tol:'x'}).rule.sign,'positive','the margin is not read for a direction rule');
 for(const bad of [{sensor:'a',kind:'at_most',other:'a'},{sensor:'',kind:'at_most',other:'b'},{sensor:'a',kind:'at_most',other:''}])
  assert.equal(S.snRuleFrom(bad).error,'sn.rule.bad.same');
 for(const tol of ['-1','x'])assert.equal(S.snRuleFrom({sensor:'a',kind:'at_most',other:'b',tol}).error,'sn.rule.bad.tol');
 for(const [when,above] of [['p',''],['p','x'],['a','1'],['b','1'],['','3']])
  assert.equal(S.snRuleFrom({sensor:'a',kind:'at_most',other:'b',tol:'',when,above}).error,'sn.rule.bad.above',when+above);
 const labels={b:{label:'B',unit:'°C',min:0,interval:60,rules:[{kind:'moves_with',other:'a',sign:'positive'}]},a:{label:'',unit:'',rules:[{kind:'at_most',other:'b',tolerance:0}]}};
 assert.deepEqual(S.snEntryWith(labels,'b',[]),{label:'B',unit:'°C',min:0,max:null,interval:60,rules:[]},'every other field is kept');
 assert.deepEqual(S.snEntryWith(labels,'new',[{kind:'at_most',other:'b',tolerance:0}]).label,'');
 assert.deepEqual(S.snRuleList(labels).map(i=>[i.column,i.index,i.rule.kind]),[['a',0,'at_most'],['b',0,'moves_with']]);
 assert.deepEqual(S.snRuleList({x:{label:'X'}}),[]);
 // The same rule is not added a second time, whatever the order of its keys; another number or mode is another rule.
 const kept=[{when:{settle:6,column:'p',below:0.5},max:0.8,kind:'range'}],again=S.snRuleFrom({sensor:'f',kind:'range',min:'',max:'0,8',when:'p',side:'below',above:'0,5',settle:'6'}).rule;
 assert.equal(S.snRuleKnown(kept,again),true);
 assert.equal(S.snRuleKnown(kept,{...again,max:0.9}),false);
 assert.equal(S.snRuleKnown(kept,{...again,when:{...again.when,settle:5}}),false);
 assert.equal(S.snRuleKnown(undefined,again),false);
 assert.ok(t('sn.rule.known')!=='sn.rule.known');
 console.log('rules between sensors verified');
}

// ---------- what the file reader understood ----------
{
 const plain={name:'a.csv',format:'text',delimiter:',',encoding:'utf-8',decimal:[]};
 assert.deepEqual(S.saReadParts(plain),[],'a view saved before the reader said this');
 assert.deepEqual(S.saReadParts({...plain,readAs:{numbers:[],missing:{},dates:{},joined:[]},unread:[]}),[]);
 const all={...plain,readAs:{numbers:['x'],missing:{y:20},dates:{ts:'day_first',t2:'unix'},joined:[['Date','Time']]},unread:['z']};
 assert.equal(S.saReadParts(all).length,6);
 const text=S.saNoteText(all);
 for(const part of ['a.csv','x','y (20)','ts','Date','z'])assert.ok(text.includes(part),part);
 // An irregular clock is judged against the references' own, and never called a spike of the reference.
 const uneven=count=>({records:400,columns:[],findings:[{check:'timestamp_irregular',column:'ts',count,detail:{peak:30}}]});
 const rates=S.saRefRates([uneven(40)]),find=(count,peak)=>({check:'timestamp_irregular',column:'ts',count,detail:{peak}});
 assert.equal(S.saUsual(find(60,30),400,rates),true);assert.equal(S.saUsual(find(200,30),400,rates),false);
 assert.equal(S.saUsual(find(40,90),400,rates),false);assert.equal(S.saUsual(find(6,30),400,S.saRefRates([])),false);
 assert.deepEqual(S.saDirtyRef(rates),[]);
 console.log('file reader notes and irregular clocks verified');
}

// ---------- the evidence is saved with the analysis ----------
{
 const r={twin:{sensors:[{sensor:'t',status:'agrees'}],isolated:null},segments:null,relations:{findings:[]},refsB64:['secret'],model:{}};
 assert.deepEqual(Object.keys(S.saEvidence(r)),['relations','twin'],'only evidence that exists, never the files');
 assert.deepEqual(S.saEvidence(undefined),{},'an analysis saved before this');
 const kept=S.saKeep({codes:[]},r);
 assert.deepEqual(kept,{codes:[],evidence:{relations:{findings:[]},twin:r.twin}});
 assert.deepEqual(S.saKeep({codes:[]},r,40),{codes:[]},'too large: saved without the evidence');
 assert.deepEqual(S.saEvidence(kept.evidence),S.saEvidence(r),'reopened: the same evidence');
}

// ---------- the suggested verdict ----------
{const base={refHeader:['ts','temp_c','pressure_kpa'],curHeader:['ts','temp_c','pressure_kpa'],profile:{columns:[{name:'ts',role:'timestamp'}]}};
 const of=(observations,hypotheses,findings=[],extra={})=>({...base,model:S.saModel(cmp(findings,[]),rec(observations,hypotheses)),...extra});
 const advice=(...a)=>{const x=S.saAdvice(of(...a));return x&&[x.verdict,x.why,x.next];};
 assert.equal(S.saAdvice(of([],[])),null,'nothing to decide on a clean file');
 assert.deepEqual(advice([obsShift],[supportedUnit],[shift]),['confirmed','fault','sa.do.distribution_shift']);
 assert.deepEqual(S.saAdvice(of([obsShift],[supportedUnit],[shift])).params,{mechanism:'unit_change',column:'pressure_kpa'});
 const empty={check:'empty_rate_change',column:'temp_c',detail:{}};
 assert.deepEqual(advice([{id:'obs-1',source:'baseline',check:'empty_rate_change',column:'temp_c'}],[],[empty]),['confirmed','definite','sa.do.empty_rate_change']);
 // a shift that no fault explains is a change to review: to be checked, never called a real problem
 assert.deepEqual(advice([obsShift],[openGenuine],[shift]),['checking','changes','evidence']);
 assert.deepEqual(advice([obsShift],[hyp('hyp-9','genuine_change','supported')],[shift]),['checking','changes','evidence']);
 // the same shift at the usual level of its operating mode, and when the sensors moved together
 assert.deepEqual(advice([obsShift],[openGenuine],[shift],{profiles:{sensors:[{sensor:'pressure_kpa',status:'agrees',contexts:['hour']}]}}),['false_alarm','context','sa.do.context.same']);
 assert.deepEqual(advice([obsShift],[openGenuine],[shift],{twin:{sensors:[{sensor:'pressure_kpa',status:'agrees'}]}}),['checking','together','sa.do.together']);
 // evidence without a finding, and a file with other columns
 assert.deepEqual(S.saAdvice(of([],[]),[{a:'x',b:'y'}]),{verdict:'checking',why:'evidence',params:{list:['y']},next:'sa.do.lag'});
 assert.deepEqual(S.saAdvice({...of([],[]),twin:{isolated:'temp_c',sensors:[{sensor:'temp_c',status:'departs'}]}})?.params,{list:['temp_c']});
 assert.deepEqual([S.saAdvice(of([],[]),[{a:'x',b:'y'}]).verdict,S.saAdvice({...of([obsShift],[supportedUnit],[shift]),curHeader:['ts','other']})],['checking',null]);
 for(const why of ['fault','definite','large','context','together','changes','evidence'])assert.ok(STRINGS['rv.adv.why.'+why],why);
 for(const v of ['confirmed','false_alarm','checking'])assert.ok(STRINGS['rv.adv.unless.'+v],v);
}
// What the language model adds to the suggestion, and the note that is prepared from it.
{const ai=(state,agreed=[],modelOnly=[])=>({state,agreed,modelOnly}),key=(...a)=>S.saAdviceModel(ai(...a),{params:{mechanism:'unit_change'}}).key;
 assert.deepEqual([key('running'),key('busy'),key('not_asked'),key('unavailable'),key('timeout'),key('done')],
  ['running','running','not_asked','none','none','none'].map(k=>'rv.adv.model.'+k));
 assert.deepEqual([key('done',['unit_change'],['noise_increase']),key('done',['noise_increase']),key('done',[],['noise_increase'])],['same','agreed','only'].map(k=>'rv.adv.model.'+k));
 assert.equal(S.saAdviceModel(null,null),null);
 assert.deepEqual([S.saCommentSum(ai('done',['a'])),S.saCommentSum(ai('done',['a'],['b'])),S.saCommentSum(ai('done',[],['b']))],['sa.ai.sum.agreed','sa.ai.sum.mixed','sa.ai.sum.only']);
 for(const k of ['same','agreed','only','running','not_asked','none'])assert.equal(STRINGS['rv.adv.model.'+k].length,2,k);
 for(const k of ['accepted','advisory','rejected','none'])assert.equal(STRINGS['sa.ai.judge.'+k].length,2,k);
 for(const k of ['rv.adv.signal','rv.adv.care','rv.adv.model','rv.adv.clean','rv.take','rv.taken','rv.draft'])assert.equal(STRINGS[k].length,2,k);
 // The note takes whole sentences only and never passes the limit of the field.
 assert.equal(S.saDraftNote(['one','two']),'one\ntwo');
 assert.equal(S.saDraftNote(['a'.repeat(300),'b'.repeat(300),'c'],500),'a'.repeat(300));
 assert.equal(S.saDraftNote([]),'');
 // Taking the suggestion fills the form only: saving stays a separate step of the person, and a note already written is kept.
 const src=require('node:fs').readFileSync(__dirname+'/sensor.js','utf8'),take=src.match(/const take=\(\)=>\{[^\n]*/)[0];
 assert.doesNotMatch(take,/saReviewSave|request\(/);assert.match(take,/if\(!d\.note\.trim\(\)\)/);}
// A reopened analysis has no files: asking the model again must not start, and must not overwrite the saved comment.
assert.deepEqual(['busy_end','error','unavailable','done','running'].map(state=>S.saAskAgain({state})),[true,true,true,false,false]);
{const src=require('node:fs').readFileSync(__dirname+'/sensor.js','utf8');
 assert.match(src,/async function saAsk[^]{0,300}if\(!runId&&!saResult\?\.body\?\.csv_b64\)return;/);
 assert.match(src,/saAskAgain\(c\)\?\(saResult\?\.body\?\.csv_b64\?/);
}
