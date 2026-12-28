// SPDX-License-Identifier: Apache-2.0
// The agent workflow in plain language: stages, routing, and one sentence per claim with every key translated.
const assert=require('node:assert/strict');
global.language='en';
const {STRINGS}=require('./strings.js');
const A=require('./agentflow.js');

const claim=(text_key,params)=>({text_key,params});
const agent=(agent_id,status,claims=[],error_code=null,selected=true)=>({agent_id,selected,result:{status,error_code,claims}});
const record={
 agents:[
  agent('A01','COMPLETED',[claim('a01.run_status',{completed:21,skipped:14})]),
  agent('A02','COMPLETED',[claim('a02.plan',{goals:1,checks:['distribution_shift']}),claim('a02.worded',{goals:['g1']})]),
  agent('A03','COMPLETED',[claim('a03.selected',{selected:['A10','A20','A23','A24']}),claim('a03.reason',{agent:'A10',reason:'first_specialist'})]),
  agent('A10','COMPLETED',[claim('a10.profile',{records:400,columns:4,findings:0})]),
  agent('A20','COMPLETED',[claim('a20.summary',{measured:3,shifted:1}),claim('a20.psi',{column:'temp_c',shifted:true}),claim('a20.psi',{column:'flow',shifted:false})]),
  agent('A23','SKIPPED',[],'MODEL_UNAVAILABLE'),
  agent('A24','COMPLETED',[claim('a24.hypothesis',{hypothesis:'hyp-2',mechanism:'calibration_offset',column:'temp_c',status:'supported'})]),
  agent('A28','COMPLETED',[claim('a28.ranking',{ranking:['hyp-2'],verdict:'single_supported',supported:1})]),
  agent('A27','FAILED',[],'TIMEOUT'),
  agent('A35','COMPLETED',[claim('a35.usage',{llm_calls:3}),claim('a35.agent',{agent:'A02'})]),
  agent('A99','COMPLETED',[claim('a99.new',{})]),
  agent('A07','SKIPPED',[],'NOT_SELECTED',false)],
 selection:[{agent_id:'A10',selected:true,reason:'first_specialist'},{agent_id:'A07',selected:false,reason:'no_history'}],
 judge:{verdicts:[{agent:'A20',verdict:'accepted'},{agent:'A20',verdict:'advisory'},{agent:'A20',verdict:'rejected'},{agent:'A20',verdict:'odd'}]},
 usage:{agents:{A02:{llm_calls:1,latency_ms:1760},A10:{llm_calls:0,latency_ms:4}}}};

// Stages: read order, only agents that ran; unknown agents are kept under "other"; skipped-not-selected are listed apart.
const flow=A.afWorkflow(record);
assert.deepEqual(flow.stages.map(s=>s.key),['take','route','check','explain','judge','background','other']);
assert.deepEqual(flow.stages.find(s=>s.key==='explain').agents,[{id:'A24',state:'done'},{id:'A23',state:'unavailable'},{id:'A28',state:'done'}]);
assert.deepEqual(flow.stages.find(s=>s.key==='judge').agents,[{id:'A27',state:'failed'}]);
assert.deepEqual(flow.notRun,[{id:'A07',reason:'no_history'}]);
assert.deepEqual(flow.routed,['A10','A20','A23','A24']);
assert.equal(flow.taker,'A02');assert.equal(flow.router,'A03');assert.equal(flow.running,false);
// Live: from the activity list before the record is sealed.
const live=A.afWorkflow(null,[['A02','finished'],['A03','running']]);
assert.equal(live.running,true);
assert.deepEqual(live.stages.map(s=>[s.key,s.agents]),[['take',[{id:'A02',state:'done'}]],['route',[{id:'A03',state:'running'}]]]);
assert.deepEqual(A.afWorkflow(null).stages,[]);
assert.equal(A.afWorkflow(null).taker,null);
assert.equal(A.afState(null),'waiting');

// One agent's output: why, sentences (bookkeeping lines dropped), Judge counts, model use and time.
const a20=A.afAgent(record,'A20');
assert.deepEqual(a20.claims,[{key:'af.c.a20.shift',params:{n:1,of:3}},{key:'af.c.a20.column',params:{column:'temp_c'}}]);
assert.deepEqual(a20.judged,{accepted:1,advisory:1,rejected:1});
assert.equal(A.afAgent(record,'A10').why,'first_specialist');
assert.equal(A.afAgent(record,'A02').model,true);
assert.equal(A.afAgent(record,'A02').ms,1760);
assert.deepEqual(A.afAgent(record,'A03').claims.map(c=>c.key),['af.c.a03']);
assert.deepEqual(A.afAgent(record,'A35').claims.map(c=>c.key),['af.c.a35']);
assert.equal(A.afAgent(record,'A28').claims[0].params.mech,'calibration_offset');
assert.equal(A.afAgent(record,'A23').code,'MODEL_UNAVAILABLE');
assert.equal(A.afAgent(record,'A99').claims[0].key,'af.c.other');
assert.equal(A.afAgent(record,'A55'),null);
assert.equal(A.afAgent({agents:[agent('A10','COMPLETED')]},'A10').ms,null);

// Every claim the runtime emits maps to a translated sentence whose placeholders are all supplied.
const samples=[
 ['a01.run_status',{completed:1,skipped:2}],['a02.plan',{goals:1,checks:[]}],['a02.worded',{}],['a03.selected',{selected:[]}],['a04.plan',{waves:5}],
 ['a05.within_budget',{exceeded:[]}],['a05.within_budget',{exceeded:['tokens']}],['a08.schema_diff',{status:'IDENTICAL'}],['a08.schema_diff',{status:'CHANGED',added:['x'],removed:[]}],
 ['a10.profile',{records:1,columns:1,findings:0}],['a10.profile',{records:1,columns:1,findings:2}],['a10.finding',{check:'outlier',column:'p',count:3}],
 ['a11.volume',{changed:false,current:5}],['a11.volume',{changed:true,current:5,baseline_min:9,baseline_max:9}],['a11.freshness',{evaluated:false}],
 ['a11.freshness',{evaluated:true,stale:false,lag_seconds:1,sla_seconds:3}],['a11.freshness',{evaluated:true,stale:true,lag_seconds:9,sla_seconds:3}],
 ['a15.watermark',{gaps:0}],['a15.watermark',{gaps:2,duplicates:1}],['a20.summary',{shifted:0,measured:3}],['a22.retrieved',{citations:0}],['a22.retrieved',{citations:2}],
 ['a23.suggested',{mechanisms:['unit_change']}],['a23.compared',{agreed:['unit_change'],model_only:[]}],['a23.compared',{agreed:[],model_only:['x']}],
 ['a23.compared',{agreed:['a'],model_only:['b']}],['a24.summary',{hypotheses:5}],['a24.hypothesis',{status:'refuted'}],['a24.hypothesis',{status:'open'}],
 ['a24.hypothesis',{status:'strange'}],['a25.stop',{stop_reason:'resolved',used:3}],['a25.stop',{stop_reason:'no_informative_probe',used:3}],['a25.stop',{stop_reason:'budget',used:3}],
 ['a25.probe',{probe:'scale_ratio',column:'t'}],['a26.stored',{}],['a27.verdict',{accepted:3,advisory:1,rejected:0}],['a27.verdict',{accepted:3,advisory:1,rejected:2}],
 ['a28.ranking',{ranking:['hyp-9'],verdict:'single_supported',supported:1}],['a28.ranking',{ranking:[],verdict:'multiple',supported:2}],['a28.ranking',{ranking:[],supported:0}],
 ['a29.options',{options:3}],['a33.pending_approval',{decision:'pending'}],['a33.pending_approval',{decision:'approved'}],['a34.reviewed',{denied:0}],['a34.reviewed',{denied:2}],
 ['a36.recorded',{}],['unknown.key',{}],
 ['a20.change_point',{column:'t',record:169,shape:'step',mean_shift_sd:1.3}],['a20.change_point',{column:'t',record:9,shape:'gradual',mean_shift_sd:-2}],
 ['a20.drift',{column:'t',total_sd:1.5}],['a30.correction',{column:'t',operation:'subtract',value:3,from_record:1}],
 ['a30.correction',{column:'t',operation:'subtract',value:3,from_record:151}],['a30.correction',{column:'t',operation:'divide',value:10,from_record:151}],
 ['a30.correction',{column:'t',operation:'subtract',value:3,from_record:151,basis:'twin'}],['a30.manual',{column:'t',mechanism:'calibration_offset',reason:'gradual_change'}],['a21.lag',{a:'x',b:'y',current_lag:5,reference_lag:0}],
 ['a20.part',{column:'t',outcome:'from_split',record:201}],['a20.part',{column:'t',outcome:'until_split',record:201}],['a20.part',{column:'t',outcome:'throughout',record:201}],
 ['a20.variation',{column:'t',psi:0.3,ceiling:0.3}],['a20.context',{column:'t',departs:true,record:9}],['a20.context',{column:'t',departs:false,record:null}],
 ['a21.relation',{a:'x',b:'y',record:91}],['a21.twin',{sensors:4,agrees:0,departs:0,isolated:null}],['a21.twin',{sensors:4,agrees:2,departs:1,isolated:'x'}],
 ['a21.twin',{sensors:4,agrees:1,departs:2,isolated:null}],['a21.twin',{sensors:4,agrees:3,departs:0,isolated:null}],
 ['a21.outage',{columns:['x','y'],sensors:2,record:5,to:60}],['a28.twin_same',{column:'t'}],['a28.twin_other',{column:'t',columns:['p']}],['a28.twin_together',{columns:['t','p']}]];
const keys=new Set();
for(const [k,p] of samples){
 const out=A.afClaim({text_key:k,params:p});
 assert.ok(out,`${k} is shown`);
 assert.ok(STRINGS[out.key],`${out.key} is translated`);
 for(const name of [...STRINGS[out.key][0].matchAll(/\{(\w+)\}/g)].map(m=>m[1]))assert.ok(name in out.params,`${out.key} gets {${name}}`);
 keys.add(out.key);
}
assert.equal(A.afClaim({text_key:'a24.hypothesis',params:{status:'strange'}}).key,'af.c.a24.open');
assert.equal(A.afClaim({text_key:'a28.ranking',params:{ranking:['hyp-9'],verdict:'single_supported',supported:1}}).key,'af.c.a28.none');
for(const k of ['a03.reason','a04.wave','a35.agent','a20.segments'])assert.equal(A.afClaim({text_key:k}),null);
assert.deepEqual(A.afClaim({text_key:'a20.part',params:{column:'t',outcome:'until_split',record:201}}),{key:'af.c.a20.part.until_split',params:{column:'t',record:201,to:200}});
assert.deepEqual([[0,0,null],[2,1,'x'],[1,2,null],[3,0,null]].map(([agrees,departs,isolated])=>A.afClaim({text_key:'a21.twin',params:{sensors:4,agrees,departs,isolated}}).key.slice(14)),['none','isolated','unclear','agrees']);
assert.equal(A.afClaim({text_key:'a30.correction',params:{operation:'subtract',from_record:151}}).key,'af.c.a30.subtract_from');
assert.equal(A.afClaim({text_key:'a30.correction',params:{operation:'subtract',from_record:151,basis:'level'}}).key,'af.c.a30.subtract_from');
assert.equal(A.afClaim({text_key:'a30.correction',params:{operation:'subtract',from_record:151,basis:'twin'}}).key,'af.c.a30.subtract_twin');
for(const r of ['not_correctable','no_change_point_evidence','change_point_uncertain','gradual_change','not_whole_file','no_power_of_ten','moved_together','estimates_differ'])assert.ok(STRINGS['af.r.'+r],r+' is worded');
assert.deepEqual(A.afClaim({text_key:'a02.plan'}).params,{n:undefined,checks:[]});
// Names, stages, states, reasons and descriptions shown on the page are translated.
for(const [stage,ids] of A.AF_STAGES){
 assert.ok(STRINGS['af.stage.'+stage],`stage ${stage}`);
 for(const id of ids)assert.ok(STRINGS['flow.name.'+id]&&(STRINGS['af.does.'+id]||STRINGS['role.'+id+'.does']),`agent ${id}`);
}
for(const s of ['done','running','unavailable','failed','waiting','not_run'])assert.ok(STRINGS['af.state.'+s]);
for(const r of ['always','first_specialist','baseline_given','time_column_present','knowledge_source_given','observations_exist','baseline_and_observations','a24_selected','accepted_findings','proposals_exist'])
 assert.ok(STRINGS['af.why.'+r],`why ${r}`);
for(const r of ['no_history','not_order_extract','no_log_source','no_cdc_source','no_type_signal','no_second_order_extract','no_failed_agent','no_patch_proposal'])
 assert.ok(STRINGS['af.skip.'+r],`skip ${r}`);
assert.equal(A.afClaim({text_key:'a20.change_point',params:{column:'t',record:9,shape:'step',mean_shift_sd:2.122839}}).params.shift,2.1,'no false precision');
assert.equal(A.afClaim({text_key:'a20.drift',params:{column:'t',total_sd:1.518}}).params.total,1.5);
assert.equal(A.afClaim(claim('a11.volume',{changed:true,current:160,baseline_min:400,baseline_max:400})).key,'af.c.a11.rows_changed.fixed');
assert.equal(A.afClaim(claim('a11.volume',{changed:true,current:160,baseline_min:380,baseline_max:400})).key,'af.c.a11.rows_changed');
// What the agents found, next to the suggested verdict: one sentence per agent and side, the most telling first.
{const ev=A.afEvidence(record),keysOf=list=>list.map(x=>x.id+' '+x.claim.key);
 assert.deepEqual(keysOf(ev.signal),['A28 af.c.a28.single','A20 af.c.a20.column'],'the changed sensor is named, not only counted');
 assert.deepEqual(ev.care,[]);
 const twin=A.afEvidence({agents:[agent('A20','COMPLETED',[claim('a20.variation',{column:'t'}),claim('a20.psi',{column:'t',shifted:true})]),
  agent('A24','COMPLETED',[claim('a24.hypothesis',{hypothesis:'h1',mechanism:'genuine_change',column:'t',status:'supported'})]),
  agent('A28','COMPLETED',[claim('a28.ranking',{ranking:['h1'],verdict:'single_supported',supported:1}),claim('a28.twin_together',{columns:['t']})])]});
 assert.deepEqual([keysOf(twin.signal),keysOf(twin.care)],[['A20 af.c.a20.column'],['A28 af.c.a28.twin.together','A20 af.c.a20.variation']],'a supported process change is no sign of a fault');
 const many=['A08','A11','A12','A15','A17','A19'].map((id,i)=>agent(id,'COMPLETED',[[claim('a08.schema_diff',{status:'DIFF',added:['x'],removed:[]})],[claim('a11.volume',{changed:true,current:1,baseline_min:2,baseline_max:3})],
  [claim('a12.error_markers',{markers:3,columns:['t']})],[claim('a15.watermark',{gaps:1})],[claim('a17.sensor_types',{role_changes:1,columns:['t']})],[claim('a19.completeness',{missing:2,present:1,expected:3})]][i]));
 assert.equal(A.afEvidence({agents:many}).signal.length,A.AF_SIDE_MAX);
 assert.deepEqual([A.afEvidence(null),A.afEvidence({agents:[agent('A10','FAILED')]})],[{signal:[],care:[]},{signal:[],care:[]}]);
 for(const key of [...A.AF_SIGNAL,...A.AF_CARE])assert.ok(STRINGS[key]?.length===2,key);
 assert.equal(A.AF_SIGNAL.filter(k=>A.AF_CARE.includes(k)).length,0,'a finding stands on one side only');}
console.log(`agent workflow verified (${keys.size} sentence kinds).`);
