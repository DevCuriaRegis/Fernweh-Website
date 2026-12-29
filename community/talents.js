(async function(){
'use strict';
const $=s=>document.querySelector(s), forest=$('#tcForest'), tip=$('#tcTip'), level=$('#tcLevel'), message=$('#tcMessage');
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const sum=a=>a.reduce((x,y)=>x+y,0);
const art=id=>'<img alt="" src="/armory/_icons/i6'+id+'.png">';
let all;
try{
  all=await (await fetch('/armory/_talents.json?v=1')).json();
}catch{message.textContent='The talent scrolls could not be opened. Reload this page.';return}
for(const [slug,c] of Object.entries(all)){
  c.nodes=c.trees.flatMap((tree,t)=>tree.nodes.map(n=>Object.assign(n,{t,max:n.ranks.length})));
  c.nodes.forEach((n,i)=>{n.i=i;n.parent=c.nodes.find(v=>v.id===n.dep)});
  const b=document.createElement('button');
  b.dataset.slug=slug;
  b.innerHTML='<i class="tcClass'+c.id+'"></i>'+esc(c.name);
  b.onclick=()=>{if(slug!==key) load(slug,lv,blank(c))};
  $('.tcClasses').append(b)
}
for(let l=70;l>=1;l--)level.add(new Option(l,l));
let key,c,lv,points,selected,touch=false,buttons,lines;
const blank=cls=>cls.nodes.map(()=>0);
const budget=l=>Math.max(0,l-9);
const prior=(n,p)=>sum(c.trees[n.t].nodes.filter(v=>v.y<n.y).map(v=>p[v.i]));
function valid(cls,p,l){
  if(!Number.isInteger(l)||l<1||l>70||p.length!==cls.nodes.length||sum(p)>budget(l))return false;
  const spent=cls.trees.map(()=>Array(9).fill(0));
  for(const n of cls.nodes){
    const r=p[n.i];
    if(!Number.isInteger(r)||r<0||r>n.max)return false;
    if(!r)continue;
    if(n.dep&&p[n.parent.i]<n.need)return false;
    if(sum(spent[n.t].slice(0,n.y))<5*n.y)return false;
    spent[n.t][n.y]+=r;
  }
  return true
}
function encode(){
  return '#'+key+'.'+lv+'.'+c.trees.map(t=>t.nodes.map(n=>points[n.i]).join('').replace(/0+$/,'')||'0').join('.')
}
function restore(){
  const hash=location.hash.slice(1);
  if(!hash)return load('paladin',70,blank(all.paladin));
  const parts=hash.split('.'),[slug,l,...groups]=parts;
  if(parts.length===5&&Object.hasOwn(all,slug)&&/^[1-9]\d?$/.test(l)){
    const cls=all[slug];
    if(groups.every((g,i)=>/^[0-5]+$/.test(g)&&g.length<=cls.trees[i].nodes.length)){
      const p=groups.flatMap((g,i)=>Array.from(g.padEnd(cls.trees[i].nodes.length,'0'),Number));
      if(valid(cls,p,+l))return load(slug,+l,p)
    }
  }
  load('paladin',70,blank(all.paladin));
  message.textContent='Invalid build. A blank Paladin scroll has been opened.'
}
function path(n){
  const p=n.parent,x=n.x*100+50,y=n.y*100+50,dx=p.x*100+50,dy=p.y*100+50;
  const horizontal=y===dy;
  const head=horizontal?x-Math.sign(x-dx)*35:x,end=horizontal?y:y-39;
  const rotation=horizontal?(x>dx?-90:90):0;
  return '<g data-to="'+n.i+'"><path d="M'+dx+' '+dy+' H'+head+' V'+end+'"/><path class="tcArrow" transform="translate('+head+' '+end+') rotate('+rotation+')" d="M-9 -10 L0 3 L9 -10Z"/></g>'
}
function load(slug,l,p){
  closeTip();key=slug;c=all[key];lv=l;points=p;
  for(const b of document.querySelectorAll('[data-slug]'))b.setAttribute('aria-pressed',b.dataset.slug===key);
  $('#tcName').textContent=c.name+' Talents';
  forest.innerHTML=c.trees.map((tree,t)=>'<section class="tcTree"><h3>'+art(tree.icon)+esc(tree.name)+' <span></span></h3><div class="tcGrid"><svg viewBox="0 0 400 900" preserveAspectRatio="none" aria-hidden="true">'+tree.nodes.filter(n=>n.dep).map(path).join('')+'</svg>'+
    tree.nodes.map(n=>'<button class="tcNode" data-i="'+n.i+'">'+art(n.icon)+'<b></b></button>').join('')+'</div><button class="tcClear">Reset '+esc(tree.name)+'</button></section>').join('');
  buttons=[...forest.querySelectorAll('.tcNode')];lines=forest.querySelectorAll('g');
  forest.querySelectorAll('.tcClear').forEach((b,t)=>b.onclick=()=>{
    closeTip();points=c.nodes.map(n=>n.t===t?0:points[n.i]);paint()
  });
  buttons.forEach((b,i)=>{
    const n=c.nodes[i];
    b.style.gridArea=(n.y+1)+' / '+(n.x+1);
    b.onpointerenter=ev=>{if(ev.pointerType==='mouse')show(n,false)};
    b.onpointerleave=ev=>{if(!touch&&ev.pointerType==='mouse')closeTip()};
    b.onfocus=()=>{if(b.matches(':focus-visible'))show(n,false)};
    b.onblur=()=>{if(!touch)closeTip()};
    let tapped=false;
    b.onpointerdown=ev=>{tapped=ev.pointerType!=='mouse'};
    b.onclick=ev=>{
      if(tapped&&ev.detail){show(n,true);return}
      show(n,false);adjust(n,ev.shiftKey?-1:1)
    };
    b.oncontextmenu=ev=>{ev.preventDefault();if(!tapped){show(n,false);adjust(n,-1)}};
    b.onkeydown=ev=>{
      if(['-','+','=','Delete','Backspace'].includes(ev.key)){
        ev.preventDefault();show(n,false);adjust(n,['+','='].includes(ev.key)?1:-1)
      }
    }
  });
  paint()
}
function tryRank(n,delta){
  const next=points.slice();next[n.i]+=delta;
  return valid(c,next,lv)?next:null
}
function adjust(n,delta){
  const next=tryRank(n,delta);
  if(!next){
    message.textContent=delta<0?'Cannot remove this rank. Check later tiers and dependent talents.':'Cannot invest here. Check the requirements and points remaining.';
    return
  }
  points=next;paint()
}
function paint(){
  const used=sum(points),left=budget(lv)-used,required=used?used+9:1;
  message.textContent='The Burning Crusade · 2.4.3 · Build 8606';
  $('#tcLink').hidden=true;
  level.value=lv;
  $('#tcStats').innerHTML='Spent <b>'+used+'</b> Remaining <b>'+left+'</b> Required level <b>'+required+'</b>';
  $('#tcSplit').textContent=c.trees.map((t,i)=>{
    const total=sum(t.nodes.map(n=>points[n.i]));
    forest.children[i].querySelector('h3 span').textContent=total;
    return t.name+' '+total
  }).join(' / ');
  for(const n of c.nodes){
    const b=buttons[n.i],r=points[n.i],state=r===n.max?'full':tryRank(n,1)?'open':r?'spent':'locked';
    b.dataset.state=state;b.lastElementChild.textContent=r+'/'+n.max;
    b.setAttribute('aria-label',n.name+', '+r+' of '+n.max+', '+state)
  }
  for(const g of lines){
    const n=c.nodes[+g.dataset.to];g.classList.toggle('met',points[n.parent.i]>=n.need)
  }
  history.replaceState(null,'',location.pathname+encode());
  if(selected)show(selected,touch)
}
function closeTip(){tip.hidden=true;selected=null;touch=false}
function show(n,mobile){
  selected=n;touch=mobile;
  const r=points[n.i],cost=5*n.y,tree=c.trees[n.t],need=cost-prior(n,points);
  const req=(ok,text)=>'<div class="'+(ok?'tcYes':'tcNo')+'">'+esc(text)+'</div>';
  let html='<strong>'+esc(n.name)+'</strong><div>Rank '+r+' / '+n.max+'</div>';
  function effect(rank,label){
    const [text,meta]=n.ranks[rank-1];
    return '<div class="tcEffect">'+label+' · '+esc(meta)+'</div><div>'+esc(text)+'</div>'
  }
  if(r)html+=effect(r,'Current');
  if(r<n.max)html+=effect(r+1,'Next rank');
  html+='<hr>'+req(lv>=10,'Requires level 10');
  if(cost)html+=req(need<=0,'Requires '+cost+' points in earlier '+tree.name+' tiers'+(need>0?' · '+need+' more':''));
  if(n.dep)html+=req(points[n.parent.i]>=n.need,'Requires '+n.parent.name+' rank '+n.need);
  if(n.spell)html+='<div>Requires trained spell: '+esc(n.spell)+'</div>';
  if(r<n.max&&sum(points)>=budget(lv))html+=req(false,'No points remaining at this level');
  if(r&&!tryRank(n,-1))html+=req(false,'Another talent requires this rank or tier investment.');
  if(!mobile)html+='<div class="tcHint">Click / Enter to invest · Right-click / − to remove</div>';
  $('#tcDetail').innerHTML=html;
  tip.hidden=false;tip.classList.toggle('touch',mobile);
  const controls=tip.querySelectorAll('button');
  controls[0].disabled=!tryRank(n,-1);controls[1].disabled=!tryRank(n,1);
  const rect=buttons[n.i].getBoundingClientRect(),w=tip.offsetWidth,h=tip.offsetHeight;
  const x=mobile?(innerWidth-w)/2:rect.right+12+w<innerWidth?rect.right+10:rect.left-w-10;
  const y=mobile?(rect.top>innerHeight/2?8:innerHeight-h-8):rect.top-26;
  tip.style.left=Math.max(6,Math.min(x,innerWidth-w-6))+'px';
  tip.style.top=Math.max(6,Math.min(y,innerHeight-h-6))+'px'
}
const [minus,plus,done]=tip.querySelectorAll('button');
minus.onclick=()=>adjust(selected,-1);plus.onclick=()=>adjust(selected,1);done.onclick=closeTip;
document.addEventListener('pointerdown',ev=>{if(!tip.contains(ev.target)&&!ev.target.closest('.tcNode'))closeTip()});
document.addEventListener('keydown',ev=>{if(ev.key==='Escape')closeTip()});
window.addEventListener('resize',closeTip);
window.addEventListener('scroll',()=>{if(!touch)closeTip()},{passive:true});
level.onchange=()=>{
  if(!valid(c,points,+level.value)){
    level.value=lv;message.textContent='Remove points first. This build requires level '+(sum(points)+9)+'.';return
  }
  lv=+level.value;paint()
};
$('#tcReset').onclick=()=>load(key,lv,blank(c));
$('#tcShare').onclick=async()=>{
  const link=location.origin+location.pathname+encode();
  try{await navigator.clipboard.writeText(link);message.textContent='Build link copied.'}
  catch{const input=$('#tcLink');input.hidden=false;input.value=link;input.select();message.textContent='Copy the selected link.'}
};
window.addEventListener('hashchange',restore);
restore()
})();
