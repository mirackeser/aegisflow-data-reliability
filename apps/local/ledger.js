// SPDX-License-Identifier: Apache-2.0
// The sealed record book on the history page: check the SHA-256 chain over the saved analyses and show, per saved
// analysis, whether it still matches its last seal. The check runs on the workbench (/api/ledger); the page only reads.
'use strict';

const LG_TONE={ok:'ok',warn:'warn',bad:'bad'};
// One sentence for the whole book, worst first: a broken chain, then analyses changed outside the page, then missing
// ones, then a book that had to start again; otherwise all is well (and analyses saved before the book are counted).
function lgState(r){
 if(!r)return null;
 if(!r.intact)return {tone:'bad',key:'lg.s.broken',params:{seq:r.broken_at}};
 if(r.counts.changed)return {tone:'bad',key:'lg.s.changed',params:{n:r.counts.changed}};
 if(r.missing.length)return {tone:'warn',key:'lg.s.missing',params:{n:r.missing.length}};
 if(r.rejected_on_load)return {tone:'warn',key:'lg.s.rejected',params:{}};
 return {tone:'ok',key:r.counts.unsealed?'lg.s.ok.unsealed':'lg.s.ok',params:{n:r.entries,sealed:r.counts.sealed,unsealed:r.counts.unsealed}};
}
const lgShort=hash=>typeof hash==='string'?hash.slice(0,12)+'…'+hash.slice(-4):'—';
// The state of one saved analysis, or null before the book was checked.
function lgOf(r,id){return r?.analyses.find(a=>a.id===id)?.state??null;}

// ---------- browser ----------
let lgResult=null,lgChecking=false,lgFailed=false,lgCheckedAt=null;
async function lgVerify(){
 if(lgChecking)return;
 lgChecking=true;lgFailed=false;render();
 try{lgResult=await request('/api/ledger');lgCheckedAt=new Date().toISOString();}catch{lgFailed=true;}
 lgChecking=false;render();
 document.getElementById('lg-state')?.focus();
}
function lgChip(id){
 const s=lgOf(lgResult,id);
 return s==='changed'?chip(t('lg.item.changed'),'bad'):s==='unsealed'?chip(t('lg.item.unsealed'),'muted'):s==='sealed'?chip(t('lg.item.sealed'),'ok'):null;
}
function lgPanel(){
 const r=lgResult,s=lgState(r);
 const changed=r?r.analyses.filter(a=>a.state==='changed'):[];
 return h('section',{class:'panel lg-panel','aria-labelledby':'lg-title'},
  h('div',{class:'ch-head'},h('h2',{id:'lg-title',text:t('lg.title')}),s?chip(t('lg.chip.'+s.tone),LG_TONE[s.tone]):null),
  h('p',{class:'hint',text:t('lg.x')}),
  h('div',{class:'lg-row'},
   h('button',{type:'button',class:'secondary sa-noprint',disabled:lgChecking,onclick:lgVerify},saIcon('ok'),h('span',{text:t(lgChecking?'lg.checking':r?'lg.again':'lg.verify')})),
   r?h('p',{class:'lg-head'},h('span',{text:t('lg.head')}),h('code',{title:r.head,text:lgShort(r.head)})):null),
  lgFailed?h('p',{class:'hint bad',role:'alert',text:t('lg.failed')}):null,
  s?h('p',{id:'lg-state',tabindex:'-1',class:'lg-state '+s.tone},h('strong',{text:t(s.key,Object.fromEntries(Object.entries(s.params).map(([k,v])=>[k,N(v)])))}),
   lgCheckedAt?h('span',{class:'hint',text:' '+t('lg.at',{at:when(lgCheckedAt)})}):null):null,
  changed.length?h('ul',{class:'lg-changed'},changed.map(a=>h('li',{text:t('lg.changed.item',{file:a.file,at:when(a.saved_at),sealed:when(a.sealed_at)})}))):null,
  r&&r.missing.length?h('p',{class:'hint',text:t('lg.missing.ids',{ids:r.missing.join(', ')})}):null,
  r&&r.recent.length?h('details',{class:'lg-recent'},h('summary',{text:t('lg.recent',{n:N(Math.min(r.recent.length,10))})}),
   h('table',{class:'lg-table'},h('thead',{},h('tr',{},...['lg.col.seq','lg.col.at','lg.col.kind','lg.col.subject','lg.col.hash'].map(k=>h('th',{scope:'col',text:t(k)})))),
    h('tbody',{},...r.recent.map(e=>h('tr',{},h('td',{text:N(e.seq)}),h('td',{text:when(e.at)}),h('td',{text:t('lg.kind.'+e.kind)}),
     h('td',{},e.subject?h('code',{text:e.subject}):'—'),h('td',{},h('code',{title:e.hash,text:lgShort(e.hash)}))))))):null,
  h('p',{class:'hint',text:t('lg.limit')}));
}

if(typeof module!=='undefined')module.exports={lgState,lgShort,lgOf};
