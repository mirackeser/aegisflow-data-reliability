'use strict';
// History (/saved): every analysis saved on this computer, newest first, and one sensor's state over time. A saved
// analysis reopens on the analysis page from its saved view; the original files are not needed. The trend shows the
// mean of the checked file in each analysis and whether the checks marked that sensor changed: it describes past
// results. Where a sensor's distance from the reference is heading is a panel of its own (aegisflow_dr.forecast).
// The pure core is tested in Node (test_saved.cjs).

// ---------- pure core ----------
// A saved analysis's state. A file whose structure did not match the reference could not be compared (buyer review, A4):
// it is its own state, not a problem; it waits for no verdict and its columns are not sensors that changed.
const svState=a=>a.summary.mismatch?'not_compared':a.summary.state;
// Sensors with a numeric mean in at least one compared analysis, the most often changed first, then by name.
function svSensors(analyses){
 const seen={};
 for(const a of analyses)if(!a.summary.mismatch)for(const c of a.summary.columns)if(c.mean!==null){
  seen[c.name]=seen[c.name]||{name:c.name,count:0,changed:0};
  seen[c.name].count++;if(c.status==='changed')seen[c.name].changed++;
 }
 return Object.values(seen).sort((a,b)=>b.changed-a.changed||a.name.localeCompare(b.name));
}
// One sensor over time, oldest first: {at, mean, status, id, file, ref}.
function svTrend(analyses,name){
 return analyses.filter(a=>!a.summary.mismatch).map(a=>({a,c:a.summary.columns.find(c=>c.name===name&&c.mean!==null)})).filter(x=>x.c)
  .map(({a,c})=>({at:a.saved_at,mean:c.mean,status:c.status,shift:c.shift??null,id:a.id,file:a.file,ref:a.references.join(', ')})).sort((x,y)=>x.at.localeCompare(y.at));
}
// Means checked against different references are not one line (A3: files and references mixed on one axis). The trend
// keeps the analyses made against the reference files used most often (on a tie, the ones used last) and counts the
// others it leaves out. Points come oldest first, so a later point of a reference is its latest use.
function svTrendRef(points){
 if(!points.length)return {points,ref:null,others:0};
 const groups=new Map();
 points.forEach((p,i)=>{const g=groups.get(p.ref)||{ref:p.ref,n:0,last:0};g.n++;g.last=i;groups.set(p.ref,g);});
 const ref=[...groups.values()].sort((a,b)=>b.n-a.n||b.last-a.last)[0].ref,same=points.filter(p=>p.ref===ref);
 return {points:same,ref,others:points.length-same.length};
}
// The trend in one sentence: a key and raw parameters.
function svTrendText(points){
 const changed=points.filter(p=>p.status==='changed').length,last=points[points.length-1];
 if(points.length<2)return {key:'sv.trend.few',params:{}};
 if(!changed)return {key:'sv.trend.steady',params:{n:points.length}};
 return {key:last.status==='changed'?'sv.trend.now':'sv.trend.before',params:{n:points.length,k:changed}};
}

// The history as a CSV table (newest first): one row per analysis, one mean column per sensor. Cells that start with
// = + - @ (or a tab or carriage return) are prefixed with ' so a spreadsheet never runs them as formulas. So is every part
// after a ";": a spreadsheet whose list separator is ";" (as with Turkish regional settings) can start a new cell there,
// and sensor names, file names and notes can hold one. Sensor names in the header follow "mean:", so they never start one.
function svCsv(analyses){
 const sensors=svSensors(analyses).map(s=>s.name).sort();
 const cell=v=>{let x=v===null||v===undefined?'':String(v);x=x.replace(/(^|;)(?=\s*[=+\-@\t\r])/g,"$1'");return /[",\n\r]/.test(x)?'"'+x.replace(/"/g,'""')+'"':x;};
 const head=['saved_at','file','references','state','findings','records','changed_sensors','review','review_note',...sensors.map(n=>'mean:'+n)];
 const rows=analyses.map(a=>{
  const by=Object.fromEntries(a.summary.columns.map(c=>[c.name,c]));
  return [a.saved_at,a.file,a.references.join('; '),svState(a),a.summary.findings,a.summary.records,
   a.summary.mismatch?'':a.summary.columns.filter(c=>c.status==='changed').map(c=>c.name).join('; '),a.review?.verdict??'',a.review?.note??'',...sensors.map(n=>by[n]?.mean??'')];
 });
 return [head,...rows].map(r=>r.map(cell).join(',')).join('\r\n')+'\r\n';
}

// Two analyses side by side, older first. ``itemsA``/``itemsB`` are their findings as {key,...} (key: where the finding
// came from, which check and which column), so a finding is "new", "gone" or "kept" by that key. Sensors: every column
// with a mean in either analysis; the ones whose state changed come first, then the largest relative move.
const SV_SIGNIFICANT=0.05;
function svCompare(a,b,itemsA=[],itemsB=[]){
 const [older,newer,before,after]=a.saved_at<=b.saved_at?[a,b,itemsA,itemsB]:[b,a,itemsB,itemsA];
 const keysBefore=new Set(before.map(i=>i.key)),keysAfter=new Set(after.map(i=>i.key));
 const added=after.filter(i=>!keysBefore.has(i.key)),removed=before.filter(i=>!keysAfter.has(i.key)),kept=after.filter(i=>keysBefore.has(i.key));
 const col=(x,name)=>x.summary.columns.find(c=>c.name===name&&c.mean!==null)||null;
 const names=[...new Set([...older.summary.columns,...newer.summary.columns].filter(c=>c.mean!==null).map(c=>c.name))];
 const sensors=names.map(name=>{
  const p=col(older,name),q=col(newer,name);
  const delta=p&&q?q.mean-p.mean:null,ratio=p&&q&&p.mean!==0?delta/Math.abs(p.mean):null;
  const stateChanged=!p||!q||p.status!==q.status;
  return {name,before:p,after:q,delta,ratio,stateChanged,notable:stateChanged||(ratio!==null&&Math.abs(ratio)>=SV_SIGNIFICANT)||(ratio===null&&delta!==null&&delta!==0)};
 }).sort((x,y)=>(y.stateChanged-x.stateChanged)||(Math.abs(y.ratio??0)-Math.abs(x.ratio??0))||x.name.localeCompare(y.name));
 const sentences=[];
 if(added.length)sentences.push({key:'sv.cmp.added',n:added.length});
 if(removed.length)sentences.push({key:'sv.cmp.removed',n:removed.length});
 if(kept.length)sentences.push({key:'sv.cmp.kept',n:kept.length});
 if(!sentences.length)sentences.push({key:'sv.cmp.clean',n:0});
 const sameRefs=older.references.length===newer.references.length&&older.references.every((r,i)=>r===newer.references[i]);
 return {older,newer,added,removed,kept,sensors,sentences,sameRefs};
}

// A period of the history: 'today' (the local calendar day of ``now``), '7d' and '30d' (the last 7 or 30 days up to
// ``now``) or 'all'.
const SV_PERIODS=['today','7d','30d','all'];
function svPeriod(analyses,key,now=new Date()){
 if(key==='all')return analyses;
 if(key==='today')return analyses.filter(a=>new Date(a.saved_at).toDateString()===now.toDateString());
 const days=key==='7d'?7:30,from=now.getTime()-days*86400000;
 return analyses.filter(a=>{const at=new Date(a.saved_at).getTime();return at>=from&&at<=now.getTime();});
}
// The period in a few plain sentences: how many analyses and how they ended, the sensors changed most often, and the
// latest one. Keys and raw parameters; the page formats them.
// The person's own verdicts (``review``), and an inconsistent result that has none yet: it is waiting for one.
const SV_REVIEWS=['confirmed','false_alarm','checking'];
// A result in which only the sensor twin singled out a sensor (``summary.twin``) passed the checks, but it is shown and
// counted as one change to review.
// The same holds for sensors that only their context profile showed apart (``summary.context``).
// ``summary.unfit``: sensors that no longer fit together, with none of them singled out; one change for the group.
const svExtra=s=>new Set([...(s.twin?[s.twin]:[]),...(s.context||[])]).size+(s.unfit?.length?1:0);
const svTwinOnly=s=>svExtra(s)>0&&/^consistent/.test(s.state);
const svLook=a=>svTwinOnly(a.summary)?'inconsistent':svState(a);
const svAwaiting=a=>svLook(a)==='inconsistent'&&!a.review;
// A saved result's title, in the analysis page's words: problems, changes to review, or both. Analyses saved before the
// two were kept apart (no ``problems``) keep their old title.
function svStateText(summary){
 const p=summary.problems,n=summary.findings;
 if(summary.mismatch)return {key:'sa.mismatch.title',params:{}};  // no data column in common with the reference
 if(svTwinOnly(summary))return {key:'sv.state.changes',params:{n:svExtra(summary)}};
 if(summary.state!=='inconsistent'||typeof p!=='number'||p===n)return {key:'sv.state.'+summary.state,params:{n}};
 return p===0?{key:'sv.state.changes',params:{n}}:{key:'sv.state.both',params:{p,c:n-p}};
}
const svOnlyChanges=a=>svTwinOnly(a.summary)||svState(a)==='inconsistent'&&a.summary.problems===0;
function svSummary(analyses){
 if(!analyses.length)return {count:0,sentences:[{key:'sv.sum.none',params:{}}],sensors:[],from:null,to:null};
 const by=s=>analyses.filter(a=>svLook(a)===s).length;
 const review=analyses.filter(svOnlyChanges).length,bad=by('inconsistent')-review,ok=by('consistent'),partial=by('consistent_partial'),
  uncompared=by('not_compared');
 const ordered=[...analyses].sort((x,y)=>x.saved_at.localeCompare(y.saved_at)),latest=ordered[ordered.length-1];
 const sensors=svSensors(analyses).filter(s=>s.changed>0).slice(0,5);
 const files=new Set(analyses.map(a=>a.file)).size;
 // At most three short lines: the counts (with the verdicts), the sensors changed most often, the latest analysis.
 const reviews=Object.fromEntries(SV_REVIEWS.map(v=>[v,analyses.filter(a=>a.review?.verdict===v).length]));
 reviews.open=analyses.filter(svAwaiting).length;
 const extra=uncompared?[{key:'sv.sum.uncompared',params:{n:uncompared}}]:[];
 if(SV_REVIEWS.some(v=>reviews[v]))extra.push({key:'sv.sum.reviews',params:reviews});
 else if(reviews.open)extra.push({key:'sv.sum.reviews_none',params:{n:reviews.open}});
 const sentences=[{key:review?'sv.sum.count.review':'sv.sum.count',params:{n:analyses.length,bad,review,clean:ok+partial},extra}];
 sentences.push(sensors.length?{key:'sv.sum.sensors',params:{list:sensors.slice(0,3).map(s=>[s.name,s.changed])}}:{key:'sv.sum.sensors_none',params:{}});
 // The latest analysis in its title's numbers and words (problems and changes apart, or the structure mismatch).
 const ls=svStateText(latest.summary),lkey=ls.key==='sa.mismatch.title'?'mismatch':ls.key.replace('sv.state.','');
 sentences.push({key:'sv.sum.latest.'+lkey,params:{file:latest.file,at:latest.saved_at,...ls.params}});
 return {count:analyses.length,bad,review,ok,partial,uncompared,files,sensors,latest,reviews,from:ordered[0].saved_at,to:latest.saved_at,sentences};
}

// ---------- sensor health across analyses ----------
// One row per sensor over the last SV_HEALTH_N compared analyses made against the reference files used most often
// (oldest first): its state, its distance from the reference mean (``shift``, in reference standard deviations) and the
// record where its level moved inside the file. ``creep`` is a sensor drifting slowly across files: in each of its last
// SV_CREEP_N analyses the distance from the reference grew by at least SV_CREEP_STEP standard deviations, away from the
// reference in one direction, and the last is at least SV_CREEP_MIN. It describes past results, not a forecast.
const SV_HEALTH_N=12,SV_CREEP_N=3,SV_CREEP_STEP=0.2,SV_CREEP_MIN=0.5;
function svCreep(shifts){
 const last=shifts.slice(-SV_CREEP_N);
 if(last.length<SV_CREEP_N||last.some(v=>v===null||v===undefined))return null;
 const sign=Math.sign(last[last.length-1]);
 if(!sign||last.some(v=>Math.sign(v)!==sign&&v!==0))return null;
 for(let i=1;i<last.length;i++)if(Math.abs(last[i])-Math.abs(last[i-1])<SV_CREEP_STEP)return null;
 return Math.abs(last[last.length-1])>=SV_CREEP_MIN?last:null;
}
// A sensor's state over its analyses, oldest first, with fixed rules written before any measurement:
// healthy -(changed)-> degraded -(changed again)-> quarantined -(clean)-> recovering -(clean again)-> healthy;
// a degraded sensor that is clean next time is healthy again, a recovering one that changes is quarantined again.
// "Quarantined" is advice to check the sensor before its data feed a decision; no value is changed or filled in.
const SV_LIFE={healthy:{changed:'degraded',ok:'healthy'},degraded:{changed:'quarantined',ok:'healthy'},
 quarantined:{changed:'quarantined',ok:'recovering'},recovering:{changed:'quarantined',ok:'healthy'}};
function svLifecycle(statuses){
 let state='healthy';const path=[];
 for(const s of statuses){if(s==='changed'||s==='ok')state=SV_LIFE[state][s];path.push(state);}
 return {state,path};
}
function svHealth(analyses){
 const compared=analyses.filter(a=>!a.summary.mismatch).sort((x,y)=>x.saved_at.localeCompare(y.saved_at));
 if(!compared.length)return {ref:null,others:0,columns:[],rows:[]};
 const {ref,others}=svTrendRef(compared.map(a=>({ref:a.references.join(', ')})));
 const same=compared.filter(a=>a.references.join(', ')===ref).slice(-SV_HEALTH_N);
 const names=[...new Set(same.flatMap(a=>a.summary.columns.filter(c=>c.mean!==null).map(c=>c.name)))];
 const rows=names.map(name=>{
  const cells=same.map(a=>{const c=a.summary.columns.find(c=>c.name===name);
   return c?{id:a.id,at:a.saved_at,file:a.file,status:c.status,shift:c.shift===undefined?null:c.shift,change:c.change===undefined?null:c.change}:null;});
  const seen=cells.filter(Boolean),changed=seen.filter(c=>c.status==='changed');
  return {name,cells,life:svLifecycle(seen.map(c=>c.status)),seen:seen.length,changed:changed.length,lastChanged:changed.length?changed[changed.length-1].at:null,
   moved:seen.filter(c=>c.change!==null).length,creep:svCreep(seen.map(c=>c.shift))};
 }).sort((a,b)=>(b.creep?1:0)-(a.creep?1:0)||b.changed-a.changed||a.name.localeCompare(b.name));
 return {ref,others,columns:same.map(a=>({id:a.id,at:a.saved_at,file:a.file})),rows};
}

// ---------- where the distances are heading ----------
// What the projection (aegisflow_dr.forecast, on the server) is given: each sensor's distances from the reference over
// the health table's analyses, oldest first. The same file analysed again (same name, same distance) is one point.
const SV_FC_LIMITS=[1,2,3],SV_FC_CHARTS=3;
function svFcSeries(health){
 const out={};
 for(const r of health.rows){
  const cells=r.cells.filter(c=>c&&c.shift!==null&&c.shift!==undefined);
  const shifts=cells.filter((c,i)=>!i||c.file!==cells[i-1].file||c.shift!==cells[i-1].shift).map(c=>c.shift);
  if(shifts.length)out[r.name]=shifts;
 }
 return out;
}
// The sensors with a projection first, the soonest at the limit on top, and the names without one by reason.
function svFcSplit(result){
 const all=Object.entries(result.sensors).map(([name,p])=>({name,...p})),rank={past:0,reaches:1,beyond:2};
 return {projected:all.filter(p=>p.next).sort((a,b)=>rank[a.state]-rank[b.state]||(a.steps||0)-(b.steps||0)||a.name.localeCompare(b.name)),
  quiet:['jump','none','few'].map(state=>({state,names:all.filter(p=>p.state===state).map(p=>p.name).sort()})).filter(g=>g.names.length)};
}
// One projection in words: a key and raw parameters.
function svFcText(p){
 if(p.state!=='reaches')return {key:'sv.fc.'+p.state,params:{limit:p.limit}};
 return {key:p.latest===null?'sv.fc.reaches.open':p.earliest===p.latest?'sv.fc.reaches.exact':'sv.fc.reaches',
  params:{limit:p.limit,n:p.steps,from:p.earliest,to:p.latest}};
}

// Search over the saved analyses: every word must occur in the file or reference names, a sensor name, the person's
// note, or the words of the state ("problem", "clean", "not compared"), without case or Turkish accents.
const svFold=s=>String(s??'').replace(/İ/g,'i').replace(/I/g,'ı').toLowerCase().replace(/ı/g,'i').normalize('NFD').replace(/[\u0300-\u036f]/g,'');
const SV_STATE_WORDS={inconsistent:'sorun problem tutarsiz inconsistent',consistent:'temiz tutarli clean consistent',
 consistent_partial:'kismen partial',not_compared:'karsilastirilamadi not compared'};
function svMatches(a,query){
 const words=svFold(query).split(/\s+/).filter(Boolean);
 if(!words.length)return true;
 const hay=svFold([a.file,...(a.references||[]),...(a.summary?.columns||[]).map(c=>c.name),a.review?.note,a.review?.verdict,SV_STATE_WORDS[svState(a)]].join(' '));
 return words.every(w=>hay.includes(w));
}
if(typeof module!=='undefined')module.exports={svFcSeries,svFcSplit,svFcText,SV_FC_LIMITS,svLifecycle,SV_LIFE,svMatches,svFold,svHealth,svCreep,svState,svTrendRef,svSensors,svTrend,svTrendText,svCsv,svCompare,svPeriod,svSummary,svAwaiting,svStateText,svOnlyChanges,SV_PERIODS,SV_REVIEWS};

// ---------- browser ----------
let svQuery='',svPending=null,svList=null,svLoading=false,svFailed=false,svSensor=null,svRemoving=null,svPicked=[],svDetails={},svPeriodKey='all',svPrinted=null,svPrinting=false,svAwaitingOnly=false,svFcLimit=2,svFc=null,svFcKey='';
async function svLoad(){
 if(svLoading||!connected)return;
 svLoading=true;svFailed=false;
 try{svList=(await request('/api/analyses')).analyses;}catch{svFailed=true;}
 svLoading=false;
 if(document.body.dataset.screen==='saved')render();
}
const SV_TONE={inconsistent:'warn',consistent:'ok',consistent_partial:'info',not_compared:'info'};
const SV_REVIEW_TONE={confirmed:'bad',false_alarm:'ok',checking:'info'};
function svStateLabel(summary){const s=svStateText(summary);return t(s.key,Object.fromEntries(Object.entries(s.params).map(([k,v])=>[k,N(v)])));}
function svItem(a){
 const changed=a.summary.mismatch?[]:a.summary.columns.filter(c=>c.status==='changed').map(c=>c.name);
 const tone=SV_TONE[svLook(a)];
 return h('li',{class:'sv-item '+svLook(a)},
  h('span',{class:'sa-mark small '+tone},saIcon(tone==='warn'?'warn':tone==='ok'?'ok':'info')),
  h('div',{class:'sv-main'},
   h('p',{class:'sv-when',text:when(a.saved_at)}),
   h('h3',{class:'sv-title',text:svStateLabel(a.summary)}),
   h('p',{class:'sv-files',text:t('sa.chosen',{ref:a.references.join(', '),file:a.file})}),
   typeof lgChip==='function'&&lgChip(a.id)?h('p',{class:'sv-review'},lgChip(a.id)):null,
   a.review?h('p',{class:'sv-review'},chip(t('rv.your',{verdict:t('rv.'+a.review.verdict)}),SV_REVIEW_TONE[a.review.verdict]),
    a.review.note?h('span',{class:'sv-review-note',text:a.review.note}):null)
    :svAwaiting(a)?h('p',{class:'sv-review'},chip(t('rv.awaiting'),'muted'))
    :a.summary.mismatch?h('p',{class:'sv-review'},chip(t('sv.not_compared'),'info')):null,
   changed.length?h('p',{class:'sv-changed'},h('span',{text:t('sv.changed')}),...changed.slice(0,6).map(n=>h('code',{text:snName(n)})),
    changed.length>6?h('span',{text:t('sv.more',{n:N(changed.length-6)})}):null):null),
  h('div',{class:'sv-actions'},
   h('button',{type:'button',class:'primary',onclick:()=>saOpenSaved(a.id)},t('sv.open')),
   h('button',{type:'button',class:'secondary sv-pick-button'+(svPicked.includes(a.id)?' on':''),'aria-pressed':svPicked.includes(a.id)?'true':'false',
    onclick:()=>svTogglePick(a.id)},t('sv.compare')),
   h('button',{type:'button',class:'text-button',title:t('sv.prov.x'),onclick:()=>svProv(a.id)},t('sv.prov')),
   h('button',{type:'button',class:'text-button',disabled:svRemoving===a.id,onclick:()=>svRemove(a)},t('sv.remove'))));
}
// ---------- comparing two analyses ----------
// Picking a third analysis replaces the first one picked. The two saved views are fetched once, for their findings.
function svTogglePick(id){
 svPicked=svPicked.includes(id)?svPicked.filter(x=>x!==id):[...svPicked,id].slice(-2);
 if(svPicked.length===2)svFetchDetails(true);  // starts before the paint, so the panel does not start its own
 render();
 if(svPicked.length===2)document.getElementById('sv-compare-title')?.focus();
}
let svFetching=false;
// The list shows 20 analyses at a time (all of them when printing); "Show more" adds the next 20.
const SV_PAGE=20;
let svShown=SV_PAGE;
async function svFetchDetails(focus=false){
 const missing=svPicked.filter(id=>!svDetails[id]);
 if(!missing.length||svFetching)return;
 svFetching=true;
 await Promise.all(missing.map(async id=>{try{svDetails[id]=await request('/api/analyses/'+encodeURIComponent(id));}catch{svDetails[id]={failed:true};}}));
 svFetching=false;
 if(document.body.dataset.screen!=='saved')return;
 render();
 if(focus)document.getElementById('sv-compare-title')?.focus();
}
// The findings of a saved analysis as {key, text}: the same plain sentence the analysis page shows.
function svFindingItems(detail){
 if(!detail?.view)return [];
 const m=saModel(detail.view.comparison,detail.view.record,detail.view.profile,detail.view.limits||[],detail.view.refRates||null);
 return [...m.findings.map(f=>({key:[f.observation.source,f.observation.check,f.observation.column??''].join('|'),
  text:saHeadlineText(f.finding,f.observation)})),
  ...m.inFile.map(p=>({key:['file',p.check,p.column??''].join('|'),text:saInFileHeadline(p)}))];
}
function svSide(a,label){
 const tone=SV_TONE[svLook(a)];
 return h('div',{class:'sv-side '+svLook(a)},
  h('p',{class:'sv-side-label',text:label}),
  h('p',{class:'sv-when',text:when(a.saved_at)}),
  h('p',{class:'sv-side-state'},h('span',{class:'sa-mark small '+tone},saIcon(tone==='warn'?'warn':tone==='ok'?'ok':'info')),h('strong',{text:svStateLabel(a.summary)})),
  h('p',{class:'sv-files',text:t('sa.chosen',{ref:a.references.join(', '),file:a.file})}));
}
function svMove(s){
 if(!s.before)return t('sv.cmp.only_after',{v:blNum(s.after.mean)});
 if(!s.after)return t('sv.cmp.only_before',{v:blNum(s.before.mean)});
 const pct=s.ratio===null?'':' ('+(s.ratio>0?'+':'')+Math.round(s.ratio*100).toLocaleString(locale())+'%)';
 return blNum(s.before.mean)+' → '+blNum(s.after.mean)+pct;
}
function svSensorRow(s){
 const status=s.stateChanged&&s.before&&s.after?t('sv.cmp.state',{a:t('sv.status.'+s.before.status),b:t('sv.status.'+s.after.status)}):null;
 return h('li',{class:'sv-cmp-sensor'+(s.after?.status==='changed'?' changed':'')},
  h('code',{text:snName(s.name)}),h('span',{class:'sv-cmp-move',text:svMove(s)}),status?h('span',{class:'sv-cmp-status',text:status}):null);
}
function svFindingGroup(cls,key,items){
 if(!items.length)return null;
 return h('div',{class:'sv-cmp-group '+cls},h('h3',{text:t(key,{n:N(items.length)})}),h('ul',{},items.map(i=>h('li',{text:i.text}))));
}
function svComparePanel(){
 if(svPicked.length<2)return svPicked.length?h('p',{class:'sv-pick-hint',role:'status',text:t('sv.cmp.pick_one_more')}):null;
 const [a,b]=svPicked.map(id=>svList.find(x=>x.id===id));
 if(!a||!b){svPicked=svPicked.filter(id=>svList.some(x=>x.id===id));return null;}
 const loaded=svPicked.every(id=>svDetails[id]),failed=svPicked.some(id=>svDetails[id]?.failed);
 if(!loaded)svFetchDetails();
 const c=svCompare(a,b,svFindingItems(svDetails[a.id]),svFindingItems(svDetails[b.id]));
 const notable=c.sensors.filter(s=>s.notable),quiet=c.sensors.filter(s=>!s.notable);
 return h('section',{class:'panel sv-compare','aria-labelledby':'sv-compare-title'},
  h('div',{class:'panel-heading'},h('h2',{id:'sv-compare-title',tabindex:'-1',text:t('sv.cmp.title')}),
   h('button',{type:'button',class:'text-button',onclick:()=>{svPicked=[];render();}},t('sv.cmp.close'))),
  h('div',{class:'sv-sides'},svSide(c.older,t('sv.cmp.before')),h('span',{class:'sv-cmp-arrow','aria-hidden':'true',text:'→'}),svSide(c.newer,t('sv.cmp.after'))),
  !loaded?h('p',{class:'hint',text:t('evidence.loading.t')}):failed?h('p',{class:'hint bad',text:t('sv.cmp.failed')}):
   h('p',{class:'sv-sentence',text:c.sentences.map(s=>t(s.key,{n:N(s.n)})).join(' ')}),
  c.sameRefs?null:h('p',{class:'hint warn-text'},saIcon('warn'),h('span',{text:t('sv.cmp.refs')})),
  loaded&&!failed?h('div',{class:'sv-cmp-groups'},svFindingGroup('added','sv.cmp.g.added',c.added),svFindingGroup('removed','sv.cmp.g.removed',c.removed),
   svFindingGroup('kept','sv.cmp.g.kept',c.kept)):null,
  c.sensors.length?h('div',{class:'sv-cmp-sensors'},
   h('h3',{text:t('sv.cmp.sensors')}),
   notable.length?h('ul',{},notable.map(svSensorRow)):h('p',{class:'hint',text:t('sv.cmp.sensors.same')}),
   quiet.length?h('details',{open:svPrinting||null},h('summary',{text:t('sv.cmp.sensors.quiet',{n:N(quiet.length)})}),h('ul',{},quiet.map(svSensorRow))):null,
   h('p',{class:'hint',text:t('sv.cmp.sensors.x')})):null);
}
// The saved analysis as a W3C PROV-JSON document (provenance.py): what was used, what made it, what came out and
// who reviewed it, with the files' SHA-256. Fetched from this computer's workbench and saved as a file.
async function svProv(id){
 try{
  const doc=await request('/api/analyses/'+encodeURIComponent(id)+'/prov');
  const url=URL.createObjectURL(new Blob([JSON.stringify(doc,null,1)],{type:'application/json'})),a=h('a',{href:url,download:'aegisflow-'+id+'.prov.json',class:'sr-only'});
  document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
 }catch(error){setNotice(error.message);}
}
// A file download built in the page: nothing is sent anywhere.
function svDownload(){
 const blob=new Blob(['\ufeff'+svCsv(svPeriod(svList,svPeriodKey))],{type:'text/csv;charset=utf-8'});
 const name='aegisflow-analysis-history'+(svPeriodKey==='all'?'':'-'+svPeriodKey)+'.csv';
 const url=URL.createObjectURL(blob),a=h('a',{href:url,download:name,class:'sr-only'});
 document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
// Deleting takes effect after SV_UNDO_MS: until then the analysis is only hidden and "Undo" brings it back. Leaving
// the page in that time still deletes it (a keep-alive request), so a delete is never lost by navigating away.
const SV_UNDO_MS=8000;
function svRemove(a){
 if(svPending)svCommit();
 const index=svList.findIndex(x=>x.id===a.id);
 if(index<0)return;
 svList=svList.filter(x=>x.id!==a.id);svPicked=svPicked.filter(id=>id!==a.id);
 svPending={a,index,timer:setTimeout(svCommit,SV_UNDO_MS)};
 render();svToast();
}
async function svCommit(){
 const p=svPending;if(!p)return;
 clearTimeout(p.timer);svPending=null;svToast();
 try{await request('/api/analyses/remove','POST',JSON.stringify({id:p.a.id}),JSON_HEADERS);}
 catch(error){if(error.status!==404){svList?.splice(Math.min(p.index,svList.length),0,p.a);setNotice(error.message,true);render();}}
}
function svUndo(){
 const p=svPending;if(!p)return;
 clearTimeout(p.timer);svPending=null;
 svList.splice(Math.min(p.index,svList.length),0,p.a);
 svToast();render();
 document.querySelectorAll('.sv-list>li')[Math.min(p.index,svList.length-1)]?.querySelector('button')?.focus();
}
function svToast(){
 let el=document.getElementById('sv-toast');
 if(!svPending){el?.remove();return;}
 if(!el){el=h('div',{id:'sv-toast',class:'toast',role:'status','aria-live':'polite'});document.body.append(el);}
 el.replaceChildren(h('span',{text:t('sv.removed.undo',{file:svPending.a.file})}),
  h('button',{type:'button',class:'toast-action',onclick:svUndo},t('sv.undo')),
  h('button',{type:'button',class:'toast-close','aria-label':t('pl.close'),onclick:svCommit},'×'));
 el.querySelector('.toast-action').focus({preventScroll:true});
}
if(typeof addEventListener==='function')addEventListener('pagehide',()=>{
 if(!svPending)return;
 fetch('/api/analyses/remove',{method:'POST',keepalive:true,headers:{Authorization:'Bearer '+token,...JSON_HEADERS},body:JSON.stringify({id:svPending.a.id})});
});
// The trend chart: the mean of each analysis as a point (changed ones marked), joined by a line, oldest on the left.
function svChart(name,points){
 const narrow=saNarrow(),W=narrow?380:720,H=narrow?220:230,l=narrow?50:64,r=narrow?14:20,top=16,bottom=H-40;
 let lo=Infinity,hi=-Infinity;
 for(const p of points){if(p.mean<lo)lo=p.mean;if(p.mean>hi)hi=p.mean;}
 if(lo===hi){lo-=1;hi+=1;}
 const pad=(hi-lo)*0.1;lo-=pad;hi+=pad;
 const x=i=>l+(points.length>1?i/(points.length-1):0.5)*(W-l-r),y=v=>top+(hi-v)/(hi-lo)*(bottom-top);
 const svg=svgEl('svg',{viewBox:`0 0 ${W} ${H}`,class:'sa-chart sv-chart'+(narrow?' narrow':''),role:'img','aria-labelledby':'sv-chart-t sv-chart-d'});
 const title=svgEl('title',{id:'sv-chart-t'}),desc=svgEl('desc',{id:'sv-chart-d'});
 title.textContent=t('sv.chart.label',{name:snName(name)});
 desc.textContent=points.map(p=>t('sv.chart.point',{at:when(p.at),mean:blNum(p.mean),state:t('sv.status.'+p.status)})).join(' ');
 svg.append(title,desc);
 for(const v of saTicks(lo,hi))svg.append(svgEl('line',{x1:l,x2:W-r,y1:y(v),y2:y(v),class:'sa-grid'}),svgText(blNum(v),{x:l-8,y:y(v)+4,class:'sa-axis','text-anchor':'end'}));
 svg.append(svgEl('path',{d:points.map((p,i)=>(i?'L':'M')+x(i).toFixed(1)+' '+y(p.mean).toFixed(1)).join(''),class:'sa-line sv-line'}));
 points.forEach((p,i)=>svg.append(svgEl('circle',{cx:x(i),cy:y(p.mean),r:p.status==='changed'?6:4.5,class:'sv-point '+p.status})));
 // Same-day analyses are told apart by their time, others by their date.
 const first=new Date(points[0].at),last=new Date(points[points.length-1].at),sameDay=first.toDateString()===last.toDateString();
 const day=iso=>sameDay?new Date(iso).toLocaleTimeString(locale(),{hour:'2-digit',minute:'2-digit'}):new Date(iso).toLocaleDateString(locale(),{day:'numeric',month:'short'});
 svg.append(svgText(day(points[0].at),{x:l,y:H-12,class:'sa-axis','text-anchor':'start'}));
 if(points.length>1)svg.append(svgText(day(points[points.length-1].at),{x:W-r,y:H-12,class:'sa-axis','text-anchor':'end'}));
 const key=(cls,label)=>h('li',{},h('span',{class:'sa-key '+cls,'aria-hidden':'true'}),h('span',{text:label}));
 const far=v=>(v>0.005?'+':'')+Number(Math.abs(v)<0.005?0:v).toLocaleString(locale(),{maximumFractionDigits:2})+' sd';
 const tips=points.map((p,i)=>({x:x(i),y:y(p.mean),title:t('ct.analysis',{n:N(i+1)}),rows:[[t('ct.when'),when(p.at)],[t('ct.file'),p.file],[t('ct.mean'),blNum(p.mean)],
  ...(p.shift===null?[]:[[t('ct.shift'),far(p.shift)]]),[t('ct.state'),t('sv.status.'+p.status)]]}));
 return h('figure',{class:'sa-figure'},ctChart(svg,tips),ctHint(),h('ul',{class:'sa-keys'},key('sv-ok',t('sv.status.ok')),key('sv-changed',t('sv.status.changed'))));
}
const SV_LIFE_TONE={healthy:'ok',degraded:'warn',quarantined:'bad',recovering:'info'};
function svHealthPanel(list){
 const hl=svHealth(list);
 if(!hl.rows.length||hl.columns.length<2)return null;
 const num=v=>v===null?'—':(v>0?'+':'')+Number(v).toLocaleString(locale(),{maximumFractionDigits:2});
 const items=[],cell=(c,name)=>c?add(c,name,h('td',{class:'sv-hcell '+c.status+(c.change!==null?' moved':'')},
  h('span',{class:'sr-only',text:t('sv.status.'+c.status)}),c.change!==null?h('span',{'aria-hidden':'true',text:'↕'}):null))
  :h('td',{class:'sv-hcell none'},h('span',{class:'sr-only',text:t('sv.health.none')}));
 const add=(c,name,el)=>{items.push({el,near:false,title:snName(name),rows:[[t('ct.file'),c.file],[t('ct.when'),when(c.at)],[t('ct.state'),t('sv.status.'+c.status)],
  [t('ct.shift'),c.shift===null?'—':t('ct.sd',{n:num(c.shift)})],...(c.change!==null?[[t('ct.level'),t('ct.record',{n:N(c.change)})]]:[])]});return el;};
 const creeping=hl.rows.filter(r=>r.creep);
 return h('section',{class:'panel sv-health','aria-labelledby':'sv-health-title'},
  h('div',{class:'panel-heading'},h('h2',{id:'sv-health-title',text:t('sv.health.title')}),
   creeping.length?chip(t('sv.health.creep.chip',{n:N(creeping.length)}),'warn'):chip(t('sv.health.n',{n:N(hl.columns.length)}),'info')),
  h('p',{class:'hint',text:t('sv.health.x',{ref:hl.ref,n:N(hl.columns.length)})+(hl.others?' '+t('sv.health.others',{n:N(hl.others)}):'')}),
  creeping.length?h('ul',{class:'sv-creep'},creeping.map(r=>h('li',{},h('strong',{text:snName(r.name)+': '}),
   h('span',{text:t('sv.health.creep',{list:r.creep.map(num).join(' → ')})})))):null,
  ctMarks(h('div',{class:'sv-health-wrap'},h('table',{class:'sv-health-table'},
   h('caption',{class:'sr-only',text:t('sv.health.title')}),
   h('thead',{},h('tr',{},h('th',{scope:'col',text:t('sv.trend.pick')}),
    ...hl.columns.map((c,i)=>h('th',{scope:'col',class:'sv-hcol',title:c.file+' · '+when(c.at),text:N(i+1)})),
    h('th',{scope:'col',text:t('sv.life.title')}),h('th',{scope:'col',text:t('sv.health.summary')}))),
   h('tbody',{},hl.rows.map(r=>h('tr',{class:r.creep?'creep':null},h('th',{scope:'row',text:snName(r.name)}),...r.cells.map(c=>cell(c,r.name)),
    h('td',{class:'sv-life'},chip(t('sv.life.'+r.life.state),SV_LIFE_TONE[r.life.state])),
    h('td',{class:'sv-hsum',text:t(r.changed?'sv.health.row':'sv.health.row.ok',{k:N(r.changed),n:N(r.seen),at:r.lastChanged?when(r.lastChanged):''})
     +(r.moved?' · '+t('sv.health.row.moved',{n:N(r.moved)}):'')})))))),items),ctHint('ct.hint.marks'),
  hl.rows.some(r=>r.life.state!=='healthy')?h('p',{class:'hint',text:t('sv.life.x')}):null,
  h('ul',{class:'sa-keys'},[['ok','sv.status.ok'],['changed','sv.status.changed'],['moved','sv.health.key.moved']].map(([cls,key])=>
   h('li',{},h('span',{class:'sa-key sv-hkey '+cls,'aria-hidden':'true'}),h('span',{text:t(key)})))));
}
// The projection is asked once per set of distances and limit; an answer that arrives after a newer question is dropped.
async function svFcLoad(series,key){
 svFcKey=key;svFc=null;
 let got;
 try{got=await request('/api/analyses/forecast','POST',JSON.stringify({series,limit:svFcLimit}),JSON_HEADERS);}catch{got={failed:true};}
 if(svFcKey!==key)return;
 svFc=got;
 if(document.body.dataset.screen==='saved'){const id=document.activeElement?.id;render();if(id==='sv-fc-limit')document.getElementById(id)?.focus();}
}
// The distances as points, then the projected line with its interval, and the limit on the side it is heading to.
function svFcChart(p,shifts,i){
 const narrow=saNarrow(),W=narrow?380:720,H=narrow?210:220,l=narrow?44:56,r=narrow?14:20,top=16,bottom=H-36;
 const side=p.slope>0?1:-1,limit=side*p.limit,n=shifts.length,total=n+p.path.length,flat=[0,limit,...shifts,...p.path.flat()];
 let lo=Math.min(...flat),hi=Math.max(...flat);
 const pad=(hi-lo)*0.08;lo-=pad;hi+=pad;
 const x=k=>l+k/(total-1)*(W-l-r),y=v=>top+(hi-v)/(hi-lo)*(bottom-top),pt=(k,v)=>x(k).toFixed(1)+' '+y(v).toFixed(1);
 const num=v=>(v>0?'+':'')+Number(v).toLocaleString(locale(),{maximumFractionDigits:2});
 const svg=svgEl('svg',{viewBox:`0 0 ${W} ${H}`,class:'sa-chart sv-chart'+(narrow?' narrow':''),role:'img','aria-labelledby':`sv-fc-t${i} sv-fc-d${i}`});
 const title=svgEl('title',{id:'sv-fc-t'+i}),desc=svgEl('desc',{id:'sv-fc-d'+i});
 title.textContent=t('sv.fc.chart',{name:snName(p.name)});
 desc.textContent=t('sv.fc.chart.x',{past:shifts.map(num).join(', '),next:p.path.map(v=>num(v[1])).join(', '),limit:num(limit)});
 svg.append(title,desc);
 for(const v of saTicks(lo,hi))svg.append(svgEl('line',{x1:l,x2:W-r,y1:y(v),y2:y(v),class:'sa-grid'}),svgText(num(v),{x:l-8,y:y(v)+4,class:'sa-axis','text-anchor':'end'}));
 const last=n-1,path=p.path;
 svg.append(svgEl('path',{d:'M'+pt(last,shifts[last])+path.map((v,k)=>'L'+pt(n+k,v[2])).join('')+[...path].reverse().map((v,k)=>'L'+pt(n+path.length-1-k,v[0])).join('')+'Z',class:'sv-fc-band'}));
 svg.append(svgEl('line',{x1:l,x2:W-r,y1:y(limit),y2:y(limit),class:'sv-fc-limit'}));
 svg.append(svgEl('path',{d:shifts.map((v,k)=>(k?'L':'M')+pt(k,v)).join(''),class:'sa-line sv-line'}));
 svg.append(svgEl('path',{d:'M'+pt(last,shifts[last])+path.map((v,k)=>'L'+pt(n+k,v[1])).join(''),class:'sa-line sv-fc-line'}));
 shifts.forEach((v,k)=>svg.append(svgEl('circle',{cx:x(k),cy:y(v),r:4.5,class:'sv-point sv-fc-point'})));
 svg.append(svgText(t('sv.fc.axis.past'),{x:l,y:H-10,class:'sa-axis','text-anchor':'start'}),svgText(t('sv.fc.axis.next',{n:N(path.length)}),{x:W-r,y:H-10,class:'sa-axis','text-anchor':'end'}));
 const key=(cls,label)=>h('li',{},h('span',{class:'sa-key '+cls,'aria-hidden':'true'}),h('span',{text:label}));
 const tips=[...shifts.map((v,k)=>({x:x(k),y:y(v),title:t('ct.analysis',{n:N(k+1)}),rows:[[t('ct.shift'),num(v)+' sd']]})),
  ...path.map((v,k)=>({x:x(n+k),y:y(v[1]),title:t('ct.next',{n:N(k+1)}),rows:[[t('ct.projected'),num(v[1])+' sd'],[t('ct.range'),num(v[0])+' … '+num(v[2])]]}))];
 return h('figure',{class:'sa-figure'},ctChart(svg,tips),ctHint(),h('ul',{class:'sa-keys'},key('sv-fc-point',t('sv.fc.key.past')),key('sv-fc-band',t('sv.fc.key.band')),key('sv-fc-limit',t('sv.fc.key.limit',{limit:num(limit)}))));
}
const SV_FC_TONE={past:'bad',reaches:'warn',beyond:'info'};
function svFcPanel(list){
 const hl=svHealth(list);
 if(hl.columns.length<2)return null;
 const series=svFcSeries(hl),names=Object.keys(series);
 if(!names.length)return null;
 const key=JSON.stringify([svFcLimit,series]);
 if(svFcKey!==key)svFcLoad(series,key);
 const num=v=>(v>0?'+':'')+Number(v).toLocaleString(locale(),{maximumFractionDigits:2}),show=params=>Object.fromEntries(Object.entries(params).map(([k,v])=>[k,v===null?'':N(v)]));
 const select=h('select',{id:'sv-fc-limit',onchange:e=>{svFcLimit=Number(e.target.value);render();document.getElementById('sv-fc-limit')?.focus();}},
  SV_FC_LIMITS.map(v=>h('option',{value:String(v),selected:v===svFcLimit?true:null,text:t('sv.fc.limit.n',{n:N(v)})})));
 const head=[h('div',{class:'panel-heading'},h('h2',{id:'sv-fc-title',text:t('sv.fc.title')}),
   h('div',{class:'sv-pick'},h('label',{for:'sv-fc-limit',text:t('sv.fc.limit')}),select)),
  h('p',{class:'hint',text:t('sv.fc.x')})];
 const panel=(...body)=>h('section',{class:'panel sv-fc','aria-labelledby':'sv-fc-title'},...head,...body);
 if(!svFc)return panel(h('p',{class:'hint',role:'status',text:t('sv.fc.loading')}));
 if(svFc.failed)return panel(h('p',{class:'hint',role:'status',text:t('sv.fc.failed')}));
 const {projected,quiet}=svFcSplit(svFc);
 return panel(
  projected.length?null:h('p',{class:'sv-sentence',text:t('sv.fc.nothing')}),
  ...projected.map((p,i)=>{const words=svFcText(p);
   return h('article',{class:'sv-fc-item'},
    h('h3',{},h('span',{text:snName(p.name)}),chip(t('sv.fc.chip.'+p.state),SV_FC_TONE[p.state])),
    h('p',{class:'sv-sentence',text:t(words.key,show(words.params))}),
    h('p',{class:'hint',text:t('sv.fc.next',{point:num(p.next[1]),low:num(p.next[0]),high:num(p.next[2])})
     +' '+(p.checked.made?t('sv.fc.checked',{k:N(p.checked.inside),n:N(p.checked.made)}):t('sv.fc.unchecked'))}),
    i<SV_FC_CHARTS?svFcChart(p,series[p.name],i):null);}),
  quiet.length?h('ul',{class:'sv-fc-quiet'},quiet.map(g=>h('li',{},h('strong',{text:g.names.map(snName).join(', ')+': '}),
   h('span',{text:t('sv.fc.quiet.'+g.state,{n:N(svFc.min_points)})})))):null);
}
function svTrendPanel(list){
 const sensors=svSensors(list);
 if(!sensors.length)return null;
 if(!sensors.some(s=>s.name===svSensor))svSensor=sensors[0].name;
 const {points,ref,others}=svTrendRef(svTrend(list,svSensor)),sentence=svTrendText(points);
 const select=h('select',{id:'sv-sensor',onchange:e=>{svSensor=e.target.value;render();document.getElementById('sv-sensor')?.focus();}},
  sensors.map(s=>h('option',{value:s.name,selected:s.name===svSensor?true:null,text:snName(s.name)})));
 return h('section',{class:'panel sv-trend','aria-labelledby':'sv-trend-title'},
  h('div',{class:'panel-heading'},h('h2',{id:'sv-trend-title',text:t('sv.trend.title')}),
   h('div',{class:'sv-pick'},h('label',{for:'sv-sensor',text:t('sv.trend.pick')}),select)),
  h('p',{class:'sv-sentence',text:t(sentence.key,{name:snName(svSensor),...Object.fromEntries(Object.entries(sentence.params).map(([k,v])=>[k,N(v)]))})}),
  ref?h('p',{class:'sv-trend-ref',text:t(others?'sv.trend.ref.some':'sv.trend.ref.all',{ref,n:N(others)})}):null,
  points.length>=2?svChart(svSensor,points):null,
  h('p',{class:'hint',text:t('sv.trend.x')}));
}
// ---------- the period and its report ----------
function svSentence(s){
 const p={...s.params};
 if(p.n!==undefined)p.n=N(p.n);
 for(const k of ['bad','ok','files','confirmed','false_alarm','checking','open','review','p','c'])if(p[k]!==undefined)p[k]=N(p[k]);
 if(p.at)p.at=when(p.at);
 if(p.list)p.list=p.list.map(([name,n])=>t('sv.sum.sensor',{name:snName(name),n:N(n)})).join(', ');
 for(const k of ['clean','checking'])if(p[k]!==undefined)p[k]=N(p[k]);
 return t(s.key,p)+(s.extra||[]).map(x=>' · '+svSentence(x)).join('');
}
function svPeriodChips(){
 return h('div',{class:'sv-periods',role:'group','aria-label':t('sv.period.label')},SV_PERIODS.map(key=>
  h('button',{type:'button',class:'sv-period'+(key===svPeriodKey?' on':''),'aria-pressed':key===svPeriodKey?'true':'false',
   onclick:()=>{svPeriodKey=key;render();document.querySelector('.sv-period.on')?.focus();}},t('sv.period.'+key))));
}
function svSummaryPanel(list){
 const sum=svSummary(list);
 return h('section',{class:'panel sv-summary','aria-labelledby':'sv-summary-title'},
  h('div',{class:'panel-heading'},h('h2',{id:'sv-summary-title',text:t('sv.sum.title')}),svPeriodChips()),
  h('div',{class:'sv-summary-text'},sum.sentences.map(x=>h('p',{text:svSentence(x)}))),
  sum.count?svShare(sum.bad/sum.count):null);
}
// The share of inconsistent analyses as one bar; the sentence above says the same in words.
function svShare(ratio){
 const w=Math.round(ratio*1000)/10,svg=svgEl('svg',{viewBox:'0 0 100 6',preserveAspectRatio:'none',class:'sv-share','aria-hidden':'true',focusable:'false'});
 svg.append(svgEl('rect',{x:0,y:0,width:w,height:6,class:'sv-share-bad'}),svgEl('rect',{x:w,y:0,width:100-w,height:6,class:'sv-share-ok'}));
 return svg;
}
function svPrintHead(list){
 const sum=svSummary(list);
 return h('header',{class:'sv-print-head'},
  h('p',{class:'sa-print-brand',text:'AegisFlow · '+t('page.analyze.title')}),
  h('h1',{text:t('sv.report.title')}),
  sum.count?h('p',{text:t('sv.report.period',{period:t('sv.period.'+svPeriodKey),from:when(sum.from),to:when(sum.to)})}):null,
  h('p',{text:t('sv.report.generated',{at:when(svPrinted||new Date().toISOString())})}),
  typeof lgResult!=='undefined'&&lgResult?h('p',{text:t('lg.print',{head:lgResult.head,state:t(lgState(lgResult).key,Object.fromEntries(Object.entries(lgState(lgResult).params).map(([k,v])=>[k,N(v)])))})}):null);
}
function svPrint(){
 svPrinted=new Date().toISOString();svPrinting=true;render();
 try{window.print();}finally{svPrinting=false;render();}
}
function svSearchField(total){
 const input=h('input',{type:'search',id:'sv-search',class:'sv-search-input',value:svQuery,placeholder:t('sv.search.placeholder'),autocomplete:'off',spellcheck:'false'});
 input.oninput=()=>{svQuery=input.value;svShown=SV_PAGE;render();const i=document.getElementById('sv-search');i.focus();i.setSelectionRange(i.value.length,i.value.length);};
 const found=svQuery.trim()?svList.filter(a=>svMatches(a,svQuery)).length:null;
 return h('div',{class:'sv-search sa-noprint'},h('label',{for:'sv-search',class:'sr-only',text:t('sv.search.label')}),input,
  found!==null?h('small',{role:'status',text:t('sv.search.count',{n:N(found),total:N(svList.length)})}):null);
}
function renderSaved(){
 const root=$('screen-saved');
 snLoad();
 const list=svList?svPeriod(svList,svPeriodKey):[];
 $('page-actions').replaceChildren(...(list.length?[h('button',{type:'button',class:'secondary',onclick:svDownload},t('sv.export')),
  h('button',{type:'button',class:'secondary',onclick:svPrint},saIcon('print'),h('span',{text:t('sv.report.print')}))]:[]),link('/analyze',t('sv.new'),'primary route'));
 if(!connected){root.replaceChildren(h('section',{class:'panel'},empty('evidence.connect.t','evidence.connect.x')));return;}
 if(!svList){
  if(!svLoading&&!svFailed)svLoad();
  root.replaceChildren(h('section',{class:'panel'},svFailed?empty('sv.failed.t','sv.failed.x',h('button',{type:'button',class:'secondary',onclick:()=>{svFailed=false;render();}},t('sa.ai.retry')))
   :empty('evidence.loading.t','evidence.loading.x')));
  return;
 }
 if(!svList.length){root.replaceChildren(h('section',{class:'panel'},empty('sv.empty.t','sv.empty.x',link('/analyze',t('sv.new'),'primary route'))));return;}
 const oldestFirst=[...list].reverse(),awaiting=list.filter(svAwaiting).length;
 const shown=(svAwaitingOnly&&!svPrinting?list.filter(svAwaiting):list).filter(a=>svPrinting||svMatches(a,svQuery));
 root.replaceChildren(...[
  svPrintHead(list),
  svSummaryPanel(list),
  typeof lgPanel==='function'?lgPanel():null,
  svComparePanel(),
  list.length?svHealthPanel(list):null,
  list.length?svFcPanel(list):null,
  list.length?svTrendPanel(oldestFirst):null,
  list.length?h('section',{class:'panel sv-list-panel','aria-labelledby':'sv-list-title'},
   h('div',{class:'panel-heading'},h('h2',{id:'sv-list-title',text:t('sv.list.title')}),h('small',{text:t('sv.list.keep')})),
   svSearchField(list.length),
   awaiting||svAwaitingOnly?h('div',{class:'sv-periods sa-noprint',role:'group','aria-label':t('rv.filter.label')},
    [[false,t('rv.filter.all',{n:N(list.length)})],[true,t('rv.filter.awaiting',{n:N(awaiting)})]].map(([on,label])=>
     h('button',{type:'button',class:'sv-period'+(svAwaitingOnly===on?' on':''),'aria-pressed':svAwaitingOnly===on?'true':'false',
      onclick:()=>{svAwaitingOnly=on;render();document.querySelector('.sv-list-panel .sv-period.on')?.focus();}},label))):null,
   shown.length?h('ol',{class:'sv-list'},(svPrinting?shown:shown.slice(0,svShown)).map(svItem)):h('p',{class:'hint',text:svQuery.trim()?t('sv.search.none',{q:svQuery.trim()}):t('rv.filter.none')}),
   !svPrinting&&shown.length>svShown?h('button',{type:'button',class:'secondary sv-more sa-noprint',
    onclick:()=>{const at=svShown;svShown+=SV_PAGE;render();document.querySelectorAll('.sv-list>li')[at]?.querySelector('a,button,input')?.focus();}},
    t('sv.page.more',{n:N(Math.min(SV_PAGE,shown.length-svShown)),left:N(shown.length-svShown)})):null):null].filter(Boolean));
}
