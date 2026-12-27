// SPDX-License-Identifier: Apache-2.0
// The guided tour of the analysis page: each step lights one part of a real result and says in two sentences what it
// is for. With no result on the page it first runs the synthetic calibration example, so the tour always shows real
// output of this computer, never a picture. Esc, the close button or the last step ends it.
'use strict';

const TR_STEPS=[
 {key:'files',sel:'.sa-files'},
 {key:'verdict',sel:'#sa-verdict'},
 {key:'findings',sel:'.sa-findings'},
 {key:'matrix',sel:'.sa-matrix'},
 {key:'network',sel:'.nw-panel'},
 {key:'twin',sel:'.tw-panel:not(.cx-panel)'},
 {key:'context',sel:'.cx-panel'},
 {key:'ai',sel:'#sa-ai'},
 {key:'review',sel:'#sa-review'},
 {key:'agents',sel:'#af-panel'},
 {key:'challenge',sel:'.ch-panel'}];
const TR_GAP=12,TR_MARGIN=12;
// The steps whose part is on the page now.
const trSteps=exists=>TR_STEPS.filter(s=>exists(s.sel));
// Where the card goes: below the lit part if it fits, else above, else over its top; never off the screen sideways.
// A part scrolled out of sight leaves the card at the nearest edge of the screen.
function trPlace(rect,card,view){
 const left=Math.max(TR_MARGIN,Math.min(rect.left,view.width-card.width-TR_MARGIN));
 const fit=top=>Math.max(TR_MARGIN,Math.min(top,view.height-card.height-TR_MARGIN));
 if(rect.bottom<=0)return {top:TR_MARGIN,left,side:'edge'};
 if(rect.top>=view.height)return {top:fit(view.height),left,side:'edge'};
 if(rect.bottom+TR_GAP+card.height<=view.height-TR_MARGIN)return {top:fit(rect.bottom+TR_GAP),left,side:'below'};
 if(rect.top-TR_GAP-card.height>=TR_MARGIN)return {top:rect.top-TR_GAP-card.height,left,side:'above'};
 return {top:fit(rect.top+TR_GAP),left,side:'over'};
}

// ---------- browser ----------
let trList=[],trAt=0,trOn=false,trOpener=null;
async function trStart(){
 if(route!=='/analyze')navigate('/analyze');
 if(!document.getElementById('sa-verdict')){
  if(typeof saExample!=='function'||typeof SA_EXAMPLES==='undefined')return;
  setNotice(t('tr.preparing'));
  saExample(SA_EXAMPLES.find(e=>e.key==='offset')||SA_EXAMPLES[0]);
  for(let i=0;i<60&&!document.getElementById('sa-verdict');i++)await new Promise(r=>setTimeout(r,250));
  setNotice('');
  if(!document.getElementById('sa-verdict'))return;
 }
 trOpener=document.activeElement;trList=trSteps(sel=>!!document.querySelector(sel));trAt=0;trOn=true;
 trShow();
}
function trEnd(){
 trOn=false;
 document.getElementById('tr-light')?.remove();document.getElementById('tr-card')?.remove();
 removeEventListener('resize',trPosition);removeEventListener('scroll',trPosition,true);
 trOpener?.focus?.();
}
function trShow(){
 const step=trList[trAt],target=step&&document.querySelector(step.sel);
 if(!target){trEnd();return;}
 // Instant, so the light and the card are placed on where the part really is; a part taller than most of the screen
 // is aligned at its top, so its heading is what is lit.
 target.scrollIntoView({block:target.getBoundingClientRect().height>innerHeight*0.7?'start':'center',behavior:'auto'});
 if(target.getBoundingClientRect().top<70)scrollBy(0,-80);
 let light=document.getElementById('tr-light'),card=document.getElementById('tr-card');
 if(!light){light=h('div',{id:'tr-light',class:'tr-light','aria-hidden':'true'});document.body.append(light);}
 if(!card){card=h('div',{id:'tr-card',class:'tr-card',role:'dialog','aria-modal':'false','aria-labelledby':'tr-title','aria-describedby':'tr-text'});document.body.append(card);}
 const last=trAt===trList.length-1;
 card.replaceChildren(
  h('p',{class:'tr-count',text:t('tr.count',{n:N(trAt+1),of:N(trList.length)})}),
  h('h2',{id:'tr-title',class:'tr-title',text:t('tr.'+step.key+'.t')}),
  h('p',{id:'tr-text',class:'tr-text',text:t('tr.'+step.key+'.x')}),
  h('div',{class:'tr-actions'},
   h('button',{type:'button',class:'text-button',onclick:trEnd},t('tr.skip')),
   h('span',{class:'tr-spacer'}),
   trAt?h('button',{type:'button',class:'secondary',onclick:()=>{trAt--;trShow();}},t('tr.back')):null,
   h('button',{type:'button',class:'primary tr-next',onclick:()=>{if(last)trEnd();else{trAt++;trShow();}}},t(last?'tr.done':'tr.next'))));
 addEventListener('resize',trPosition);addEventListener('scroll',trPosition,true);
 trPosition();setTimeout(trPosition,400);
 card.querySelector('.tr-next').focus({preventScroll:true});
}
function trPosition(){
 const step=trList[trAt],target=step&&document.querySelector(step.sel),light=document.getElementById('tr-light'),card=document.getElementById('tr-card');
 if(!trOn||!target||!light||!card)return;
 const r=target.getBoundingClientRect(),pad=6;
 Object.assign(light.style,{top:(r.top-pad)+'px',left:(r.left-pad)+'px',width:(r.width+2*pad)+'px',height:(r.height+2*pad)+'px'});
 const view={width:innerWidth,height:innerHeight},shown={top:Math.max(0,r.top),bottom:r.bottom<=0?r.bottom:Math.min(view.height,r.bottom),left:r.left};
 const at=trPlace(shown,{width:card.offsetWidth,height:card.offsetHeight},view);
 Object.assign(card.style,{top:at.top+'px',left:at.left+'px'});card.dataset.side=at.side;
}
if(typeof document!=='undefined')document.addEventListener('keydown',e=>{
 if(!trOn)return;
 if(e.key==='Escape'){e.preventDefault();trEnd();}
 else if(e.key==='ArrowRight'&&trAt<trList.length-1){trAt++;trShow();}
 else if(e.key==='ArrowLeft'&&trAt>0){trAt--;trShow();}
});

if(typeof module!=='undefined')module.exports={TR_STEPS,trSteps,trPlace};
