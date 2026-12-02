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

if(typeof module!=='undefined')module.exports={svSensors,svTrend,svTrendText,svCsv};

// ---------- browser ----------
let svList=null,svLoading=false,svFailed=false,svSensor=null,svRemoving=null;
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
   h('button',{type:'button',class:'secondary',disabled:svRemoving===a.id,onclick:()=>svRemove(a)},t('sv.remove'))));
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
  svTrendPanel(oldestFirst),
  h('section',{class:'panel sv-list-panel','aria-labelledby':'sv-list-title'},
   h('div',{class:'panel-heading'},h('h2',{id:'sv-list-title',text:t('sv.list.title')}),h('small',{text:t('sv.list.keep')})),
   h('ol',{class:'sv-list'},svList.map(svItem)))].filter(Boolean));
}
