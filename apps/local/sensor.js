'use strict';
// Sensor analysis (/analyze): a reference sensor file and a new one in, inconsistencies, candidate explanations, an
// advisory model comment and a printable report out. It uses only existing endpoints: /api/profile,
// /api/baselines/save|compare|investigate and /api/agents/run. Findings are fixed-rule differences; candidates are
// "consistent with fixed probes", never a cause; the model comment is advisory and checked by the Judge. The pure core
// is tested in Node (test_sensor.cjs).

if(typeof module!=='undefined'&&typeof incCandidates==='undefined')Object.assign(globalThis,require('./incident.js'));

// ---------- pure core (also used by test_sensor.cjs) ----------
const SA_BASELINE='sensor-analysis',SA_MAX_REFS=5,SA_MAX_BYTES=1000000,SA_AS_OF='2026-01-02T02:40:00';
const SA_EXAMPLES=[{key:'unit',file:'unit_error.csv'},{key:'offset',file:'calibration_offset.csv'},{key:'values',file:'missing_values.csv'},
 {key:'rows',file:'missing_rows.csv'},{key:'healthy',file:'healthy.csv'}];
const SA_POLL_MS=1000,SA_POLL_MAX=120;

// The first problem with the chosen files, as a string key, or null.
function saProblem(refs,current){
 if(!refs||!refs.length)return 'sa.err.noref';
 if(refs.length>SA_MAX_REFS)return 'sa.err.count';
 if(!current)return 'sa.err.nofile';
 if([...refs,current].some(f=>!f.size||f.size>SA_MAX_BYTES))return 'sa.err.size';
 return null;
}
// One block per observation: baseline observations follow comparison.findings in order, profile ones carry no finding.
function saModel(comparison,record){
 const baseline=record.observations.filter(o=>o.source==='baseline');
 const findings=record.observations.map(o=>{
  const mine=record.hypotheses.filter(hp=>hp.explains.includes(o.id));
  return {observation:o,finding:o.source==='baseline'?comparison.findings[baseline.indexOf(o)]||null:null,
   supported:mine.filter(hp=>hp.status==='supported'),open:mine.filter(hp=>hp.status==='open').length,
   genuineOpen:mine.some(hp=>hp.mechanism==='genuine_change'&&hp.status==='open')};
 });
 const state=findings.length?'inconsistent':comparison.not_evaluated.length?'consistent_partial':'consistent';
 return {state,count:findings.length,records:comparison.records,asOf:comparison.as_of,sha:comparison.source_sha256,
  baselineDigest:comparison.baseline_digest,findings,skipped:comparison.not_evaluated};
}
// The advisory comment from an agent run's detail (GET /api/agents/runs/<id>).
function saComment(detail){
 const base={mechanisms:[],verdict:null,agreed:[],modelOnly:[],code:null,runId:detail?.run_id||null};
 if(detail?.state==='running')return {...base,state:'running'};
 if(detail?.state==='error'||!detail?.record)return {...base,state:'error'};
 const model=incCandidates(detail.record,null).model;
 if(!model)return {...base,state:'not_asked'};
 if(!model.mechanisms)return {...base,state:'unavailable',code:model.error};
 return {...base,state:'done',mechanisms:model.mechanisms,verdict:model.verdict,
  agreed:model.compared?.agreed||[],modelOnly:model.compared?.modelOnly||[]};
}
const saCommentKey=comment=>'sa.ai.'+comment.state;
// The page brief's two live answers: keys and raw parameters.
function saBrief(c){
 const out=(hk,hp,nk)=>({happened:{key:hk,params:hp},next:{key:nk,params:{}}});
 if(!c.connected)return out('sa.brief.connect',{},'sa.next.connect');
 if(!c.model)return out('sa.brief.none',{},'sa.next.start');
 if(c.model.state==='inconsistent')return out('sa.brief.found',{n:c.model.count},'sa.next.read');
 return out(c.model.state==='consistent'?'sa.brief.ok':'sa.brief.partial',{},'sa.next.print');
}

if(typeof module!=='undefined')module.exports={SA_BASELINE,SA_MAX_REFS,SA_MAX_BYTES,SA_AS_OF,SA_EXAMPLES,saProblem,saModel,saComment,saCommentKey,saBrief};
