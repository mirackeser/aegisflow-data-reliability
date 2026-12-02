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
assert.equal(S.saProblem([{size:10}],{size:1000001}),'sa.err.size');
assert.equal(S.saProblem([{size:0}],{size:10}),'sa.err.size');
assert.equal(S.saProblem([{size:10}],{size:1000000}),null);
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
assert.equal(S.saModel(cmp([],[{check:'freshness',column:'ts',reason:'no_as_of'}]),rec([],[])).state,'consistent_partial');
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
 assert.equal(S.saCommentKey({state}),'sa.ai.'+state);assert.ok(STRINGS['sa.ai.'+state],`sa.ai.${state} is missing`);
}

// ---------- page brief ----------
const brief=S.saBrief;
const texts=[brief({connected:false}),brief({connected:true,model:null}),brief({connected:true,model:{state:'consistent',count:0}}),
 brief({connected:true,model:{state:'consistent_partial',count:0}}),brief({connected:true,model:{state:'inconsistent',count:3}})];
assert.equal(texts[0].happened.key,'sa.brief.connect');
assert.equal(new Set(texts.map(x=>x.happened.key)).size,5,'each situation has its own sentence');
assert.deepEqual(texts[4].happened.params,{n:3});
for(const x of texts)assert.ok(STRINGS[x.happened.key]&&STRINGS[x.next.key],`${x.happened.key} / ${x.next.key} missing`);
console.log('sensor analysis core verified.');
