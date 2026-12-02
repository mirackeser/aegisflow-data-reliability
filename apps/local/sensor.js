'use strict';
// Sensor analysis (/analyze): a reference sensor file and a new one in, inconsistencies, candidate explanations, an
// advisory model comment and a printable report out. It uses only existing endpoints: /api/profile,
// /api/baselines/save|compare|investigate and /api/agents/run. Findings are fixed-rule differences; candidates are
// "consistent with fixed probes", never a cause; the model comment is advisory and checked by the Judge. The pure core
// is tested in Node (test_sensor.cjs).

if(typeof module!=='undefined'&&typeof incCandidates==='undefined')Object.assign(globalThis,require('./incident.js'));

// ---------- pure core (also used by test_sensor.cjs) ----------
const SA_BASELINE='_analysis',SA_MAX_REFS=5,SA_MAX_BYTES=1000000,SA_AS_OF='2026-01-02T02:40:00';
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
// The advisory comment from an agent run's detail (GET /api/agents/runs/<id>). With ``expect`` ({sha, baselineDigest,
// asOf} of the shown analysis) a run on other inputs, e.g. after another analysis replaced the reference, is 'changed'.
function saComment(detail,expect=null){
 const base={mechanisms:[],verdict:null,agreed:[],modelOnly:[],code:null,runId:detail?.run_id||null};
 const input=detail?.input;
 if(expect&&(!input||input.sha256!==expect.sha||input.baseline_digest!==expect.baselineDigest||(input.as_of??null)!==(expect.asOf??null)))
  return {...base,state:'changed'};
 if(detail?.state==='running')return {...base,state:'running'};
 if(detail?.state==='error'||!detail?.record)return {...base,state:'error'};
 const a23=(detail.record.agents||[]).find(a=>a.agent_id==='A23')?.result||null;
 if(!a23||(a23.status==='SKIPPED'&&a23.error_code==='NOT_SELECTED'))return {...base,state:'not_asked'};
 if(a23.status==='SKIPPED')return {...base,state:'unavailable',code:a23.error_code};
 const model=incCandidates(detail.record,null).model;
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

// ---------- drawing data (pure): the charts read the uploaded files in the browser, nothing is sent again ----------
// RFC 4180 CSV: quoted cells, doubled quotes, CRLF and a leading byte-order mark; blank lines are skipped.
function saParseCsv(text){
 const src=String(text).replace(/^﻿/,''),records=[];
 let row=[],cell='',quoted=false,touched=false;
 const end=()=>{if(touched||row.length){row.push(cell);records.push(row);}row=[];cell='';touched=false;};
 for(let i=0;i<src.length;i++){
  const ch=src[i];
  if(quoted){if(ch!=='"')cell+=ch;else if(src[i+1]==='"'){cell+='"';i++;}else quoted=false;}
  else if(ch==='"'){quoted=true;touched=true;}
  else if(ch===','){row.push(cell);cell='';touched=true;}
  else if(ch==='\n'||ch==='\r'){if(ch==='\r'&&src[i+1]==='\n')i++;end();}
  else{cell+=ch;touched=true;}
 }
 end();
 return {header:records[0]||[],rows:records.slice(1)};
}
// One column as numbers: a blank cell is empty (its index is kept), a non-numeric cell is null but not empty.
function saColumn(table,name){
 let k=table.header.indexOf(name);
 if(k<0)k=table.header.findIndex(n=>n.trim()===name);
 if(k<0)return null;
 const values=[],empties=[];
 table.rows.forEach((row,i)=>{
  const cell=(row[k]??'').trim();
  if(!cell){empties.push(i);values.push(null);return;}
  const v=Number(cell);values.push(Number.isFinite(v)?v:null);
 });
 return {values,empties};
}
// Mean and population standard deviation over the numeric values.
function saStats(values){
 const xs=values.filter(v=>v!==null&&Number.isFinite(v));
 if(!xs.length)return {n:0,mean:null,sd:null};
 const mean=xs.reduce((a,b)=>a+b,0)/xs.length;
 return {n:xs.length,mean,sd:Math.sqrt(xs.reduce((a,b)=>a+(b-mean)**2,0)/xs.length)};
}
// At most ``max`` points: each bucket keeps its lowest and highest value, so a single spike is never drawn away.
function saDownsample(values,max=600){
 const points=values.map((v,i)=>({i,v})).filter(p=>p.v!==null&&Number.isFinite(p.v));
 if(points.length<=max)return points;
 const buckets=Math.max(1,Math.floor(max/2)),size=Math.ceil(points.length/buckets),out=[];
 for(let s=0;s<points.length;s+=size){
  const part=points.slice(s,s+size);
  let lo=part[0],hi=part[0];
  for(const p of part){if(p.v<lo.v)lo=p;if(p.v>hi.v)hi=p;}
  out.push(...(lo===hi?[lo]:lo.i<hi.i?[lo,hi]:[hi,lo]));
 }
 return out;
}
// A one-line, plain-language headline for a finding (or a profile observation): a key and raw parameters.
function saHeadline(finding,observation=null){
 if(!finding)return {key:'sa.h.profile.'+observation.check,params:{column:observation.column}};
 const column=finding.column,d=finding.detail||{};
 switch(finding.check){
  case 'distribution_shift':{
   const {baseline_mean:bm,current_mean:cm,baseline_sd:bs,current_sd:cs}=d;
   if(bm&&cm&&bm*cm>0&&Math.abs(Math.log10(cm/bm))>=0.9)
    return cm>bm?{key:'sa.h.scale',params:{column,r:String(Math.round(cm/bm))}}:{key:'sa.h.scale_down',params:{column,r:String(Math.round(bm/cm))}};
   if(bs>0){
    const k=Math.abs(cm-bm)/bs;
    if(k>=0.5)return {key:cm>bm?'sa.h.shift_up':'sa.h.shift_down',params:{column,k:k.toFixed(1)}};
    if(cs/bs>=1.5)return {key:'sa.h.wider',params:{column}};
    if(cs/bs<=0.8)return {key:'sa.h.narrower',params:{column}};
   }
   return {key:'sa.h.shift',params:{column}};
  }
  case 'empty_rate_change':return {key:'sa.h.empty',params:{column,a:d.baseline,b:d.current}};
  case 'volume_change':return {key:d.direction==='drop'?'sa.h.rows_drop':'sa.h.rows_increase',params:{n:d.current,lo:d.baseline_min,hi:d.baseline_max}};
  case 'sampling_interval_change':return {key:'sa.h.interval',params:{column,a:d.baseline_seconds,b:d.current_seconds}};
  case 'freshness':return {key:'sa.h.late',params:{column,lag:d.lag_seconds,sla:d.sla_seconds}};
  case 'column_missing':return {key:'sa.h.missing',params:{column}};
  case 'column_added':return {key:'sa.h.added',params:{column}};
  case 'role_change':return {key:'sa.h.role',params:{column,a:d.baseline,b:d.current}};
  default:return {key:'sa.h.other',params:{column}};
 }
}
// The health matrix: per column its schema, empty-rate and distribution checks, and the three file-level checks.
// A cell is ok, changed, skipped (with the engine's reason) or na (the check does not apply to that column).
function saHealth(comparison,refHeader,curHeader){
 const found=(check,column)=>comparison.findings.find(f=>f.check===check&&(column===undefined||f.column===column));
 const skipped=(check,column)=>comparison.not_evaluated.find(n=>n.check===check&&(column===undefined||n.column===column));
 const psi=comparison.measurements?.psi||{},cell=(state,reason)=>reason?{state,reason}:{state};
 const columns=[...refHeader,...curHeader.filter(n=>!refHeader.includes(n))].map(name=>{
  const schemaFinding=['column_missing','column_added','role_change'].map(check=>found(check,name)).find(Boolean);
  const schema=schemaFinding?cell('changed',schemaFinding.check):cell('ok');
  if(!refHeader.includes(name)||!curHeader.includes(name))return {name,schema,empty:cell('na'),distribution:cell('na')};
  const skip=skipped('distribution_shift',name);
  return {name,schema,empty:cell(found('empty_rate_change',name)?'changed':'ok'),
   distribution:found('distribution_shift',name)?cell('changed'):skip?cell('skipped',skip.reason):name in psi?cell('ok'):cell('na')};
 });
 const fileCell=check=>{const skip=skipped(check);return found(check)?cell('changed'):skip?cell('skipped',skip.reason):cell('ok');};
 const file={volume:fileCell('volume_change'),sampling:fileCell('sampling_interval_change'),freshness:fileCell('freshness')};
 const counts={ok:0,changed:0,skipped:0};
 for(const c of columns.flatMap(c=>[c.schema,c.empty,c.distribution]).concat(Object.values(file)))if(c.state in counts)counts[c.state]++;
 return {columns,file,counts};
}
// The five-step strip at the top of the page.
const SA_STEPS=['files','compare','explain','ai','report'];
function saSteps({busy=false,result=null,ai=null}={}){
 const waiting=ai&&(ai.state==='running'||ai.state==='busy');
 const at=result?(waiting?3:4):busy?1:0;
 return SA_STEPS.map((key,i)=>({key,state:i<at?'done':i===at?'active':'todo'}));
}

if(typeof module!=='undefined')module.exports={SA_BASELINE,SA_MAX_REFS,SA_MAX_BYTES,SA_AS_OF,SA_EXAMPLES,SA_STEPS,saProblem,saModel,saComment,saCommentKey,saBrief,
 saParseCsv,saColumn,saStats,saDownsample,saHeadline,saHealth,saSteps};

// ---------- browser page ----------
// File inputs are created once and re-attached on every paint, so a repaint never drops the chosen files.
let saRefs=[],saFile=null,saAsOf='',saBusy=false,saError='',saResult=null,saAi=null,saSeq=0,saInputs=null,saPrinted=null;

function saFields(){
 if(saInputs)return saInputs;
 const refs=h('input',{type:'file',id:'sa-refs',accept:'.csv,text/csv',multiple:true});
 const file=h('input',{type:'file',id:'sa-file',accept:'.csv,text/csv'});
 const asOf=h('input',{type:'datetime-local',id:'sa-asof',step:'1'});
 refs.onchange=()=>{saRefs=[...refs.files];saChanged();};
 file.onchange=()=>{saFile=file.files[0]||null;saChanged();};
 asOf.onchange=()=>{saAsOf=asOf.value;saChanged();};
 saInputs={refs,file,asOf};return saInputs;
}
// New inputs make any shown result (and any pending answer) stale.
function saChanged(){saSeq++;saBusy=false;saError='';saResult=null;saAi=null;render();}
const saSleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));

async function saAnalyse(refs,file,asOf,example=null){
 if(saBusy||!requireSession())return;
 const problem=saProblem(refs,file);
 if(problem){saError=t(problem);saResult=null;saAi=null;render();document.getElementById('sa-error')?.focus();return;}
 const seq=++saSeq;saBusy=true;saError='';saResult=null;saAi=null;render();
 let result=null,error='';
 try{
  const references_b64=await Promise.all(refs.map(blBase64)),csv_b64=await blBase64(file);
  const saved=await request('/api/baselines/save','POST',JSON.stringify({name:SA_BASELINE,references_b64,analysis:true}),JSON_HEADERS);
  const body={name:SA_BASELINE,csv_b64};
  // Time-zone-aware data gets the entered local time as a UTC instant; naive data gets the wall-clock value as typed.
  if(asOf)body.as_of=saved.time_aware===true&&!Number.isNaN(new Date(asOf).getTime())?new Date(asOf).toISOString().replace(/\.\d{3}Z$/,'Z'):asOf;
  const [comparison,investigation,profile]=await Promise.all([
   request('/api/baselines/compare','POST',JSON.stringify(body),JSON_HEADERS),
   request('/api/baselines/investigate','POST',JSON.stringify(body),JSON_HEADERS),
   request('/api/profile','POST',await file.arrayBuffer(),{'Content-Type':'text/csv'})]);
  const record=investigation.investigation;
  // Another analysis (this tab's older one, or another tab) can replace the slot between the save and the compare.
  if(comparison.baseline_digest!==saved.digest)throw new Error(t('sa.err.changed'));
  if(!hyMatches(record,comparison))throw new Error(t('hy.err.changed'));
  result={model:saModel(comparison,record),record,profile,body,example,refNames:refs.map(f=>f.name),fileName:file.name};
 }catch(failure){error=failure.message;}
 if(seq!==saSeq)return;
 saBusy=false;saResult=result;saError=error;
 saAi=result?{state:result.model.state==='inconsistent'?'running':'not_asked'}:null;
 render();
 document.getElementById(result?'sa-verdict':'sa-error')?.focus();
 if(result?.model.state==='inconsistent')saAsk(seq);
}
// The comment panel alone is repainted while the model works, so focus elsewhere on the page is kept.
function saPaintAi(){
 const old=document.getElementById('sa-ai');
 if(!old)return;
 const fresh=saComments();
 old.replaceChildren(...fresh.childNodes);
 if(fresh.hasAttribute('aria-busy'))old.setAttribute('aria-busy','true');else old.removeAttribute('aria-busy');
}
function saSetAi(comment){
 const changed=JSON.stringify(comment)!==JSON.stringify(saAi);
 saAi=comment;
 if(changed)saPaintAi();
}
// The advisory comment: one agent run on the same files. An earlier run (for files since replaced) may still hold the
// runtime: the start waits for it at most SA_POLL_MAX seconds, and the answer is then polled for its own SA_POLL_MAX
// seconds. ``runId`` resumes polling a run already started. Only one loop runs per analysis.
let saAsking=0;
async function saAsk(seq,runId=null){
 if(saAsking===seq||seq!==saSeq)return;
 saAsking=seq;
 const r=saResult,expect={sha:r.model.sha,baselineDigest:r.model.baselineDigest,asOf:r.body.as_of??null};
 let comment=null;
 try{
  for(let i=0;i<SA_POLL_MAX&&!runId;i++){
   try{({run_id:runId}=await request('/api/agents/run','POST',JSON.stringify({csv_b64:r.body.csv_b64,baseline:SA_BASELINE,as_of:r.body.as_of,name:r.fileName}),JSON_HEADERS));}
   catch(failure){
    if(failure.status!==409)throw failure;
    if(seq!==saSeq)return;
    saSetAi({state:'busy'});await saSleep(SA_POLL_MS);
   }
   if(seq!==saSeq)return;
  }
  if(!runId)comment={state:'busy_end'};
  else{
   saSetAi({state:'running',runId});
   comment={state:'timeout',runId};
   for(let i=0;i<SA_POLL_MAX;i++){
    await saSleep(SA_POLL_MS);
    if(seq!==saSeq)return;
    const detail=await request('/api/agents/runs/'+encodeURIComponent(runId));
    if(seq!==saSeq)return;
    const now=saComment(detail,expect);
    if(now.state!=='running'){comment=now;break;}
   }
  }
 }catch(failure){comment={state:'error',runId};}
 finally{if(saAsking===seq)saAsking=0;}
 if(seq!==saSeq)return;
 saSetAi(comment);
}
async function saExample(example){
 if(saBusy||!requireSession())return;
 saChanged();
 try{
  const load=async name=>{const response=await fetch('/examples/'+name,{cache:'no-store'});if(!response.ok)throw new Error();
   return new File([await response.blob()],name,{type:'text/csv'});};
  const [reference,file]=await Promise.all([load('reference.csv'),load(example.file)]);
  await saAnalyse([reference],file,SA_AS_OF,example.key);
 }catch{saError=t('sa.err.example');render();}
}

// ---------- drawing ----------
function saFilesPanel(){
 const f=saFields(),field=(input,label,extra)=>h('div',{class:'bl-field'},h('label',{for:input.id,text:t(label)}),input,extra||null);
 return h('section',{class:'panel sa-files','aria-labelledby':'sa-files-title'},
  h('div',{class:'panel-heading'},h('h2',{id:'sa-files-title',text:t('sa.files.title')})),
  h('div',{class:'sa-inputs'},field(f.refs,'sa.ref.label'),field(f.file,'sa.new.label'),
   field(f.asOf,'sa.asof.label',h('small',{text:t('sa.asof.x')}))),
  h('div',{class:'button-row'},h('button',{type:'button',class:'primary',id:'sa-run',disabled:saBusy,onclick:()=>saAnalyse(saRefs,saFile,saAsOf)},t(saBusy?'sa.busy':'sa.run'))),
  saError?h('p',{class:'hint bad',id:'sa-error',role:'alert',tabindex:'-1',text:saError}):null,
  h('div',{class:'sa-examples'},h('h3',{text:t('sa.examples.title')}),h('p',{class:'hint',text:t('sa.examples.x')}),
   h('div',{class:'button-row'},SA_EXAMPLES.map(e=>h('button',{type:'button',class:'secondary','data-example':e.key,disabled:saBusy,onclick:()=>saExample(e)},t('sa.ex.'+e.key))))));
}
const SA_TONE={inconsistent:'warn',consistent:'ok',consistent_partial:'info'};
function saVerdict(r){
 const m=r.model;
 return h('section',{class:'panel sa-verdict '+m.state,id:'sa-verdict',tabindex:'-1','aria-labelledby':'sa-verdict-title'},
  h('div',{class:'panel-heading'},h('h2',{id:'sa-verdict-title',text:t('sa.verdict.'+m.state,{n:N(m.count)})}),
   h('div',{class:'sa-chips'},r.example?chip(t('sa.example.tag'),'info'):null,chip(t('bl.state.'+(m.state==='inconsistent'?'changed':'ok')),SA_TONE[m.state]))),
  h('p',{text:t('sa.chosen',{ref:r.refNames.join(', '),file:r.fileName})}),
  h('p',{class:'hint',text:t('sa.summary',{file:r.fileName,n:N(m.records),asof:m.asOf||t('sa.asof.none')})}),
  h('dl',{class:'sa-ids'},h('dt',{text:t('sa.report.sha')}),h('dd',{},h('code',{text:m.sha})),
   h('dt',{text:t('sa.report.baseline')}),h('dd',{},h('code',{text:m.baselineDigest}))));
}
function saFinding(item,i,rec,byId,obsById){
 const o=item.observation,name=o.source==='baseline'?t('bl.check.'+o.check):tt('pf.check.'+o.check,t('hy.check.'+o.check));
 const detail=item.finding?blDetail(item.finding):tt('pf.explain.'+o.check,'');
 return h('li',{class:'sa-finding'},
  h('div',{class:'sa-finding-head'},h('span',{class:'sa-n',text:t('sa.finding.n',{n:N(i+1)})}),h('h3',{},name,o.column?h('code',{text:o.column}):null)),
  detail?h('p',{class:'hint',text:detail}):null,
  h('h4',{text:t('sa.cand.title')}),
  item.supported.length?h('ol',{class:'hy-cards'},item.supported.map(hp=>hyCard(hp,rec,byId,obsById))):h('p',{class:'sa-none',text:t('sa.cand.none')}),
  item.open?h('p',{class:'hy-meta',text:t('sa.cand.open',{n:N(item.open)})}):null,
  item.genuineOpen&&item.supported.length?h('p',{class:'hy-genuine'},hyIcon('open'),h('span',{text:t('hy.genuine')})):null);
}
function saFindings(r){
 const rec=r.record,byId=Object.fromEntries(rec.hypotheses.map(hp=>[hp.id,hp])),obsById=Object.fromEntries(rec.observations.map(o=>[o.id,o]));
 return h('section',{class:'panel','aria-labelledby':'sa-findings-title'},h('div',{class:'panel-heading'},h('h2',{id:'sa-findings-title',text:t('sa.findings.title')}),chip(N(r.model.count),'warn')),
  h('ol',{class:'sa-finding-list'},r.model.findings.map((item,i)=>saFinding(item,i,rec,byId,obsById))));
}
function saComments(){
 const c=saAi||{state:'running'},list=items=>items.length?items.map(m=>t('hy.mech.'+m)).join(', '):t('sa.ai.none');
 return h('section',{class:'panel sa-ai',id:'sa-ai','aria-labelledby':'sa-ai-title','aria-busy':c.state==='running'||c.state==='busy'?'true':null},
  h('div',{class:'panel-heading'},h('h2',{id:'sa-ai-title',text:t('sa.ai.title')}),chip(t('flow.verdict.advisory'),'info')),
  h('p',{class:'hint',text:t('sa.ai.x')}),
  h('p',{class:'sa-ai-state',role:'status',text:t(saCommentKey(c),{code:c.code?tt('flow.code.'+c.code,c.code):''})}),
  c.state==='done'?[h('ol',{class:'sa-ai-list'},c.mechanisms.map(m=>h('li',{text:t('hy.mech.'+m)}))),
   h('p',{class:'hy-meta',text:t('sa.ai.verdict',{verdict:t('flow.verdict.'+(c.verdict||'none'))})}),
   h('p',{class:'hy-meta',text:t('sa.ai.agreed',{list:list(c.agreed)})}),
   h('p',{class:'hy-meta',text:t('sa.ai.only',{list:list(c.modelOnly)})})]:null,
  c.state==='timeout'&&c.runId?h('div',{class:'button-row sa-noprint'},h('button',{type:'button',class:'secondary',onclick:()=>saAsk(saSeq,c.runId)},t('sa.ai.wait'))):null,
  c.state==='busy_end'||c.state==='error'||c.state==='unavailable'?h('div',{class:'button-row sa-noprint'},h('button',{type:'button',class:'secondary',onclick:()=>saAsk(saSeq)},t('sa.ai.retry'))):null,
  c.runId?h('p',{class:'sa-noprint'},h('a',{href:'/flow?run='+encodeURIComponent(c.runId),class:'text-link',onclick:e=>ccOpenRun(e,c.runId)},t('sa.ai.open'))):null);
}
function saSkipped(r){
 if(!r.model.skipped.length)return null;
 return h('section',{class:'panel','aria-labelledby':'sa-skipped-title'},h('div',{class:'panel-heading'},h('h2',{id:'sa-skipped-title',text:t('sa.skipped.title')}),chip(N(r.model.skipped.length),'muted')),
  h('ul',{class:'bl-list'},r.model.skipped.map(n=>h('li',{},blIcon('skipped'),h('div',{},h('strong',{text:t('bl.check.'+n.check)}),n.column?h('code',{text:n.column}):null,h('p',{class:'hint',text:blReason(n)}))))));
}
function saLimits(){
 return h('section',{class:'panel sa-limits','aria-labelledby':'sa-limits-title'},h('h2',{id:'sa-limits-title',text:t('sa.limits.title')}),h('p',{class:'hint',text:t('sa.limits.x')}));
}
function saPrint(){saPrinted=new Date().toISOString();render();window.print();}
function renderSensor(){
 const root=$('screen-analyze'),r=saResult;
 $('page-actions').replaceChildren(...(r&&connected?[h('button',{type:'button',class:'primary',id:'sa-print',onclick:saPrint},t('sa.print'))]:[]));
 if(!connected){root.replaceChildren(saFilesPanel(),h('section',{class:'panel'},empty('evidence.connect.t','evidence.connect.x')),saLimits());return;}
 root.replaceChildren(...[
  h('header',{class:'sa-print-head'},h('h1',{text:t('sa.report.title')}),h('p',{text:t('sa.report.generated',{at:when(saPrinted||new Date().toISOString())})})),
  saFilesPanel(),
  r?saVerdict(r):null,
  r&&r.model.count?saFindings(r):null,
  r?saComments():null,
  r?saSkipped(r):null,
  r?profilePanel(r.profile):null,
  saLimits()].filter(Boolean));
}
