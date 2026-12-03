'use strict';
// History (/saved): every analysis saved on this computer, newest first, and one sensor's state over time. A saved
// analysis reopens on the analysis page from its saved view; the original files are not needed. The trend shows the
// mean of the checked file in each analysis and whether the checks marked that sensor changed: it describes past
// results, it does not forecast. The pure core is tested in Node (test_saved.cjs).

// ---------- pure core ----------
// Sensors with a numeric mean in at least one analysis, the most often changed first, then by name.
function svSensors(analyses){
 const seen={};
 for(const a of analyses)for(const c of a.summary.columns)if(c.mean!==null){
  seen[c.name]=seen[c.name]||{name:c.name,count:0,changed:0};
  seen[c.name].count++;if(c.status==='changed')seen[c.name].changed++;
 }
 return Object.values(seen).sort((a,b)=>b.changed-a.changed||a.name.localeCompare(b.name));
}
// One sensor over time, oldest first: {at, mean, status, id, file}.
function svTrend(analyses,name){
 return analyses.map(a=>({a,c:a.summary.columns.find(c=>c.name===name&&c.mean!==null)})).filter(x=>x.c)
  .map(({a,c})=>({at:a.saved_at,mean:c.mean,status:c.status,id:a.id,file:a.file})).sort((x,y)=>x.at.localeCompare(y.at));
}
// The trend in one sentence: a key and raw parameters.
function svTrendText(points){
 const changed=points.filter(p=>p.status==='changed').length,last=points[points.length-1];
 if(points.length<2)return {key:'sv.trend.few',params:{}};
 if(!changed)return {key:'sv.trend.steady',params:{n:points.length}};
 return {key:last.status==='changed'?'sv.trend.now':'sv.trend.before',params:{n:points.length,k:changed}};
}

// The history as a CSV table (newest first): one row per analysis, one mean column per sensor. Cells that start with
// = + - @ are prefixed with ' so a spreadsheet never runs them as formulas.
function svCsv(analyses){
 const sensors=svSensors(analyses).map(s=>s.name).sort();
 const cell=v=>{let x=v===null||v===undefined?'':String(v);if(/^[=+\-@\t\r]/.test(x))x="'"+x;return /[",\n\r]/.test(x)?'"'+x.replace(/"/g,'""')+'"':x;};
 const head=['saved_at','file','references','state','findings','records','changed_sensors',...sensors.map(n=>'mean:'+n)];
 const rows=analyses.map(a=>{
  const by=Object.fromEntries(a.summary.columns.map(c=>[c.name,c]));
  return [a.saved_at,a.file,a.references.join('; '),a.summary.state,a.summary.findings,a.summary.records,
   a.summary.columns.filter(c=>c.status==='changed').map(c=>c.name).join('; '),...sensors.map(n=>by[n]?.mean??'')];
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

if(typeof module!=='undefined')module.exports={svSensors,svTrend,svTrendText,svCsv,svCompare};

// ---------- browser ----------
let svList=null,svLoading=false,svFailed=false,svSensor=null,svRemoving=null,svPicked=[],svDetails={};
async function svLoad(){
 if(svLoading||!connected)return;
 svLoading=true;svFailed=false;
 try{svList=(await request('/api/analyses')).analyses;}catch{svFailed=true;}
 svLoading=false;
 if(document.body.dataset.screen==='saved')render();
}
const SV_TONE={inconsistent:'warn',consistent:'ok',consistent_partial:'info'};
function svItem(a){
 const changed=a.summary.columns.filter(c=>c.status==='changed').map(c=>c.name);
 const tone=SV_TONE[a.summary.state];
 return h('li',{class:'sv-item '+a.summary.state},
  h('span',{class:'sa-mark small '+tone},saIcon(tone==='warn'?'warn':tone==='ok'?'ok':'info')),
  h('div',{class:'sv-main'},
   h('p',{class:'sv-when',text:when(a.saved_at)}),
   h('h3',{class:'sv-title',text:t('sv.state.'+a.summary.state,{n:N(a.summary.findings)})}),
   h('p',{class:'sv-files',text:t('sa.chosen',{ref:a.references.join(', '),file:a.file})}),
   changed.length?h('p',{class:'sv-changed'},h('span',{text:t('sv.changed')}),...changed.slice(0,6).map(n=>h('code',{text:n})),
    changed.length>6?h('span',{text:t('sv.more',{n:N(changed.length-6)})}):null):null),
  h('div',{class:'sv-actions'},
   h('button',{type:'button',class:'primary',onclick:()=>saOpenSaved(a.id)},t('sv.open')),
   h('button',{type:'button',class:'secondary sv-pick-button'+(svPicked.includes(a.id)?' on':''),'aria-pressed':svPicked.includes(a.id)?'true':'false',
    onclick:()=>svTogglePick(a.id)},t('sv.compare')),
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
 return saModel(detail.view.comparison,detail.view.record).findings.map(f=>({key:[f.observation.source,f.observation.check,f.observation.column??''].join('|'),
  text:saHeadlineText(f.finding,f.observation)}));
}
function svSide(a,label){
 const tone=SV_TONE[a.summary.state];
 return h('div',{class:'sv-side '+a.summary.state},
  h('p',{class:'sv-side-label',text:label}),
  h('p',{class:'sv-when',text:when(a.saved_at)}),
  h('p',{class:'sv-side-state'},h('span',{class:'sa-mark small '+tone},saIcon(tone==='warn'?'warn':tone==='ok'?'ok':'info')),h('strong',{text:t('sv.state.'+a.summary.state,{n:N(a.summary.findings)})})),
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
  h('code',{text:s.name}),h('span',{class:'sv-cmp-move',text:svMove(s)}),status?h('span',{class:'sv-cmp-status',text:status}):null);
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
   quiet.length?h('details',{},h('summary',{text:t('sv.cmp.sensors.quiet',{n:N(quiet.length)})}),h('ul',{},quiet.map(svSensorRow))):null,
   h('p',{class:'hint',text:t('sv.cmp.sensors.x')})):null);
}
// A file download built in the page: nothing is sent anywhere.
function svDownload(){
 const blob=new Blob(['\ufeff'+svCsv(svList)],{type:'text/csv;charset=utf-8'});
 const url=URL.createObjectURL(blob),a=h('a',{href:url,download:'aegisflow-analysis-history.csv',class:'sr-only'});
 document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
async function svRemove(a){
 if(!confirm(t('sv.remove.confirm',{file:a.file,at:when(a.saved_at)})))return;
 svRemoving=a.id;render();
 try{await request('/api/analyses/remove','POST',JSON.stringify({id:a.id}),JSON_HEADERS);svList=svList.filter(x=>x.id!==a.id);setNotice(t('sv.removed'));}
 catch(error){setNotice(error.message,true);}
 svRemoving=null;render();
}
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
 title.textContent=t('sv.chart.label',{name});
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
 return h('figure',{class:'sa-figure'},svg,h('ul',{class:'sa-keys'},key('sv-ok',t('sv.status.ok')),key('sv-changed',t('sv.status.changed'))));
}
function svTrendPanel(list){
 const sensors=svSensors(list);
 if(!sensors.length)return null;
 if(!sensors.some(s=>s.name===svSensor))svSensor=sensors[0].name;
 const points=svTrend(list,svSensor),sentence=svTrendText(points);
 const select=h('select',{id:'sv-sensor',onchange:e=>{svSensor=e.target.value;render();document.getElementById('sv-sensor')?.focus();}},
  sensors.map(s=>h('option',{value:s.name,selected:s.name===svSensor?true:null,text:s.name})));
 return h('section',{class:'panel sv-trend','aria-labelledby':'sv-trend-title'},
  h('div',{class:'panel-heading'},h('h2',{id:'sv-trend-title',text:t('sv.trend.title')}),
   h('div',{class:'sv-pick'},h('label',{for:'sv-sensor',text:t('sv.trend.pick')}),select)),
  h('p',{class:'sv-sentence',text:t(sentence.key,{name:svSensor,...Object.fromEntries(Object.entries(sentence.params).map(([k,v])=>[k,N(v)]))})}),
  points.length>=2?svChart(svSensor,points):null,
  h('p',{class:'hint',text:t('sv.trend.x')}));
}
function renderSaved(){
 const root=$('screen-saved');
 $('page-actions').replaceChildren(...(svList?.length?[h('button',{type:'button',class:'secondary',onclick:svDownload},t('sv.export'))]:[]),link('/analyze',t('sv.new'),'primary route'));
 if(!connected){root.replaceChildren(h('section',{class:'panel'},empty('evidence.connect.t','evidence.connect.x')));return;}
 if(!svList){
  if(!svLoading&&!svFailed)svLoad();
  root.replaceChildren(h('section',{class:'panel'},svFailed?empty('sv.failed.t','sv.failed.x',h('button',{type:'button',class:'secondary',onclick:()=>{svFailed=false;render();}},t('sa.ai.retry')))
   :empty('evidence.loading.t','evidence.loading.x')));
  return;
 }
 if(!svList.length){root.replaceChildren(h('section',{class:'panel'},empty('sv.empty.t','sv.empty.x',link('/analyze',t('sv.new'),'primary route'))));return;}
 const oldestFirst=[...svList].reverse();
 root.replaceChildren(...[
  svComparePanel(),
  svTrendPanel(oldestFirst),
  h('section',{class:'panel sv-list-panel','aria-labelledby':'sv-list-title'},
   h('div',{class:'panel-heading'},h('h2',{id:'sv-list-title',text:t('sv.list.title')}),h('small',{text:t('sv.list.keep')})),
   h('ol',{class:'sv-list'},svList.map(svItem)))].filter(Boolean));
}
