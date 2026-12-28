'use strict';
// The agent workflow of one analysis, in plain language: which agent took the job, which agents it routed it to, and
// what each one produced. Everything shown comes from the run's live activity (GET /api/agents/runs/<id>, "activity")
// or from its sealed record; nothing is inferred. Claims become sentences through fixed keys (af.c.*); an unknown claim
// is shown as "recorded an output", never guessed. The pure core is tested in Node (test_agentflow.cjs).

// ---------- pure core ----------
// Stages in the order a person reads the job; "background" holds the bookkeeping agents, folded away by default.
const AF_STAGES=[
 ['take',['A02']],['route',['A03']],
 ['check',['A10','A07','A08','A09','A11','A12','A13','A14','A15','A16','A17','A18','A19','A20','A21','A22']],
 ['explain',['A24','A25','A23','A28']],['judge',['A27']],['act',['A29','A30','A31','A32','A33']],
 ['background',['A04','A05','A06','A26','A34','A35','A36','A01']]];
const AF_STAGE_OF=Object.fromEntries(AF_STAGES.flatMap(([stage,ids])=>ids.map(id=>[id,stage])));

const afResult=(record,id)=>(record?.agents||[]).find(a=>a.agent_id===id)?.result||null;
function afState(result){
 if(!result)return 'waiting';
 if(result.status==='COMPLETED')return 'done';
 if(result.status==='SKIPPED')return result.error_code==='NOT_SELECTED'?'not_run':'unavailable';
 return 'failed';
}
// The workflow: stages with the agents that ran (or are running), the agents that were not needed, and the routing.
// ``activity`` is the live list [[agent, 'running'|'finished']] while the record is not sealed yet.
function afWorkflow(record,activity=[]){
 const states={};
 if(record){
  for(const a of record.agents||[]){const s=afState(a.result);if(a.selected&&s!=='not_run')states[a.agent_id]=s;}
 }else for(const [id,s] of activity||[])states[id]=s==='finished'?'done':'running';
 const stages=AF_STAGES.map(([key,ids])=>({key,agents:ids.filter(id=>id in states).map(id=>({id,state:states[id]}))}))
  .filter(s=>s.agents.length);
 const other=Object.keys(states).filter(id=>!(id in AF_STAGE_OF)).map(id=>({id,state:states[id]}));
 if(other.length)stages.push({key:'other',agents:other});
 const notRun=record?(record.selection||[]).filter(s=>!s.selected).map(s=>({id:s.agent_id,reason:s.reason})):[];
 const routedClaim=afResult(record,'A03')?.claims?.find(c=>c.text_key==='a03.selected')?.params||{};
 const routed=routedClaim.selected||[],routedCount=typeof routedClaim.count==='number'?routedClaim.count:routed.length;
 const running=!record,worked=Object.values(states).filter(s=>s==='done').length;
 return {stages,notRun,routed,routedCount,worked,total:(record?.agents||[]).length||36,running,taker:'A02' in states?'A02':null,router:'A03' in states?'A03':null};
}
// Hypothesis id -> mechanism, from the counter-hypothesis agent's claims.
function afMechanisms(record){
 const out={};
 for(const c of afResult(record,'A24')?.claims||[])if(c.text_key==='a24.hypothesis')out[c.params.hypothesis]=c.params.mechanism;
 return out;
}
// One claim as {key, params} for a sentence, or null for bookkeeping lines a person does not need.
function afClaim(claim,mechanisms={}){
 const p=claim.params||{},k=claim.text_key,list=v=>Array.isArray(v)?v:[];
 switch(k){
  case 'a01.run_status':return {key:'af.c.a01',params:{done:p.completed,skipped:p.skipped}};
  case 'a02.plan':return {key:'af.c.a02',params:{n:p.goals,checks:list(p.checks)}};
  case 'a02.worded':return {key:'af.c.a02.worded',params:{}};
  case 'a03.selected':return {key:'af.c.a03',params:{n:list(p.selected).length,agents:list(p.selected)}};
  case 'a04.plan':return {key:'af.c.a04',params:{n:p.waves}};
  case 'a05.within_budget':return {key:list(p.exceeded).length?'af.c.a05.over':'af.c.a05.ok',params:{used:p.used_llm_calls,limit:p.limit_llm_calls}};
  case 'a08.schema_diff':return p.status==='IDENTICAL'?{key:'af.c.a08.same',params:{}}:{key:'af.c.a08.diff',params:{added:list(p.added).length,removed:list(p.removed).length}};
  case 'a10.profile':return {key:p.findings?'af.c.a10.found':'af.c.a10.clean',params:{rows:p.records,columns:p.columns,n:p.findings}};
  case 'a10.finding':return {key:'af.c.a10.finding',params:{check:p.check,column:p.column,n:p.count}};
  case 'a11.volume':return p.changed?{key:p.baseline_min===p.baseline_max?'af.c.a11.rows_changed.fixed':'af.c.a11.rows_changed',params:{n:p.current,lo:p.baseline_min,hi:p.baseline_max}}:{key:'af.c.a11.rows_same',params:{n:p.current}};
  case 'a11.freshness':return !p.evaluated?{key:'af.c.a11.fresh_skip',params:{}}:{key:p.stale?'af.c.a11.late':'af.c.a11.fresh',params:{lag:p.lag_seconds,sla:p.sla_seconds}};
  case 'a15.watermark':{const issues=(p.gaps||0)+(p.duplicates||0)+(p.out_of_order||0)+(p.mixed_timezone||0);
   return issues?{key:'af.c.a15.issues',params:{gaps:p.gaps||0,dup:p.duplicates||0,back:p.out_of_order||0}}:{key:'af.c.a15.ok',params:{}};}
  case 'a20.summary':return p.shifted?{key:'af.c.a20.shift',params:{n:p.shifted,of:p.measured}}:{key:'af.c.a20.none',params:{of:p.measured}};
  case 'a20.psi':return p.shifted?{key:'af.c.a20.column',params:{column:p.column}}:null;
  case 'a20.segments':return null;
  case 'a20.change_point':return {key:'af.c.a20.cp',params:{column:p.column,record:p.record,shape:p.shape==='step'?'step':'gradual',shift:Number(p.mean_shift_sd.toFixed(1))}};
  case 'a20.drift':return {key:'af.c.a20.drift',params:{column:p.column,total:Number(p.total_sd.toFixed(1))}};
  case 'a20.part':return {key:'af.c.a20.part.'+(p.outcome==='from_split'||p.outcome==='until_split'?p.outcome:'throughout'),params:{column:p.column,record:p.record,to:(p.record||1)-1}};
  case 'a20.variation':return {key:'af.c.a20.variation',params:{column:p.column}};
  case 'a20.context':return {key:p.departs?'af.c.a20.context.departs':'af.c.a20.context.agrees',params:{column:p.column,record:p.record}};
  case 'a22.retrieved':return {key:p.citations?'af.c.a22.found':'af.c.a22.none',params:{n:p.citations}};
  case 'a23.suggested':return {key:'af.c.a23.suggested',params:{mechs:list(p.mechanisms)}};
  case 'a23.compared':return list(p.model_only).length?{key:list(p.agreed).length?'af.c.a23.mixed':'af.c.a23.only',params:{agreed:list(p.agreed),only:list(p.model_only)}}
   :{key:'af.c.a23.agreed',params:{agreed:list(p.agreed)}};
  case 'a24.summary':return {key:'af.c.a24',params:{n:p.hypotheses}};
  case 'a24.hypothesis':return {key:'af.c.a24.'+(['supported','refuted','open'].includes(p.status)?p.status:'open'),params:{mech:p.mechanism,column:p.column}};
  case 'a25.stop':return {key:p.stop_reason==='resolved'?'af.c.a25.resolved':p.stop_reason==='no_informative_probe'?'af.c.a25.exhausted':'af.c.a25.stop',params:{n:p.used}};
  case 'a25.probe':return {key:'af.c.a25.probe',params:{probe:p.probe,column:p.column}};
  case 'a26.stored':return {key:'af.c.a26',params:{}};
  case 'a27.verdict':return {key:p.rejected?'af.c.a27.rejected':'af.c.a27.ok',params:{accepted:p.accepted,advisory:p.advisory,rejected:p.rejected}};
  case 'a28.ranking':{const top=mechanisms[list(p.ranking)[0]]||null;
   return p.verdict==='single_supported'&&top?{key:'af.c.a28.single',params:{mech:top}}:p.supported>1?{key:'af.c.a28.many',params:{n:p.supported}}:{key:'af.c.a28.none',params:{}};}
  case 'a29.options':return {key:'af.c.a29',params:{n:p.options}};
  case 'a33.pending_approval':return {key:p.decision==='pending'?'af.c.a33.pending':'af.c.a33.decided',params:{}};
  case 'a34.reviewed':return {key:p.denied?'af.c.a34.denied':'af.c.a34.ok',params:{n:p.denied}};
  case 'a35.usage':return {key:'af.c.a35',params:{n:p.llm_calls}};
  case 'a36.recorded':return {key:'af.c.a36',params:{}};
  // A sensor analysis: the duties of the order, log and CDC roles on a sensor file (aegisflow_dr.sensor_team).
  case 'a06.clear':return {key:'af.c.a06.clear',params:{n:p.agents,gaps:p.needs_evidence}};
  case 'a07.sensor_run':return {key:'af.c.a07.run',params:{n:p.records,span:p.span_seconds,step:p.median_interval_seconds,gap:p.longest_interval_seconds}};
  case 'a28.twin_same':return {key:'af.c.a28.twin.same',params:{column:p.column}};
  case 'a28.twin_other':return {key:'af.c.a28.twin.other',params:{column:p.column,columns:list(p.columns)}};
  case 'a28.twin_together':return {key:'af.c.a28.twin.together',params:{columns:list(p.columns)}};
  case 'a09.sensor_contract':return p.breaches?{key:'af.c.a09.breach',params:{n:p.breaches,of:p.sensors}}:{key:'af.c.a09.ok',params:{of:p.sensors}};
  case 'a09.out_of_range':return {key:'af.c.a09.column',params:{column:p.column,n:p.outside,of:p.checked,lo:p.low,hi:p.high}};
  case 'a12.error_markers':return p.markers?{key:'af.c.a12.found',params:{n:p.markers,columns:list(p.columns)}}:{key:'af.c.a12.none',params:{}};
  case 'a12.column':return {key:'af.c.a12.column',params:{column:p.column,sentinels:p.sentinels,words:p.error_words}};
  case 'a13.impact':return p.sensors?{key:'af.c.a13.sensors',params:{n:p.sensors,columns:list(p.columns)}}:list(p.file_level).length?{key:'af.c.a13.file',params:{checks:list(p.file_level)}}:{key:'af.c.a13.none',params:{}};
  case 'a13.sensor':return null;
  case 'a14.sql_crosscheck':return list(p.disagree).length?{key:'af.c.a14.differ',params:{columns:list(p.disagree)}}:{key:'af.c.a14.ok',params:{n:p.agree}};
  case 'a16.replay':return p.replayed?{key:'af.c.a16.replayed',params:{n:p.replayed}}:{key:'af.c.a16.ok',params:{}};
  case 'a17.sensor_types':return p.role_changes||p.type_mismatches?{key:'af.c.a17.changed',params:{columns:list(p.columns)}}:{key:'af.c.a17.ok',params:{n:p.compared}};
  case 'a18.time_keys':return {key:p.shared_timestamps||p.incomplete_records?'af.c.a18.issues':'af.c.a18.ok',params:{n:p.timestamps,dup:p.shared_timestamps,gaps:p.incomplete_records}};
  case 'a19.completeness':return p.missing||p.surplus?{key:'af.c.a19.gap',params:{n:p.present,of:p.expected,missing:p.missing,surplus:p.surplus}}:{key:'af.c.a19.ok',params:{n:p.present}};
  case 'a21.cross_sensor':return p.related?{key:p.broken?'af.c.a21.broken':'af.c.a21.ok',params:{n:p.related,broken:p.broken}}:{key:'af.c.a21.none',params:{of:p.sensors}};
  case 'a21.lag':return {key:'af.c.a21.lag',params:{a:p.a,b:p.b,lag:p.current_lag,ref:p.reference_lag}};
  case 'a21.relation':return {key:'af.c.a21.relation',params:{a:p.a,b:p.b,record:p.record}};
  case 'a21.twin':return !p.agrees&&!p.departs?{key:'af.c.a21.twin.none',params:{of:p.sensors}}:p.isolated?{key:'af.c.a21.twin.isolated',params:{column:p.isolated}}:p.departs?{key:'af.c.a21.twin.unclear',params:{n:p.departs}}:{key:'af.c.a21.twin.agrees',params:{n:p.agrees}};
  case 'a21.outage':return {key:'af.c.a21.outage',params:{n:p.sensors,record:p.record,to:p.to}};
  case 'a21.pair':return p.broken?{key:'af.c.a21.pair',params:{a:p.a,b:p.b,before:p.reference_r,after:p.current_r}}:null;
  case 'a30.sensor_summary':return p.corrections?{key:'af.c.a30.some',params:{n:p.corrections}}:{key:'af.c.a30.none',params:{}};
  case 'a30.correction':return {key:'af.c.a30.'+(p.operation==='divide'?'divide':'subtract')+(p.basis==='twin'?'_twin':p.from_record>1?'_from':''),params:{column:p.column,value:p.value,from:p.from_record}};
  case 'a30.manual':return {key:'af.c.a30.manual',params:{column:p.column,mech:p.mechanism,reason:p.reason}};
  case 'a31.sandbox':return list(p.still_flagged).length?{key:'af.c.a31.partial',params:{columns:list(p.still_flagged)}}:{key:'af.c.a31.cleared',params:{columns:list(p.cleared)}};
  case 'a32.regression':return {key:p.passed?'af.c.a32.ok':'af.c.a32.new',params:{n:p.new_findings,rows:p.backfill_records}};
  case 'a03.reason':case 'a04.wave':case 'a35.agent':return null;
  default:return {key:'af.c.other',params:{}};
 }
}
// What one agent did: why it ran, its sentences, how the Judge treated its claims, whether it used the model.
function afAgent(record,id){
 const result=afResult(record,id);
 if(!result)return null;
 const mechanisms=afMechanisms(record);
 const claims=(result.claims||[]).map(c=>afClaim(c,mechanisms)).filter(Boolean);
 const judged={accepted:0,advisory:0,rejected:0};
 for(const v of record.judge?.verdicts||[])if(v.agent===id&&v.verdict in judged)judged[v.verdict]++;
 const usage=record.usage?.agents?.[id]||{};
 const why=(record.selection||[]).find(s=>s.agent_id===id)?.reason||null;
 return {id,state:afState(result),why,claims,judged,model:(usage.llm_calls||0)>0,ms:usage.latency_ms??null,code:result.error_code||null};
}
// What the agents found, for the person who decides: findings that show a difference or a problem, and findings that
// ask for care (usual variation, a change of the process, more than one possible explanation). One sentence per agent
// and side, the most telling first; the order below is that order. Sentences are the agents' own claims, never new ones.
const AF_SIGNAL=['af.c.a28.single','af.c.a28.twin.same','af.c.a31.cleared','af.c.a21.twin.isolated','af.c.a21.outage','af.c.a21.lag','af.c.a21.broken','af.c.a20.context.departs',
 'af.c.a20.part.from_split','af.c.a20.part.until_split','af.c.a20.cp','af.c.a20.drift','af.c.a20.column','af.c.a20.shift','af.c.a12.found','af.c.a10.finding','af.c.a19.gap','af.c.a15.issues','af.c.a11.late','af.c.a11.rows_changed','af.c.a11.rows_changed.fixed',
 'af.c.a08.diff','af.c.a17.changed','af.c.a09.breach','af.c.a14.differ'];
const AF_CARE=['af.c.a28.twin.other','af.c.a28.twin.together','af.c.a28.many','af.c.a28.none','af.c.a20.context.agrees','af.c.a21.twin.agrees','af.c.a21.ok','af.c.a20.variation','af.c.a21.twin.unclear','af.c.a32.new','af.c.a31.partial'];
const AF_SIDE_MAX=4;
function afEvidence(record){
 const mechanisms=afMechanisms(record),out={signal:[],care:[]};
 for(const [side,order] of [['signal',AF_SIGNAL],['care',AF_CARE]]){
  const best=[];
  for(const agent of record?.agents||[]){
   let pick=null;
   for(const claim of agent.result?.claims||[]){
    const c=afClaim(claim,mechanisms),rank=c?order.indexOf(c.key):-1;
    // A supported process change is no fault: it belongs to the side that asks for care.
    if(rank<0||c.params.mech==='genuine_change'||(pick&&pick.rank<=rank))continue;
    pick={id:agent.agent_id,claim:c,rank};
   }
   if(pick)best.push(pick);
  }
  out[side]=best.sort((a,b)=>a.rank-b.rank).slice(0,AF_SIDE_MAX).map(({id,claim})=>({id,claim}));
 }
 return out;
}

if(typeof module!=='undefined')module.exports={AF_STAGES,AF_SIGNAL,AF_CARE,AF_SIDE_MAX,afState,afWorkflow,afMechanisms,afClaim,afAgent,afEvidence};

// ---------- browser ----------
let afSelected=null,afShowBackground=false;
const afName=id=>tt('af.name.'+id,tt('flow.name.'+id,id));
// List parameters become translated, comma-joined names.
function afParams(params){
 const out={...params},join=items=>items.join(', ')||t('af.nothing');
 if(params.checks)out.checks=join(params.checks.map(c=>tt('bl.check.'+c,tt('hy.check.'+c,c))));
 if(params.agents)out.agents=join(params.agents.map(afName));
 for(const k of ['mechs','agreed','only'])if(params[k])out[k]=join(params[k].map(m=>tt('hy.mech.'+m,m)));
 if(params.mech)out.mech=tt('hy.mech.'+params.mech,params.mech);
 if(params.shape)out.shape=t('sa.cp.shape.'+params.shape);
 if(params.reason)out.reason=tt('af.r.'+params.reason,params.reason);
 if(params.probe)out.probe=tt('hy.probe.'+params.probe,params.probe);
 if(params.check)out.check=tt('pf.check.'+params.check,tt('bl.check.'+params.check,params.check));
 for(const k of ['lag','sla'])if(params[k]!==undefined)out[k]=blDur(params[k]);
 for(const k of ['n','of','done','skipped','rows','columns','used','limit','accepted','advisory','rejected','added','removed','gaps','dup','back','lo','hi','missing','surplus','broken','sentinels','words','value','shift','total','before','after'])
  if(typeof params[k]==='number')out[k]=N(params[k]);
 for(const k of ['span','step','gap'])if(typeof params[k]==='number')out[k]=blDur(params[k]);
 for(const k of ['column','a','b'])if(typeof params[k]==='string'&&typeof snName==='function')out[k]=snName(params[k]);
 if(Array.isArray(params.columns))out.columns=params.columns.map(c=>typeof snName==='function'?snName(c):c).join(', ')||t('af.nothing');
 return out;
}
const AF_ICON={done:'check',running:'spark',unavailable:'skip',failed:'warn',waiting:'skip'};
function afChip(agent){
 const pressed=afSelected===agent.id;
 return h('button',{type:'button',class:'af-agent '+agent.state,'aria-pressed':String(pressed),'data-agent':agent.id,
  onclick:()=>{afSelected=pressed?null:agent.id;afRepaint();}},
  h('span',{class:'af-dot','aria-hidden':'true'},agent.state==='running'?h('span',{class:'sa-spinner'}):saIcon(AF_ICON[agent.state]||'info')),
  h('span',{class:'af-agent-name',text:afName(agent.id)}),
  h('span',{class:'sr-only',text:t('af.state.'+agent.state)}));
}
function afDetail(record,id){
 const a=record?afAgent(record,id):null;
 const head=h('div',{class:'af-detail-head'},h('h3',{id:'af-detail-title',text:afName(id)}),
  h('button',{type:'button',class:'secondary af-close',onclick:()=>{afSelected=null;afRepaint();}},t('af.close')));
 const does=h('p',{class:'af-does',text:tt('af.does.'+id,t('role.'+id+'.does'))});
 if(!a)return h('div',{class:'af-detail',role:'region','aria-labelledby':'af-detail-title'},head,does,h('p',{class:'hint',text:t('af.detail.wait')}));
 const judged=a.judged,total=judged.accepted+judged.advisory+judged.rejected;
 return h('div',{class:'af-detail',role:'region','aria-labelledby':'af-detail-title'},head,does,
  a.why?h('p',{class:'af-why'},h('strong',{text:t('af.why')}),h('span',{text:tt('af.why.'+a.why,t('af.why.other'))})):null,
  h('h4',{text:t('af.output')}),
  a.state==='done'?(a.claims.length?h('ul',{class:'af-claims'},a.claims.map(c=>h('li',{text:t(c.key,afParams(c.params))}))):h('p',{class:'hint',text:t('af.output.none')}))
   :h('p',{class:'hint',text:t('af.state.'+a.state)+(a.code?' · '+tt('flow.code.'+a.code,a.code):'')}),
  h('p',{class:'af-facts'},
   total?chip(t(judged.rejected?'af.judge.rejected':judged.advisory?'af.judge.advisory':'af.judge.ok',{n:N(judged.rejected)}),judged.rejected?'bad':judged.advisory?'info':'ok'):null,
   a.model?chip(t('af.model'),'info'):null,
   a.ms!==null&&a.ms>=1000?chip(t('af.took',{s:(a.ms/1000).toLocaleString(locale(),{maximumFractionDigits:1})}),'muted'):null));
}
// The panel; ``run`` is {runId, activity, record} or null before an agent run exists.
let afRun=null;
function afPanel(run=afRun){
 afRun=run;
 const record=run?.record||null,flow=afWorkflow(record,run?.activity||[]);
 const visible=flow.stages.filter(s=>s.key!=='background'),background=flow.stages.find(s=>s.key==='background');
 const status=!run||run.gone?'waiting':flow.running?'running':'done';
 const lead=run?.gone?t('af.lead.gone'):!run?t('af.lead.waiting'):flow.taker?t(flow.routedCount?'af.lead.routed':'af.lead.took',{taker:afName(flow.taker),router:afName(flow.router||'A03'),n:N(flow.routedCount)}):t('af.lead.starting');
 const stage=s=>h('li',{class:'af-stage '+s.key},
  h('p',{class:'af-stage-name',text:t('af.stage.'+s.key)}),
  h('div',{class:'af-stage-agents'},s.agents.map(afChip)));
 const selectedHere=afSelected&&flow.stages.some(s=>s.agents.some(a=>a.id===afSelected));
 return h('section',{class:'panel af-panel '+status,id:'af-panel','aria-labelledby':'af-title','aria-busy':status==='running'?'true':null},
  h('div',{class:'panel-heading'},h('h2',{id:'af-title'},h('span',{text:t('af.title')})),chip(t('af.status.'+status),status==='done'?'ok':status==='running'?'info':'muted')),
  h('p',{class:'af-lead',role:'status',text:lead}),
  record?h('p',{class:'af-count'},h('strong',{text:t('af.count',{n:N(flow.worked),of:N(flow.total)})}),flow.worked<flow.total?h('span',{text:' '+t('af.count.x')}):null):null,
  visible.length?h('ol',{class:'af-flow'},visible.map(stage)):null,
  background?h('div',{class:'af-more'},
   h('button',{type:'button',class:'text-button','aria-expanded':String(afShowBackground),onclick:()=>{afShowBackground=!afShowBackground;afRepaint();}},
    t(afShowBackground?'af.background.hide':'af.background.show',{n:N(background.agents.length)})),
   afShowBackground?h('ol',{class:'af-flow'},stage(background)):null):null,
  selectedHere?afDetail(record,afSelected):visible.length?h('p',{class:'hint af-tip',text:t('af.tip')}):null,
  flow.notRun.length?h('details',{class:'af-notrun'},h('summary',{text:t('af.notrun',{n:N(flow.notRun.length)})}),
   h('ul',{},flow.notRun.map(n=>h('li',{},h('strong',{text:afName(n.id)}),h('span',{text:' — '+tt('af.skip.'+n.reason,t('af.skip.other'))}))))):null,
  run?.runId?h('p',{class:'sa-noprint'},h('a',{href:'/office',class:'route secondary af-office',text:t('af.office')})):null,
  run?.runId?h('p',{class:'sa-noprint'},h('a',{href:'/flow?run='+encodeURIComponent(run.runId),class:'text-link',onclick:e=>ccOpenRun(e,run.runId)},t('af.open'))):null);
}
// Only the panel is repainted, so focus stays on the agent the person clicked.
function afRepaint(){
 const old=document.getElementById('af-panel');
 if(!old)return;
 const focused=document.activeElement?.dataset?.agent||(document.activeElement?.classList.contains('text-button')?'__more':null);
 const fresh=afPanel();
 old.replaceWith(fresh);
 if(focused==='__more')fresh.querySelector('.af-more .text-button')?.focus();
 else if(focused)fresh.querySelector(`[data-agent="${focused}"]`)?.focus();
}
