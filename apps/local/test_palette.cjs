// SPDX-License-Identifier: Apache-2.0
// The command palette: accent-free matching, ranking, hidden commands and the keys that open it.
const assert=require('node:assert/strict');
const P=require('./palette.js');
assert.equal(P.plFold('Geçmiş İŞLEMLER Işık'),'gecmis islemler isik');
assert.equal(P.plFold('Ölçüm ÇALIŞ'),'olcum calis');
const cmds=[{id:'a',label:'Geçmiş',keys:['history']},{id:'b',label:'Analiz',keys:['analysis']},{id:'c',label:'Örnek: Birim hatası',keys:['unit']},
 {id:'d',label:'Zinciri doğrula',keys:['mühür','seal']},{id:'e',label:'Gizli',hidden:true},{id:'f',label:'Kalite ölçümü'}];
assert.deepEqual(P.plFilter(cmds,'').map(c=>c.id),['a','b','c','d','f'],'an empty query lists all but the hidden');
assert.deepEqual(P.plFilter(cmds,'gecmis').map(c=>c.id),['a']);
assert.deepEqual(P.plFilter(cmds,'muhur').map(c=>c.id),['d'],'keywords are searched, accents folded');
assert.deepEqual(P.plFilter(cmds,'birim hata').map(c=>c.id),['c'],'every word must match');
assert.deepEqual(P.plFilter(cmds,'birim xyz'),[]);
assert.deepEqual(P.plFilter(cmds,'gizli'),[],'hidden commands never show');
assert.equal(P.plScore('olc',cmds[5]),2,'a word start scores 2');
assert.equal(P.plScore('lcu',cmds[5]),1,'inside a word scores 1');
{const ranked=P.plFilter([{id:'x',label:'Sağlam dosya',keys:['healthy']},{id:'y',label:'Dosyaları analiz et'}],'dos');
 assert.deepEqual(ranked.map(c=>c.id),['x','y'],'equal scores keep the given order');
 const r2=P.plFilter([{id:'x',label:'Kaydedilen doğrular'},{id:'y',label:'Doğrula'}],'ogru');assert.equal(r2.length,2);}
{const r=P.plFilter([{id:'x',label:'Karşılaştır analiz'},{id:'y',label:'Analiz'}],'anal kar');assert.deepEqual(r.map(c=>c.id),['x']);}
const key=(k,o={})=>({key:k,ctrlKey:false,metaKey:false,altKey:false,...o});
assert.equal(P.plOpens(key('k',{metaKey:true}),true),true,'⌘K opens even in a text field');
assert.equal(P.plOpens(key('K',{ctrlKey:true}),false),true);
assert.equal(P.plOpens(key('k',{ctrlKey:true,altKey:true}),false),false);
assert.equal(P.plOpens(key('/'),false),true);
assert.equal(P.plOpens(key('/'),true),false,'"/" types a slash in a text field');
assert.equal(P.plOpens(key('k'),false),false);
assert.equal(P.PL_SHORTCUTS.length,5);
console.log('command palette verified.');
