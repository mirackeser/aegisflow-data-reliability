// SPDX-License-Identifier: Apache-2.0
// Pre-flight check of the chosen files, before the analysis runs: how many records and columns each file has, which
// column holds the time, and which sensors the new file shares with the references. It reads the files in the browser
// after the workbench's own conversion (/api/convert), and it decides nothing: the analysis still runs the same way.
// The warnings name what the analysis will then report or skip, so a wrong file is noticed before waiting for it.
'use strict';

// The engine's own minimums: a change point needs two segments of changepoint.MIN_SEGMENT (10) values; the sampling
// interval needs baseline.MIN_DELTAS (10) gaps, so 11 time stamps.
const PF_MIN_CHANGE=20,PF_MIN_TIMES=11,PF_SHARE=0.9;
const PF_TIME=/^\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2}(\.\d{1,6})?)?)?(Z|[+-]\d{2}:\d{2})?$/;
const PF_NUMBER=/^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$/;

// One table: its size and the role of each column (time, number or other), by the share of its filled cells.
function pfDescribe(table){
 const header=table.header.map(n=>String(n).trim()),rows=table.rows.length,columns=[];
 header.forEach((name,k)=>{
  let filled=0,times=0,numbers=0;
  for(const row of table.rows){
   const cell=String(row[k]??'').trim();
   if(!cell)continue;
   filled++;if(PF_TIME.test(cell))times++;else if(PF_NUMBER.test(cell))numbers++;
  }
  const role=!filled?'empty':times/filled>=PF_SHARE?'time':numbers/filled>=PF_SHARE?'number':'other';
  columns.push({name,role,filled,empty:rows-filled});
 });
 return {rows,columns,time:columns.filter(c=>c.role==='time').map(c=>c.name),sensors:columns.filter(c=>c.role==='number').map(c=>c.name)};
}
// The new file against the references: shared sensors, sensors only on one side, and the warnings in order of weight.
function pfCompare(refs,cur){
 const refSensors=[...new Set(refs.flatMap(r=>r.sensors))],refAll=new Set(refs.flatMap(r=>r.columns.map(c=>c.name)));
 const common=cur.sensors.filter(n=>refSensors.includes(n)),onlyNew=cur.sensors.filter(n=>!refAll.has(n));
 const onlyRef=refSensors.filter(n=>!cur.columns.some(c=>c.name===n));
 const warnings=[];
 if(cur.sensors.length&&refSensors.length&&!common.length)warnings.push({key:'none_common',tone:'bad'});
 if(!cur.rows)warnings.push({key:'no_rows',tone:'bad'});
 const layouts=new Set(refs.map(r=>r.columns.map(c=>c.name).join('\u0000')));
 if(layouts.size>1)warnings.push({key:'ref_layouts',tone:'warn',params:{n:refs.length}});
 if(onlyRef.length&&common.length)warnings.push({key:'only_ref',tone:'warn',params:{list:onlyRef}});
 if(onlyNew.length&&common.length)warnings.push({key:'only_new',tone:'info',params:{list:onlyNew}});
 const empty=cur.columns.filter(c=>c.role==='empty').map(c=>c.name);
 if(empty.length&&cur.rows)warnings.push({key:'empty',tone:'warn',params:{list:empty}});
 if(!cur.time.length)warnings.push({key:'no_time',tone:'info'});
 else if(cur.rows<PF_MIN_TIMES)warnings.push({key:'few_times',tone:'info',params:{n:PF_MIN_TIMES}});
 if(cur.rows&&cur.rows<PF_MIN_CHANGE)warnings.push({key:'few_rows',tone:'info',params:{n:PF_MIN_CHANGE}});
 const ready=!warnings.some(w=>w.tone==='bad');
 return {common,onlyNew,onlyRef,warnings,ready};
}
// The key of a set of chosen files: a new choice makes the shown check stale.
const pfKey=(refs,file)=>[...refs,file].filter(Boolean).map(f=>[f.name,f.size,f.lastModified].join(':')).join('|');

// ---------- browser ----------
let pfState=null,pfFor='',pfBusy=false;
async function pfRun(){
 const key=pfKey(saRefs,saFile);
 if(!saRefs.length||!saFile||!connected){pfState=null;pfFor='';return;}
 if(key===pfFor||pfBusy)return;
 pfFor=key;pfBusy=true;pfState=null;
 try{
  const read=async f=>{const c=await saNormalize(f);return {name:f.name,desc:pfDescribe(saParseCsv(await c.file.text()))};};
  const [refs,cur]=await Promise.all([Promise.all(saRefs.map(read)),read(saFile)]);
  if(pfKey(saRefs,saFile)===key)pfState={refs,cur,cmp:pfCompare(refs.map(r=>r.desc),cur.desc)};
 }catch(error){if(pfKey(saRefs,saFile)===key)pfState={error:error.message};}
 pfBusy=false;
 if(pfKey(saRefs,saFile)!==key)pfFor='';
 if(document.body.dataset.screen==='analyze')render();
}
function pfList(items,cls){return h('span',{class:'pf-names'},...items.slice(0,8).map(n=>h('code',{class:cls,text:snName(n)})),items.length>8?h('span',{text:t('sv.more',{n:N(items.length-8)})}):null);}
function pfPanel(){
 if(!saRefs.length||!saFile)return null;
 queueMicrotask(pfRun);
 if(pfBusy||!pfState)return h('div',{class:'pf-panel',role:'status'},h('span',{class:'sa-spinner','aria-hidden':'true'}),h('span',{text:t('pf.checking')}));
 if(pfState.error)return h('div',{class:'pf-panel'},h('p',{class:'hint bad',text:t('pf.failed',{reason:pfState.error})}));
 const {refs,cur,cmp}=pfState,refRows=refs.reduce((s,r)=>s+r.desc.rows,0);
 const line=(icon,tone,content)=>h('li',{class:'pf-item '+tone},h('span',{class:'pf-icon','aria-hidden':'true'},saIcon(icon)),h('div',{},...content));
 return h('div',{class:'pf-panel','aria-labelledby':'pf-title'},
  h('div',{class:'pf-head'},h('h3',{id:'pf-title',text:t('pf.title')}),chip(t(!cmp.ready?'pf.notready':cmp.warnings.some(w=>w.tone==='warn')?'pf.ready.warn':'pf.ready'),!cmp.ready?'bad':cmp.warnings.some(w=>w.tone==='warn')?'warn':'ok')),
  h('ul',{class:'pf-items'},
   line('file','ok',[h('strong',{text:t('pf.sizes',{file:cur.name,rows:N(cur.desc.rows),cols:N(cur.desc.columns.length),refs:N(refs.length),refRows:N(refRows)})})]),
   line(cur.desc.time.length?'ok':'info',cur.desc.time.length?'ok':'info',[h('span',{text:cur.desc.time.length?t('pf.time',{list:cur.desc.time.join(', ')}):t('pf.time.none')})]),
   cmp.common.length?line('ok','ok',[h('span',{text:t('pf.common',{n:N(cmp.common.length)})+' '}),pfList(cmp.common,'ok')]):null,
   ...cmp.warnings.map(w=>line(w.tone==='info'?'info':'warn',w.tone,[h('span',{text:t('pf.w.'+w.key,Object.fromEntries(Object.entries(w.params||{}).map(([k,v])=>[k,Array.isArray(v)?'':N(v)])))+(w.params?.list?' ':'')}),
    w.params?.list?pfList(w.params.list,w.tone):null]))),
  h('p',{class:'hint',text:t('pf.x')}));
}

if(typeof module!=='undefined')module.exports={PF_MIN_CHANGE,PF_MIN_TIMES,pfDescribe,pfCompare,pfKey};
