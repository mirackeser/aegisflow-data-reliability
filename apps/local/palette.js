// SPDX-License-Identifier: Apache-2.0
// The command palette (Ctrl+K or ⌘K, or "/" outside a text field) and the keyboard shortcuts ("?"). Every command is
// a button that already exists on a page; the palette only finds it faster. Nothing is sent anywhere by searching.
'use strict';

// Lower case without Turkish or other accents, so "gecmis" finds "Geçmiş" and "olcum" finds "ölçüm".
function plFold(text){
 return String(text).replace(/İ/g,'i').replace(/I/g,'ı').toLowerCase().replace(/ı/g,'i')
  .normalize('NFD').replace(/[\u0300-\u036f]/g,'');
}
// A command matches when every word of the query starts a word of its label or keywords (or, failing that, occurs
// inside them). Starting matches rank first; ties keep the commands' own order.
function plScore(query,command){
 const words=plFold(query).split(/\s+/).filter(Boolean);
 if(!words.length)return 1;
 const hay=plFold([command.label,...(command.keys||[])].join(' ')),tokens=hay.split(/[^a-z0-9]+/).filter(Boolean);
 let score=0;
 for(const w of words){
  if(tokens.some(x=>x.startsWith(w)))score+=2;
  else if(hay.includes(w))score+=1;
  else return 0;
 }
 return score;
}
function plFilter(commands,query){
 return commands.map((c,i)=>({c,i,s:plScore(query,c)})).filter(x=>x.s>0&&!x.c.hidden)
  .sort((a,b)=>b.s-a.s||a.i-b.i).map(x=>x.c);
}
// Whether a key press opens the palette: Ctrl+K or ⌘K anywhere; "/" only when no text field has the focus.
function plOpens(event,inField){
 if((event.ctrlKey||event.metaKey)&&!event.altKey&&String(event.key).toLowerCase()==='k')return true;
 return event.key==='/'&&!inField&&!event.ctrlKey&&!event.metaKey&&!event.altKey;
}
const PL_SHORTCUTS=[['⌘K / Ctrl+K','pl.sc.palette'],['/','pl.sc.slash'],['?','pl.sc.help'],['Ctrl+Enter','pl.sc.run'],['Esc','pl.sc.esc']];

// ---------- browser ----------
let plQuery='',plIndex=0,plHelp=false;
function plInField(target){return !!target&&(target.isContentEditable||/^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName));}
function plGo(path){navigate(path);}
// The commands, built when the palette opens so each reflects the page's current state.
function plCommands(){
 const group=k=>t('pl.group.'+k);
 const has=name=>typeof globalThis[name]==='function';
 const list=[
  {id:'go-analyze',group:group('pages'),label:t('nav.analyze'),keys:['analiz','analysis','upload','dosya'],run:()=>plGo('/analyze')},
  {id:'go-saved',group:group('pages'),label:t('nav.saved'),keys:['history','gecmis','kayit'],run:()=>plGo('/saved')},
  {id:'go-office',group:group('pages'),label:t('nav.office'),keys:['agents','ajan','ofis'],run:()=>plGo('/office')},
  {id:'go-quality',group:group('pages'),label:t('nav.quality.short'),keys:['quality','kalite','olcum','evaluation'],run:()=>plGo('/quality')},
  {id:'run',group:group('actions'),label:t('pl.run'),keys:['analyse','calistir','baslat'],hidden:!(typeof saRefs!=='undefined'&&saRefs.length&&saFile),
   run:()=>{plGo('/analyze');has('saRunAll')&&saRunAll();}},
  ...(typeof SA_EXAMPLES!=='undefined'?SA_EXAMPLES:[]).map(e=>({id:'ex-'+e.key,group:group('examples'),label:t('pl.example',{name:t('sa.ex.'+e.key)}),
   keys:[t('sa.exd.'+e.key),'ornek','example'],run:()=>{plGo('/analyze');has('saExample')&&saExample(e);}})),
  {id:'challenge',group:group('actions'),label:t('pl.challenge'),keys:['meydan','challenge','gizli','secret','ariza'],hidden:!has('chStart'),
   run:()=>{plGo('/analyze');chStart();}},
  {id:'ledger',group:group('actions'),label:t('lg.verify'),keys:['muhur','zincir','seal','chain','ledger','sha'],hidden:!has('lgVerify'),
   run:()=>{plGo('/saved');lgVerify();}},
  {id:'print',group:group('actions'),label:t('pl.print'),keys:['pdf','rapor','report','yazdir'],hidden:!(typeof saResult!=='undefined'&&saResult&&route==='/analyze'),
   run:()=>has('saPrint')&&saPrint()},
  {id:'tour',group:group('help'),label:t('pl.tour'),keys:['tur','tour','rehber','guide','yardim'],hidden:!has('trStart'),run:()=>trStart()},
  {id:'lang-tr',group:group('settings'),label:'Türkçe',keys:['dil','language','turkish'],hidden:language==='tr',run:()=>setLanguage('tr')},
  {id:'lang-en',group:group('settings'),label:'English',keys:['dil','language','ingilizce'],hidden:language==='en',run:()=>setLanguage('en')},
  {id:'help',group:group('help'),label:t('pl.help'),keys:['kisayol','shortcut','klavye','keyboard'],run:()=>{plHelp=true;plDraw();}}];
 return list;
}
function plDialog(){
 let d=document.getElementById('pl-dialog');
 if(d)return d;
 d=h('dialog',{id:'pl-dialog',class:'pl-dialog','aria-labelledby':'pl-title'});
 d.addEventListener('close',()=>{plHelp=false;plOpener?.focus?.();});
 d.addEventListener('click',e=>{if(e.target===d)d.close();});
 document.body.append(d);
 return d;
}
let plOpener=null;
function plOpen(help=false){
 const d=plDialog();
 plOpener=document.activeElement;plQuery='';plIndex=0;plHelp=help;
 plDraw();
 if(!d.open)d.showModal();
 d.querySelector('input')?.focus();
}
function plDraw(){
 const d=plDialog();
 if(plHelp){
  d.replaceChildren(h('div',{class:'pl-box'},h('h2',{id:'pl-title',class:'pl-title',text:t('pl.help')}),
   h('dl',{class:'pl-shortcuts'},...PL_SHORTCUTS.flatMap(([k,label])=>[h('dt',{},h('kbd',{text:k})),h('dd',{text:t(label)})])),
   h('div',{class:'pl-foot'},h('button',{type:'button',class:'secondary',onclick:()=>{plHelp=false;plDraw();d.querySelector('input')?.focus();}},t('pl.back')),
    h('button',{type:'button',class:'primary',onclick:()=>d.close()},t('pl.close')))));
  d.querySelector('.pl-foot .primary').focus();
  return;
 }
 const found=plFilter(plCommands(),plQuery);
 plIndex=Math.max(0,Math.min(plIndex,found.length-1));
 const input=h('input',{type:'search',class:'pl-input',value:plQuery,placeholder:t('pl.placeholder'),'aria-label':t('pl.placeholder'),
  role:'combobox','aria-expanded':'true','aria-controls':'pl-list','aria-activedescendant':found.length?'pl-opt-'+plIndex:null,autocomplete:'off',spellcheck:'false'});
 input.oninput=()=>{plQuery=input.value;plIndex=0;plDraw();const i=d.querySelector('input');i.focus();i.setSelectionRange(i.value.length,i.value.length);};
 input.onkeydown=e=>{
  if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();plIndex=(plIndex+(e.key==='ArrowDown'?1:-1)+found.length)%Math.max(found.length,1);plMark();}
  else if(e.key==='Enter'&&found[plIndex]){e.preventDefault();plRun(found[plIndex]);}
 };
 let last=null;
 const items=found.map((c,i)=>{
  const head=c.group!==last?h('li',{class:'pl-group',role:'presentation',text:c.group}):null;last=c.group;
  return [head,h('li',{id:'pl-opt-'+i,class:'pl-item'+(i===plIndex?' on':''),role:'option','aria-selected':i===plIndex?'true':'false',
   onclick:()=>plRun(c),onmousemove:()=>{if(plIndex!==i){plIndex=i;plMark();}}},h('span',{text:c.label}))];
 }).flat().filter(Boolean);
 d.replaceChildren(h('div',{class:'pl-box'},h('h2',{id:'pl-title',class:'sr-only',text:t('pl.title')}),
  h('div',{class:'pl-search'},input,h('kbd',{text:'Esc'})),
  found.length?h('ul',{id:'pl-list',class:'pl-list',role:'listbox','aria-label':t('pl.title')},items):h('p',{class:'pl-empty',text:t('pl.none',{q:plQuery})}),
  h('p',{class:'pl-foot-hint',text:t('pl.hint')})));
}
function plMark(){
 const d=plDialog();
 d.querySelectorAll('.pl-item').forEach(el=>{const on=el.id==='pl-opt-'+plIndex;el.classList.toggle('on',on);el.setAttribute('aria-selected',on?'true':'false');if(on)el.scrollIntoView({block:'nearest'});});
 d.querySelector('input')?.setAttribute('aria-activedescendant','pl-opt-'+plIndex);
}
function plRun(command){
 const d=plDialog();
 if(command.id==='help'){command.run();return;}
 plOpener=null;d.close();
 command.run();
}
if(typeof document!=='undefined')document.addEventListener('keydown',event=>{
 const d=document.getElementById('pl-dialog');
 if(d?.open)return;
 if(plOpens(event,plInField(event.target))){event.preventDefault();plOpen();return;}
 if(event.key==='?'&&!plInField(event.target)&&!event.ctrlKey&&!event.metaKey){event.preventDefault();plOpen(true);return;}
 if(event.key==='Enter'&&(event.ctrlKey||event.metaKey)&&route==='/analyze'&&typeof saRunAll==='function'&&saRefs.length&&saFile&&!saBusy){event.preventDefault();saRunAll();}
});

if(typeof module!=='undefined')module.exports={plFold,plScore,plFilter,plOpens,PL_SHORTCUTS};
