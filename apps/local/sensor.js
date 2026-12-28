'use strict';
// Sensor analysis (/analyze): a reference sensor file and a new one in, inconsistencies, candidate explanations, an
// advisory model comment, the agent workflow and a printable report out. Files are first brought to plain CSV by
// /api/convert (Excel, semicolons, decimal commas); then /api/profile, /api/baselines/save|compare|investigate and
// /api/agents/run. Every finished analysis is saved (/api/analyses/save) for the history page. Findings are fixed-rule differences; candidates are
// "consistent with fixed probes", never a cause; the model comment is advisory and checked by the Judge. The pure core
// is tested in Node (test_sensor.cjs).

if(typeof module!=='undefined'&&typeof incCandidates==='undefined')Object.assign(globalThis,require('./incident.js'));

// ---------- pure core (also used by test_sensor.cjs) ----------
const SA_BASELINE='_analysis',SA_MAX_REFS=5,SA_MAX_BYTES=5000000,SA_AS_OF='2026-01-02T02:40:00';
// The engine's limits per file, shown under the drop zones (profiling.MAX_ROWS, MAX_COLUMNS, MAX_BYTES and
// tabular.MAX_INPUT_BYTES; a test keeps them equal).
const SA_LIMITS={rows:100000,columns:40,csvBytes:5000000,fileBytes:SA_MAX_BYTES};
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
// Problems inside the new file that need no reference: the profile's findings (a wrong-type value, an isolated jump,
// timestamps out of order...), readings outside a sensor's physical limits and broken process rules from the sensor
// dictionary. They count in
// the verdict like the differences from the reference, so a clean comparison can never hide a broken file. Profile
// checks the investigation already turned into observations (SA_OBSERVED) are not counted twice, nor an empty-value
// finding on a column whose empty share the comparison already flagged.
const SA_OBSERVED=['flatline','duplicate_rows','timestamp_duplicate'];
// Spikes and level shifts are judged against the reference: real hourly data has rush hours and weather fronts, so a
// column counts only when the new file has them clearly more often (more than twice the reference rate, plus 0.2% of
// the records) or clearly larger (the biggest more than SA_PEAK times the reference's biggest; none in the reference
// means any is larger). Rates are per record and peaks in the column's units, the highest over the reference files.
// Views saved before peaks were measured have no ``_peaks`` mark and are judged by rate alone, as when they were saved.
// Uneven time steps are judged the same way: a logger that is irregular in the references too is not a new problem.
const SA_RELATIVE=['outlier','level_shift','timestamp_irregular'],SA_PEAK=2;
// A spike or level shift larger than the reference column's whole observed range is a problem. Measured on UCI Air
// Quality at normal (26 fortnight pairs): unmodified groups reach at most 0.94 (spikes) and 1.55 (one level shift, the
// rest at most 0.96); planted +10 SD spikes are at least 1.12 and the jumps of planted ×10 unit errors at least 2.97.
const SA_SEVERE=1;
function saRefRates(refProfiles){
 const rates={_peaks:true,_ranges:true};
 // Each numeric column's observed range over all reference files together (highest − lowest), as the page's text says. The
 // widest single file is not enough: files recorded at different levels cover more together.
 const seen=new Map();
 for(const p of refProfiles||[])for(const c of p.columns||[])if(c.role==='numeric'&&typeof c.min==='number'&&typeof c.max==='number'){
  const [lo,hi]=seen.get(c.name)||[c.min,c.max];seen.set(c.name,[Math.min(lo,c.min),Math.max(hi,c.max)]);}
 for(const [name,[lo,hi]] of seen)rates['range|'+name]=hi-lo;
 for(const p of refProfiles||[])for(const f of p.findings||[])if(SA_RELATIVE.includes(f.check)&&p.records){
  const key=f.check+'|'+f.column;
  if(f.count/p.records>=(rates[key]||0)){rates['count|'+key]=f.count;rates['records|'+key]=p.records;}
  rates[key]=Math.max(rates[key]||0,f.count/p.records);
  rates['peak|'+key]=Math.max(rates['peak|'+key]||0,Number(f.detail?.peak)||0);}
 return rates;
}
function saUsual(f,records,refRates){
 if(!refRates||!SA_RELATIVE.includes(f.check)||!(records>0)||saSevere(f,refRates))return false; // larger than the reference's whole range: never "usual"
 const key=f.check+'|'+f.column;
 if(f.count/records>2*(refRates[key]||0)+0.002)return false;
 return !(refRates._peaks&&typeof f.detail?.peak==='number')||f.detail.peak<=SA_PEAK*(refRates['peak|'+key]||0);
}
// Columns where the reference itself has spikes or level shifts: shown under the verdict, because a reference with
// faults would hide the same faults in the new file.
const saDirtyRef=refRates=>[...new Set(Object.keys(refRates||{}).filter(k=>k.split('|')[0]!=='timestamp_irregular'&&SA_RELATIVE.includes(k.split('|')[0])).map(k=>k.split('|')[1]))];
// The dirty-reference line, when the not-counted list (which already asks to check the reference) is not shown.
const saDirtyShown=m=>m.usual?.length?[]:saDirtyRef(m.refRates);
// How large a spike or level-shift group's biggest jump is against the reference column's whole observed range
// (max − min), or null when either is unknown (views saved before ranges were kept). Above SA_SEVERE the group is a
// problem, not a change to review: such a jump cannot come from the variation the reference showed.
function saSeverity(f,refRates){
 const peak=f.detail?.peak,range=refRates?.['range|'+f.column];
 if(!refRates?._ranges||typeof peak!=='number'||typeof range!=='number')return null;
 return range>0?peak/range:peak>0?Infinity:0;
}
const saSevere=(f,refRates)=>SA_RELATIVE.includes(f.check)&&(saSeverity(f,refRates)??0)>SA_SEVERE;
// The same rule for a distribution shift: how far the column's mean moved against the reference column's whole
// observed range, or null when either is unknown. Measured on UCI at normal (26 fortnight pairs): the 132 unmodified
// shifts reach at most 0.96; the shifts of planted ×10 unit errors at least 1.03. Swapped or halved columns go far above.
function saShiftSeverity(finding,refRates){
 const d=finding?.detail,range=refRates?.['range|'+finding?.column];
 if(!refRates?._ranges||typeof d?.current_mean!=='number'||typeof d?.baseline_mean!=='number'||typeof range!=='number')return null;
 const shift=Math.abs(d.current_mean-d.baseline_mean);
 return range>0?shift/range:shift>0?Infinity:0;
}
const saShiftSevere=(finding,refRates)=>finding?.check==='distribution_shift'&&(saShiftSeverity(finding,refRates)??0)>SA_SEVERE;
function saInFile(record,profile,limitHits=[],refRates=null){
 const flagged=new Set(record.observations.filter(o=>o.check==='empty_rate_change').map(o=>o.column));
 const fromProfile=(profile?.findings||[]).filter(f=>!SA_OBSERVED.includes(f.check)&&!(f.check==='empty_rate'&&flagged.has(f.column))&&!saUsual(f,profile.records,refRates))
  .map(f=>({check:f.check,column:f.column,count:f.count,records:(f.records||[]).slice(0,20),detail:f.detail||{},severe:saSevere(f,refRates)}));
 return [...fromProfile,...limitHits];
}
// Readings outside a sensor's physical limits ({column: {min, max}} in the sensor dictionary), per column.
function saLimitHits(table,labels){
 const out=[];
 for(const [column,entry] of Object.entries(labels||{})){
  const lo=typeof entry?.min==='number'?entry.min:null,hi=typeof entry?.max==='number'?entry.max:null;
  const i=table.header.findIndex(n=>n.trim()===column);
  if(i<0||(lo===null&&hi===null))continue;
  const records=[];let low=null,high=null;
  table.rows.forEach((row,r)=>{
   const v=Number(String(row[i]??'').trim());
   if(String(row[i]??'').trim()===''||!Number.isFinite(v))return;
   if((lo!==null&&v<lo)||(hi!==null&&v>hi)){records.push(r+1);low=low===null?v:Math.min(low,v);high=high===null?v:Math.max(high,v);}
  });
  if(records.length)out.push({check:'physical_limit',column,count:records.length,records:records.slice(0,20),detail:{min:lo,max:hi,low,high}});
 }
 return out;
}
// The declared process rules (relations.py) the new file breaks: a person stated them, so a broken one is a problem like a
// reading outside a physical limit. A rule the references break too is not counted: then the rule itself needs a review,
// and the relation evidence says so. ``detail`` keeps the finding, which carries the rule and its numbers.
function saRuleHits(relations){
 return (relations?.findings||[]).filter(f=>['physical','temporal','declared_relationship'].includes(f.category)&&!(f.references_broken>0)&&f.references_agree!==false)
  .map(f=>({check:'process_rule',column:f.sensor,count:f.broken??f.intervals.length,records:(f.records||(f.steps||[]).map(s=>s.record)).slice(0,20),detail:f}));
}
// The expected sampling interval of a time column ({column: {interval}} in seconds, in the sensor dictionary). When the
// file's typical step between readings (the median of the positive steps) is more than SA_INTERVAL_TOL away from it,
// the file is a problem: the logger runs at another rate than the sensor card says, even when the reference ran at the
// same wrong rate and the comparison sees no change. Steps that are off are counted and the first are listed.
const SA_INTERVAL_TOL=0.1;
const saTimeColumns=profile=>(profile?.columns||[]).filter(c=>c.role==='timestamp').map(c=>c.name);
function saIntervalHits(table,labels,timeColumns){
 const out=[];
 for(const column of timeColumns||[]){
  const expected=labels?.[column]?.interval,i=table.header.findIndex(n=>n.trim()===column);
  if(typeof expected!=='number'||!(expected>0)||i<0)continue;
  const steps=[];let prev=null;
  table.rows.forEach((row,r)=>{
   const text=String(row[i]??'').trim(),ms=text?Date.parse(text):NaN;
   if(Number.isNaN(ms))return;
   if(prev!==null&&ms>prev)steps.push({seconds:(ms-prev)/1000,record:r+1});
   prev=ms;
  });
  if(steps.length<2)continue;
  const sorted=steps.map(x=>x.seconds).sort((a,b)=>a-b),n=sorted.length,median=n%2?sorted[(n-1)/2]:(sorted[n/2-1]+sorted[n/2])/2;
  if(Math.abs(median-expected)<=SA_INTERVAL_TOL*expected)continue;
  const off=steps.filter(x=>Math.abs(x.seconds-expected)>SA_INTERVAL_TOL*expected);
  out.push({check:'expected_interval',column,count:off.length,records:off.slice(0,20).map(x=>x.record),detail:{expected,median,steps:n}});
 }
 return out;
}
// The sentence under the verdict title. A clean verdict with spikes left uncounted must not say no check found anything.
// Only changes to review: the sentence says no definite check failed, in the title's words, never "problems".
const saOnlyChanges=m=>m.state==='inconsistent'&&!m.problems&&m.changes>0;
const saVerdictKey=m=>saOnlyChanges(m)?'sa.verdict.changes.x':'sa.verdict.'+m.state+(m.state!=='inconsistent'&&m.usual?.length?'.usual':'')+'.x';
// The one sentence "what to do next": for the first problem shown, else for a clean result (with or without skipped
// checks). Each is a fixed key per check (sa.do.*); nothing is inferred about the cause.
const SA_DO=['column_missing','column_added','role_change','sampling_interval_change','volume_change','freshness','empty_rate_change',
 'distribution_shift','empty_rate','type_mismatch','duplicate_rows','constant_column','outlier','level_shift','flatline','timestamp_duplicate',
 'timestamp_out_of_order','timestamp_gap','timestamp_irregular','timestamp_mixed_timezone','physical_limit','expected_interval','process_rule'];
function saNextAction(model,segmentOnly=[]){
 // A definite problem comes first; a change to review only when there is none.
 const cards=[...model.findings,...model.inFile],pick=cards.find(c=>!saIsChange(c))||cards[0];
 const first=pick?.observation?.check||pick?.check||null;
 if(first==='flatline'&&pick.code)return 'sa.do.flatline_code';
 if(first)return SA_DO.includes(first)?'sa.do.'+first:'sa.do.other';
 if(segmentOnly.length)return 'sa.do.segments';
 return model.state==='consistent_partial'?'sa.do.clean_partial':'sa.do.clean';
}
// One block per observation: baseline observations follow comparison.findings in order, profile ones carry no finding.
// One problem seen by several checks (e.g. eight negative flow readings: flatline, level shift and below the minimum)
// is one card and counts once: an in-file problem on the same column whose records mostly (half of the smaller set)
// match an earlier card is folded into that card's ``also`` list.
function saGroup(findings,inFile,profile){
 const recs=o=>new Set(o.source==='profile'?((profile?.findings||[]).find(f=>f.check===o.check&&f.column===o.column)?.records||[]):[]);
 // A level shift names the first record after a jump, which can sit just outside a flatline run: a neighbour counts.
 const near=(r,set)=>set.has(r)||set.has(r-1)||set.has(r+1);
 const same=(a,b)=>{if(!a.size||!b.size)return false;const [x,y]=a.size<=b.size?[a,b]:[b,a];let n=0;for(const r of x)if(near(r,y))n++;return n*2>=x.size;};
 const hosts=findings.map(f=>{f.also=[];return {column:f.observation.column,set:recs(f.observation),item:f};});
 const kept=[];
 // A constant column lists no records: it covers every record of the file.
 const every=()=>new Set(Array.from({length:profile?.records||0},(_,i)=>i+1));
 for(const p of inFile){
  const set=p.check==='constant_column'&&!p.records.length?every():new Set(p.records),host=hosts.find(c=>c.column&&c.column===p.column&&same(c.set,set));
  if(host){host.item.also.push(p.check);if(p.severe)host.item.severe=true;continue;}
  const item={...p,also:[]};kept.push(item);hosts.push({column:p.column,set,item});
 }
 return kept;
}
// Two groups on the result page. "Problems" are definite: missing or wrong-type values, repeated records, values out of
// limits, a stuck or constant sensor, columns or rows that changed. "Changes to review" are statistical: a shifted
// distribution, a level shift or spikes. On unmodified real data (UCI, 26 fortnight pairs) these made 286 of 368 cards.
// A change card stays a problem when the same records also break a definite check, when a fixed probe supports a
// fault mechanism for it (e.g. a unit change), or when it is larger than the reference column's whole observed range
// (the biggest jump, or for a distribution shift the move of the mean). Nothing is dropped: both groups are counted.
// ``within`` (saWithin) marks a shift that the references show among themselves too: a change to review.
const SA_CHANGES=['distribution_shift','level_shift','outlier'];
function saIsChange(card){
 const check=card.observation?.check??card.check;
 return !!card.within||!card.severe&&SA_CHANGES.includes(check)&&(card.also||[]).every(c=>SA_CHANGES.includes(c))&&
  !(card.supported||[]).some(hp=>hp.mechanism!=='genuine_change');
}
// The changes group's sentence claims "none larger than the reference's whole range" only when every change card's size
// was compared with that range (null for views saved before ranges were kept, or a column the reference lacks).
function saChangesKey(m,cards){
 const size=c=>c.observation?saShiftSeverity(c.finding,m.refRates):saSeverity(c,m.refRates);
 return cards.every(c=>size(c)!==null)?'sa.changes.x':'sa.changes.x.unknown';
}
// The first summary tile, in the title's numbers and words: problems (with the changes beside them), or only changes.
// ``beside``: changes to review that have no card of their own (a moved level, a lag, sensors that no longer fit).
function saFindingsTile(m,beside=0){
 if(beside&&!m.count)return {label:'sa.tile.changes',value:beside,tone:'warn',note:{key:'sa.tile.changes.x',params:{}}};
 if(saOnlyChanges(m))return {label:'sa.tile.changes',value:m.changes,tone:'warn',note:{key:'sa.tile.changes.x',params:{}}};
 const problems=m.problems??m.count;
 return {label:'sa.tile.findings',value:problems,tone:problems||m.changes?'warn':'ok',
  note:m.changes?{key:'sa.tile.findings.more',params:{n:m.changes}}:{key:problems?'sa.tile.findings.x':'sa.tile.findings.none',params:{}}};
}
// The verdict title: the two groups' numbers apart, and a request to check the reference when spikes or shifts were
// left uncounted because the reference has them too.
function saTitle(m){
 const ref=m.usual?.length?' · '+t('sa.title.checkref'):'';
 if(m.state!=='inconsistent')return t('sa.verdict.'+m.state)+ref;
 if(!m.changes)return t('sa.verdict.inconsistent',{n:N(m.count)})+ref;
 // Only changes: say they need review, never "no problem" first.
 if(!m.problems)return t('sa.title.onlychanges',{n:N(m.changes)})+ref;
 return t('sa.title.problems',{n:N(m.problems)})+' · '+t('sa.title.changes',{n:N(m.changes)})+ref;
}
// One not-counted group in words, with both files' numbers and the rule.
function saUsualText(u){
 const name=`${snName(u.column)} (${tt('pf.check.'+u.check,u.check)})`;
 if(u.refCount===null||u.refCount===undefined)return t('sa.usual.item.old',{name,n:N(u.count)});
 const size=u.refPeak===null||u.peak===null?'':t('sa.usual.size',{peak:saNum(u.peak),ref:saNum(u.refPeak)});
 return t('sa.usual.item',{name,ref:N(u.refCount),refRecords:N(u.refRecords),n:N(u.count),records:N(u.records)})+size;
}
// The check time is optional: without it the freshness check is not done, and that alone does not make a result partial.
function saOptional(n){return n.check==='freshness'&&n.reason==='no_as_of';}
function saModel(comparison,record,profile=null,limitHits=[],refRates=null,codeRecords=null){
 profile=saProfileWithoutCodeSteps(profile,codeRecords);
 const baseline=record.observations.filter(o=>o.source==='baseline');
 const findings=record.observations.map(o=>{
  const mine=record.hypotheses.filter(hp=>hp.explains.includes(o.id)),finding=o.source==='baseline'?comparison.findings[baseline.indexOf(o)]||null:null;
  return {observation:o,finding,severe:saShiftSevere(finding,refRates),code:o.check==='flatline'&&saFlatCode(profile,o.column),
   supported:mine.filter(hp=>hp.status==='supported'),open:mine.filter(hp=>hp.status==='open').length,
   genuineOpen:mine.some(hp=>hp.mechanism==='genuine_change'&&hp.status==='open')};
 });
 const inFile=saGroup(findings,saInFile(record,profile,limitHits,refRates),profile),count=findings.length+inFile.length;
 // The spikes and shifts left out because the reference has them about as often (shown, not counted).
 const usual=(profile?.findings||[]).filter(f=>saUsual(f,profile.records,refRates)).map(f=>{const key=f.check+'|'+f.column;
  return {check:f.check,column:f.column,count:f.count,records:profile.records,refCount:refRates['count|'+key]??null,refRecords:refRates['records|'+key]??null,
   peak:f.detail?.peak??null,refPeak:refRates._peaks?refRates['peak|'+key]??0:null};});
 const skipped=comparison.not_evaluated.filter(n=>!saOptional(n)),optional=comparison.not_evaluated.filter(saOptional);
 const state=count?'inconsistent':skipped.length?'consistent_partial':'consistent';
 const changes=[...findings,...inFile].filter(saIsChange).length;
 return {state,count,problems:count-changes,changes,differences:findings.length,records:comparison.records,asOf:comparison.as_of,sha:comparison.source_sha256,
  baselineDigest:comparison.baseline_digest,findings,inFile,limitHits,usual,refRates,skipped,optional};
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
// The model reads only the differences from the reference; in-file problems come from fixed rules.
const saAskAgain=c=>['busy_end','error','unavailable'].includes(c.state);
const saCommentKey=(comment,inFile=0)=>comment.state==='not_asked'&&inFile?'sa.ai.not_asked_file':'sa.ai.'+comment.state;
// The page brief's two live answers: keys and raw parameters.
function saBrief(c){
 const out=(hk,hp,nk)=>({happened:{key:hk,params:hp},next:{key:nk,params:{}}});
 if(!c.connected)return out('sa.brief.connect',{},'sa.next.connect');
 if(!c.model)return out('sa.brief.none',{},'sa.next.start');
 if(c.mismatch)return out('sa.brief.mismatch',{},'sa.next.mismatch');
 if(saOnlyChanges(c.model))return out('sa.brief.changes',{n:c.model.changes},'sa.next.read');
 if(c.model.state==='inconsistent')return out('sa.brief.found',{n:c.model.count},'sa.next.read');
 return out(c.model.state==='consistent'?'sa.brief.ok':'sa.brief.partial',{},'sa.next.print');
}

// Values such as -999, -9999 or 9999 that repeat in a column: devices often write them for "no reading". They are
// named as a possible error code on the column's card, never as a verdict: such a value can be a real reading. Only two
// things change because of them: a level shift's step into or out of one is left out, and a flat run of one gets advice
// about the code (both below).
const SA_CODE=/^(?:-999|-9999|9999)(?:\.0+)?$/;  // exactly the codes the review named
function saCodes(table){
 const out=[];
 table.header.forEach((name,i)=>{
  const counts={};
  for(const row of table.rows){const v=String(row[i]??'').trim();if(SA_CODE.test(v)){const k=String(Number(v));counts[k]=(counts[k]||0)+1;}}
  for(const [value,count] of Object.entries(counts))if(count>=2)out.push({column:name.trim(),value,count});
 });
 return out;
}
// The records that hold one of those codes, per column (1-based, as the checks number them).
function saCodeRecords(table){
 const out={};
 for(const c of saCodes(table)){
  const i=table.header.findIndex(n=>n.trim()===c.column),set=out[c.column]=out[c.column]||new Set();
  table.rows.forEach((row,r)=>{const v=String(row[i]??'').trim();if(SA_CODE.test(v)&&String(Number(v))===c.value)set.add(r+1);});
 }
 return out;
}
// A jump into or out of a recognised error code is not a new level (buyer review, A1: a 9999 in the first record made
// "the signal jumps to a new level" at record 2, because the first value cannot be a spike). Such steps leave the level
// shift; one left with no step is dropped. The spikes card still names the code.
function saWithoutCodeSteps(f,codes){
 if(f.check!=='level_shift'||!codes?.size)return f;
 const keep=f.records.map(r=>!codes.has(r)&&!codes.has(r-1)),dropped=keep.filter(k=>!k).length;
 if(!dropped)return f;
 if(f.count-dropped<=0)return null;
 const records=f.records.filter((r,i)=>keep[i]),shifts=(f.detail?.shifts||[]).filter((v,i)=>keep[i]);
 // Only when every step was listed is the largest one known again.
 const peak=f.count===f.records.length&&shifts.length?Math.max(...shifts.map(Math.abs)):f.detail?.peak;
 return {...f,count:f.count-dropped,records,detail:{...f.detail,shifts,peak}};
}
const saProfileWithoutCodeSteps=(profile,codeRecords)=>profile&&{...profile,
 findings:(profile.findings||[]).map(f=>saWithoutCodeSteps(f,codeRecords?.[f.column])).filter(Boolean)};
// A flat run made of an error code (A2): the advice is about the code, not a stuck sensor.
const saFlatCode=(profile,column)=>{
 const runs=(profile?.findings||[]).find(f=>f.check==='flatline'&&f.column===column)?.detail?.runs||[];
 return runs.length>0&&runs.every(r=>SA_CODE.test(String(r.value)));
};
// Columns with a possible error code but no card of their own, for the line under the verdict.
const saCodesWithoutCard=(codes,m)=>(codes||[]).filter(c=>![...m.findings.map(f=>f.observation.column),...m.inFile.map(p=>p.column)].includes(c.column));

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
 const fileCell=check=>{const skip=skipped(check);return found(check)?cell('changed'):skip?cell(saOptional(skip)?'optional':'skipped',skip.reason):cell('ok');};
 const file={volume:fileCell('volume_change'),sampling:fileCell('sampling_interval_change'),freshness:fileCell('freshness')};
 const counts={ok:0,changed:0,skipped:0,optional:0};
 for(const c of columns.flatMap(c=>[c.schema,c.empty,c.distribution]).concat(Object.values(file)))if(c.state in counts)counts[c.state]++;
 return {columns,file,counts};
}
// What the result covers: every record of the file (the engine reads the whole file; nothing is sampled), how many
// checks ran and which could not, with the engine's reason.
const SA_TOP=3;
function saCoverage(model,health){
 const c=health.counts;
 return {records:model.records,ran:c.ok+c.changed,skipped:model.skipped.map(n=>({check:n.check,column:n.column||null,reason:n.reason})),
  optional:(model.optional||[]).map(n=>({check:n.check,column:n.column||null,reason:n.reason}))};
}
// The history summary: per current column its mean (numeric cells only) and whether any check marked it changed.
// Each sensor's mean, state, distance from the reference mean in reference standard deviations (``shift``) and the
// record where A20 found its level moving inside the file (``change``), so the history can follow a sensor across files.
// ``signature`` (what the engine found, aegisflow_dr.cases) is kept so a later result can find this one once it is judged.
function saSummary(model,health,curTable,curHeader,refTables=[],segments=null,signature=null){
 const columns=curHeader.slice(0,40).map(name=>{
  const col=saColumn(curTable,name),st=col?saStats(col.values):{n:0,mean:null},hc=health.columns.find(c=>c.name===name);
  const cells=hc?[hc.schema,hc.empty,hc.distribution]:[];
  const status=cells.some(c=>c.state==='changed')?'changed':cells.some(c=>c.state==='skipped')?'skipped':'ok';
  const refs=refTables.map(tbl=>saColumn(tbl,name)).filter(Boolean),rs=refs.length?saStats(refs.flatMap(c=>c.values)):{n:0};
  const shift=st.n&&rs.n>1&&rs.sd>0?Number(((st.mean-rs.mean)/rs.sd).toFixed(3)):null;
  const ch=saSegmentOf({segments},name)?.change,change=ch&&ch.evidence==='strong'&&Number.isInteger(ch.record)?ch.record:null;
  return {name,mean:st.n?Number(st.mean.toPrecision(6)):null,status,shift,change};
 });
 // ``problems`` (definite problems among the findings) lets the history page tell "only changes to review" apart.
 return {state:model.state,findings:model.count,...(Number.isInteger(model.problems)?{problems:model.problems}:{}),records:model.records,columns,
  ...(Array.isArray(signature)?{signature}:{})};
}
// A numeric column's chart data, computed once from the files and saved with the analysis, so a reopened result draws
// the same chart without the files.
function saSeries(name,curTable,refTables){
 const cur=saColumn(curTable,name),refs=refTables.map(tbl=>saColumn(tbl,name)).filter(Boolean);
 if(!cur||!refs.length||!cur.values.some(v=>v!==null))return null;
 const rs=saStats(refs.flatMap(c=>c.values)),cs=saStats(cur.values);
 const band=rs.n?[rs.mean-3*rs.sd,rs.mean+3*rs.sd]:null;
 // A loop, not Math.min(...values): a long file would overflow the argument list.
 let lo=Infinity,hi=-Infinity;
 for(const v of [...cur.values,...refs[0].values,...(band||[])])if(v!==null){if(v<lo)lo=v;if(v>hi)hi=v;}
 const curPts=saDownsample(cur.values),refPts=saDownsample(refs[0].values),refN=refs[0].values.filter(v=>v!==null).length;
 const runs=[];
 for(const i of cur.empties){const last=runs[runs.length-1];if(last&&i===last[1]+1)last[1]=i;else runs.push([i,i]);}
 const outside=band&&cs.n?cur.values.filter(v=>v!==null&&(v<band[0]||v>band[1])).length/cs.n:null;
 return {curLen:cur.values.length,refLen:refs[0].values.length,curPts,refPts,curFull:curPts.length===cs.n,refFull:refPts.length===refN,
  runs,emptyCount:cur.empties.length,cs,rs,band,outside,lo,hi};
}
// The columns a finding draws as a line chart.
const SA_IF_CHART=['outlier','level_shift','flatline','physical_limit','process_rule'];
function saChartColumns(model){
 return [...new Set([...model.findings.filter(it=>it.observation.column&&(['distribution_shift','empty_rate_change'].includes(it.finding?.check)||(!it.finding&&it.observation.check==='flatline')))
  .map(it=>it.observation.column),...(model.inFile||[]).filter(p=>p.column&&SA_IF_CHART.includes(p.check)).map(p=>p.column)])];
}
// The five-step strip at the top of the page.
const SA_STEPS=['files','compare','explain','ai','report'];
function saSteps({busy=false,result=null,ai=null}={}){
 const waiting=ai&&(ai.state==='running'||ai.state==='busy');
 const at=result?(waiting?3:4):busy?1:0;
 return SA_STEPS.map((key,i)=>({key,state:i<at?'done':i===at?'active':'todo'}));
}

// Several new files are checked one after another; this counts how far a batch is and how it went.
const SA_MAX_BATCH=20;
// A finished file's state in the batch and watch lists, as the history has it (A4): a file whose structure did not match
// the reference could not be compared; it is not "N problems".
const saListState=summary=>summary?.mismatch?'not_compared':summary?.state;
const saListText=summary=>saListState(summary)==='not_compared'?t('sv.not_compared'):t('sv.state.'+summary.state,{n:N(summary.findings)});
function saBatchCount(items){
 const done=items.filter(i=>i.state==='done'),state=s=>done.filter(i=>saListState(i.result?.summary)===s).length;
 return {total:items.length,done:done.length,bad:state('inconsistent'),uncompared:state('not_compared'),
  failed:done.filter(i=>!i.result).length};
}
// The sensor dictionary's display name: the plain label (or the column name) with the unit in brackets.
function saSensorName(labels,name){
 const entry=labels&&Object.prototype.hasOwnProperty.call(labels,name)?labels[name]:null;
 if(!entry)return name;
 const base=entry.label||name;
 return entry.unit?`${base} (${entry.unit})`:base;
}
// What to tell the person about a file the folder watcher analysed: nothing for a consistent file, otherwise the file,
// the number of findings and the first finding's headline (a key and parameters; the page words it).
function saAlert(r){
 if(!r||r.summary?.state!=='inconsistent')return null;
 const first=r.model.findings[0];
 return {file:r.fileName,n:r.summary.findings,headline:first?saHeadline(first.finding,first.observation):null};
}

// The browser's own print command (Ctrl/Cmd+P) gets the same paper version as the PDF button: the saved decision
// instead of the decision form. The PDF button has already set it up, so the event then changes nothing.
function saPrintOnEvent(screen,hasResult,printing){return screen==='analyze'&&!!hasResult&&!printing;}
// A file with four problems opened a result of about 4,300 px, mostly charts and explanations (buyer review, A5). A card
// now shows what changed, its numbers and what to do; its chart and likely explanation fold under one line, which
// printing opens so the PDF keeps them. Nothing to fold gives no line.
function saCardFold(label,parts,printing){
 const shown=parts.filter(Boolean);
 return shown.length?h('details',{class:'sa-more',open:printing||null},h('summary',{text:t(label)}),...shown):null;
}
if(typeof module!=='undefined')module.exports={saAdvice,saAdviceModel,saCommentSum,saDraftNote,saAskAgain,saWithin,saTwinUnclear,saReadParts,saNoteText,saFewRefs,saEvidence,saKeep,saOutages,saOutageUnits,saOutageLine,snRuleFrom,snRuleText,snWhenText,snRangeText,snRuleMode,snEntryWith,snRuleList,snRuleKnown,snRuleKinds,saLagItems,saFixItems,saFixLines,saSegmentOnlyColumns,saTwinOnly,saTogether,saAllTogether,saOwnSpread,saSpreadLine,saContextOnly,saSameContext,saSegmentOf,saStrongChange,saSegmentLines,saCounterLine,saCaseToken,saCasesLine,saUpdateFiles,saUpdateName,saUpdateSummary,saUpdateShown,saOptional,saPrintOnEvent,saCardFold,saNoCommon,saCodes,saCodeRecords,saWithoutCodeSteps,saFlatCode,saNextAction,saCodesWithoutCard,SA_CODE,SA_LIMITS,saOnlyChanges,saChangesKey,saFindingsTile,saSeverity,saSevere,saShiftSeverity,saShiftSevere,SA_SEVERE,saDirtyShown,saIsChange,SA_CHANGES,saTitle,saUsualText,saRefRates,saUsual,saDirtyRef,SA_PEAK,saVerdictKey,SA_RELATIVE,saGroup,saNextAction,SA_DO,saInFile,saLimitHits,saRuleHits,saInFileHeadline,saIntervalHits,saTimeColumns,SA_INTERVAL_TOL,SA_OBSERVED,saCoverage,SA_TOP,SA_BASELINE,SA_MAX_REFS,SA_MAX_BYTES,SA_AS_OF,SA_EXAMPLES,SA_STEPS,saProblem,saModel,saComment,saCommentKey,saBrief,
 saParseCsv,saColumn,saStats,saDownsample,saHeadline,saHealth,saSteps,saSummary,saSeries,saChartColumns,saAlert,saSensorName,saBatchCount,saListState,saListText,SA_MAX_BATCH};

// ---------- browser page ----------
// File inputs are created once and re-attached on every paint, so a repaint never drops the chosen files.
// saError is a string key (or a server message shown as sent), so a language switch re-translates it.
const SA_ACCEPT='.csv,.txt,.tsv,.xlsx,text/csv,text/plain,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';
// How small a jump counts as a spike or level shift: the profile's threshold (sensitive 4.25, normal 4.5, loose 6 robust SD).
const SA_SENS=['sensitive','normal','loose'];
let saSens='normal';
let saRefs=[],saFile=null,saBatch=[],saBatchRun=null,saAsOf='',saBusy=false,saError='',saResult=null,saAi=null,saSeq=0,saInputs=null,saPrinted=null,saPrinting=false;

function saFields(){
 if(saInputs){for(const o of saInputs.sens.options)o.text=t('sa.sens.'+o.value);return saInputs;}
 const refs=h('input',{type:'file',id:'sa-refs',class:'sa-file-input',accept:SA_ACCEPT,multiple:true});
 const file=h('input',{type:'file',id:'sa-file',class:'sa-file-input',accept:SA_ACCEPT,multiple:true});
 const asOf=h('input',{type:'datetime-local',id:'sa-asof',step:'1'});
 refs.onchange=()=>{saRefs=[...refs.files];saRefSet=null;saChanged();};
 file.onchange=()=>{const all=[...file.files];saFile=all[0]||null;saBatch=all.slice(1,SA_MAX_BATCH);saChanged();};
 asOf.onchange=()=>{saAsOf=asOf.value;saChanged();};
 const sens=h('select',{id:'sa-sens'},SA_SENS.map(v=>h('option',{value:v,selected:v===saSens||null,text:t('sa.sens.'+v)})));
 sens.onchange=()=>{saSens=sens.value;saChanged();};
 saInputs={refs,file,asOf,sens};return saInputs;
}
// New inputs make any shown result (and any pending answer) stale.
function saChanged(){saFix=null;saBatchRun=null;saSeq++;saBusy=false;saError='';saResult=null;saAi=null;afRun=null;afSelected=null;render();}
// Any table file becomes the engine's CSV on the server (Excel's first sheet, semicolons, decimal commas, Windows
// Turkish text); the converted file keeps the original name for display. ``note`` says what was converted.
async function saNormalize(file){
 const table=await request('/api/convert','POST',JSON.stringify({data_b64:await blBase64(file)}),JSON_HEADERS);
 const bytes=Uint8Array.from(atob(table.csv_b64),c=>c.charCodeAt(0));
 const note={name:file.name,format:table.format,sheet:table.sheet,delimiter:table.delimiter,encoding:table.encoding,decimal:table.decimal_comma,
  readAs:table.read_as,unread:table.unread};
 return {file:new File([bytes],file.name,{type:'text/csv'}),note};
}
const saNoteNeeded=n=>n.format==='xlsx'||n.delimiter!==','||n.encoding!=='utf-8'||n.decimal.length>0||saReadParts(n).length>0;
const saSleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));

async function saAnalyse(refs,file,asOf,example=null){
 if(saBusy||!requireSession())return;
 const problem=saProblem(refs,file);
 if(problem){saError=problem;saResult=null;saAi=null;render();document.getElementById('sa-error')?.focus();return;}
 const seq=++saSeq;saBusy=true;saError='';saResult=null;saAi=null;render();
 let result=null,error='';
 try{
  const converted=await Promise.all([...refs,file].map(saNormalize));
  const notes=converted.map(c=>c.note).filter(saNoteNeeded);
  refs=converted.slice(0,-1).map(c=>c.file);file=converted[converted.length-1].file;
  const refFiles=refs;
  const references_b64=await Promise.all(refs.map(blBase64)),csv_b64=await blBase64(file);
  const saved=await request('/api/baselines/save','POST',JSON.stringify({name:SA_BASELINE,references_b64,analysis:true}),JSON_HEADERS);
  const body={name:SA_BASELINE,csv_b64};
  // Time-zone-aware data gets the entered local time as a UTC instant; naive data gets the wall-clock value as typed.
  if(asOf)body.as_of=saved.time_aware===true&&!Number.isNaN(new Date(asOf).getTime())?new Date(asOf).toISOString().replace(/\.\d{3}Z$/,'Z'):asOf;
  const [comparison,investigation,profile,inside]=await Promise.all([
   request('/api/baselines/compare','POST',JSON.stringify(body),JSON_HEADERS),
   request('/api/baselines/investigate','POST',JSON.stringify(body),JSON_HEADERS),
   request('/api/profile','POST',await file.arrayBuffer(),{'Content-Type':'text/csv','X-Sensitivity':saSens}),
   // Change points, drift and sensor relations inside the file: extra evidence, so the analysis goes on without it.
   request('/api/baselines/segments','POST',JSON.stringify({...body,references_b64}),JSON_HEADERS).then(v=>v,()=>null)]);
  const segments=inside?.segments||null,relations=inside?.relations||null,counterfactual=inside?.counterfactual||null,twin=inside?.twin||null,profiles=inside?.profiles||null,variation=inside?.variation||null,outage=inside?.outage||null,cases=inside?.cases||null;
  // The references' own spikes and shifts, at the same sensitivity, so the new file's are judged against normal behaviour.
  const refRates=saRefRates(await Promise.all(refs.map(async f=>request('/api/profile','POST',await f.arrayBuffer(),{'Content-Type':'text/csv','X-Sensitivity':saSens}))));
  const record=investigation.investigation;
  // Another analysis (this tab's older one, or another tab) can replace the slot between the save and the compare.
  if(comparison.baseline_digest!==saved.digest)throw new Error('sa.err.changed');
  if(!hyMatches(record,comparison))throw new Error('hy.err.changed');
  // The files are read again here to draw them; besides the physical limits and the error-code steps (saCodeRecords),
  // every judgement came from the server's checks.
  const [refTables,curTable]=await Promise.all([Promise.all(refs.map(async f=>saParseCsv(await f.text()))),file.text().then(saParseCsv)]);
  const refHeader=refTables[0].header.map(n=>n.trim()),curHeader=curTable.header.map(n=>n.trim());
  const model=saModel(comparison,record,profile,[...saLimitHits(curTable,saLabels),...saIntervalHits(curTable,saLabels,saTimeColumns(profile)),...saRuleHits(relations)],refRates,saCodeRecords(curTable));
  saWithin({model,segments,variation,profiles,twin});
  const health=saHealth(comparison,refHeader,curHeader),codes=saCodes(curTable);
  const series=Object.fromEntries(saChartColumns(model).map(name=>[name,saSeries(name,curTable,refTables)]).filter(([,v])=>v));
  const net=typeof nwModel==='function'?saNet(refTables,curTable,refHeader,curHeader,profile,model,segments,comparison.records,relations):null;
  result={model,record,profile,segments,relations,twin,profiles,variation,outage,counterfactual,cases,body,example,refNames:refs.map(f=>f.name),fileName:file.name,notes,refFiles,refSet:saRefSet,refsB64:references_b64,
   comparison,refHeader,curHeader,health,series,net,codes,summary:saSummary(model,health,curTable,curHeader,refTables,segments,inside?.signature||null),savedId:null,savedAt:null};
  const odd=saTwinOnly(result,model,saSegmentOnlyColumns(result,model));
  if(odd&&result.summary.columns.some(c=>c.name===odd))result.summary.twin=odd;  // the history shows it as a change to review
  const apart=saContextOnly(result,model,saSegmentOnlyColumns(result,model)).filter(n=>result.summary.columns.some(c=>c.name===n));
  if(apart.length)result.summary.context=apart;
  const unfit=saTwinUnclear(result,model,saSegmentOnlyColumns(result,model));
  if(unfit.length&&unfit.every(n=>result.summary.columns.some(c=>c.name===n)))result.summary.unfit=unfit;
  if(saNoCommon(result))result.summary.mismatch=true;  // the history then shows the same single message
 }catch(failure){error=failure.message;}
 if(seq!==saSeq)return;
 saBusy=false;saResult=result;saError=error;
 saAi=result?{state:'running'}:null;
 afRun=null;afSelected=null;saFix=null;
 render();
 document.getElementById(result?'sa-verdict':'sa-error')?.focus();
 if(result){saSave(seq);saAsk(seq);}
}
// The relation map and fault timeline (network.js): numeric sensors present in both the reference and the new file.
function saNet(refTables,curTable,refHeader,curHeader,profile,model,segments,records,relations){
 const time=new Set(saTimeColumns(profile));
 const values=(tbl,name)=>saColumn(tbl,name)?.values||[];
 const numeric=name=>values(curTable,name).filter(v=>v!==null).length>=2;
 const names=curHeader.filter(n=>!time.has(n)&&refHeader.includes(n)&&numeric(n));
 return nwModel({names,refColumns:refTables.map(tbl=>Object.fromEntries(names.map(n=>[n,values(tbl,n)]))),
  curColumns:Object.fromEntries(names.map(n=>[n,values(curTable,n)])),model,profile,segments,records,isChange:saIsChange,relations});
}
// ---------- reference library ----------
// Named reference sets kept on this computer: choose one instead of picking the trusted files again.
let saLib=null,saLibLoading=false,saRefSet=null,saLibNaming=false,saLibBusy=false,saLibMessage='';
async function saLibLoad(){
 if(saLibLoading||!connected)return;
 saLibLoading=true;
 try{saLib=(await request('/api/references')).sets;}catch{saLib=[];}
 saLibLoading=false;
 if(document.body.dataset.screen==='analyze')render();
}
async function saLibUse(name){
 if(!name){saRefSet=null;saRefs=[];saChanged();return;}
 saLibBusy=true;render();
 try{
  const set=await request('/api/references/get','POST',JSON.stringify({name}),JSON_HEADERS);
  saRefs=set.files.map(f=>new File([Uint8Array.from(atob(f.csv_b64),c=>c.charCodeAt(0))],f.name,{type:'text/csv'}));
  saRefSet=name;saLibMessage='';
 }catch(error){saLibMessage=error.message;}
 saLibBusy=false;saChanged();
 document.getElementById('sa-lib')?.focus();
}
async function saLibSave(name){
 const r=saResult;
 if(!r||!name.trim())return;
 saLibBusy=true;render();
 try{
  const files=await Promise.all(r.refFiles.map(async f=>({name:f.name,csv_b64:await blBase64(f)})));
  await request('/api/references/save','POST',JSON.stringify({name:name.trim(),files}),JSON_HEADERS);
  saLib=null;saRefSet=name.trim();r.refSet=saRefSet;saLibNaming=false;saLibMessage=t('sa.lib.saved',{name:name.trim()});
 }catch(error){saLibMessage=error.message;}
 saLibBusy=false;render();
}
async function saLibRemove(name){
 if(!confirm(t('sa.lib.remove.confirm',{name})))return;
 try{await request('/api/references/remove','POST',JSON.stringify({name}),JSON_HEADERS);saLibMessage=t('sa.lib.removed',{name});if(saRefSet===name)saRefSet=null;}
 catch(error){saLibMessage=error.message;}
 saLib=null;render();
}
function saLibraryRow(){
 if(!connected)return null;
 if(saLib===null){saLibLoad();return null;}
 const r=saResult,canSave=r&&!r.example&&!r.reopened&&r.refFiles?.length&&!r.refSet;
 const select=h('select',{id:'sa-lib',disabled:saBusy||saLibBusy,onchange:e=>saLibUse(e.target.value)},
  h('option',{value:'',text:t(saLib.length?'sa.lib.none':'sa.lib.empty')}),
  saLib.map(set=>h('option',{value:set.name,selected:saRefSet===set.name?true:null,text:t('sa.lib.option',{name:set.name,n:N(set.files.length)})})));
 return h('div',{class:'sa-lib'},
  h('div',{class:'sa-lib-pick'},h('label',{for:'sa-lib',text:t('sa.lib.label')}),select,
   saRefSet&&saLib.some(s=>s.name===saRefSet)?h('button',{type:'button',class:'text-button',onclick:()=>saLibRemove(saRefSet)},t('sa.lib.remove')):null),
  canSave&&!saLibNaming?h('button',{type:'button',class:'secondary',disabled:saLibBusy,onclick:()=>{saLibNaming=true;render();document.getElementById('sa-lib-name')?.focus();}},t('sa.lib.keep')):null,
  canSave&&saLibNaming?h('form',{class:'sa-lib-form',onsubmit:e=>{e.preventDefault();saLibSave(document.getElementById('sa-lib-name').value);}},
   h('label',{for:'sa-lib-name',text:t('sa.lib.name')}),
   h('input',{id:'sa-lib-name',type:'text',maxlength:'80',required:true,value:r.refNames[0].replace(/\.[^.]+$/,'')}),
   h('button',{type:'submit',class:'primary',disabled:saLibBusy},t('sa.lib.save')),
   h('button',{type:'button',class:'secondary',onclick:()=>{saLibNaming=false;render();}},t('sa.lib.cancel'))):null,
  saLibMessage?h('p',{class:'hint',role:'status',text:saLibMessage}):null);
}
// ---------- several files ----------
// Each new file is analysed against the same references, one after another, and saved like any other analysis. The
// next file waits until the agents and the model comment of the previous one have answered. Changing the inputs ends
// the batch.
const saBatchActive=()=>!!saBatchRun&&saBatchRun.items.some(i=>i.state!=='done');
async function saRunAll(){
 if(!saBatch.length)return saAnalyse(saRefs,saFile,saAsOf);
 if(saBusy||saBatchActive()||!requireSession())return;
 const files=[saFile,...saBatch],refs=saRefs,asOf=saAsOf;
 const problem=files.map(f=>saProblem(refs,f)).find(Boolean);
 if(problem){saError=problem;render();document.getElementById('sa-error')?.focus();return;}
 const run={items:files.map(f=>({name:f.name,state:'waiting',result:null,error:''}))};
 saBatchRun=run;render();
 document.getElementById('sa-batch-title')?.focus();
 for(let i=0;i<files.length;i++){
  while(saBusy||saAsking)await saSleep(400);
  if(saBatchRun!==run)return;
  const item=run.items[i];
  item.state='running';
  await saAnalyse(refs,files[i],asOf);
  if(saBatchRun!==run)return;
  item.state='done';item.result=saResult;item.error=saResult?'':saError||'sa.watch.failed';
  saBatchPaint();
 }
 while(saAsking)await saSleep(400);
 if(saBatchRun===run)saBatchPaint();
}
function saBatchPaint(){
 const old=document.getElementById('sa-batch');
 if(old)old.replaceWith(saBatchPanel());
}
function saBatchPanel(){
 const run=saBatchRun;
 if(!run)return null;
 const c=saBatchCount(run.items),finished=c.done===c.total;
 return h('section',{class:'panel sa-batch sa-noprint',id:'sa-batch','aria-labelledby':'sa-batch-title'},
  h('div',{class:'panel-heading'},h('h2',{id:'sa-batch-title',tabindex:'-1',text:t('sa.batch.title')}),
   h('span',{class:'hint',role:'status',text:finished?t(c.bad?'sa.batch.done':'sa.batch.done_clean',{total:N(c.total),bad:N(c.bad)})+
    (c.uncompared?' '+t('sv.sum.uncompared',{n:N(c.uncompared)})+'.':''):t('sa.batch.progress',{done:N(c.done),total:N(c.total)})})),
  h('ol',{class:'sa-watch-recent sa-batch-list'},run.items.map(i=>{
   const state=saListState(i.result?.summary);
   return h('li',{class:state==='inconsistent'||i.error?'bad':state==='not_compared'?'':state?'ok':i.state==='running'?'running':''},
    h('span',{class:'sa-watch-file',text:i.name}),
    h('span',{class:'sa-watch-state',text:i.error?tt(i.error,i.error):state?saListText(i.result.summary):t(i.state==='running'?'sa.watch.working':'sa.batch.waiting')}),
    i.result&&(i.result===saResult||(i.result.savedId&&i.result.savedId===saResult?.savedId))?h('span',{class:'sa-batch-shown',text:t('sa.batch.shown')}):
     i.result?.savedId?h('button',{type:'button',class:'text-button',onclick:()=>saOpenSaved(i.result.savedId)},t('sa.watch.open')):null);
  })),
  h('p',{class:'hint',text:t('sa.batch.x')}));
}
// ---------- sensor dictionary ----------
// A plain name and unit per column, kept by the workbench (labels.json) and shown wherever the column appears. It
// changes only the display: the files, the checks, the saved analyses and the CSV keep the column names.
let saLabels={},saLabelsState='',saLabelOpen=false,saLabelBusy=false,saLabelMessage='';
function snName(name){return saSensorName(saLabels,name);}
function snCell(name){
 const shown=snName(name);
 return shown===name?h('code',{text:name}):h('span',{class:'sn-cell'},h('span',{text:shown}),h('code',{text:name}));
}
async function snLoad(){
 if(saLabelsState||!connected)return;
 saLabelsState='loading';
 try{saLabels=(await request('/api/labels')).labels;}catch{saLabels={};}
 saLabelsState='loaded';
 if(['analyze','saved'].includes(document.body.dataset.screen))render();
}
// A limit or interval field: empty is none; a decimal comma is read as a point.
function snLimit(value){
 const text=String(value).trim().replace(',','.');
 if(!text)return null;
 const n=Number(text);
 return Number.isFinite(n)?n:NaN;
}
async function snSave(form,columns){
 const labels=Object.fromEntries(columns.map((c,i)=>[c,{label:form.elements['sn-label-'+i].value,unit:form.elements['sn-unit-'+i].value,
  min:snLimit(form.elements['sn-min-'+i]?.value??''),max:snLimit(form.elements['sn-max-'+i]?.value??''),
  interval:snLimit(form.elements['sn-int-'+i]?.value??''),...(saLabels[c]?.rules?{rules:saLabels[c].rules}:{})}]));  // rules are kept
 if(Object.values(labels).some(e=>Number.isNaN(e.min)||Number.isNaN(e.max)||(e.min!==null&&e.max!==null&&e.min>e.max))){
  saLabelMessage=t('sn.limit.bad');render();document.getElementById('sn-summary')?.focus();return;
 }
 if(Object.values(labels).some(e=>e.interval!==null&&!(e.interval>0))){
  saLabelMessage=t('sn.interval.bad');render();document.getElementById('sn-summary')?.focus();return;
 }
 saLabelBusy=true;saLabelMessage='';
 try{saLabels=(await request('/api/labels/save','POST',JSON.stringify({labels}),JSON_HEADERS)).labels;saLabelMessage=t('sn.saved');}
 catch(error){saLabelMessage=error.message;}
 saLabelBusy=false;render();
 document.getElementById('sn-summary')?.focus();
}
// ---------- process rules (checked by aegisflow_dr.relations) ----------
// What a person who knows the process states: one sensor at most another (plus a margin), a sensor inside a range, a
// sensor that changes at most so much from a record to the next, two sensors moving the same or opposite way, or one
// that must answer a rise of another in time. The first three can hold only in an operating mode: while another sensor
// is above or below a value, after a settling time. The engine checks each rule in every analysis.
let snRuleMessage='';
const SN_RULE_FIELDS={at_most:['other','tol','mode'],range:['min','max','mode'],rate:['rate','mode'],positive:['other'],negative:['other'],
 responds:['rise','other','dir','change','within']};
function snRuleKinds(){return Object.keys(SN_RULE_FIELDS);}
// {rule.when} from the mode fields, null without a mode, or an error key.
function snRuleMode({when,side,above,settle},taken){
 const wait=snLimit(settle??''),value=snLimit(above??'');
 if(!when)return String(above??'').trim()||String(settle??'').trim()?{error:'sn.rule.bad.above'}:{when:null};
 if(value===null||Number.isNaN(value)||taken.includes(when))return {error:'sn.rule.bad.above'};
 if(wait!==null&&!(Number.isInteger(wait)&&wait>=0&&wait<=1000))return {error:'sn.rule.bad.settle'};
 return {when:{column:when,[side==='below'?'below':'above']:value,...(wait?{settle:wait}:{})}};
}
function snRuleFrom(f){
 const {sensor,kind,other}=f,needsOther=(SN_RULE_FIELDS[kind]||[]).includes('other');
 if(!sensor||(needsOther&&(!other||sensor===other)))return {error:'sn.rule.bad.same'};
 if(kind==='positive'||kind==='negative')return {column:sensor,rule:{kind:'moves_with',other,sign:kind}};
 const above0=v=>v!==null&&v>0;
 let rule;
 if(kind==='responds'){
  const rise=snLimit(f.rise??''),change=snLimit(f.change??''),within=snLimit(f.within??'');
  if(!above0(rise)||!above0(change)||!Number.isInteger(within)||within<1||within>1000)return {error:'sn.rule.bad.responds'};
  return {column:sensor,rule:{kind,other,rise,sign:f.dir==='negative'?'negative':'positive',change,within}};
 }
 if(kind==='range'){
  const min=snLimit(f.min??''),max=snLimit(f.max??'');
  if(Number.isNaN(min)||Number.isNaN(max)||(min===null&&max===null)||(min!==null&&max!==null&&min>max))return {error:'sn.rule.bad.range'};
  rule={kind,...(min===null?{}:{min}),...(max===null?{}:{max})};
 }else if(kind==='rate'){
  const most=snLimit(f.rate??'');
  if(most===null||!(most>=0))return {error:'sn.rule.bad.rate'};
  rule={kind,max_change:most};
 }else{
  const margin=snLimit(f.tol??'');
  if(margin!==null&&!(margin>=0))return {error:'sn.rule.bad.tol'};
  rule={kind:'at_most',other,tolerance:margin??0};
 }
 const mode=snRuleMode(f,kind==='rate'?[]:[sensor,other]);
 if(mode.error)return mode;
 return {column:sensor,rule:mode.when?{...rule,when:mode.when}:rule};
}
// The whole dictionary entry of ``column`` with ``rules`` in place of its rules (a save replaces the entry).
function snEntryWith(labels,column,rules){
 const e=labels[column]||{};
 return {label:e.label||'',unit:e.unit||'',min:typeof e.min==='number'?e.min:null,max:typeof e.max==='number'?e.max:null,
  interval:typeof e.interval==='number'?e.interval:null,rules};
}
function snRuleList(labels){
 return Object.keys(labels).sort().flatMap(column=>(labels[column].rules||[]).map((rule,index)=>({column,index,rule})));
}
// "2 ≤ flow ≤ 5", or one side of it.
function snRangeText(name,{min,max}){return max===undefined?name+' ≥ '+N(min):(min===undefined?'':N(min)+' ≤ ')+name+' ≤ '+N(max);}
// A rule or a finding with its operating mode in front of or behind it, as the language wants.
function snWhenText(text,when){
 if(!when)return text;
 const below=when.below!==undefined,p={text,c:snName(when.column),v:N(below?when.below:when.above),n:N(when.settle??0)};
 return t('sn.rule.when.'+(below?'below':'above')+(when.settle?'.settle':''),p);
}
function snRuleText({column,rule}){
 const p={a:snName(column),b:snName(rule.other??'')};
 if(rule.kind==='moves_with')return t('sn.rule.text.'+rule.sign,p);
 if(rule.kind==='responds')return t('sn.rule.text.responds.'+rule.sign,{...p,rise:N(rule.rise),ch:N(rule.change),n:N(rule.within)});
 return snWhenText(rule.kind==='range'?snRangeText(p.a,rule):rule.kind==='rate'?t('sn.rule.text.rate',{a:p.a,max:N(rule.max_change)})
  :t('sn.rule.text.at_most',{a:p.a,b:p.b,tol:N(rule.tolerance)}),rule.when);
}
async function snRuleSave(column,rules,message){
 saLabelBusy=true;snRuleMessage='';
 try{saLabels=(await request('/api/labels/save','POST',JSON.stringify({labels:{[column]:snEntryWith(saLabels,column,rules)}}),JSON_HEADERS)).labels;snRuleMessage=t(message);}
 catch(error){snRuleMessage=error.message;}
 saLabelBusy=false;render();
 document.getElementById('sn-rules-title')?.focus();
}
const SN_RULE_INPUTS=['sensor','kind','other','tol','min','max','rate','rise','dir','change','within','when','side','above','settle'];
const snRuleDraft=form=>Object.fromEntries(SN_RULE_INPUTS.map(k=>[k,form.elements['sn-r-'+k]?.value]).filter(([,v])=>v!==undefined));
// Whether the list already holds ``rule``; the order of the keys does not matter.
function snRuleKey(v){return v&&typeof v==='object'?JSON.stringify(Object.keys(v).sort().map(k=>[k,snRuleKey(v[k])])):JSON.stringify(v);}
function snRuleKnown(rules,rule){return (rules||[]).some(r=>snRuleKey(r)===snRuleKey(rule));}
let snRuleKept=null; // what was typed, kept when a rule is refused
function snRuleAdd(form){
 const draft=snRuleDraft(form),made=snRuleFrom(draft);
 if(!made.error&&snRuleKnown(saLabels[made.column]?.rules,made.rule))made.error='sn.rule.known';
 if(made.error){snRuleKept=draft;snRuleMessage=t(made.error);render();document.getElementById('sn-rules-title')?.focus();return;}
 snRuleKept=null;
 snRuleSave(made.column,[...(saLabels[made.column]?.rules||[]),made.rule],'sn.rule.saved');
}
// The form shows only the fields of the chosen kind; changing the kind keeps what the kinds share.
function snRuleForm(numbers,draft={}){
 const kind=draft.kind||'at_most',shown=SN_RULE_FIELDS[kind];
 const field=(label,control)=>h('label',{class:'sn-rule-field'},h('span',{text:t(label)}),control);
 const pick=(name,options,chosen,extra={})=>h('select',{name:'sn-r-'+name,...extra},options.map(([value,text])=>h('option',{value,text,selected:value===chosen||null})));
 const input=(name,placeholder)=>h('input',{type:'text',inputmode:'decimal',name:'sn-r-'+name,maxlength:'24',class:'sn-unit',placeholder:placeholder||null,value:draft[name]||''});
 const sensors=numbers.map(c=>[c,snName(c)]);
 const parts={other:()=>[field(kind==='responds'?'sn.rule.answer':'sn.rule.other',pick('other',sensors,draft.other||numbers[1]))],
  dir:()=>[field('sn.rule.dir',pick('dir',['positive','negative'].map(k=>[k,t('sn.rule.dir.'+k)]),draft.dir))],
  mode:()=>[field('sn.rule.when',pick('when',[['',t('sn.rule.when.none')],...sensors],draft.when)),
   field('sn.rule.side',pick('side',['above','below'].map(k=>[k,t('sn.rule.side.'+k)]),draft.side)),
   field('sn.rule.above',input('above')),field('sn.rule.settle',input('settle','0'))]};
 return h('form',{class:'sn-rule-form',onsubmit:e=>{e.preventDefault();snRuleAdd(e.target);}},
  field('sn.rule.kind',pick('kind',snRuleKinds().map(k=>[k,t('sn.rule.kind.'+k)]),kind,{onchange:e=>{
   const next=snRuleForm(numbers,snRuleDraft(e.target.form));e.target.form.replaceWith(next);next.elements['sn-r-kind'].focus();}})),
  field(kind==='responds'?'sn.rule.cause':'sn.rule.sensor',pick('sensor',sensors,draft.sensor)),
  ...shown.flatMap(name=>parts[name]?parts[name]():[field('sn.rule.'+name,input(name,name==='tol'?'0':''))]),
  h('button',{type:'submit',class:'secondary',disabled:saLabelBusy},t('sn.rule.add')));
}
function snRules(numbers){
 if(numbers.length<2)return null;
 const list=snRuleList(saLabels);
 return h('div',{class:'sn-rules'},
  h('h3',{id:'sn-rules-title',tabindex:'-1',text:t('sn.rules.title')}),
  h('p',{class:'hint',text:t('sn.rules.x')}),
  list.length?h('ul',{class:'sn-rule-list'},list.map(item=>h('li',{},h('span',{text:snRuleText(item)}),
   h('button',{type:'button',class:'text-button',disabled:saLabelBusy,'aria-label':t('sn.rule.remove.for',{text:snRuleText(item)}),
    onclick:()=>snRuleSave(item.column,saLabels[item.column].rules.filter((_,i)=>i!==item.index),'sn.rule.removed')},t('sn.rule.remove'))))):
   h('p',{class:'hint',text:t('sn.rules.none')}),
  snRuleForm(numbers,snRuleKept||{}),
  snRuleMessage?h('p',{class:'hint',role:'status',text:snRuleMessage}):null);
}
function snPanel(r){
 const columns=[...new Set(r.curHeader||[])];
 if(!columns.length)return null;
 const named=columns.filter(c=>snName(c)!==c).length;
 // Physical limits only make sense for number columns; a time column takes the expected sampling interval instead.
 const roles=new Map((r.profile?.columns||[]).map(c=>[c.name,c.role])),numeric=c=>!roles.has(c)||roles.get(c)==='numeric',
  time=c=>roles.get(c)==='timestamp';
 return h('details',{class:'panel sn-panel sa-noprint',open:saLabelOpen||null,ontoggle:e=>{saLabelOpen=e.target.open;}},
  h('summary',{id:'sn-summary'},h('span',{class:'sn-summary-title',text:t('sn.title')}),
   h('span',{class:'hint',text:named?t('sn.count',{n:N(named),total:N(columns.length)}):t('sn.none')})),
  h('p',{class:'hint',text:t('sn.x')}),
  h('form',{class:'sn-form',onsubmit:e=>{e.preventDefault();snSave(e.target,columns);}},
   h('div',{class:'sn-table-wrap'},h('table',{class:'sn-table'},
    h('thead',{},h('tr',{},h('th',{scope:'col',text:t('sn.column')}),h('th',{scope:'col',text:t('sn.label')}),h('th',{scope:'col',text:t('sn.unit')}),
     h('th',{scope:'col',text:t('sn.min')}),h('th',{scope:'col',text:t('sn.max')}))),
    h('tbody',{},columns.map((c,i)=>h('tr',{},
     h('th',{scope:'row'},h('code',{text:c})),
     h('td',{},h('input',{type:'text',name:'sn-label-'+i,maxlength:'80','aria-label':t('sn.label.for',{column:c}),placeholder:t('sn.label.ph'),value:saLabels[c]?.label||''})),
     h('td',{},h('input',{type:'text',name:'sn-unit-'+i,maxlength:'20',class:'sn-unit','aria-label':t('sn.unit.for',{column:c}),placeholder:t('sn.unit.ph'),value:saLabels[c]?.unit||''})),
     ...(numeric(c)?[h('td',{},h('input',{type:'text',inputmode:'decimal',name:'sn-min-'+i,maxlength:'24',class:'sn-unit','aria-label':t('sn.min.for',{column:c}),value:typeof saLabels[c]?.min==='number'?String(saLabels[c].min):''})),
     h('td',{},h('input',{type:'text',inputmode:'decimal',name:'sn-max-'+i,maxlength:'24',class:'sn-unit','aria-label':t('sn.max.for',{column:c}),value:typeof saLabels[c]?.max==='number'?String(saLabels[c].max):''}))]
     :time(c)?[h('td',{colspan:'2'},h('label',{class:'sn-interval'},h('span',{text:t('sn.interval')}),
       h('input',{type:'text',inputmode:'decimal',name:'sn-int-'+i,maxlength:'24',class:'sn-unit','aria-label':t('sn.interval.for',{column:c}),placeholder:t('sn.interval.ph'),value:typeof saLabels[c]?.interval==='number'?String(saLabels[c].interval):''})))]
     :[h('td',{colspan:'2',class:'hint',text:t('sn.limit.na')})])))))),
   h('div',{class:'button-row'},h('button',{type:'submit',class:'primary',disabled:saLabelBusy},t('sn.save'))),
   saLabelMessage?h('p',{class:'hint',role:'status',text:saLabelMessage}):null),
  snRules(columns.filter(c=>roles.get(c)==='numeric')));
}
// ---------- folder watching ----------
// The workbench watches one folder; while a page is open, each new file there is analysed against a saved reference
// set, one at a time, and saved to the history like any other analysis. The page asks every SA_WATCH_MS; a file the
// person is choosing by hand, or an analysis (and its agents) still working, makes the next file wait.
const SA_WATCH_MS=5000,SA_WATCH_RECENT=6;
let saWatch=null,saWatchOpen=false,saWatchBusy=false,saWatchMessage='',saWatchRecent=[],saWatchTimer=0,saWatchTaking=false;
const saB64File=(b64,name)=>new File([Uint8Array.from(atob(b64),c=>c.charCodeAt(0))],name,{type:'text/csv'});
function saWatchIdle(){
 const choosing=!saResult&&!saError&&(saFile||(saRefs.length&&!saRefSet));
 return !saBusy&&!saAsking&&!saWatchTaking&&!choosing&&!saBatchActive();
}
async function saWatchTick(){
 if(!connected||saWatchTaking)return;
 const before=JSON.stringify(saWatch);
 try{saWatch=await request('/api/watch');}catch{return;}
 const next=saWatch.watching&&!saWatch.problem?saWatch.pending?.[0]:null;
 if(!next||!saWatchIdle()){if(JSON.stringify(saWatch)!==before)saWatchPaint();return;}
 saWatchTaking=true;
 const entry={name:next.name,result:null,error:''};
 try{
  const set=await request('/api/references/get','POST',JSON.stringify({name:saWatch.reference_set}),JSON_HEADERS);
  const taken=await request('/api/watch/take','POST',JSON.stringify({name:next.name}),JSON_HEADERS);
  const refs=set.files.map(f=>saB64File(f.csv_b64,f.name)),file=saB64File(taken.data_b64,taken.name);
  saWatch={...saWatch,pending:saWatch.pending.filter(p=>p.name!==next.name)};
  saChanged();saRefs=refs;saFile=file;saBatch=[];saRefSet=saWatch.reference_set;
  saWatchRecent=[entry,...saWatchRecent].slice(0,SA_WATCH_RECENT);
  await saAnalyse(refs,file,'');
  entry.result=saResult;entry.error=saResult?'':saError||'sa.watch.failed';
  saWatchAlert(saResult);
 }catch(error){
  if(error.status!==404){entry.error=error.message;saWatchRecent=[entry,...saWatchRecent.filter(e=>e!==entry)].slice(0,SA_WATCH_RECENT);}
 }
 saWatchTaking=false;saWatchPaint();
}
// ---------- alerts for watched files ----------
// Opt-in desktop notifications (a preference kept in this browser, like the language) and, while the tab is in the
// background, a count in its title. Only files the watcher analysed raise them; nothing leaves this computer.
const SA_NOTIFY_KEY='aegis-watch-notify';
let saNotifyMessage='';
function saNotifyOn(){
 try{return localStorage.getItem(SA_NOTIFY_KEY)==='1'&&'Notification' in window&&Notification.permission==='granted';}catch{return false;}
}
async function saNotifyToggle(on){
 saNotifyMessage='';
 if(!on)localStorage.removeItem(SA_NOTIFY_KEY);
 else if(!('Notification' in window))saNotifyMessage=t('sa.alert.unsupported');
 else{
  const permission=Notification.permission==='granted'?'granted':await Notification.requestPermission();
  if(permission==='granted'){localStorage.setItem(SA_NOTIFY_KEY,'1');saNotifyMessage=t('sa.alert.on');}
  else saNotifyMessage=t('sa.alert.denied');
 }
 saWatchPaint(true);
 document.getElementById('sa-notify')?.focus();
}
const saTitleBase=()=>document.title.replace(/^\([^)]*\) /,'');
function saWatchAlert(r){
 const alert=saAlert(r);
 if(!alert)return;
 if(document.hidden){pageBadge++;document.title=`(${N(pageBadge)}) ${saTitleBase()}`;}
 if(!saNotifyOn())return;
 const first=r.model.findings[0];
 const note=new Notification(t('sa.alert.title',{file:alert.file,n:N(alert.n)}),{body:first?saHeadlineText(first.finding,first.observation):'',tag:'aegisflow-watch'});
 note.onclick=()=>{window.focus();if(saResult===r)navigate('/analyze');else if(r.savedId)saOpenSaved(r.savedId);note.close();};
}
if(typeof document!=='undefined')document.addEventListener('visibilitychange',()=>{if(!document.hidden&&pageBadge){pageBadge=0;document.title=saTitleBase();}});
function saWatchStartTimer(){if(!saWatchTimer){saWatchTimer=setInterval(saWatchTick,SA_WATCH_MS);saWatchTick();}}
async function saWatchStart(folder,set){
 saWatchBusy=true;saWatchMessage='';saWatchPaint(true);
 try{saWatch=await request('/api/watch/start','POST',JSON.stringify({folder,reference_set:set}),JSON_HEADERS);saWatchOpen=false;}
 catch(error){saWatchMessage=error.message;}
 saWatchBusy=false;saWatchPaint(true);
 document.getElementById(saWatch?.watching?'sa-watch-title':'sa-watch-folder')?.focus();
}
async function saWatchStop(){
 saWatchBusy=true;saWatchPaint(true);
 try{saWatch=await request('/api/watch/stop','POST','{}',JSON_HEADERS);saWatchMessage=t('sa.watch.stopped');}
 catch(error){saWatchMessage=error.message;}
 saWatchBusy=false;saWatchPaint(true);
 document.getElementById('sa-watch-title')?.focus();
}
// Only the panel is repainted on each check, so focus and typing elsewhere on the page are kept.
// A background check never repaints the open form under the person's typing; their own clicks (force) always do.
function saWatchPaint(force=false){
 if(document.body.dataset.screen!=='analyze')return;
 const old=document.getElementById('sa-watch');
 if(!old||(!force&&saWatchOpen&&old.contains(document.activeElement)))return;
 const fresh=saWatchPanel();
 if(fresh)old.replaceWith(fresh);
}
function saWatchRecentList(){
 if(!saWatchRecent.length)return null;
 return h('ul',{class:'sa-watch-recent'},saWatchRecent.map(e=>{
  const r=e.result,state=saListState(r?.summary);
  return h('li',{class:state==='inconsistent'?'bad':e.error?'bad':state==='not_compared'?'':state?'ok':''},
   h('span',{class:'sa-watch-file',text:e.name}),
   h('span',{class:'sa-watch-state',text:e.error?tt(e.error,e.error):state?saListText(r.summary):t('sa.watch.working')}),
   r?.savedId&&r!==saResult?h('button',{type:'button',class:'text-button',onclick:()=>saOpenSaved(r.savedId)},t('sa.watch.open')):null);
 }));
}
function saWatchPanel(){
 if(!connected)return null;
 saWatchStartTimer();
 if(saLib===null){saLibLoad();}
 const w=saWatch,sets=saLib||[];
 const heading=h('div',{class:'panel-heading'},h('h2',{id:'sa-watch-title',tabindex:'-1',text:t('sa.watch.title')}),
  w?.watching?chip(t(w.problem?'sa.watch.paused':'sa.watch.on'),w.problem?'warn':'ok'):null);
 const body=[];
 if(w?.watching){
  body.push(h('p',{class:'sa-watch-line'},h('span',{class:'sa-watch-dot'+(w.problem?' paused':''),'aria-hidden':'true'}),
   h('span',{text:t('sa.watch.where',{folder:w.folder,set:w.reference_set})})));
  body.push(h('p',{class:'hint',text:w.problem?t('sa.watch.problem.'+w.problem):
   w.pending.length?t('sa.watch.queue',{n:N(w.pending.length)}):w.settling?t('sa.watch.settling'):t('sa.watch.waiting')}));
  body.push(saWatchRecentList());
  body.push(h('label',{class:'sa-watch-notify',for:'sa-notify'},
   h('input',{type:'checkbox',id:'sa-notify',checked:saNotifyOn()||null,onchange:e=>saNotifyToggle(e.target.checked)}),
   h('span',{},h('span',{text:t('sa.alert.toggle')}),h('small',{text:t('sa.alert.x')}))));
  if(saNotifyMessage)body.push(h('p',{class:'hint',role:'status',text:saNotifyMessage}));
  body.push(h('div',{class:'sa-watch-actions'},h('button',{type:'button',class:'secondary',disabled:saWatchBusy,onclick:saWatchStop},t('sa.watch.stop'))));
 }else if(!sets.length){
  body.push(h('p',{class:'hint',text:t('sa.watch.x')}),h('p',{class:'hint',text:t('sa.watch.needref')}));
 }else if(!saWatchOpen){
  body.push(h('p',{class:'hint',text:t('sa.watch.x')}),
   h('div',{class:'sa-watch-actions'},h('button',{type:'button',class:'secondary',onclick:()=>{saWatchOpen=true;saWatchMessage='';saWatchPaint(true);document.getElementById('sa-watch-folder')?.focus();}},t('sa.watch.open.form'))));
 }else{
  body.push(h('form',{class:'sa-watch-form',onsubmit:e=>{e.preventDefault();saWatchStart(document.getElementById('sa-watch-folder').value,document.getElementById('sa-watch-set').value);}},
   h('div',{class:'bl-field'},h('label',{for:'sa-watch-folder',text:t('sa.watch.folder')}),
    h('input',{id:'sa-watch-folder',type:'text',required:true,maxlength:'1024',autocomplete:'off',spellcheck:'false',placeholder:t('sa.watch.folder.ph'),value:saWatch?.folder||''}),
    h('small',{text:t('sa.watch.folder.x')})),
   h('div',{class:'bl-field'},h('label',{for:'sa-watch-set',text:t('sa.watch.set')}),
    h('select',{id:'sa-watch-set'},sets.map(set=>h('option',{value:set.name,selected:saRefSet===set.name?true:null,text:set.name})))),
   h('p',{class:'hint',text:t('sa.watch.rule')}),
   h('div',{class:'sa-watch-actions'},
    h('button',{type:'submit',class:'primary',disabled:saWatchBusy},t('sa.watch.start')),
    h('button',{type:'button',class:'secondary',onclick:()=>{saWatchOpen=false;saWatchMessage='';saWatchPaint(true);}},t('sa.lib.cancel')))));
 }
 if(saWatchMessage)body.push(h('p',{class:'hint',role:'status',text:saWatchMessage}));
 return h('section',{class:'panel sa-watch sa-noprint',id:'sa-watch','aria-labelledby':'sa-watch-title'},heading,...body.filter(Boolean));
}
// ---------- history ----------
// The reference files' SHA-256, as the engine computes them, for the provenance export; none when the browser cannot.
async function saDigests(files,names){
 try{
  return await Promise.all((files||[]).map(async(f,i)=>({name:names[i],
   sha256:[...new Uint8Array(await crypto.subtle.digest('SHA-256',await f.arrayBuffer()))].map(b=>b.toString(16).padStart(2,'0')).join('')})));
 }catch{return [];}
}
// The evidence beside the fixed checks (change points, relations, twin, usual level, the references' own variation,
// shared outages) and the relation map. It is saved with the analysis, so a reopened result reads the same as on the day it was made; a
// result too large for the store is saved without it.
const SA_EVIDENCE=['segments','relations','counterfactual','twin','profiles','variation','outage','net'],SA_VIEW_BYTES=650000;
function saEvidence(r){return Object.fromEntries(SA_EVIDENCE.filter(k=>r?.[k]).map(k=>[k,r[k]]));}
function saKeep(view,r,limit=SA_VIEW_BYTES){
 const full={...view,evidence:saEvidence(r)};
 return new TextEncoder().encode(JSON.stringify(full)).length<=limit?full:view;
}
// Every finished analysis is saved: the summary for the history list and trend, and the page's view for reopening.
async function saSave(seq){
 const r=saResult;
 const view=saKeep({comparison:r.comparison,record:r.record,profile:r.profile,refHeader:r.refHeader,curHeader:r.curHeader,health:r.health,
  series:r.series,example:r.example,notes:r.notes,limits:r.model.limitHits,refRates:r.model.refRates,codes:r.codes||[],
  refDigests:await saDigests(r.refFiles,r.refNames)},r);
 try{
  const saved=await request('/api/analyses/save','POST',JSON.stringify({file:r.fileName,references:r.refNames,as_of:r.body.as_of??null,
   summary:r.summary,run_id:null,view}),JSON_HEADERS);
  if(seq!==saSeq)return;
  r.savedId=saved.id;r.savedAt=saved.saved_at;r.review=saved.review||null;svList=null;
  if(saAi&&saAi.state!=='running'&&saAi.state!=='busy')saAnnotate(r);
 }catch{if(seq===saSeq){r.saveFailed=true;}}
 if(seq===saSeq){document.getElementById('sa-saved')?.replaceWith(saSavedNote(r));document.getElementById('sa-review')?.replaceWith(saReviewPanel(r));}
}
// The model comment (and its run, for the agent workflow) joins the saved analysis once the run has answered.
function saAnnotate(r){
 if(!r?.savedId||!saAi)return;
 request('/api/analyses/annotate','POST',JSON.stringify({id:r.savedId,ai:saAi,run_id:saAi.runId||afRun?.runId||null}),JSON_HEADERS).catch(()=>{});
}
function saSavedNote(r){
 return h('p',{class:'sa-saved-note sa-noprint',id:'sa-saved'},
  r.saveFailed?h('span',{text:t('sa.saved.failed')}):r.savedId?[saIcon('check'),h('span',{text:t(r.reopened?'sa.saved.reopened':'sa.saved.ok',{at:when(r.savedAt)})}),
   r.review?chip(t('rv.your',{verdict:t('rv.'+r.review.verdict)}),RV_TONE[r.review.verdict]):null,
   h('a',{href:'/saved',class:'route text-link',text:t('sa.saved.history')})]:h('span',{text:t('sa.saved.saving')}));
}
// ---------- the person's verdict ----------
// After the engine's result the person can record what it turned out to be: a real problem, a false alarm, or still
// being checked, with a short note. It is kept with the saved analysis and shown in the history and the reports, next
// to the engine's result; it never changes that result. The panel alone is repainted, so focus stays where it was.
const SA_REVIEWS=['confirmed','false_alarm','checking'],RV_TONE={confirmed:'bad',false_alarm:'ok',checking:'info'};
const RV_ICON={confirmed:'warn',false_alarm:'ok',checking:'info'};
let saReviewDraft=null,saReviewBusy=false,saReviewMessage='';
function saReviewFor(r){
 if(saReviewDraft?.id!==r.savedId){saReviewDraft={id:r.savedId,verdict:r.review?.verdict||null,note:r.review?.note||''};saReviewMessage='';}
 return saReviewDraft;
}
// The verdict the evidence speaks for, with its reason, the next step and what would change it: {verdict, why, params,
// next} as text keys, or null when there is nothing to decide. Fixed rules on the findings shown, not the local model,
// and never chosen for the person. A definite data error or a supported fault explanation suggests a real problem; a
// file that only covers other hours or modes, each at its usual level, a false alarm; everything else has to be checked.
function saAdvice(r,lags=[]){
 const m=r.model;
 if(saNoCommon(r))return null;
 const cards=[...m.findings,...m.inFile],check=c=>c.observation?.check||c.check,column=c=>c.observation?.column||c.column||null;
 if(!cards.length){
  // In the order of the sentence under the title, so both name the same sensor.
  const moved=saSegmentOnlyColumns(r,m),odd=saTwinOnly(r,m,moved),groups=[['segments',moved],['lag',lags.map(p=>p.b)],['twin',odd?[odd]:[]],['context',saContextOnly(r,m,moved)],['unfit',saTwinUnclear(r,m,moved)]];
  const [next,list]=groups.find(([,names])=>names.length)||[];
  return next?{verdict:'checking',why:'evidence',params:{list},next:'sa.do.'+next}:null;
 }
 const problems=cards.filter(c=>!saIsChange(c)),fault=c=>(c.supported||[]).find(hp=>hp.mechanism!=='genuine_change');
 const definite=problems.find(c=>[check(c),...(c.also||[])].some(x=>!SA_CHANGES.includes(x)));
 const explained=problems.find(fault);
 if(explained)return {verdict:'confirmed',why:'fault',params:{mechanism:fault(explained).mechanism,column:column(explained)},next:saNextAction(m)};
 if(definite)return {verdict:'confirmed',why:'definite',params:{check:check(definite),column:column(definite)},next:saNextAction(m)};
 if(problems.length)return {verdict:'checking',why:'large',params:{column:column(problems[0])},next:saNextAction(m)};
 const same=saSameContext(r,m),usual=[...same.sensors,...same.modes];
 if(same.sensors.length&&saAllTogether(r,m,usual))return {verdict:'false_alarm',why:'context',params:{},next:'sa.do.context.same'};
 if(saAllTogether(r,m,[...usual,...saTogether(r,m)]))return {verdict:'checking',why:'together',params:{},next:'sa.do.together'};
 return {verdict:'checking',why:'changes',params:{},next:'evidence'};
}
// What the language model adds to the suggestion: a text key and the mechanisms it names. Never a reason by itself.
function saAdviceModel(ai,advice){
 if(!ai)return null;
 if(ai.state==='running'||ai.state==='busy')return {key:'rv.adv.model.running',mechs:[]};
 if(ai.state==='not_asked')return {key:'rv.adv.model.not_asked',mechs:[]};
 if(ai.state!=='done')return {key:'rv.adv.model.none',mechs:[]};
 if(advice?.params?.mechanism&&ai.agreed.includes(advice.params.mechanism))return {key:'rv.adv.model.same',mechs:[advice.params.mechanism]};
 if(ai.agreed.length)return {key:'rv.adv.model.agreed',mechs:ai.agreed};
 return ai.modelOnly.length?{key:'rv.adv.model.only',mechs:ai.modelOnly}:{key:'rv.adv.model.none',mechs:[]};
}
// The comment in one sentence: whether the measurements stand behind what the model said.
function saCommentSum(c){return c.agreed.length?(c.modelOnly.length?'sa.ai.sum.mixed':'sa.ai.sum.agreed'):'sa.ai.sum.only';}
const saMechs=list=>list.map(m=>t('hy.mech.'+m)).join(', ');
const saAdviceWhy=a=>{const name=a.params.column?snName(a.params.column):'',what=a.params.mechanism?t('hy.mech.'+a.params.mechanism):a.params.check?saAdviceCheck(a.params.check):'';
 return t('rv.adv.why.'+a.why,{what:what+(name?' · '+name:''),column:name,list:(a.params.list||[]).map(snName).join(', ')});};
// A note the person can edit: the suggestion, its reason and the agents' sentences that fit into ``max`` characters.
function saDraftNote(lines,max=500){
 let out='';
 for(const line of lines){const next=out?out+'\n'+line:line;if(next.length>max)break;out=next;}
 return out;
}
function saAdviceDraft(a,found){
 return saDraftNote([t('rv.draft',{verdict:t('rv.'+a.verdict)}),saAdviceWhy(a),
  ...[...found.signal.slice(0,2),...found.care.slice(0,1)].map(x=>afName(x.id)+': '+t(x.claim.key,afParams(x.claim.params)))]);
}
// The agents' findings next to the suggestion; an agent's name opens its full output in the workflow panel below.
function saAdviceAgents(found){
 const side=(key,list)=>list.length?h('div',{class:'rv-side '+key},h('p',{class:'rv-side-t',text:t('rv.adv.'+key)}),
  h('ul',{},list.map(x=>h('li',{},h('button',{type:'button',class:'text-button',onclick:()=>{afSelected=x.id;afRepaint();document.querySelector('#af-panel .af-detail')?.scrollIntoView({block:'center'});},text:afName(x.id)+':'}),
   h('span',{text:' '+t(x.claim.key,afParams(x.claim.params))}))))):null;
 return [side('signal',found.signal),side('care',found.care)];
}
function saAdviceBox(a,found,ai){
 const model=saAdviceModel(ai,a);
 return h('div',{class:'rv-advice '+a.verdict,id:'rv-advice'},
  h('p',{class:'rv-advice-t'},h('span',{text:t('rv.adv.title')}),chip(t('rv.'+a.verdict),RV_TONE[a.verdict])),
  h('p',{},h('strong',{text:t('rv.adv.why')}),h('span',{text:' '+saAdviceWhy(a)})),
  ...(found?saAdviceAgents(found):[]),
  model?h('p',{},h('strong',{text:t('rv.adv.model')}),h('span',{text:' '+t(model.key,{list:saMechs(model.mechs)})})):null,
  h('p',{},h('strong',{text:t('rv.adv.next')}),h('span',{text:' '+t(a.next==='evidence'?'rv.adv.next.evidence':a.next,{list:(a.params.list||[]).map(snName).join(', ')})})),
  h('p',{},h('strong',{text:t('rv.adv.unless')}),h('span',{text:' '+t('rv.adv.unless.'+a.verdict)})),
  h('p',{class:'hint',text:t('rv.adv.x')}));
}
const saAdviceCheck=check=>STRINGS['bl.check.'+check]?t('bl.check.'+check):tt('pf.check.'+check,check);
function saReviewPanel(r){
 const rv=r.review;
 // A file that could not be compared with the reference (A4) has nothing to decide on: no verdict is asked for.
 if(!r.savedId||saPrinting&&!rv||r.summary?.mismatch&&!rv)return h('div',{id:'sa-review',hidden:true});
 if(saPrinting)return h('section',{class:'panel sa-review',id:'sa-review'},h('h2',{text:t('rv.title')}),
  h('p',{text:t('rv.print',{verdict:t('rv.'+rv.verdict),at:when(rv.at)})}),rv.note?h('p',{class:'rv-quote',text:rv.note}):null);
 const record=afRun?.record||null,d=saReviewFor(r),advice=saAdvice(r,r.reopened?[]:saLagItems(record)),found=advice&&record?afEvidence(record):null;
 const take=()=>{d.verdict=advice.verdict;if(!d.note.trim())d.note=saAdviceDraft(advice,found||{signal:[],care:[]});saReviewMessage=t('rv.taken');saReviewPaint('#rv-note');};
 return h('section',{class:'panel sa-review',id:'sa-review','aria-labelledby':'sa-review-title'},
  h('div',{class:'panel-heading'},h('h2',{id:'sa-review-title',text:t('rv.title')}),
   rv?chip(t('rv.'+rv.verdict),RV_TONE[rv.verdict]):chip(t('rv.none'),r.model.count?'warn':'muted')),
  h('p',{class:'hint',text:t('rv.x')}),
  advice?saAdviceBox(advice,found,saAi):!r.model.count?h('p',{class:'rv-advice false_alarm',id:'rv-advice',text:t('rv.adv.clean')}):null,
  advice&&d.verdict!==advice.verdict?h('div',{class:'button-row rv-take'},h('button',{type:'button',class:'secondary',id:'rv-take',onclick:take},t('rv.take'))):null,
  h('form',{class:'rv-form',onsubmit:e=>{e.preventDefault();saReviewSave(r,false);}},
   h('div',{class:'rv-choices',role:'group','aria-label':t('rv.choose')},SA_REVIEWS.map(v=>
    h('button',{type:'button',class:'rv-choice '+v+(d.verdict===v?' on':''),'aria-pressed':d.verdict===v?'true':'false',
     onclick:()=>{d.verdict=d.verdict===v?null:v;saReviewMessage='';saReviewPaint('.rv-choice.'+v);}},
     saIcon(RV_ICON[v]),h('span',{class:'rv-choice-t',text:t('rv.'+v)+(advice?.verdict===v?' · '+t('rv.adv.tag'):'')}),h('small',{text:t('rv.'+v+'.x')})))),
   h('label',{class:'rv-note-label',for:'rv-note',text:t('rv.note')}),
   h('textarea',{id:'rv-note',class:'rv-note',name:'note',maxlength:'500',rows:'3',placeholder:t('rv.note.ph'),
    oninput:e=>{d.note=e.target.value;},text:d.note}),
   h('div',{class:'button-row'},
    h('button',{type:'submit',class:'primary',id:'rv-save',disabled:saReviewBusy},t(rv?'rv.update':'rv.save')),
    rv?h('button',{type:'button',class:'text-button',id:'rv-clear',disabled:saReviewBusy,onclick:()=>saReviewSave(r,true)},t('rv.clear')):null),
   h('p',{class:'hint rv-status',role:'status',text:saReviewMessage||(rv?t('rv.at',{at:when(rv.at)}):'')})));
}
function saReviewPaint(focus){
 const old=document.getElementById('sa-review');
 if(!old||!saResult)return;
 old.replaceWith(saReviewPanel(saResult));
 document.getElementById('sa-saved')?.replaceWith(saSavedNote(saResult));
 document.getElementById('sa-update')?.replaceWith(saUpdatePanel(saResult));
 if(focus)document.querySelector('#sa-review '+focus)?.focus();
}
async function saReviewSave(r,clear){
 const d=saReviewFor(r);
 if(!clear&&!d.verdict){saReviewMessage=t('rv.pick');saReviewPaint('.rv-choice');return;}
 saReviewBusy=true;saReviewPaint();
 try{
  const saved=await request('/api/analyses/review','POST',JSON.stringify({id:r.savedId,verdict:clear?null:d.verdict,note:clear?'':d.note}),JSON_HEADERS);
  r.review=saved.review;saReviewDraft=null;svList=null;
  saReviewFor(r);saReviewMessage=t(saved.review?'rv.saved':'rv.cleared',{at:when(saved.review?.at)});
 }catch{saReviewMessage=t('rv.failed');}
 saReviewBusy=false;
 if(saResult===r)saReviewPaint('#rv-save');
}
// Reopen a saved analysis: the verdict, findings and charts come from the saved view; the files are not needed.
async function saOpenSaved(id){
 if(!requireSession())return;
 const batch=saBatchActive()?null:saBatchRun;  // a finished batch list stays, so its other files can be opened too
 saChanged();
 saBatchRun=batch;
 try{
  const item=await request('/api/analyses/'+encodeURIComponent(id));
  const v=item.view;
  saResult={...saEvidence(v.evidence),model:saModel(v.comparison,v.record,v.profile,v.limits||[],v.refRates||null),record:v.record,profile:v.profile,body:{as_of:item.as_of},example:v.example||null,
   refNames:item.references,fileName:item.file,notes:v.notes||[],comparison:v.comparison,refHeader:v.refHeader,curHeader:v.curHeader,
   health:v.health,series:v.series||{},codes:v.codes||[],summary:item.summary,savedId:item.id,savedAt:item.saved_at,review:item.review||null,reopened:true};
  saWithin(saResult,item.summary?.problems??saResult.model.problems);
  saAi=item.ai||{state:'not_asked'};
  navigate('/analyze');
  if(item.run_id){
   try{const detail=await request('/api/agents/runs/'+encodeURIComponent(item.run_id));afRun={runId:item.run_id,activity:detail.activity||[],record:detail.record};
    // "Ask again" on a reopened analysis used to save a failure over the comment; the stored run still has the answer.
    if(saAi.state==='error'&&detail.record&&saResult?.savedId===id)saAi=saComment(detail);}
   catch{afRun={runId:null,activity:[],record:null,gone:true};}
   if(saResult?.savedId===id)render();  // the panel appears only now that its run is known
  }
 }catch{saError='sa.err.saved';render();}
}
// The comment panel alone is repainted while the model works, so focus elsewhere on the page is kept.
function saPaintAi(){
 const old=document.getElementById('sa-ai');
 if(!old)return;
 const fresh=saComments();
 old.replaceChildren(...fresh.childNodes);
 for(const name of ['class','aria-busy'])if(fresh.hasAttribute(name))old.setAttribute(name,fresh.getAttribute(name));else old.removeAttribute(name);
 document.getElementById('sa-steps')?.replaceWith(saStepList());
}
function saSetAi(comment){
 const changed=JSON.stringify(comment)!==JSON.stringify(saAi);
 saAi=comment;
 if(!changed)return;
 saPaintAi();saReviewRefresh();
}
// The suggestion names what the agents and the model said; a person typing in the panel is not interrupted.
function saReviewRefresh(){
 const review=document.getElementById('sa-review');
 if(review&&saResult&&!review.contains(document.activeElement))review.replaceWith(saReviewPanel(saResult));
}
// The advisory comment: one agent run on the same files. An earlier run (for files since replaced) may still hold the
// runtime: the start waits for it at most SA_POLL_MAX seconds, and the answer is then polled for its own SA_POLL_MAX
// seconds. ``runId`` resumes polling a run already started. Only one loop runs per analysis.
let saAsking=0;
async function saAsk(seq,runId=null){
 if(saAsking===seq||seq!==saSeq)return;
 // A reopened analysis has no files (they are never saved): a new run cannot start, and its saved comment must stay.
 if(!runId&&!saResult?.body?.csv_b64)return;
 saAsking=seq;
 const r=saResult,expect={sha:r.model.sha,baselineDigest:r.model.baselineDigest,asOf:r.body.as_of??null};
 let comment=null;
 try{
  for(let i=0;i<SA_POLL_MAX&&!runId;i++){
   try{({run_id:runId}=await request('/api/agents/run','POST',JSON.stringify({csv_b64:r.body.csv_b64,baseline:SA_BASELINE,as_of:r.body.as_of,name:r.fileName,team:'sensor',references_b64:r.refsB64||[]}),JSON_HEADERS));}
   catch(failure){
    if(failure.status!==409)throw failure;
    if(seq!==saSeq)return;
    saSetAi({state:'busy'});await saSleep(SA_POLL_MS);
   }
   if(seq!==saSeq)return;
  }
  if(!runId)comment={state:'busy_end'};
  else{
   afRun={runId,activity:[],record:null};afRepaint();
   saSetAi({state:'running',runId});
   comment={state:'timeout',runId};
   for(let i=0;i<SA_POLL_MAX;i++){
    await saSleep(SA_POLL_MS);
    if(seq!==saSeq)return;
    const detail=await request('/api/agents/runs/'+encodeURIComponent(runId));
    if(seq!==saSeq)return;
    afRun={runId,activity:detail.activity||[],record:detail.record||null,decisions:detail.decisions||{}};afRepaint();saFixRepaint();
    const now=saComment(detail,expect);
    if(now.state!=='running'){comment=now;break;}
   }
  }
 }catch(failure){comment={state:'error',runId};}
 finally{if(saAsking===seq)saAsking=0;}
 if(seq!==saSeq)return;
 saSetAi(comment);
 saAnnotate(saResult);
}
async function saExample(example){
 if(saBusy||!requireSession())return;
 saChanged();
 try{
  const load=async name=>{const response=await fetch('/examples/'+name,{cache:'no-store'});if(!response.ok)throw new Error();
   return new File([await response.blob()],name,{type:'text/csv'});};
  const [reference,file]=await Promise.all([load('reference.csv'),load(example.file)]);
  saRefs=[reference];saFile=file;saBatch=[];saRefSet=null;
  await saAnalyse([reference],file,SA_AS_OF,example.key);
 }catch{saError='sa.err.example';render();}
}

// ---------- drawing ----------
// Icons are decorative (aria-hidden): every state they mark is also written as text next to them.
const SA_ICONS={
 ref:'M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3zM4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3',
 file:'M6 2.5h8l4 4v15H6zM14 2.5v4h4M9 12h6M9 16h6',
 upload:'M12 15V4M7.5 8.5 12 4l4.5 4.5M4 15v5h16v-5',
 play:'M7 4.5v15l12-7.5z',
 ok:'M12 2.5a9.5 9.5 0 1 0 0 19 9.5 9.5 0 0 0 0-19zM7.5 12.2l3 3 6-6.2',
 warn:'M12 3 22 20.5H2zM12 9.5v5M12 17.6v.4',
 info:'M12 2.5a9.5 9.5 0 1 0 0 19 9.5 9.5 0 0 0 0-19zM12 11v6M12 7.4v.4',
 skip:'M12 2.5a9.5 9.5 0 1 0 0 19 9.5 9.5 0 0 0 0-19zM8 12h8',
 check:'M5 12.5l4.5 4.5L19 7.5',
 spark:'M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M18 6l-2.5 2.5M8.5 15.5 6 18',
 print:'M7 8V3h10v5M7 17H4v-7h16v7h-3M7 14h10v7H7z',
 ex_unit:'M4 20h16M6 16v4M10.5 12v8M15 7v13M19.5 3v17',
 ex_offset:'M3 18c3-3 6 3 9 0s6 3 9 0M3 10c3-3 6 3 9 0s6 3 9 0M12 13.5V9',
 ex_values:'M3 16l3.5-5 3 3M14.5 10l3 3 3.5-5M11 12.5h.01M13 12.5h.01',
 ex_rows:'M4 6h16M4 10h16M4 14h7M4 18h4',
 ex_healthy:'M3 13l3-3 3 4 3-7 3 9 3-5 3 2'
};
function saIcon(name){
 const svg=svgEl('svg',{viewBox:'0 0 24 24',class:'sa-ico','aria-hidden':'true',focusable:'false'});
 svg.append(svgEl('path',{d:SA_ICONS[name]}));
 return svg;
}
function saSize(bytes){
 if(bytes<1024)return t('sa.size.b',{v:N(bytes)});
 const kb=bytes/1024;
 return kb<1024?t('sa.size.kb',{v:kb.toLocaleString(locale(),{maximumFractionDigits:1})}):t('sa.size.mb',{v:(kb/1024).toLocaleString(locale(),{maximumFractionDigits:1})});
}
const saRange=(lo,hi)=>lo===hi?N(lo):`${N(lo)}–${N(hi)}`;

function saStepList(){
 return h('ol',{class:'sa-steps',id:'sa-steps','aria-label':t('sa.steps.label')},saSteps({busy:saBusy,result:saResult,ai:saAi}).map((s,i)=>
  h('li',{class:'sa-step '+s.state,'aria-current':s.state==='active'?'step':null},
   h('span',{class:'sa-step-n','aria-hidden':'true'},s.state==='done'?saIcon('check'):String(i+1)),
   h('span',{class:'sa-step-name',text:t('sa.step.'+s.key)}),
   h('span',{class:'sr-only',text:t('sa.step.state.'+s.state)}))));
}
function saHero(){
 return h('section',{class:'sa-hero','aria-labelledby':'sa-hero-title'},
  h('div',{class:'sa-hero-copy'},
   h('p',{class:'sa-kicker'},h('span',{text:t('sa.hero.kicker')})),
   h('h2',{id:'sa-hero-title',text:t('sa.hero.title')}),
   h('p',{class:'sa-lede',text:t('sa.hero.x')})),
  saStepList());
}
// A drop zone is the visible label of a real file input: a click, Enter or Space opens the picker, a drop sets the files.
function saZone(kind){
 const f=saFields(),input=kind==='refs'?f.refs:f.file,files=kind==='refs'?saRefs:saFile?[saFile,...saBatch]:[];
 const zone=h('div',{class:'sa-zone'+(files.length?' filled':''),'data-zone':kind},input,
  h('label',{for:input.id,class:'sa-zone-label'},
   h('span',{class:'sa-zone-icon'},saIcon(kind==='refs'?'ref':'file')),
   h('strong',{class:'sa-zone-title',text:t(kind==='refs'?'sa.ref.label':'sa.new.label')}),
   h('span',{class:'sa-zone-hint',text:t(kind==='refs'?'sa.zone.refs':'sa.zone.file')}),
   h('span',{class:'sa-zone-cta'},saIcon('upload'),h('span',{text:t(files.length?'sa.zone.change':'sa.zone.choose')}))),
  files.length?h('ul',{class:'sa-file-chips','aria-label':t('sa.zone.chosen')},files.map(x=>h('li',{},saIcon('file'),
   h('span',{class:'sa-file-name',text:x.name}),h('small',{text:saSize(x.size)})))):null);
 zone.ondragenter=zone.ondragover=e=>{e.preventDefault();zone.classList.add('over');};
 zone.ondragleave=e=>{if(!zone.contains(e.relatedTarget))zone.classList.remove('over');};
 zone.ondrop=e=>{
  e.preventDefault();zone.classList.remove('over');
  const dropped=[...(e.dataTransfer?.files||[])];
  if(!dropped.length||saBusy)return;
  if(kind==='refs'){saRefs=dropped;saRefSet=null;}else{saFile=dropped[0];saBatch=dropped.slice(1,SA_MAX_BATCH);}
  saChanged();
 };
 return zone;
}
function saFileLimitsText(){
 const mb=b=>N(b/1e6)+' MB';
 return t('sa.filelimits',{rows:N(SA_LIMITS.rows),columns:N(SA_LIMITS.columns),csv:mb(SA_LIMITS.csvBytes),file:mb(SA_LIMITS.fileBytes)});
}
function saFilesPanel(){
 const f=saFields();
 return h('section',{class:'panel sa-files','aria-labelledby':'sa-files-title'},
  h('div',{class:'panel-heading'},h('h2',{id:'sa-files-title',text:t('sa.files.title')}),h('small',{text:t('sa.files.local')})),
  h('div',{class:'sa-zones'},saZone('refs'),h('span',{class:'sa-vs','aria-hidden':'true',text:'vs'}),saZone('file')),
  h('p',{class:'hint sa-file-limits',id:'sa-file-limits',text:saFileLimitsText()}),
  typeof pfPanel==='function'?pfPanel():null,
  h('div',{class:'sa-run-row'},
   h('div',{class:'bl-field sa-sens'},h('label',{for:f.sens.id,text:t('sa.sens.label')}),f.sens,h('small',{text:t('sa.sens.x')})),
   h('button',{type:'button',class:'primary sa-run',id:'sa-run',disabled:saBusy||saBatchActive(),'aria-busy':saBusy?'true':null,onclick:saRunAll},
    saBusy?h('span',{class:'sa-spinner','aria-hidden':'true'}):saIcon('play'),
    h('span',{text:saBusy?t('sa.busy'):saBatch.length?t('sa.run.batch',{n:N(saBatch.length+1)}):t('sa.run')}))),
  saError?h('p',{class:'hint bad sa-error',id:'sa-error',role:'alert',tabindex:'-1'},saIcon('warn'),h('span',{text:tt(saError,saError)})):null,
  h('div',{class:'sa-examples'},
   h('div',{class:'sa-examples-head'},h('h3',{text:t('sa.examples.title')}),chip(t('sa.example.synthetic'),'muted')),
   h('p',{class:'hint',text:t('sa.examples.x')}),
   h('ul',{class:'sa-example-grid'},SA_EXAMPLES.map(e=>h('li',{},
    h('button',{type:'button',class:'sa-example'+(saResult?.example===e.key?' current':''),'data-example':e.key,disabled:saBusy,
     'aria-pressed':saResult?.example===e.key?'true':'false',onclick:()=>saExample(e)},
     h('span',{class:'sa-example-icon '+e.key},saIcon('ex_'+e.key)),
     h('strong',{text:t('sa.ex.'+e.key)}),
     h('span',{class:'sa-example-x',text:t('sa.exd.'+e.key)})))))));
}

// ---------- verdict ----------
const SA_TONE={inconsistent:'warn',consistent:'ok',consistent_partial:'info'};
function saTile(label,value,tone,note){
 return h('div',{class:'sa-tile '+(tone||'')},h('dt',{text:label}),h('dd',{},h('span',{class:'sa-tile-v',text:value}),note?h('small',{text:note}):null));
}
// No data column of the new file is in the reference (the time column aside): the file is from another device or in
// another layout, so the page says that once instead of a missing and an added card for every column.
function saNoCommon(r){
 const time=new Set((r.profile?.columns||[]).filter(c=>c.role==='timestamp').map(c=>c.name));
 const ref=new Set(r.refHeader||[]),data=(r.curHeader||[]).filter(n=>!time.has(n));
 return ref.size>0&&data.length>0&&!data.some(n=>ref.has(n));
}
function saMismatch(r){
 return h('section',{class:'panel sa-verdict inconsistent',id:'sa-verdict',tabindex:'-1','aria-labelledby':'sa-verdict-title'},
  h('div',{class:'sa-verdict-top'},
   h('span',{class:'sa-mark warn'},saIcon('warn')),
   h('div',{class:'sa-verdict-copy'},
    h('p',{class:'sa-kicker',text:t('sa.verdict.kicker')}),
    h('h2',{id:'sa-verdict-title',text:t('sa.mismatch.title')}),
    h('p',{class:'sa-verdict-x',text:t('sa.mismatch.x',{ref:r.refHeader.join(', '),file:r.curHeader.join(', ')})}),
    h('p',{class:'sa-do'},h('strong',{text:t('sa.do.title')}),h('span',{text:' '+t('sa.mismatch.do')})),
    h('p',{class:'sa-chosen'},h('span',{text:t('sa.chosen',{ref:r.refNames.join(', '),file:r.fileName})})),
    saSavedNote(r))));
}
// A finding that rests on one or two references (docs/evaluation/reference-count.md); the built-in examples have one by design.
function saFewRefs(r,review){return !r.example&&r.refNames.length<3&&(review||r.model.state==='inconsistent');}
function saVerdict(r){
 if(saNoCommon(r))return saMismatch(r);
 const m=r.model,c=r.health.counts,vol=r.comparison.measurements.volume,moved=saSegmentOnlyColumns(r,m),lags=r.reopened?[]:saLagItems(afRun?.record);
 // No problem card, but a sensor's level moved inside the file or two sensors fell out of step, or a sensor left
 // what the others say: a change to review
 // (yellow), never "no inconsistency".
 const odd=saTwinOnly(r,m,moved),apart=saContextOnly(r,m,moved),unfit=lags.length?[]:saTwinUnclear(r,m,moved),review=(moved.length>0||lags.length>0||!!odd||apart.length>0||unfit.length>0)&&m.state!=='inconsistent',tone=review?'warn':SA_TONE[m.state],extra=moved.length+lags.length+(odd?1:0)+apart.length+(unfit.length?1:0);
 // One reading per sensor: the context says more than "they moved together".
 const usual=saUsualModes(r),modeOnly=[...new Set([...m.findings,...m.inFile].filter(c=>c.within&&usual.includes(c.observation?.column??c.column)).map(c=>c.observation?.column??c.column))];
 const same=saSameContext(r,m),explained=[...same.sensors,...same.modes],together=saTogether(r,m).filter(n=>!explained.includes(n)),spread=saOwnSpread(r,m).filter(n=>!explained.includes(n)&&!together.includes(n)&&m.findings.every(c=>c.observation.column!==n||saIsChange(c))),apartOnly=!moved.length&&!lags.length&&!odd&&apart.length&&m.state!=='inconsistent';
 const lagOnly=!moved.length&&lags.length&&m.state!=='inconsistent',twinOnly=!moved.length&&!lags.length&&odd&&m.state!=='inconsistent',unfitOnly=!moved.length&&!odd&&!apart.length&&unfit.length&&m.state!=='inconsistent';
 return h('section',{class:'panel sa-verdict '+(review?'inconsistent':m.state),id:'sa-verdict',tabindex:'-1','aria-labelledby':'sa-verdict-title'},
  h('div',{class:'sa-verdict-top'},
   h('span',{class:'sa-mark '+tone},saIcon(tone==='warn'?'warn':tone==='ok'?'ok':'info')),
   h('div',{class:'sa-verdict-copy'},
    h('p',{class:'sa-kicker',text:t('sa.verdict.kicker')}),
    h('h2',{id:'sa-verdict-title',text:review?t(extra===1?'sa.title.onlychanges.one':'sa.title.onlychanges',{n:N(extra)}):saTitle(m)}),
    h('p',{class:'sa-verdict-x',text:t(review?(moved.length?'sa.verdict.segments':lags.length?'sa.verdict.lag':apartOnly?'sa.verdict.context':unfitOnly?'sa.verdict.unfit':r.twin?'sa.verdict.twin':'sa.verdict.twin.saved'):saVerdictKey(m),{list:odd?snName(odd):(unfitOnly?unfit:apart).map(snName).join(', ')})}),
    m.inFile.length?h('p',{class:'sa-split',text:t('sa.split',{diff:N(m.differences),file:N(m.inFile.length)})}):null,
    m.usual?.length?h('div',{class:'sa-split sa-usual'},h('p',{text:t('sa.usual.rule')}),h('ul',{},m.usual.map(u=>h('li',{text:saUsualText(u)})))):null,
    ...saOutages(r,m).map(o=>h('p',{class:'sa-split sa-together',text:t(o.cards.length===m.problems?'sa.out.verdict.all':'sa.out.verdict',{n:N(o.cards.length),of:N(m.problems??m.count)})})),
    together.length?h('p',{class:'sa-split sa-together',text:t(together.length===1?'sa.together.single':'sa.together',{list:together.map(snName).join(', ')})}):null,
    same.sensors.length?h('p',{class:'sa-split sa-together',text:t('sa.context.same',{list:same.sensors.map(snName).join(', ')})}):null,
    modeOnly.length?h('p',{class:'sa-split sa-together',text:t('sa.context.mode',{list:modeOnly.map(snName).join(', ')})}):null,
    spread.length?h('p',{class:'sa-split sa-together',text:t('sa.spread.same',{list:spread.map(snName).join(', ')})}):null,
    unfit.length&&!unfitOnly?h('p',{class:'sa-split',text:t('sa.unfit',{list:unfit.map(snName).join(', ')})}):null,
    apart.length&&!apartOnly?h('p',{class:'sa-split',text:t('sa.context.apart',{list:apart.map(snName).join(', ')})}):null,
    saDirtyShown(m).length?h('p',{class:'sa-split sa-dirty',text:t('sa.dirty',{list:saDirtyShown(m).map(snName).join(', ')})}):null,
    saCodesWithoutCard(r.codes,m).length?h('p',{class:'sa-split sa-code',text:t('sa.codes.other',{list:saCodesWithoutCard(r.codes,m).map(c=>snName(c.column)+': '+saCodeItems([c])).join('; ')})}):null,
    h('p',{class:'sa-do'},h('strong',{text:t('sa.do.title')}),h('span',{text:' '+(saOutages(r,m).some(o=>o.cards.length===m.problems)?t('sa.out.do'):lagOnly?t('sa.do.lag',{list:lags.map(p=>snName(p.b)).join(', ')}):twinOnly?t('sa.do.twin',{list:snName(odd)}):apartOnly?t('sa.do.context',{list:apart.map(snName).join(', ')}):unfitOnly?t('sa.do.unfit',{list:unfit.map(snName).join(', ')}):!odd&&!apart.length&&!lags.length&&same.sensors.length&&saAllTogether(r,m,[...together,...explained])?t('sa.do.context.same'):!odd&&!apart.length&&!lags.length&&saAllTogether(r,m)?t('sa.do.together'):!odd&&!apart.length&&!lags.length&&spread.length&&saAllTogether(r,m,[...spread,...together,...explained])?t('sa.do.spread',{list:spread.map(snName).join(', ')}):t(saNextAction(m,moved),{list:moved.map(snName).join(', ')}))})),
    saFewRefs(r,review)?h('p',{class:'sa-split sa-fewrefs',text:t('sa.fewrefs',{n:N(r.refNames.length)})}):null,
    h('p',{class:'sa-chosen'},h('span',{text:t('sa.chosen',{ref:r.refNames.join(', '),file:r.fileName})}),r.example?chip(t('sa.example.tag'),'info'):null),
    r.notes?.length?h('ul',{class:'sa-notes'},r.notes.map(n=>h('li',{},saIcon('info'),h('span',{text:saNoteText(n)})))):null,
    saSavedNote(r))),
  h('dl',{class:'sa-tiles'},
   (ft=>saTile(t(ft.label),N(ft.value),ft.tone,t(ft.note.key,Object.fromEntries(Object.entries(ft.note.params).map(([k,v])=>[k,N(v)])))))(saFindingsTile(m,review?extra:0)),
   saTile(t('sa.tile.checks'),t('sa.tile.checks.v',{ok:N(c.ok),run:N(c.ok+c.changed)}),c.changed?'warn':'ok',c.skipped?t('sa.tile.checks.x',{n:N(c.skipped)}):t('sa.tile.checks.all')),
   saTile(t('sa.tile.records'),`${saRange(vol.baseline_min,vol.baseline_max)} → ${N(m.records)}`,'',t('sa.tile.records.x')),
   saTile(t('sa.tile.columns'),`${N(r.refHeader.length)} → ${N(r.curHeader.length)}`,'',t('sa.tile.columns.x'))),
  saCoverageBox(r),
  h('details',{class:'sa-tech',open:saPrinting||null},h('summary',{text:t('sa.tech.title')}),
   h('p',{class:'hint',text:t('sa.summary',{file:r.fileName,n:N(m.records),asof:m.asOf||t('sa.asof.none')})}),
   h('dl',{class:'sa-ids'},h('dt',{text:t('sa.report.sha')}),h('dd',{},h('code',{text:m.sha})),
    h('dt',{text:t('sa.report.baseline')}),h('dd',{},h('code',{text:m.baselineDigest})))));
}

function saCoverageBox(r){
 const cov=saCoverage(r.model,r.health);
 return h('div',{class:'sa-coverage'},
  h('p',{},saIcon('check'),h('span',{text:t('sa.cov.records',{n:N(cov.records)})})),
  h('p',{},saIcon(cov.skipped.length?'skip':'check'),h('span',{text:t(cov.skipped.length?'sa.cov.some':'sa.cov.all',{ran:N(cov.ran),n:N(cov.skipped.length)})})),
  cov.skipped.length?h('ul',{class:'sa-cov-skipped'},cov.skipped.map(n=>h('li',{},
   h('strong',{text:t('bl.check.'+n.check)+(n.column?' · '+snName(n.column):'')}),h('span',{text:' — '+blReason(n)})))):null,
  null);
}
// How the reader understood numbers, empty marks and dates written another way, and the columns it could not read as
// numbers. Views saved before this was kept have neither.
function saReadParts(n){
 const r=n.readAs||{},missing=Object.entries(r.missing||{});
 return [r.numbers?.length?t('sa.note.numbers',{columns:r.numbers.join(', ')}):null,
  missing.length?t('sa.note.missing',{list:missing.map(([name,count])=>name+' ('+N(count)+')').join(', ')}):null,
  ...Object.entries(r.dates||{}).map(([column,order])=>t('sa.note.date.'+order,{column})),
  ...(r.joined||[]).map(([date,time])=>t('sa.note.joined',{date,time})),
  n.unread?.length?t('sa.note.unread',{columns:n.unread.join(', ')}):null].filter(Boolean);
}
// What the file reader converted, in one sentence per file.
function saNoteText(n){
 const parts=[n.format==='xlsx'?t('sa.note.xlsx',{sheet:n.sheet||'1'}):n.delimiter===';'?t('sa.note.semicolon'):n.delimiter==='\t'?t('sa.note.tab'):null,
  n.encoding==='cp1254'?t('sa.note.cp1254'):null,n.decimal.length?t('sa.note.decimal',{columns:n.decimal.join(', ')}):null,...saReadParts(n)].filter(Boolean);
 return n.name+': '+parts.join('; ');
}
// ---------- health matrix ----------
const SA_CELL_ICON={ok:'ok',changed:'warn',skipped:'skip',optional:'skip'};
function saCellBody(c,check){
 if(c.state==='na')return [h('span',{class:'sa-na','aria-hidden':'true',text:'—'}),h('span',{class:'sr-only',text:t('sa.cell.na')})];
 const label=c.state==='changed'&&c.reason?t('sa.cell.'+c.reason):t('sa.cell.'+c.state);
 return [saIcon(SA_CELL_ICON[c.state]),h('span',{class:'sa-cell-t',text:label}),
  c.state==='skipped'?h('small',{class:'sa-cell-why',text:blReason({check,reason:c.reason})}):c.state==='optional'?h('small',{class:'sa-cell-why',text:t('sa.optional.why')}):null];
}
function saMatrix(r){
 const hm=r.health,cell=(c,check)=>h('td',{class:'sa-cell '+c.state},saCellBody(c,check));
 const file=[['volume','volume_change'],['sampling','sampling_interval_change'],['freshness','freshness']];
 return h('section',{class:'panel sa-matrix','aria-labelledby':'sa-matrix-title'},
  h('div',{class:'panel-heading'},h('h2',{id:'sa-matrix-title',text:t('sa.matrix.title')}),
   h('div',{class:'sa-counts'},chip(t('sa.count.ok',{n:N(hm.counts.ok)}),'ok'),chip(t('sa.count.changed',{n:N(hm.counts.changed)}),hm.counts.changed?'warn':'muted'),
    chip(t('sa.count.skipped',{n:N(hm.counts.skipped)}),'muted'))),
  h('p',{class:'hint',text:t('sa.matrix.x')}),
  h('ul',{class:'sa-file-checks'},file.filter(([k])=>hm.file[k].state!=='optional').map(([k,check])=>h('li',{class:'sa-file-check '+hm.file[k].state},
   h('span',{class:'sa-file-check-name',text:t('sa.matrix.'+k)}),h('span',{class:'sa-cell '+hm.file[k].state},saCellBody(hm.file[k],check))))),
  h('div',{class:'sa-table-wrap',tabindex:'0',role:'region','aria-labelledby':'sa-matrix-title'},
   h('table',{class:'sa-table'},
    h('thead',{},h('tr',{},['sa.matrix.column','sa.matrix.schema','sa.matrix.empty','sa.matrix.dist'].map(k=>h('th',{scope:'col',text:t(k)})))),
    h('tbody',{},hm.columns.map(c=>h('tr',{class:[c.schema,c.empty,c.distribution].some(x=>x.state==='changed')?'hot':null},
     h('th',{scope:'row'},snCell(c.name)),cell(c.schema,'schema'),cell(c.empty,'empty_rate_change'),cell(c.distribution,'distribution_shift')))))));
}

// ---------- charts (SVG, presentation attributes and classes only) ----------
function saPath(points,x,y,breakGaps){
 let d='',prev=null;
 for(const p of points){d+=(prev===null||(breakGaps&&p.i-prev>1)?'M':'L')+x(p.i).toFixed(1)+' '+y(p.v).toFixed(1);prev=p.i;}
 return d;
}
let saChartId=0;
// Narrow screens get a smaller drawing, so its text stays readable when scaled to the width.
const saNarrow=()=>typeof matchMedia==='function'&&!matchMedia('(min-width:700px)').matches;
// Round axis values (steps of 1, 2, 2.5 or 5 times a power of ten) inside [lo, hi].
function saTicks(lo,hi){
 const raw=(hi-lo)/4,mag=10**Math.floor(Math.log10(raw)),step=[1,2,2.5,5,10].map(k=>k*mag).find(v=>v>=raw),out=[];
 for(let v=Math.ceil(lo/step)*step;v<=hi+step*1e-9;v+=step)out.push(Number(v.toPrecision(12)));
 return out;
}
// A numeric column: the new series, the first reference faintly behind it, the reference band (mean ± 3 sd over all
// reference files) and the empty cells as a strip under the axis. Both series are stretched over the same width.
function saLineChart(name,r){
 const sr=r.series?.[name];
 if(!sr)return null;
 const {cs,rs,band}=sr;
 let {lo,hi}=sr;
 if(lo===hi){lo-=1;hi+=1;}
 const pad=(hi-lo)*0.06;lo-=pad;hi+=pad;
 const narrow=saNarrow(),W=narrow?380:720,H=narrow?230:240,l=narrow?46:60,rr=narrow?8:14,top=14,plotB=H-44,strip=plotB+8;
 const xOf=n=>i=>l+(n>1?i/(n-1):0.5)*(W-l-rr),y=v=>top+(hi-v)/(hi-lo)*(plotB-top);
 const xc=xOf(sr.curLen),xr=xOf(sr.refLen);
 const id='sa-ch-'+(++saChartId),summary=saChartSummary(sr);
 const svg=svgEl('svg',{viewBox:`0 0 ${W} ${H}`,class:'sa-chart'+(narrow?' narrow':''),role:'img','aria-labelledby':`${id}-t ${id}-d`});
 const title=svgEl('title',{id:id+'-t'}),desc=svgEl('desc',{id:id+'-d'});
 title.textContent=t('sa.chart.label',{column:snName(name)});desc.textContent=summary;
 svg.append(title,desc);
 for(const v of saTicks(lo,hi)){
  svg.append(svgEl('line',{x1:l,x2:W-rr,y1:y(v),y2:y(v),class:'sa-grid'}),svgText(blNum(v),{x:l-8,y:y(v)+4,class:'sa-axis','text-anchor':'end'}));
 }
 if(band){
  const b0=Math.max(top,y(band[1])),b1=Math.min(plotB,y(band[0]));
  if(b1>b0)svg.append(svgEl('rect',{x:l,y:b0,width:W-l-rr,height:b1-b0,class:'sa-band'}));
  svg.append(svgEl('line',{x1:l,x2:W-rr,y1:y(rs.mean),y2:y(rs.mean),class:'sa-mean'}));
 }
 svg.append(svgEl('path',{d:saPath(sr.refPts,xr,y,sr.refFull),class:'sa-line ref'}));
 svg.append(svgEl('path',{d:saPath(sr.curPts,xc,y,sr.curFull),class:'sa-line cur'}));
 svg.append(svgEl('line',{x1:l,x2:W-rr,y1:plotB,y2:plotB,class:'sa-axis-line'}));
 // Empty cells: consecutive runs become one block on the strip under the axis.
 const step=(W-l-rr)/Math.max(1,sr.curLen-1);
 for(const [a,b] of sr.runs)svg.append(svgEl('rect',{x:xc(a)-step/2,y:strip,width:Math.max(2,(b-a+1)*step),height:7,class:'sa-empty'}));
 svg.append(svgText('1',{x:l,y:H-8,class:'sa-axis','text-anchor':'start'}),
  svgText(N(sr.curLen),{x:W-rr,y:H-8,class:'sa-axis','text-anchor':'end'}),
  svgText(t('sa.chart.x'),{x:(l+W-rr)/2,y:H-8,class:'sa-axis','text-anchor':'middle'}));
 // Where the level changed (A20 evidence): a line at the record, and each side's level without the cycle.
 const cp=saStrongChange(r,name);
 if(cp&&sr.curLen>1){
  const at=xc(cp.record-1);
  for(const side of [cp.before,cp.after])if(side.mean>=lo&&side.mean<=hi)
   svg.append(svgEl('line',{x1:xc(side.records[0]-1),x2:xc(side.records[1]-1),y1:y(side.mean),y2:y(side.mean),class:'sa-seg'}));
  svg.append(svgEl('line',{x1:at,x2:at,y1:top,y2:plotB,class:'sa-cp'}),
   svgText(t('sa.cp.mark',{n:N(cp.record)}),{x:Math.min(at+6,W-rr-4),y:top+10,class:'sa-axis strong','text-anchor':at+6>W-rr-90?'end':'start'}));
 }
 const key=(cls,label)=>h('li',{},h('span',{class:'sa-key '+cls,'aria-hidden':'true'}),h('span',{text:label}));
 const tips=sr.curPts.map(p=>({x:xc(p.i),y:y(p.v),title:t('ct.record',{n:N(p.i+1)}),rows:[[snName(name),blNum(p.v)],
  ...(band?[[t('ct.band'),blNum(band[0])+' … '+blNum(band[1])],[t('ct.state'),t(p.v<band[0]||p.v>band[1]?'ct.outside':'ct.inside')]]:[])]}));
 return h('figure',{class:'sa-figure'},ctChart(svg,tips),ctHint(),
  h('ul',{class:'sa-keys'},key('cur',t('sa.chart.cur')),key('ref',t('sa.chart.ref')),band?key('band',t('sa.chart.band')):null,sr.emptyCount?key('empty',t('sa.chart.empty')):null,
   cp?key('cp',t('sa.chart.cp')):null),
  h('figcaption',{class:'hint',text:summary}));
}
function saChartSummary({cs,rs,outside,emptyCount}){
 return [t('sa.chart.sum.cur',{n:N(cs.n),mean:blNum(cs.mean),sd:blNum(cs.sd),e:N(emptyCount)}),
  rs.n?t('sa.chart.sum.ref',{mean:blNum(rs.mean),sd:blNum(rs.sd)}):'',
  outside!==null?t('sa.chart.sum.out',{p:blShare(outside)}):''].filter(Boolean).join(' ');
}
// A record-count change: the reference range and the new count as two bars.
function saBarsChart(d){
 const narrow=saNarrow(),W=narrow?380:720,H=104,l=narrow?96:118,rr=narrow?66:70,max=Math.max(d.baseline_max,d.current,1),x=v=>l+v/max*(W-l-rr);
 const svg=svgEl('svg',{viewBox:`0 0 ${W} ${H}`,class:'sa-chart bars'+(narrow?' narrow':''),role:'img','aria-label':t('sa.chart.rows.label',{ref:saRange(d.baseline_min,d.baseline_max),n:N(d.current)})});
 const items=[],row=(yy,label,v,cls,lo)=>{
  svg.append(svgText(label,{x:l-12,y:yy+19,class:'sa-axis strong','text-anchor':'end'}));
  svg.append(svgEl('rect',{x:l,y:yy,width:Math.max(2,x(v)-l),height:28,rx:5,class:'sa-bar '+cls}));
  items.push({el:svg.lastChild,title:label,rows:lo!==undefined&&lo<v?[[t('ct.least'),N(lo)],[t('ct.most'),N(v)]]:[[t('ct.records'),N(v)]]});
  if(lo!==undefined&&lo<v)svg.append(svgEl('rect',{x:l,y:yy,width:Math.max(2,x(lo)-l),height:28,rx:5,class:'sa-bar '+cls+' floor'}));
  svg.append(svgText(lo!==undefined?saRange(lo,v):N(v),{x:x(v)+10,y:yy+19,class:'sa-axis strong'}));
 };
 row(12,t('sa.chart.rows.ref'),d.baseline_max,'ref',d.baseline_min);
 row(58,t('sa.chart.rows.cur'),d.current,'cur');
 return h('figure',{class:'sa-figure'},ctMarks(svg,items),ctHint('ct.hint.marks'));
}
function saChart(item,r){
 const f=item.finding,o=item.observation;
 if(f?.check==='volume_change')return saBarsChart(f.detail);
 if(o.column&&(['distribution_shift','empty_rate_change'].includes(f?.check)||(!f&&o.check==='flatline')))return saLineChart(o.column,r);
 return null;
}

// ---------- change points and drift (A20 evidence, aegisflow_dr.segments) ----------
function saSegmentOf(r,column){return r?.segments?.columns?.find(c=>c.column===column)||null;}
function saStrongChange(r,column){const c=saSegmentOf(r,column)?.change;return c&&c.evidence==='strong'?c:null;}
function saSigned(v){return (v>0?'+':'')+Number(v).toLocaleString(locale(),{maximumFractionDigits:1});}
// One line per strong change or drift of a column, or null: evidence beside the rules, never a verdict.
function saSegmentLines(r,column){
 const seg=saSegmentOf(r,column);
 if(!seg)return [];
 const lines=[],c=seg.change;
 if(c&&c.evidence==='strong')lines.push(t('sa.cp.change',{n:N(c.record),time:c.timestamp?' ('+when(c.timestamp)+')':'',
  shape:t('sa.cp.shape.'+c.shape),shift:saSigned(c.mean_shift_sd)}));
 if(seg.drift.evidence==='strong')lines.push(t('sa.cp.drift',{shift:saSigned(seg.drift.total_sd)}));
 return lines;
}
function saSegmentNote(r,column){
 const lines=saSegmentLines(r,column);
 if(!lines.length)return null;
 return h('div',{class:'sa-cp-note'},...lines.map(text=>h('p',{text})),h('p',{class:'hint',text:t('sa.cp.x')}));
}
// What the distribution check finds on the parts of the file before and from the sensor's change point
// (aegisflow_dr.counterfactual): one sentence for a distribution shift card, or null.
const saPsi=v=>Number(v).toLocaleString(locale(),{minimumFractionDigits:2,maximumFractionDigits:2});
function saCounterLine(r,column){
 const item=r?.counterfactual?.items?.find(i=>i.column===column);
 if(!item)return null;
 const cf=r.counterfactual,p={from:N(item.split_record),to:N((item.split_record||1)-1),limit:saPsi(cf.threshold),min:N(cf.min_values)};
 if(item.before?.psi!=null)p.before=saPsi(item.before.psi);
 if(item.after?.psi!=null)p.after=saPsi(item.after.psi);
 return t('sa.cf.'+item.outcome,p);
}
function saCounterNote(r,column){
 const text=saCounterLine(r,column);
 return text&&h('div',{class:'sa-cf-note'},h('p',{text}),h('p',{class:'hint',text:t('sa.cf.x')}));
}
// The references differ from each other about as much as the new file differs from them (aegisflow_dr.variation): one
// sentence for a distribution shift card, or null. The finding itself stays.
function saSpreadLine(r,column){
 const item=r?.variation?.items?.find(i=>i.column===column);
 return item?.status==='within_references'?t('sa.spread.within',{psi:saPsi(item.psi),max:saPsi(item.ceiling),margin:N(r.variation.margin)}):null;
}
function saSpreadNote(r,column){
 const text=saSpreadLine(r,column);
 return text&&h('div',{class:'sa-cf-note'},h('p',{text}),h('p',{class:'hint',text:t('sa.spread.x')}));
}
// ---------- sensors that went silent together (aegisflow_dr.outage) ----------
// The problem cards for empty values that belong to one shared outage, two or more in each: [{group, events, cards}].
// A card that also breaks another check stays on its own.
const saEmptyCard=c=>[c.observation?.check??c.check,...(c.also||[])].every(k=>k==='empty_rate'||k==='empty_rate_change');
function saOutages(r,m){
 const cards=[...m.findings,...m.inFile].filter(c=>saEmptyCard(c)&&!saIsChange(c));
 return (r?.outage?.groups||[]).map(group=>({group,events:group.events.map(i=>r.outage.events[i]),
  cards:cards.filter(c=>group.sensors.includes(c.observation?.column??c.column))})).filter(o=>o.cards.length>1);
}
// The problem list with the cards of one outage put together, in the place of the first of them.
function saOutageUnits(problems,outages){
 const of=new Map(outages.flatMap(o=>o.cards.map(c=>[c,o]))),seen=new Set(),out=[];
 for(const c of problems){
  const o=of.get(c.item);
  if(!o)out.push(c);
  else if(!seen.has(o)){seen.add(o);out.push({outage:o,cards:problems.filter(x=>of.get(x.item)===o)});}
 }
 return out;
}
function saOutageLine(o){
 const spans=o.events.map(e=>N(e.first_record)+'–'+N(e.last_record)+(e.from&&e.to?` (${when(e.from)} – ${when(e.to)})`:'')).slice(0,3);
 return t(o.events.some(e=>e.scope==='all')?'sa.out.all':'sa.out.some',{n:N(o.cards.length),list:o.cards.map(c=>snName(c.observation?.column??c.column)).join(', '),
  records:spans.join('; ')+(o.events.length>3?' …':'')});
}
function saOutageCard(u,i){
 return h('li',{class:'sa-finding sa-outage'},
  h('div',{class:'sa-finding-head'},h('span',{class:'sa-n',text:t('sa.finding.n',{n:N(i+1)})}),
   h('span',{class:'sa-check'},h('span',{text:t('sa.out.name')})),chip(t('sa.out.tag',{n:N(u.cards.length)}),'warn')),
  h('h3',{class:'sa-headline',text:t('sa.out.title',{n:N(u.cards.length)})}),
  h('p',{text:saOutageLine(u.outage)}),
  h('p',{class:'hint',text:t('sa.out.x')}),
  h('p',{class:'sa-do'},h('strong',{text:t('sa.do.title')}),h('span',{text:' '+t('sa.out.do')})),
  h('details',{class:'sa-more',open:saPrinting||null},h('summary',{text:t('sa.out.more',{n:N(u.cards.length)})}),
   h('ol',{class:'sa-finding-list'},u.cards.map((c,k)=>c.make(k)))));
}
// ---------- a new reference set after a false alarm (aegisflow_dr.adaptive) ----------
// When the person marks a result a false alarm (the process really changed), the page offers a new reference set:
// this file added to the reference files, or this file alone as a new operating point. The server first checks the
// file itself, how far the reference would move and whether test faults are still found with the new set. Nothing is
// saved until the person saves it, under a new name; the set it came from stays as it was.
let saUpd=null;
function saUpdFor(r){
 if(saUpd?.id!==r.savedId)saUpd={id:r.savedId,mode:'add',busy:false,proposal:null,error:'',saved:null};
 return saUpd;
}
function saUpdateFiles(r,mode){
 const own={name:r.fileName,csv_b64:r.body.csv_b64};
 return mode==='restart'?[own]:[...r.refNames.map((name,i)=>({name,csv_b64:r.refsB64[i]})),own].slice(-SA_MAX_REFS);
}
function saUpdateName(r,today=new Date()){
 const day=[today.getFullYear(),today.getMonth()+1,today.getDate()].map((n,i)=>i?String(n).padStart(2,'0'):String(n)).join('-');
 return ((r.refSet||r.refNames[0].replace(/\.[^.]+$/,''))+' · '+day).slice(0,80);
}
function saUpdateSummary(p){
 return {caught:p.probes.filter(x=>x.caught).length,total:p.probes.length,
  moves:p.moves.filter(m=>m.shift_sd!=null).map(m=>({column:m.column,shift:Math.round(m.shift_sd*10)/10||0}))};
}
function saUpdateShown(r){return !!(r?.review?.verdict==='false_alarm'&&r.refsB64?.length&&r.body?.csv_b64&&!r.reopened&&!saPrinting);}
function saUpdatePanel(r){
 if(!saUpdateShown(r))return h('div',{id:'sa-update',hidden:true});
 const u=saUpdFor(r),p=u.proposal;
 return h('section',{class:'panel sa-update',id:'sa-update','aria-labelledby':'sa-update-title'},
  h('div',{class:'panel-heading'},h('h2',{id:'sa-update-title',text:t('sa.up.title')}),
   p?chip(t('sa.up.'+p.status),p.status==='ready'?'ok':'warn'):null),
  h('p',{class:'hint',text:t('sa.up.x')}),
  h('div',{class:'rv-choices',role:'group','aria-label':t('sa.up.mode')},['add','restart'].map(m=>
   h('button',{type:'button',class:'rv-choice'+(u.mode===m?' on':''),'aria-pressed':u.mode===m?'true':'false',
    onclick:()=>{u.mode=m;u.proposal=null;u.saved=null;u.error='';saUpdatePaint('#sa-up-check');}},
    h('span',{class:'rv-choice-t',text:t('sa.up.'+m)}),h('small',{text:t('sa.up.'+m+'.x')})))),
  h('div',{class:'button-row'},h('button',{type:'button',class:'secondary',id:'sa-up-check',disabled:u.busy,onclick:()=>saUpdateCheck(r)},
   t(u.busy&&!p?'sa.up.checking':'sa.up.check'))),
  p?saUpdateResult(r,u,p):null,
  u.error?h('p',{class:'hint',role:'alert',text:u.error}):null,
  u.saved?h('p',{class:'sa-up-saved',role:'status',text:t(r.refSet?'sa.up.saved':'sa.up.saved.files',{name:u.saved,old:r.refSet})}):null);
}
function saUpdateResult(r,u,p){
 const s=saUpdateSummary(p),checks=p.in_file.map(f=>tt('pf.check.'+f.check,f.check)+(f.column?' · '+snName(f.column):'')).join(', ');
 return h('div',{class:'sa-up-result'},
  h('p',{text:t('sa.up.probes',{caught:N(s.caught),n:N(s.total),sd:N(p.offset_sd)})}),
  s.moves.length?h('p',{class:'hint',text:t('sa.up.moves',{items:s.moves.map(m=>snName(m.column)+' '+saSigned(m.shift)).join(', ')})}):null,
  p.reasons.map(reason=>h('p',{class:'sa-up-reason',text:t('sa.up.reason.'+reason,{limit:N(p.max_move_sd),items:checks})})),
  p.status==='ready'&&!u.saved?h('form',{class:'sa-lib-form',onsubmit:e=>{e.preventDefault();saUpdateSave(r,document.getElementById('sa-up-name').value);}},
   h('label',{for:'sa-up-name',text:t('sa.up.name')}),
   h('input',{id:'sa-up-name',type:'text',maxlength:'80',required:true,value:saUpdateName(r)}),
   h('button',{type:'submit',class:'primary',disabled:u.busy},t('sa.up.save'))):null);
}
function saUpdatePaint(focus){
 const old=document.getElementById('sa-update');
 if(!old||!saResult)return;
 old.replaceWith(saUpdatePanel(saResult));
 if(focus)document.querySelector('#sa-update '+focus)?.focus();
}
async function saUpdateCheck(r){
 const u=saUpdFor(r);
 u.busy=true;u.proposal=null;u.error='';u.saved=null;saUpdatePaint();
 try{
  u.proposal=await request('/api/baselines/propose','POST',JSON.stringify({references_b64:r.refsB64,csv_b64:r.body.csv_b64,mode:u.mode,
   ...(r.body.as_of?{as_of:r.body.as_of}:{})}),JSON_HEADERS);
 }catch(error){u.error=error.message;}
 u.busy=false;
 if(saResult===r)saUpdatePaint('#sa-up-check');
}
async function saUpdateSave(r,name){
 const u=saUpdFor(r);
 name=name.trim();
 if(!name)return;
 u.busy=true;u.error='';saUpdatePaint();
 try{
  // The server refuses an existing name too; asking first gives the person the reason in their language.
  const sets=(await request('/api/references')).sets||[];
  if(sets.some(set=>set.name===name))u.error=t('sa.up.exists',{name});
  else{
   await request('/api/references/save','POST',JSON.stringify({name,files:saUpdateFiles(r,u.mode),keep:true}),JSON_HEADERS);
   u.saved=name;
  }
 }catch(error){u.error=error.message;}
 u.busy=false;
 if(u.saved){saLib=null;saLibLoad();}
 if(saResult===r)saUpdatePaint();
}
// ---------- earlier judged analyses with findings like these (aegisflow_dr.cases) ----------
// Earlier analyses a person marked as a real problem, a false alarm or still being checked, whose findings overlap this
// result's: shown with their verdict, note and date so the person can see what was decided before. They never set this
// analysis's verdict or the person's own, and nothing is corrected from them.
function saCaseToken(token){
 const m=/^(check|mechanism):([a-z_]+)@(.+)$/.exec(token||'');
 if(!m)return String(token);
 const name=m[1]==='check'?tt('bl.check.'+m[2],m[2]):tt('hy.mech.'+m[2],m[2]);
 return m[3]==='*'?name:name+' · '+(typeof snName==='function'?snName(m[3]):m[3]);
}
function saCasesLine(c){
 if(!c?.searched)return {key:'sa.cases.none',p:{}};
 if(!c.found)return {key:'sa.cases.nomatch',p:{n:N(c.searched)}};
 return {key:'sa.cases.found',p:{found:N(c.found),n:N(c.searched),confirmed:N(c.tally.confirmed),false_alarm:N(c.tally.false_alarm),checking:N(c.tally.checking)}};
}
function saCasesPanel(r){
 const c=r.cases;
 if(!c?.signature?.length||saPrinting)return null;
 const line=saCasesLine(c),list=(items,key)=>items.length?h('p',{class:'hint',text:t(key,{items:items.map(saCaseToken).join(', ')})}):null;
 return h('section',{class:'panel sa-cases',id:'sa-cases','aria-labelledby':'sa-cases-title'},
  h('div',{class:'panel-heading'},h('h2',{id:'sa-cases-title',text:t('sa.cases.title')}),
   chip(t(c.found?'sa.cases.chip':'sa.cases.chip.none',{n:N(c.found)}),c.found?'info':'muted')),
  h('p',{text:t(line.key,line.p)}),
  c.matches.length?h('ul',{class:'sa-cases-list'},c.matches.map(m=>h('li',{},
   h('div',{class:'sa-case-head'},chip(t('rv.'+m.verdict),RV_TONE[m.verdict]),h('strong',{text:m.file}),
    h('span',{class:'hint',text:when(m.saved_at)}),h('span',{class:'hint',text:t('sa.cases.score',{p:N(Math.round(m.score*100))})})),
   m.note?h('p',{class:'rv-quote',text:m.note}):null,
   list(m.shared,'sa.cases.shared'),list(m.only_here,'sa.cases.here'),list(m.only_there,'sa.cases.there'),
   h('button',{type:'button',class:'text-button',onclick:()=>saOpenSaved(m.id)},t('sa.cases.open'))))):null,
  h('p',{class:'hint',text:t('sa.cases.x')}));
}
// Columns with strong change or drift evidence that no card shows: one compact list under the findings.
function saSegmentOnly(r,shown){
 const items=(r.segments?.columns||[]).filter(c=>!shown.has(c.column)&&(c.change?.evidence==='strong'||c.drift.evidence==='strong'));
 if(!items.length)return null;
 return h('div',{class:'sa-cp-only'},h('h3',{text:t('sa.cp.only.title')}),h('p',{class:'hint',text:t('sa.cp.only.x')}),
  h('ul',{},items.map(c=>h('li',{},h('code',{text:snName(c.column)}),saSegmentNote(r,c.column)))));
}

// Sensors with strong change point evidence that no card shows (the model's cards name their columns).
function saSegmentOnlyColumns(r,m){
 const shown=new Set([...m.findings,...m.inFile].map(c=>c.observation?.column||c.column).filter(Boolean));
 return (r.segments?.columns||[]).filter(c=>!shown.has(c.column)&&(c.change?.evidence==='strong'||c.drift?.evidence==='strong')).map(c=>c.column);
}
// The one sensor the twin singles out, when no card and no change point names it. A reopened analysis keeps its name.
function saTwinOnly(r,m,moved){
 const sensor=r.twin?r.twin.isolated:r.summary?.twin,shown=new Set([...m.findings,...m.inFile].map(c=>c.observation?.column||c.column).concat(moved));
 return sensor&&!shown.has(sensor)?sensor:null;
}
// Sensors that no longer fit together although no finding names any of them, and the twin cannot tell which one changed:
// one change to review, never "no inconsistency". Measured in docs/evaluation/sensor-twin.md.
function saTwinUnclear(r,m,moved){
 const names=r.twin&&!r.reopened?(r.twin.isolated?[]:r.twin.sensors.filter(s=>s.status==='departs').map(s=>s.sensor)):r.summary?.unfit||[];
 const shown=new Set([...m.findings,...m.inFile].map(c=>c.observation?.column||c.column).concat(moved));
 return names.length>1&&!names.some(n=>shown.has(n))?names:[];
}
// The sensors that leave the usual level of their hour, weekday or mode while nothing else names them.
function saContextOnly(r,m,moved){
 const names=r.profiles?r.profiles.sensors.filter(s=>s.status==='departs').map(s=>s.sensor):r.summary?.context||[];
 const shown=new Set([...m.findings,...m.inFile].map(c=>c.observation?.column||c.column).concat(moved,saTwinOnly(r,m,moved)||[]));
 return names.filter(n=>!shown.has(n));
}
// The sensors whose only findings are level changes and whose twin agrees with the other sensors: they moved together,
// which looks like a change of the process rather than a fault of one sensor. Measured in docs/evaluation/methods.md.
const SA_LEVEL=['distribution_shift','level_shift'];
function saTogether(r,m){return saLevelOnly(r,m,(r.twin?.sensors||[]).filter(s=>s.status==='agrees').map(s=>s.sensor));}
// The same for sensors that keep the usual level of their hour, weekday or mode: the file only covers another mix of
// them. The mode column itself belongs to that explanation. Measured in docs/evaluation/context-profiles.md.
function saSameContext(r,m){
 const own=(r.profiles?.sensors||[]).filter(s=>s.status==='agrees'),sensors=saLevelOnly(r,m,own.map(s=>s.sensor));
 const modes=own.filter(s=>sensors.includes(s.sensor)).flatMap(s=>s.contexts).filter(c=>c.startsWith('mode:')).map(c=>c.slice(5));
 return {sensors,modes:saLevelOnly(r,m,modes)};
}
// Sensors whose only evidence is a distribution shift that the references show among themselves as well: no other
// check, no change point and no drift. Measured in docs/evaluation/reference-variation.md.
function saOwnSpread(r,m){
 const moved=c=>{const s=saSegmentOf(r,c);return s?.change?.evidence==='strong'||s?.drift?.evidence==='strong';};
 const names=(r.variation?.items||[]).filter(i=>i.status==='within_references'&&!moved(i.column)).map(i=>i.column);
 return saLevelOnly(r,m,names,['distribution_shift']);
}
// Such a shift is a change to review, not a problem, although a fixed probe reads it as an offset: that probe sees that the
// level is elsewhere, and so it is between the references. Two shifts stay problems: one larger than the references' whole
// range (PSI has a ceiling, so it cannot tell such a shift from a small one) and one with another supported mechanism, such
// as a unit error. ``saved``, for a reopened analysis: the number of problems it was saved with; if the rule gives another
// number, the analysis is from before the rule and stays as it was.
// The same holds for the other two explanations the page gives for a level that moved: the sensor is at its usual level for
// the hour, day or mode, or two or more sensors moved together the way they do in the references.
// The mode column of a file that only covers another mix of modes is a change as well, whatever a probe reads into its two
// values: the sensors that follow the mode keep their usual level in each mode, which a wrong or stuck mode would break.
const SA_WITHIN=['calibration_offset','genuine_change'],SA_MODE=['distribution_shift','level_shift','constant_column','flatline'];
// Mode columns whose followers all read what they usually read in the mode the column reports.
function saUsualModes(r){
 const of=status=>(r.profiles?.sensors||[]).filter(s=>s.status===status).flatMap(s=>s.contexts||[]).filter(c=>c.startsWith('mode:')).map(c=>c.slice(5));
 const gone=of('departs');
 return [...new Set(of('agrees'))].filter(c=>!gone.includes(c));
}
function saWithin(r,saved=null){
 const m=r.model,same=saSameContext(r,m),modes=new Set(saUsualModes(r)),both=saTogether(r,m),own=new Set([...saOwnSpread(r,m),...same.sensors,...(both.length>1?both:[])]),count=()=>[...m.findings,...m.inFile].filter(saIsChange).length;
 const cards=[...m.findings,...m.inFile].filter(c=>{const column=c.observation?.column??c.column;
  return !c.severe&&(modes.has(column)&&[c.observation?.check||c.check,...(c.also||[])].every(x=>SA_MODE.includes(x))||
   own.has(column)&&!!c.observation&&(c.supported||[]).every(hp=>SA_WITHIN.includes(hp.mechanism)));});
 for(const c of cards)c.within=true;
 if(saved!==null&&m.count-count()!==saved)for(const c of cards)delete c.within;
 m.changes=count();m.problems=m.count-m.changes;
 return r;
}
function saLevelOnly(r,m,names,allowed=SA_LEVEL){
 const agrees=new Set(names),checks=new Map();
 const add=(column,list)=>{if(column)checks.set(column,(checks.get(column)||[]).concat(list));};
 for(const c of [...m.findings,...m.inFile])add(c.observation?.column||c.column,[c.observation?.check||c.check,...(c.also||[])]);
 for(const column of saSegmentOnlyColumns(r,m))add(column,['level_shift']);
 return [...checks].filter(([column,list])=>agrees.has(column)&&list.every(x=>allowed.includes(x))).map(([column])=>column);
}
// Whether that covers every finding of the file: the next step is then the process log, not the sensor's calibration.
function saAllTogether(r,m,names=saTogether(r,m)){
 const together=new Set(names),cards=[...m.findings,...m.inFile];
 return together.size>0&&cards.every(c=>together.has(c.observation?.column||c.column))&&saSegmentOnlyColumns(r,m).every(c=>together.has(c));
}
// With no finding at all, strong change point evidence still gets its own panel, or it would not be seen.
function saSegmentPanel(r){
 const only=saSegmentOnly(r,new Set());
 return only&&h('section',{class:'panel sa-findings'},only);
}

// ---------- approved correction: a corrected copy ----------
// A30's proposals with A31's trial on a copy and A32's regression check, A30's items for a person, and the decisions.
function saFixItems(record,decisions={}){
 if(!record)return {items:[],manual:[],trial:null,regression:null};
 const agent=id=>(record.agents||[]).find(a=>a.agent_id===id)?.result?.claims||[];
 const items=(record.approvals?.[0]?.items||[]).map((item,index)=>({...item,index,decision:decisions[String(index)]?.decision||null}))
  .filter(item=>item.text_key==='a30.correction');
 const trial=agent('A31').find(c=>c.text_key==='a31.sandbox')?.params||null;
 const regression=agent('A32').find(c=>c.text_key==='a32.regression')?.params||null;
 return {items,manual:agent('A30').filter(c=>c.text_key==='a30.manual').map(c=>c.params),trial,regression};
}
// The report's numbers in one sentence per corrected column.
function saFixLines(report){
 return (report?.corrections||[]).map(c=>{
  const b=c.corrected_part.before,a=c.corrected_part.after,ref=b&&b.mean_minus_reference!==undefined,num=v=>v===undefined||v===null?'-':saNum(v);
  return t(ref?'sa.fix.done.ref':'sa.fix.done',{column:c.column,where:c.from_record>1?t('sa.fix.where.from',{from:N(c.from_record)}):t('sa.fix.where.all'),
   n:N(c.records_changed),before:num(b?.mean),after:num(a?.mean),db:num(b?.mean_minus_reference),da:num(a?.mean_minus_reference),sdb:num(b?.sd),sda:num(a?.sd)});
 });
}
let saFix=null;  // {busy, error, report, csv}
// What the agent run adds below its panel: timing shifts between sensors (A21) and the proposed correction (A30-A33).
function saExtras(r){return h('div',{id:'sa-extras'},saLagPanel(r),saFixPanel(r));}
function saFixRepaint(){
 const old=document.getElementById('sa-extras'),r=saResult;
 if(old&&r&&!r.reopened)old.replaceWith(saExtras(r));
 const verdict=document.getElementById('sa-verdict');
 if(verdict&&r&&!saNoCommon(r)){const focused=document.activeElement===verdict;const fresh=saVerdict(r);verdict.replaceWith(fresh);if(focused)fresh.focus();}
 saReviewRefresh();  // the agents' lag evidence can change the suggestion
}
// A21's pairs whose lag moved, from the agent record.
function saLagItems(record){
 return ((record?.agents||[]).find(a=>a.agent_id==='A21')?.result?.claims||[]).filter(c=>c.text_key==='a21.lag').map(c=>c.params);
}
function saLagPanel(r){
 const items=saLagItems(afRun?.record);
 if(!items.length)return null;
 const num=v=>v===null||v===undefined?'—':saNum(v);
 return h('section',{class:'panel sa-findings',id:'sa-lag','aria-labelledby':'sa-lag-title'},
  h('div',{class:'panel-heading'},h('h2',{id:'sa-lag-title',text:t('sa.lag.title')}),chip(N(items.length),'warn')),
  h('p',{class:'hint',text:t('sa.lag.x')}),
  h('ul',{class:'sa-fix-list'},items.map(p=>h('li',{text:t('sa.lag.item',{a:snName(p.a),b:snName(p.b),n:N(Math.abs(p.current_lag-p.reference_lag)),
   dir:t(p.current_lag>p.reference_lag?'sa.lag.late':'sa.lag.early'),ref:N(p.reference_lag),at:num(p.current_r_at_lag),was:num(p.current_r_at_reference_lag)})}))));
}
async function saFixDecide(index,decision){
 if(!afRun?.runId||!requireSession())return;
 try{
  const result=await request('/api/agents/approval','POST',JSON.stringify({run_id:afRun.runId,item:index,decision}),JSON_HEADERS);
  afRun={...afRun,decisions:result.decisions};saFix={...(saFix||{}),report:null,csv:null,error:''};
 }catch(error){saFix={...(saFix||{}),error:error.message};}
 saFixRepaint();
}
async function saFixMake(){
 if(!afRun?.runId||!saResult||!requireSession())return;
 saFix={busy:true};saFixRepaint();
 try{
  const result=await request('/api/corrections/copy','POST',JSON.stringify({run_id:afRun.runId,csv_b64:saResult.body.csv_b64}),JSON_HEADERS);
  saFix={busy:false,report:result.report,csv:result.csv_b64,error:''};
 }catch(error){saFix={busy:false,error:error.message};}
 saFixRepaint();
}
function saFixDownload(kind){
 if(!saFix?.report)return;
 const base=(saResult?.fileName||'dosya').replace(/\.[^.]+$/,'');
 if(kind==='csv')download(base+'_duzeltilmis.csv','text/csv',Uint8Array.from(atob(saFix.csv),c=>c.charCodeAt(0)));
 else download(base+'_duzeltme_raporu.json','application/json',JSON.stringify({file:saResult.fileName,...saFix.report},null,2));
}
function saFixPanel(r){
 if(!afRun?.record)return null;
 const {items,manual,trial,regression}=saFixItems(afRun.record,afRun.decisions||{});
 if(!items.length&&!manual.length)return null;
 const approved=items.filter(i=>i.decision==='approved').length;
 const say=(key,params)=>{const c=afClaim({text_key:key,params});return c?t(c.key,afParams(c.params)):'';};
 return h('section',{class:'panel sa-fix',id:'sa-fix','aria-labelledby':'sa-fix-title'},
  h('div',{class:'panel-heading'},h('h2',{id:'sa-fix-title',text:t('sa.fix.title')}),
   chip(items.length?t(approved?'sa.fix.chip.approved':'sa.fix.chip.pending',{n:N(approved),of:N(items.length)}):t('sa.fix.chip.manual'),approved?'ok':'warn')),
  h('p',{class:'hint',text:t(items.length?'sa.fix.x':'sa.fix.x.manual')}),
  items.length?h('ol',{class:'sa-fix-list'},items.map((item,position)=>h('li',{},
   h('p',{},h('strong',{text:say('a30.correction',item.params)})),
   trial?h('p',{class:'hint',text:t(trial.still_flagged?.length?'sa.fix.trial.partial':'sa.fix.trial.ok',{columns:(trial.still_flagged?.length?trial.still_flagged:trial.cleared||[]).map(snName).join(', ')})
    +(regression?' '+t(regression.passed?'sa.fix.reg.ok':'sa.fix.reg.new',{n:N(regression.new_findings||0)}):'')}):null,
   h('div',{class:'button-row',role:'group','aria-label':t('sa.fix.decide',{n:position+1})},
    h('button',{type:'button',class:item.decision==='approved'?'':'secondary','aria-pressed':String(item.decision==='approved'),onclick:()=>saFixDecide(item.index,'approved')},t('sa.fix.approve')),
    h('button',{type:'button',class:'secondary','aria-pressed':String(item.decision==='rejected'),onclick:()=>saFixDecide(item.index,'rejected')},t('sa.fix.reject'))),
   h('p',{class:'hint',text:item.decision?t('sa.fix.decided.'+item.decision):t('sa.fix.pending')})))):null,
  manual.length?h('div',{class:'sa-fix-manual'},h('h3',{text:t('sa.fix.manual')}),h('ul',{},manual.map(m=>h('li',{text:say('a30.manual',m)})))):null,
  items.length?h('div',{class:'button-row'},
   h('button',{type:'button',disabled:!approved||saFix?.busy||null,onclick:saFixMake},t(saFix?.busy?'sa.fix.making':'sa.fix.make'))):null,
  saFix?.error?h('p',{class:'sa-error',role:'alert',text:saFix.error}):null,
  saFix?.report?h('div',{class:'sa-fix-done',role:'status'},
   ...saFixLines(saFix.report).map(text=>h('p',{text})),
   h('p',{text:t(saFix.report.other_columns_unchanged&&saFix.report.corrections.every(c=>c.records_before_unchanged)?'sa.fix.same':'sa.fix.notsame')}),
   h('p',{class:'hint'},h('span',{text:t('sa.fix.hash')+' '}),h('code',{text:saFix.report.original_sha256.slice(0,16)}),h('span',{text:' → '+t(saFix.report.original_changed?'sa.fix.hash.changed':'sa.fix.hash.same')})),
   h('div',{class:'button-row'},
    h('button',{type:'button',onclick:()=>saFixDownload('csv')},t('sa.fix.download')),
    h('button',{type:'button',class:'secondary',onclick:()=>saFixDownload('json')},t('sa.fix.report')))):null);
}

// ---------- findings ----------
function saHeadlineText(f,o){
 const {key,params}=saHeadline(f,o),p={...params};
 if(p.column)p.column=snName(p.column);
 if(key==='sa.h.empty'){p.a=blShare(p.a);p.b=blShare(p.b);}
 if(key==='sa.h.rows_drop'||key==='sa.h.rows_increase'){p.range=saRange(p.lo,p.hi);p.n=N(p.n);}
 if(key==='sa.h.interval'){p.a=blDur(p.a);p.b=blDur(p.b);}
 if(key==='sa.h.late'){p.lag=blDur(p.lag);p.sla=blDur(p.sla);}
 if(key==='sa.h.role'){p.a=tt('pf.role.'+p.a,p.a);p.b=tt('pf.role.'+p.b,p.b);}
 if(p.k!==undefined)p.k=Number(p.k).toLocaleString(locale(),{maximumFractionDigits:1});
 if(p.r!==undefined)p.r=N(Number(p.r));
 return t(key,p);
}
// Before → after numbers for a finding, as a definition list.
function saMetrics(f){
 if(!f)return null;
 const d=f.detail||{},m=(label,a,b)=>h('div',{class:'sa-metric'},h('dt',{text:label}),h('dd',{},h('span',{class:'sa-before',text:a}),h('span',{class:'sa-arrow','aria-hidden':'true',text:'→'}),h('span',{class:'sr-only',text:t('sa.m.to')}),h('strong',{text:b})));
 let rows=[];
 if(f.check==='distribution_shift')rows=[m(t('sa.m.mean'),blNum(d.baseline_mean),blNum(d.current_mean)),m(t('sa.m.sd'),blNum(d.baseline_sd),blNum(d.current_sd)),
  m(t('sa.m.psi'),t('sa.m.limit',{v:N(d.threshold)}),blPsi(d.psi))];
 else if(f.check==='empty_rate_change')rows=[m(t('sa.m.empty'),blShare(d.baseline),blShare(d.current))];
 else if(f.check==='volume_change')rows=[m(t('sa.m.rows'),saRange(d.baseline_min,d.baseline_max),N(d.current))];
 else if(f.check==='sampling_interval_change')rows=[m(t('sa.m.interval'),blDur(d.baseline_seconds),blDur(d.current_seconds))];
 else if(f.check==='freshness')rows=[m(t('sa.m.age'),t('sa.m.max',{v:blDur(d.sla_seconds)}),blDur(d.lag_seconds))];
 else if(f.check==='role_change')rows=[m(t('sa.m.type'),tt('pf.role.'+d.baseline,d.baseline),tt('pf.role.'+d.current,d.current))];
 return rows.length?h('dl',{class:'sa-metrics','aria-label':t('sa.m.legend')},rows):null;
}
// The best supported candidate and the probe measurement that supports it.
function saBest(item,rec){
 const best=item.supported[0];
 if(!best)return h('div',{class:'sa-best none'},h('p',{class:'sa-best-label',text:t('sa.best.title')}),h('p',{class:'hint',text:t('sa.cand.none')}),
  item.open?h('p',{class:'hy-meta',text:t('sa.cand.open',{n:N(item.open)})}):null);
 const probe=rec.probes.find(p=>p.outcomes[best.id]==='supports');
 return h('div',{class:'sa-best'},
  h('p',{class:'sa-best-label',text:t('sa.best.title')}),
  h('p',{class:'sa-best-name'},hyIcon('supported'),h('strong',{text:t('hy.mech.'+best.mechanism)}),best.column?h('code',{text:snName(best.column)}):null),
  h('p',{class:'hint',text:t('hy.mech.'+best.mechanism+'.x')}),
  probe?h('p',{class:'sa-because',text:t('sa.best.because',{probe:hyProbeName(probe),values:hyValues(probe.measured)})}):null,
  item.supported.length>1?h('p',{class:'hy-meta',text:t('sa.best.more',{n:N(item.supported.length-1)})}):null,
  item.genuineOpen?h('p',{class:'hy-genuine'},hyIcon('open'),h('span',{text:t('hy.genuine')})):null);
}
function saFinding(item,i,r,byId,obsById){
 const rec=r.record,o=item.observation,f=item.finding;
 const name=o.source==='baseline'?t('bl.check.'+o.check):tt('pf.check.'+o.check,t('hy.check.'+o.check));
 const detail=f?blDetail(f):tt('pf.explain.'+o.check,'');
 const bins=f?.check==='distribution_shift'?r.comparison.measurements.bin_shares?.[o.column]:null;
 return h('li',{class:'sa-finding'},
  h('div',{class:'sa-finding-head'},h('span',{class:'sa-n',text:t('sa.finding.n',{n:N(i+1)})}),
   h('span',{class:'sa-check'},h('span',{text:name}),o.column?h('code',{text:snName(o.column)}):null)),
  h('h3',{class:'sa-headline',text:saHeadlineText(f,o)}),
  saCodeNote(r.codes,o.column),
  saAlso(item.also),
  saMetrics(f),
  o.column?saSegmentNote(r,o.column):null,
  f?.check==='distribution_shift'?saSpreadNote(r,o.column):null,
  f?.check==='distribution_shift'?saCounterNote(r,o.column):null,
  saCardFold('sa.more',[saChart(item,r),saBest(item,rec),
   h('details',{class:'sa-details',open:saPrinting||null},h('summary',{text:t('sa.details')}),
    detail?h('p',{class:'hint',text:detail}):null,
    bins?h('div',{},h('h4',{text:t('bl.bins.title')}),blBinChart(snName(o.column),bins)):null,
    h('h4',{text:t('sa.cand.title')}),
    item.supported.length?h('ol',{class:'hy-cards'},item.supported.map(hp=>hyCard(hp,rec,byId,obsById))):h('p',{class:'sa-none',text:t('sa.cand.none')}),
    item.open?h('p',{class:'hy-meta',text:t('sa.cand.open',{n:N(item.open)})}):null)],saPrinting));
}
function saFindings(r){
 const rec=r.record,byId=Object.fromEntries(rec.hypotheses.map(hp=>[hp.id,hp])),obsById=Object.fromEntries(rec.observations.map(o=>[o.id,o]));
 return h('section',{class:'panel sa-findings','aria-labelledby':'sa-findings-title'},
  h('div',{class:'panel-heading'},h('h2',{id:'sa-findings-title',text:t('sa.findings.problems')}),chip(N(r.model.problems??r.model.count),(r.model.problems??r.model.count)?'warn':'ok')),
  h('p',{class:'hint',text:t('sa.findings.x')}),
  ...(()=>{
   // Definite problems first and open; changes to review after them, folded with their count in the summary.
   const all=[...r.model.findings.map(item=>({item,make:i=>saFinding(item,i,r,byId,obsById)})),...r.model.inFile.map(p=>({item:p,make:i=>saInFileCard(p,i,r)}))];
   const cards=all.filter(c=>!saIsChange(c.item)),changes=all.filter(c=>saIsChange(c.item));
   const problems=saOutageUnits(cards,saOutages(r,r.model)).map(u=>u.outage?{make:i=>saOutageCard(u,i)}:u);
   return [problems.length?h('ol',{class:'sa-finding-list'},problems.slice(0,SA_TOP).map((c,i)=>c.make(i))):h('p',{class:'sa-none',text:t('sa.findings.noproblem')}),
    problems.length>SA_TOP?h('details',{class:'sa-fold sa-more-findings',open:saPrinting||null},h('summary',{text:t('sa.findings.more',{n:N(problems.length-SA_TOP)})}),
     h('ol',{class:'sa-finding-list',start:String(SA_TOP+1)},problems.slice(SA_TOP).map((c,i)=>c.make(i+SA_TOP)))):null,
    changes.length?h('details',{class:'sa-fold sa-changes',id:'sa-changes',open:saPrinting||null},
     h('summary',{},h('strong',{text:t('sa.changes.title',{n:N(changes.length)})}),h('span',{class:'sa-changes-list',text:' '+t('sa.changes.list',{list:saChangeNames(changes.map(c=>c.item))})})),
     h('p',{class:'hint',text:t(saChangesKey(r.model,changes.map(c=>c.item)))}),
     h('ol',{class:'sa-finding-list',start:String(problems.length+1)},changes.map((c,i)=>c.make(problems.length+i)))):null,
    saSegmentOnly(r,new Set(all.map(c=>c.item.observation?.column||c.item.column).filter(Boolean)))];
  })());
}
// The columns and checks of the changes to review, for the folded group's summary line.
function saChangeNames(items){
 const names=items.map(it=>{const check=it.observation?.check??it.check,column=it.observation?.column??it.column;
  return `${column?snName(column)+' ':''}(${tt('pf.check.'+check,t('bl.check.'+check))})`;});
 return names.slice(0,4).join(', ')+(names.length>4?' '+t('sa.changes.more',{n:N(names.length-4)}):'');
}
// A problem inside the new file (no reference needed): what it is, where, how many records, and what to do.
function saInFileHeadline(p){
 const params={column:p.column?snName(p.column):'',n:N(p.count)};
 if(p.check==='physical_limit')Object.assign(params,{low:saNum(p.detail.low),high:saNum(p.detail.high),
  range:`${p.detail.min===null?'−∞':saNum(p.detail.min)} … ${p.detail.max===null?'+∞':saNum(p.detail.max)}`});
 if(p.check==='expected_interval')Object.assign(params,{expected:blDur(p.detail.expected),median:blDur(p.detail.median)});
 if(p.check==='process_rule')Object.assign(params,{rule:snRuleText({column:p.column,rule:p.detail}),of:N(p.detail.checked??0)});
 return t('sa.if.'+(SA_IF.includes(p.check)?p.check:'other')+(p.check==='process_rule'&&p.detail.checked===undefined?'.windows':''),params);
}
const SA_IF=['empty_rate','type_mismatch','duplicate_rows','constant_column','outlier','level_shift','flatline','timestamp_duplicate',
 'timestamp_out_of_order','timestamp_gap','timestamp_irregular','timestamp_mixed_timezone','physical_limit','expected_interval','process_rule'];
// The sensor card's own checks have their own name and explanation; the engine's come from the profile strings.
const SA_CARD_CHECK={physical_limit:'sa.if.limit',expected_interval:'sa.if.interval',process_rule:'sa.if.rule'};
const saCheckName=c=>SA_CARD_CHECK[c]?t(SA_CARD_CHECK[c]+'.name'):tt('pf.check.'+c,c);
const saNum=v=>v===null||v===undefined?'—':Number(v).toLocaleString(locale(),{maximumFractionDigits:4});
// The other checks that saw the same records (folded into this card, not counted again).
const saAlso=also=>also?.length?h('p',{class:'sa-also',text:t('sa.if.also',{list:also.map(saCheckName).join(', ')})}):null;
const saCodeItems=codes=>codes.map(c=>t('sa.code.item',{value:c.value,n:N(c.count)})).join(', ');
function saCodeNote(codes,column){
 const mine=(codes||[]).filter(c=>c.column===column);
 return mine.length?h('p',{class:'sa-code'},saIcon('info'),h('span',{text:t('sa.code',{list:saCodeItems(mine)})})):null;
}
function saInFileCard(p,i,r=null){
 return h('li',{class:'sa-finding sa-infile'},
  h('div',{class:'sa-finding-head'},h('span',{class:'sa-n',text:t('sa.finding.n',{n:N(i+1)})}),
   h('span',{class:'sa-check'},h('span',{text:saCheckName(p.check)}),p.column?h('code',{text:snName(p.column)}):null),
   chip(t('sa.if.tag'),'warn')),
  h('h3',{class:'sa-headline',text:saInFileHeadline(p)}),
  h('p',{class:'hint',text:SA_CARD_CHECK[p.check]?t(SA_CARD_CHECK[p.check]+'.x'):tt('pf.explain.'+p.check,'')}),
  // The measured numbers of a broken rule stand in the card itself, so a reopened analysis shows them too.
  p.check==='process_rule'?h('p',{class:'sa-records',text:nwRelItems({findings:[p.detail]}).map(nwRelText).join(' ')}):null,
  p.records.length?h('p',{class:'sa-records',text:t('sa.if.records',{list:p.records.slice(0,10).map(N).join(', ')})}):null,
  saCodeNote(r?.codes,p.column),
  saAlso(p.also),
  p.column&&r?saSegmentNote(r,p.column):null,
  h('p',{class:'sa-do'},h('strong',{text:t('sa.do.title')}),h('span',{text:' '+t('sa.do.'+(SA_DO.includes(p.check)?p.check:'other'))})),
  saCardFold('sa.chart',[r&&p.column&&SA_IF_CHART.includes(p.check)?saLineChart(p.column,r):null],saPrinting));
}

// ---------- advisory comment ----------
const SA_JUDGE_TONE={accepted:'ok',advisory:'info',rejected:'bad'};
function saComments(){
 const c=saAi||{state:'running'},waiting=c.state==='running'||c.state==='busy';
 return h('section',{class:'panel sa-ai '+c.state,id:'sa-ai','aria-labelledby':'sa-ai-title','aria-busy':waiting?'true':null},
  h('div',{class:'panel-heading'},h('h2',{id:'sa-ai-title'},h('span',{text:t('sa.ai.title')})),chip(t('flow.verdict.advisory'),'info')),
  h('p',{class:'hint',text:t('sa.ai.x')}),
  h('p',{class:'sa-ai-state',role:'status'},waiting?h('span',{class:'sa-spinner','aria-hidden':'true'}):null,
   h('span',{text:t(saCommentKey(c,saResult?.model?.inFile?.length||0),{code:c.code?tt('flow.code.'+c.code,c.code):''})})),
  c.state==='done'?[
   h('ol',{class:'sa-ai-list'},c.mechanisms.map(m=>{const agreed=c.agreed.includes(m);
    return h('li',{class:agreed?'agreed':'only'},hyIcon(agreed?'supported':'open'),h('span',{class:'sa-ai-name',text:t('hy.mech.'+m)}),
     h('small',{class:'sa-ai-mark',text:t(agreed?'sa.ai.mark.agreed':'sa.ai.mark.only')}),h('small',{class:'sa-ai-means',text:t('hy.mech.'+m+'.x')}));})),
   h('p',{class:'sa-ai-sum'},h('strong',{text:t('sa.ai.sum')}),h('span',{text:' '+t(saCommentSum(c),{agreed:saMechs(c.agreed),only:saMechs(c.modelOnly)})})),
   h('p',{class:'sa-judge'},h('span',{text:t('sa.ai.judge')}),chip(t('flow.verdict.'+(c.verdict||'none')),SA_JUDGE_TONE[c.verdict]||'muted'),h('small',{text:t('sa.ai.judge.'+(c.verdict||'none'))}))]:null,
  c.state==='timeout'&&c.runId?h('div',{class:'button-row sa-noprint'},h('button',{type:'button',class:'secondary',onclick:()=>saAsk(saSeq,c.runId)},t('sa.ai.wait'))):null,
  saAskAgain(c)?(saResult?.body?.csv_b64?h('div',{class:'button-row sa-noprint'},h('button',{type:'button',class:'secondary',onclick:()=>saAsk(saSeq)},t('sa.ai.retry'))):h('p',{class:'hint sa-noprint',text:t('sa.ai.retry.files')})):null,
  c.runId?h('p',{class:'sa-noprint'},h('a',{href:'/flow?run='+encodeURIComponent(c.runId),class:'text-link',onclick:e=>ccOpenRun(e,c.runId)},t('sa.ai.open'))):null);
}
function saSkipped(r){
 if(!r.model.skipped.length)return null;
 return h('section',{class:'panel','aria-labelledby':'sa-skipped-title'},h('div',{class:'panel-heading'},h('h2',{id:'sa-skipped-title',text:t('sa.skipped.title')}),chip(N(r.model.skipped.length),'muted')),
  h('ul',{class:'bl-list'},r.model.skipped.map(n=>h('li',{},blIcon('skipped'),h('div',{},h('strong',{text:t('bl.check.'+n.check)}),n.column?h('code',{text:snName(n.column)}):null,h('p',{class:'hint',text:blReason(n)}))))));
}
// Saved references and the folder watch: used now and then, so folded under the files; it opens by itself while a
// reference is being named or a folder is watched.
let saAdvOpen=false;
function saAdvanced(){
 const lib=saLibraryRow(),watch=saWatchPanel();
 if(!lib&&!watch)return null;
 const open=saAdvOpen||saLibNaming||!!saLibMessage||saWatchOpen||!!saWatch?.watching;
 return h('details',{class:'sa-fold-panel sa-advanced sa-noprint',open:open||null,ontoggle:e=>{saAdvOpen=e.target.open;}},
  h('summary',{},h('span',{text:t('sa.fold.advanced')})),h('div',{class:'sa-adv-body'},lib,watch));
}
// A technical section folded away behind its title; printing opens it.
const saFoldOpen={};
function saFold(key,panel){
 if(!panel)return null;
 // Remembered, so saving inside a panel (a rule, a label) does not close it.
 return h('details',{class:'sa-fold-panel',open:saPrinting||saFoldOpen[key]||null,ontoggle:e=>{if(e.target===e.currentTarget&&!saPrinting)saFoldOpen[key]=e.target.open;}},h('summary',{},h('span',{text:t(key)})),panel);
}
function saLimits(){
 return h('section',{class:'panel sa-limits','aria-labelledby':'sa-limits-title'},h('h2',{id:'sa-limits-title',text:t('sa.limits.title')}),h('p',{class:'hint',text:t('sa.limits.x')}));
}
// Printing opens every disclosure first, so the report carries the technical details too.
function saPrint(){
 saPrinted=new Date().toISOString();saPrinting=true;render();
 try{window.print();}finally{saPrinting=false;render();}
}
function saPrintHead(r){
 return h('header',{class:'sa-print-head'},
  h('p',{class:'sa-print-brand',text:'AegisFlow · '+t('page.analyze.title')}),
  h('h1',{text:t('sa.report.title')}),
  h('p',{text:t('sa.report.generated',{at:when(saPrinted||new Date().toISOString())})}),
  r?h('p',{text:t('sa.chosen',{ref:r.refNames.join(', '),file:r.fileName})}):null);
}
// A file dropped outside a zone would make the browser open it; on this page the drop is ignored instead.
let saDropGuard=false,saPrintEvent=false;
function renderSensor(){
 const root=$('screen-analyze'),r=saResult;
 snLoad();
 if(!saDropGuard){
  saDropGuard=true;
  for(const type of ['dragover','drop'])addEventListener(type,e=>{if(document.body.dataset.screen==='analyze'&&!e.defaultPrevented)e.preventDefault();});
  // Crossing the narrow breakpoint redraws the charts at the other size.
  matchMedia('(min-width:700px)').addEventListener('change',()=>{if(document.body.dataset.screen==='analyze'&&saResult)render();});
  addEventListener('beforeprint',()=>{if(!saPrintOnEvent(document.body.dataset.screen,saResult,saPrinting))return;
   saPrintEvent=true;saPrinted=new Date().toISOString();saPrinting=true;render();});
  addEventListener('afterprint',()=>{if(!saPrintEvent)return;saPrintEvent=false;saPrinting=false;render();});
 }
 $('page-actions').replaceChildren(...(connected&&typeof trStart==='function'?[h('button',{type:'button',class:'secondary',id:'sa-tour',onclick:trStart},saIcon('info'),h('span',{text:t('tr.start')}))]:[]),
  ...(r&&connected?[h('button',{type:'button',class:'secondary',id:'sa-print',onclick:saPrint},saIcon('print'),h('span',{text:t('sa.print')}))]:[]));
 if(!connected){root.replaceChildren(saHero(),saFilesPanel(),h('section',{class:'panel'},empty('evidence.connect.t','evidence.connect.x')),saLimits());return;}
 root.replaceChildren(...[
  saPrintHead(r),
  saFilesPanel(),
  chPanel(),
  saAdvanced(),
  saBatchPanel(),
  r?saVerdict(r):null,
  r?chResultPanel(r):null,
  r&&typeof nwPanel==='function'?nwPanel(r):null,
  r&&!saNoCommon(r)&&typeof twPanel==='function'?twPanel(r):null,
  r&&!saNoCommon(r)&&typeof cxPanel==='function'?cxPanel(r):null,
  r&&r.model.count&&!saNoCommon(r)?saFindings(r):null,
  r&&!r.model.count&&!saNoCommon(r)?saSegmentPanel(r):null,
  r&&!r.reopened?saCasesPanel(r):null,
  r?h('div',{class:'sa-pair'},saComments(),saReviewPanel(r)):null,
  r?saUpdatePanel(r):null,
  r&&(!r.reopened||afRun)?afPanel():null,
  r&&!r.reopened?saExtras(r):null,
  r&&!saNoCommon(r)?saFold('sa.fold.matrix',saMatrix(r)):null,
  r?saFold('sa.fold.profile',profilePanel(r.profile)):null,
  r?saFold('sa.fold.names',snPanel(r)):null,
  saLimits()].filter(Boolean));
}
