(()=>{
const $=s=>document.querySelector(s),q=$('.libform [name=q]'),f=q?.form;
let delay,seq=0;
if(q)q.oninput=()=>{
 clearTimeout(delay);const id=++seq;
 $('#libnames').replaceChildren();
 if(q.value.length>=2)delay=setTimeout(async()=>{
  try{const a=await (await fetch('/database/suggest/?'+new URLSearchParams({q:q.value,type:f.elements.type.value}))).json();
  if(id===seq)$('#libnames').replaceChildren(...a.map(n=>new Option(n,n)))}catch{}
 },240)
};
try{
 const key='library-recent',list=JSON.parse(localStorage.getItem(key)||'[]'),r=$('[data-recent]'),box=$('#librecent');
 if(r)localStorage.setItem(key,JSON.stringify([[r.dataset.recent,r.querySelector('strong').textContent],...list.filter(x=>x[0]!==r.dataset.recent)].slice(0,6)));
 if(box&&list.length){
 box.innerHTML='<h3>Recently viewed on this browser</h3>';
 for(const [k,n] of list){const m=/^([a-z]+)(\d+)$/.exec(k);if(!m)continue;
 const a=document.createElement('a');a.textContent=n;a.dataset.key=k;a.href='/database/'+m[1]+'/'+m[2]+'/';box.append(a,' · ')}
 const b=document.createElement('button');b.textContent='Clear';b.onclick=()=>{localStorage.removeItem(key);box.remove()};box.append(b)}
}catch{}
const tip=document.createElement('div'),cache=new Map();tip.id='libtip';tip.role='tooltip';tip.hidden=true;document.body.append(tip);
let active,timer,touch=false;
function hide(){clearTimeout(timer);active?.removeAttribute('aria-describedby');active=null;tip.hidden=true}
function show(a){
 hide();active=a;
 timer=setTimeout(async()=>{
 const k=a.dataset.key;
 try{if(!cache.has(k)){
 const res=await fetch('/database/tip/?k='+encodeURIComponent(k));if(!res.ok)return;
 if(cache.size>=60)cache.delete(cache.keys().next().value);
 cache.set(k,await res.text())}
 if(active!==a)return;
 tip.innerHTML=cache.get(k);tip.hidden=false;a.setAttribute('aria-describedby','libtip');
 const r=a.getBoundingClientRect();
 tip.style.left=Math.max(4,Math.min(innerWidth-tip.offsetWidth-6,r.left))+'px';
 tip.style.top=Math.max(4,r.bottom+tip.offsetHeight+8<innerHeight?r.bottom+5:r.top-tip.offsetHeight-5)+'px';
 }catch{}
 },touch?0:170)}
document.addEventListener('pointerdown',ev=>{touch=ev.pointerType==='touch';if(active&&!active.contains(ev.target))hide()});
document.addEventListener('click',ev=>{const a=ev.target.closest('a[data-key]');if(touch&&a&&active!==a){ev.preventDefault();show(a)}});
for(const t of ['pointerover','focusin'])document.addEventListener(t,ev=>{const a=ev.target.closest('a[data-key]');if(a&&ev.pointerType!=='touch'&&(!touch||t==='pointerover'))show(a)});
for(const t of ['pointerout','focusout'])document.addEventListener(t,ev=>{if(!touch&&active===ev.target)hide()});
document.addEventListener('keydown',ev=>{touch=false;if(ev.key==='Escape')hide()});
window.addEventListener('scroll',hide,true);window.addEventListener('resize',hide);
})();
