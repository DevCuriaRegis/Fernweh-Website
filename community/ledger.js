(async()=>{
'use strict';
const app=document.querySelector('#viapp');if(!app)return;
const B='/guide/professions/',mode=app.dataset.mode,H=JSON.parse(app.dataset.profile||'{}'),params=new URLSearchParams(location.search);
try{
const {P,R,T,I,A,S,nodes,rules}=await (await fetch(B+'data/')).json();
const E=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),entries=Object.entries,keys=Object.keys,join=a=>a.join(''),num=(x,min=0,max=999999)=>Math.min(max,Math.max(min,Math.floor(+x||0))),$=id=>document.getElementById('vi'+id);
const max=rules.max||375,ranks=['Untrained','Apprentice','Journeyman','Expert','Artisan','Master'],races={0:'Unspecified',1:'Human',2:'Orc',3:'Dwarf',4:'Night Elf',5:'Undead',6:'Tauren',7:'Gnome',8:'Troll',10:'Blood Elf',11:'Draenei'};
const link=(k,n)=>{let m=/^([a-z]+)(\d+)$/.exec(k);return m?'<a data-key="'+k+'" href="/database/'+m[1]+'/'+m[2]+'/">'+E(n||A[k]||I[k]?.n||R[m[2]]?.n||k)+'</a>':''};
const opt=(obj,val)=>join(entries(obj).map(([k,n])=>'<option value="'+E(k)+'" '+(String(val)===k?'selected':'')+'>'+E(n)+'</option>'));
const select=(id,label,obj,v)=>'<label>'+label+'<select id="vi'+id+'">'+opt(obj,v)+'</select></label>',input=(id,label,v,m=999999,min=0)=>'<label>'+label+'<input id="vi'+id+'" type="number" min="'+min+'" max="'+m+'" value="'+num(v,min,m)+'"></label>',btn=(act,text,k='')=>'<button type="button" data-act="'+act+'" data-id="'+E(k)+'">'+text+'</button>',text=(id,label,v='')=>'<label>'+label+'<input id="vi'+id+'" maxlength="60" value="'+E(v)+'"></label>';
const coin=c=>(c<0?'−':'')+Math.floor(Math.abs(c)/10000)+'g '+Math.floor(Math.abs(c)%10000/100)+'s '+Math.round(Math.abs(c)%100)+'c';
const local=(k,d)=>{try{return JSON.parse(localStorage.getItem('vi.'+k))??d}catch{return d}},save=(k,v)=>{try{localStorage.setItem('vi.'+k,JSON.stringify(v));return true}catch{return false}};
const known=new Set(H.known||[]),recipes=entries(R).map(([k,r])=>({...r,id:+k})),byOut={};
for(const r of recipes)if(r.out&&r.qty>0)(byOut[r.out]??=[]).push(r);
const primary=Object.fromEntries(entries(P).filter(([k])=>![129,185,356].includes(+k)));
const add=(m,k,v)=>m[k]=(m[k]||0)+v;
const mat=(k,n)=>E(n)+' × '+link(k),materials=m=>entries(m).map(([k,v])=>mat(k,v)).join(' · ');
function source(r){
 const a=[];
 if(r.trainer)a.push('Trainer '+link(r.trainer)+' '+E(r.terms));
 if(r.book)a.push('Learn from '+link(r.book)+' '+(I[r.book]?.src||[]).map(k=>link(k)).join(', '));
 if(r.quest)a.push(link(r.quest));
 if(r.rep)a.push('Standing with '+link(r.rep));
 if(r.spec)a.push('Requires '+link('spell'+r.spec));
 if(r.hint)a.push(E(r.hint));
 if(!a.length)a.push('Acquisition unresolved');
 if(r.cd)a.push('Cooldown '+r.cd+' s');
 if(r.tools?.length)a.push('Tools '+r.tools.map(k=>link(k)).join(', '));
 if(r.focus)a.push('Facility #'+r.focus);
 return a.join(' · ')
}
function grade(r,v){
 const i=v>=r.g?3:v>=Math.ceil((r.g+r.y)/2)?2:v>=r.y?1:0;
 return '<b class="viGrade'+i+'">'+['Orange','Yellow','Green','Gray'][i]+'</b>'
}
let cart=local('cart',[]),owned=local('owned',{}),prices=local('prices',{}),journal=H.journal||local('plans',[]),pending,over={},manual={},route=[],current,craftChoice={},calcId=num(params.get('recipe')),planCost=0;
function storeList(){
 if(!pending||!keys(pending.m).length)return;
 if(cart.length>=40)return alert('Remove a list before adding more.');
 cart.push(pending);if(!save('cart',cart))return alert('Browser storage unavailable.');
 location.href=B+'shopping-list/'
}
async function action(action,value){
 const body=new URLSearchParams({csrf:H.csrf,action,value:JSON.stringify(value)});
 if(body.toString().length>1024)throw Error('Plan too large. Save a shorter segment.');
 const response=await fetch(B+'journal/',{method:'POST',body});
 if(!response.ok)throw Error('Unable to save. Check your session or journal capacity.');
 location.reload()
}
function planPage(s={}){
 const p=num(s.p||app.dataset.p||params.get('p')||keys(H.skills||{})[0]||171);
 if(!P[p])return planPage({p:171});
 const v=H.skills?.[p],start=num(s.start??v?.[0]??params.get('start')??1,1,max);
 const special={0:'No school',...Object.fromEntries(entries(S).filter(([,j])=>j===p).map(([i])=>[i,A['spell'+i]]))};
 const school=s.school||keys(special).find(i=>known.has(+i))||0;
 over=s.over||{};manual=s.manual||{};
 app.innerHTML='<div class="viControls">'+(mode==='guide'?'<input id="vip" type="hidden" value="'+p+'">':select('p','Profession',P,p))+input('start','Base skill',start,max,1)+input('goal','Target',s.goal??params.get('goal')??max,max,1)+select('rank','Current rank',ranks,s.rank??(v?Math.ceil(v[1]/75):Math.ceil(start/75)))+select('rule','Progression',{realm:'Realm',normal:'Standard TBC',custom:'Custom points'},s.rule||'realm')+input('gain','Custom gain',s.gain||1,25,1)+select('strategy','Route',['Beginner','Trainers','Common materials','Avoid reputation','Avoid schools','Gather my own','Manual prices'],s.strategy||0)+input('margin','Reserve %',s.margin??10,100)+select('school','Specialization',special,school)+input('level','Character level',s.level||H.level||rules.level||70,255,1)+select('race','Race',races,s.race||H.race||0)+select('side','Faction',{Alliance:'Alliance',Horde:'Horde',Either:'Either'},s.side||H.side||'Either')+'</div><p>'+btn('reset','Reset')+' '+btn('share','Copy public scenario')+'</p><div id="viresult"></div><div id="vifield"></div>';
 $('p').onchange=()=>planPage({p:+$('p').value});
 for(const el of app.querySelectorAll('.viControls input,.viControls select'))if(el!==$('p'))el.onchange=()=>{over={};compute()};
 compute();field(p)
}
function field(p){
 if(!nodes[p])return;
 $('field').innerHTML='<h3>Gathering records</h3>'+text('find','Zone, resource or yield')+'<div id="visamples"></div>';
 let show=()=>{const matches=nodes[p].filter(([k,n,z,note])=>[n,A[z],note].join(' ').toLowerCase().includes($('find').value.toLowerCase()));
 $('samples').innerHTML='<small>Showing up to 60 of '+matches.length+' records. Open the source for its loot table.</small>'+join(matches.slice(0,60).map(([k,n,z,note,need])=>'<div class="craftLine">'+link(k,n)+' · '+link(z)+(need?' · skill '+need:'')+' · '+E(note)+'</div>'))};
 $('find').oninput=show;show()
}
function compute(){
 const s={over,manual};for(const el of app.querySelectorAll('.viControls input,.viControls select'))s[el.id.slice(2)]=el.value;
 const p=+s.p,start=num(s.start,1,max),goal=num(s.goal,1,max),gather=[182,186,393,356].includes(p),custom=s.rule==='custom',gain=p===356?1:custom?num(s.gain,1,25):s.rule==='normal'?1:(gather?rules.gather:rules.craft)||1;
 $('gain').disabled=!custom||p===356;
 const bonus=rules.bonuses?.[s.race],rank=Math.max(Math.ceil(start/75),+s.rank);
 let msg='<p>'+E(s.side)+' · level '+num(s.level)+' · '+gain+' point(s) per successful increase. '+(bonus?.[0]===p?'Racial bonus +'+bonus[1]+' shown separately. ':'')+'Base skill controls progress. Check faction access before traveling.</p>';
 if(+s.rank<Math.ceil(start/75)&&+s.rank!==0)msg+='Rank adjusted to fit current skill.';
 if(goal<=start){pending=null;$('result').innerHTML='Choose a target above your current skill.';return}
 let training='',fees=0;
 for(let j=+s.rank===0?1:rank+1;j<=Math.ceil(goal/75);j++){
 const t=T[p]?.[j];if(!t)continue;
 let level=/level (\d+)/.exec(t.terms||'');
 training+='<div class="craftLine">'+link('spell'+t.id,ranks[j])+' · '+(t.need?'skill '+t.need+' · ':'')+source(t)+(level&&+level[1]>+s.level?' · level too low':'')+'</div>';fees+=t.cost||0
 }
 const heading='<h3>'+E(P[p])+' · '+start+' → '+goal+'</h3>'+msg+training;
 let at=start,total=0,wins=0,m={},use={},out='',paid=new Set(),unresolved=false;
 route=[];current=s;
 const rs=recipes.filter(r=>r.p===p&&r.g>0&&r.y>0&&r.g>=r.y);
 const eligible=r=>known.has(r.id)||manual[r.id]||r.need&&r.need<=at&&(!r.spec||r.spec===+s.school);
 const chance=(r,v)=>v>=r.g?0:v<=r.y?1:Math.floor(1000*(r.g-v)/(r.g-r.y))/1000;
 function score(r){
 let cost=0;for(const [k,n] of entries(r.m)){
 let i=I[k];cost+=n*(1+i.quality*(s.strategy==='2'?6:1));
 if(s.strategy==='5'&&!i.src.some(a=>/object|creature|zone/.test(a)))cost+=5;
 if(s.strategy==='6')cost+=n*(prices[k]??(i.price?i.price/i.bundle:100000))/100
 }
 return (cost+8)/Math.max(.001,chance(r,at))+(r.cd?300:0)+(known.has(r.id)||manual[r.id]?-15:r.trainer||r.hint?0:s.strategy==='1'?120:15)+(r.rep?(s.strategy==='3'?250:40):0)+(r.spec?(s.strategy==='4'?250:20):0)+(r.qty===0&&r.out?8:0)
 }
 while(at<goal&&route.length<375){
  const cap=Math.max(rank,Math.floor(at/75)+1)*75;
  if(gather){
   const end=Math.min(goal,75*(Math.floor(at/75)+1)),count=Math.ceil((end-at)/gain);
   out+='<p><b>'+at+' → '+end+'</b> · '+count+' successful increases · '+ranks[Math.ceil(end/75)]+'</p>';wins+=count;at=Math.min(cap,at+count*gain);continue
  }
  const pool=rs.filter(r=>r.g>at&&eligible(r)&&chance(r,at)>0).sort((a,b)=>score(a)-score(b)||a.id-b.id);
  const r=pool.find(r=>r.id===+over[at])||pool[0];
  if(!r){out+='<p>No eligible technique at '+at+'. Check your school, known recipes or trainer.</p>';unresolved=true;break}
  const from=at,stop=Math.min(goal,cap,at+18,r.g),initial=chance(r,at);
  let expected=0,steps=0;
  do{
   const prob=chance(r,at);if(!prob)break;
   expected+=1/prob;at=Math.min(cap,at+gain);steps++
  }while(at<stop&&chance(r,at)>=0.5);
  const crafts=Math.ceil(expected);total+=crafts;wins+=steps;
  if(!paid.has(r.id)&&!known.has(r.id)&&!manual[r.id])fees+=r.cost||0;paid.add(r.id);
  for(const [k,n] of entries(r.m)){add(m,k,crafts*n);(use[k]??={})[r.id]=r.n}
  route.push({from,to:at,id:r.id});
  const opts=[r,...pool.filter(a=>a.id!==r.id).slice(0,24)];
  out+='<section class="vistep"><b>'+from+' → '+at+'</b> · '+ranks[Math.ceil(at/75)]+' · '+grade(r,from)+' · '+Math.round(initial*1000)/10+'% at start<select aria-label="Technique at '+from+'" data-swap="'+from+'">'+join(opts.map(o=>'<option value="'+o.id+'">'+E(o.n)+' · '+(o.need||'?')+' / '+o.y+' / '+o.g+'</option>'))+'</select>'+link('spell'+r.id)+' · '+crafts+' crafts for '+steps+' increases · <a href="'+B+'calculator/?recipe='+r.id+'">Calculate</a><p>Per craft · '+materials(r.m)+'</p><small>'+(known.has(r.id)||manual[r.id]?'Known · ':'')+source(r)+'</small><p>'+btn('known',manual[r.id]?'Clear known':'Mark known',r.id)+' '+btn('done','Continue from '+at,at)+'</p></section>'
 }
 planCost=fees;pending={name:P[p]+' '+start+'–'+at,m,use,fees,margin:num(s.margin,0,100)};
 const fieldNote=p===356?'Fishing uses a separate catch counter. Catch totals vary.':'Field gains depend on node difficulty and eligibility. Successful increases are not attempts.';
 const extra=gather?'<p>'+fieldNote+' <a href="'+B+P[p].toLowerCase().replace(" ","-")+'/">Regional guide</a></p>':'<p>Chance declines linearly after yellow to zero at gray. Green marks the approximate midpoint. Options show learning skill / yellow / gray. Estimates round up per step and may overrun a target by a gain. Prices are hints only. Check recipe availability and school restrictions.</p>';
 $('result').innerHTML=heading+'<div class="visum">'+(goal-start)+' points requested · '+wins+' increases'+(gather?'':' · ≈ '+total+' crafts')+' · listed training '+coin(fees)+(unresolved?' · partial plan':'')+'</div>'+extra+
 (H.g&&H.skills[p]?btn('list','List trade publicly',p)+' '+btn('remove','Withdraw listing',p):'')+
 (keys(m).length?'<details><summary>'+keys(m).length+' materials before reserve</summary>'+materials(m)+'</details>'+btn('add','Add plan to shopping list'):'')+
 text('name','Plan name',pending.name)+btn('save','Save plan')+out
}
function calc(){
 let id=R[calcId]?calcId:2330;if(!R[id])id=+keys(R)[0];
 app.innerHTML='<div class="viControls">'+text('find','Search recipes or ID')+select('recipe','Technique',{},id)+input('qty','Desired output',1,10000,1)+select('expand','Components',['Purchase directly','Craft intermediates'],0)+input('sale','Sale per item (copper)',0,99999999)+input('margin','Reserve %',0,100)+'</div><div id="viresult"></div>';
 const filter=()=>{const q=$('find').value.toLowerCase(),hits=recipes.filter(r=>r.n.toLowerCase().includes(q)||String(r.id)===q).sort((a,b)=>a.n.localeCompare(b.n)).slice(0,160);
 if(!q&&!hits.some(r=>r.id===id))hits.unshift({...R[id],id});
 $('recipe').innerHTML=join(hits.map(r=>'<option value="'+r.id+'" '+(r.id===id?'selected':'')+'>'+E(r.n)+' · '+r.id+'</option>'));update()};
 function update(){
  id=+$('recipe').value;const r=R[id];pending=null;
  if(!r){$('result').textContent='No matching recipe.';return}
  const qty=num($('qty').value,1,10000),count=r.qty?Math.ceil(qty/r.qty):qty,prod=count*r.qty,m={},crafts={},extras={},choices={},used={},expand=+$('expand').value;
  let warning='',calls=0;
  function require(k,n,path){
   if(++calls>600||path.length>8||path.includes(k)){warning='Expansion stopped at a repeated or deep ingredient. Remaining components are purchases.';add(m,k,n);return}
   let opts=byOut[k];
   if(!opts||!expand){add(m,k,n);return}
   const pick=craftChoice[k]??opts[0].id,sub=opts.find(o=>o.id===+pick);
   choices[k]='<label>'+E(I[k].n)+'<select data-inter="'+k+'">'+opt({0:'Purchase',...Object.fromEntries(opts.map(o=>[o.id,o.n+' · '+P[o.p]]))},pick)+'</select></label>';
   if(!sub){add(m,k,n);return}
   const need=n-(extras[k]||0),batches=Math.max(0,Math.ceil(need/sub.qty));extras[k]=batches*sub.qty-need;
   if(!batches)return;
   add(crafts,sub.id,batches);
   for(const [j,v] of entries(sub.m))require(j,batches*v,[...path,k])
  }
  for(const [k,n] of entries(r.m))require(k,n*count,r.out?[r.out]:[]);
  let cost=0,missing=0;
  const parts=join(entries(m).map(([k,n])=>{
   used[k]={[id]:r.n};const i=I[k],v=prices[k]??(i.price?Math.ceil(i.price/i.bundle):null);
   if(v==null)missing++;else cost+=prices[k]==null&&i.price?Math.ceil(n/i.bundle)*i.price:v*n;
   return '<div class="craftLine">'+mat(k,n)+' · '+i.src.map(a=>link(a)).join(' · ')+'<label>Unit copper <input type="number" min="0" data-price="'+k+'" value="'+(prices[k]??'')+'" placeholder="'+(i.price?Math.ceil(i.price/i.bundle)+' vendor':'unknown')+'"></label></div>'
  }));
  const sale=prod*num($('sale').value,0,99999999);
  pending={name:r.n+' × '+count,m,use:used,margin:num($('margin').value,0,100),fees:0};
  $('result').innerHTML='<h3>'+link('spell'+id,r.n)+'</h3><p>'+E(P[r.p])+' · skill '+(r.need||'unresolved')+' · '+source(r)+'</p><p>'+count+' crafts · '+(r.out?link(r.out)+' · ':'')+(prod?prod+' base output':'Output variable or non-item. Quantity means crafts.')+'</p><p>Per craft · '+materials(r.m)+'</p>'+join(Object.values(choices))+join(entries(crafts).map(([i,n])=>'<p>'+n+' × '+link('spell'+i,R[i].n)+' · '+source(R[i])+'</p>'))+warning+parts+'<div class="visum">Inputs '+coin(cost)+(missing?' · partial, '+missing+' missing prices':prod?' · break-even '+coin(Math.ceil(cost/prod))+' each · sale '+coin(sale)+' · gross balance '+coin(sale-cost):'')+'</div><p>Before fees and spare stock. Vendor estimates use full bundles. No bonus procs counted.</p>'+btn('add','Add ingredients');
  for(const el of app.querySelectorAll('[data-inter]'))el.onchange=()=>{craftChoice[el.dataset.inter]=+el.value;update()};
  priceEvents(update)
 }
 $('find').oninput=filter;for(const el of app.querySelectorAll('select,input[type=number]'))el.onchange=update;filter()
}
function priceEvents(fn){for(const el of app.querySelectorAll('[data-price]'))el.onchange=()=>{const k=el.dataset.price;if(el.value==='')delete prices[k];else prices[k]=num(el.value,0,99999999);save('prices',prices);fn()}}
let lines=[];
function shopping(){
 let k='item'+num(params.get('item'));
 app.innerHTML='<p>Lists, checked quantities and prices stay in this browser. Add another plan from the <a href="'+B+'ledger/">Ledger</a> or <a href="'+B+'calculator/">calculator</a>.</p>'+(I[k]?'<p>'+link(k)+input('quantity','Quantity',1)+' '+btn('single','Add material',k)+'</p>':'')+'<div id="vicart"></div><div class="viControls">'+input('margin','Override reserve %',0,100)+select('reserve','Reserve',['Per plan','Override all'],0)+select('sort','Order',['Name','Profession / plan','Source','Remaining'],0)+select('hide','Show',['All materials','Outstanding'],0)+'</div><p>'+btn('copy','Copy')+btn('csv','CSV')+btn('print','Print')+btn('clear','Clear acquired')+'</p><div id="viresult"></div>';
 for(const el of app.querySelectorAll('.viControls select,.viControls input'))el.onchange=basket;
 basket()
}
function basket(){
 $('cart').innerHTML=join(cart.map((c,i)=>'<p>'+E(c.name)+' · '+c.margin+'% '+btn('drop','Remove',i)+'</p>'))||'Your shopping list is empty.';
 let m={},use={},from={},fees=0,vendor=0,cost=0,missing=0;
 for(const c of cart){
  fees+=c.fees||0;const margin=+$('reserve').value?num($('margin').value,0,100):c.margin;
  for(const [k,n] of entries(c.m))if(I[k]){
   add(m,k,n*(100+margin));Object.assign(use[k]??={},c.use[k]);(from[k]??=[]).push(c.name)
  }
 }
 lines=entries(m).map(([k,v])=>{
  const i=I[k],n=Math.ceil(v/100),have=num(owned[k]),left=Math.max(0,n-have),source=i.src.map(a=>A[a]).join(', ');
  if(left){if(prices[k]!=null)cost+=left*prices[k];else if(i.price){let v=Math.ceil(left/i.bundle)*i.price;cost+=v;vendor+=v}else missing++}
  return {k,n,have,left,i,source}
 }).sort((a,b)=>[a.i.n.localeCompare(b.i.n),from[a.k][0].localeCompare(from[b.k][0]),a.source.localeCompare(b.source),b.left-a.left][+$('sort').value]).filter(a=>!+$('hide').value||a.left);
 $('result').innerHTML='<div class="visum">Remaining purchases '+coin(cost)+' · vendor portion '+coin(vendor)+' · training '+coin(fees)+' · combined '+coin(cost+fees)+(missing?' · partial, '+missing+' missing prices':'')+'</div><p>Base vendor prices before discounts. Training is summed by plan. Enter manual prices in copper per unit.</p>'+join(lines.map(({k,i,n,have,left})=>{
 const size=Math.max(1,i.size);
 return '<section class="vistep">'+(i.icon?'<img loading="lazy" width="30" alt="" src="/armory/_icons/'+E(i.icon)+'.png"> ':'')+link(k)+' · need '+n+' · owned '+have+' · <b>'+left+' left</b> · '+Math.floor(left/size)+' stacks of '+size+' + '+left%size+'<div class="viControls"><label>Owned<input data-owned="'+k+'" type="number" value="'+have+'" min="0"></label><label>Unit copper<input type="number" min="0" data-price="'+k+'" value="'+(prices[k]??'')+'" placeholder="'+(i.price?Math.ceil(i.price/i.bundle)+' vendor':'unknown')+'"></label>'+btn('check',left?'Acquired':'Undo',k)+'</div><small>'+E(from[k].join(', '))+' · '+entries(use[k]).map(([id,n])=>link('spell'+id,n)).join(' · ')+'</small><p>'+i.src.map(a=>link(a)).join(' · ')+'</p></section>'
 }));
 for(const el of app.querySelectorAll('[data-owned]'))el.onchange=()=>{owned[el.dataset.owned]=num(el.value);save('owned',owned);basket()};
 priceEvents(basket)
}
function pairs(){
 const styles=['Raiding','Dungeon progression','PvP','Solo leveling','Gold-making','Self-sufficient','Guild support','Collection'];
 app.innerHTML='<div class="viControls">'+select('class','Class',['Warrior','Paladin','Hunter','Rogue','Priest','Shaman','Mage','Warlock','Druid'],0)+select('role','Build',['Physical','Caster','Healer','Tank'],0)+select('style','Playstyle',styles,0)+select('pref','Preference',['Balanced','Gathering','Crafting','Economic independence'],0)+input('slots','Primary limit',rules.slots||2,10,1)+'</div><fieldset><legend>Already learned</legend>'+join(entries(primary).map(([p,n])=>'<label><input type="checkbox" value="'+p+'">'+E(n)+'</label>'))+'</fieldset><div id="viresult"></div>';
 function update(){
  let chosen=Array.from(app.querySelectorAll(':checked')).filter(el=>el.type==='checkbox').map(el=>+el.value),slots=num($('slots').value,1,10),pref=+$('pref').value;
  const partner={164:186,186:755,755:186,202:186,171:182,182:171,393:165,165:393,333:197,197:333};
  const pick=[164,164,165,165,197,165,197,197,165][+$('class').value],style=[171,333,202,165,182,186,755,202][+$('style').value],role=[164,197,171,755][+$('role').value];
  let candidates=[...chosen.map(p=>partner[p]),style,pick,role,333,171,755,165,197,164,202];
  if(pref===1)candidates.unshift(182,186,393);
  if(pref===2)candidates=[style,pick,role,333,171,755,165,197,164,202,186,182,393];
  if(pref===3)candidates.unshift(partner[pick],pick);
  let result=[];
  for(let p of candidates)for(let i of pref===2||pref===1?[p]:[p,partner[p]])if(!chosen.includes(i)&&!result.includes(i)&&result.length+chosen.length<slots)result.push(i);
  const reason={164:'Shape plate and weapons from bars.',186:'Supply ore to smiths, engineers and jewelers. Budget time for circuits.',755:'Cut socket upgrades. Prospecting consumes ore.',202:'Build devices and goggles. Many require personal skill.',171:'Brew raid consumables from herbs.',182:'Supply flasks and potions. Harvests depend on local competition.',393:'Turn beast hunts into a hide supply.',165:'Craft leather, mail and drums from hides.',197:'Convert looted cloth into bags and robes.',333:'Disenchant spare equipment and improve gear.'};
  $('result').innerHTML='<h3>'+styles[+$('style').value]+'</h3>'+join(result.map(p=>'<p>'+link('profession'+p,P[p])+' · '+reason[p]+' Partner · '+E(P[partner[p]])+'.</p>'))+(result.length?'':'No open primary slots.')+'<p>Educational choices based on your class, role and supply preferences. Local demand and recipe access vary. Secondary skills use no primary slots.</p>'
 }
 app.onchange=update;update()
}
function journalPage(){
 app.innerHTML='<p>'+(H.csrf?'Private account plans.':'Plans saved in this browser.')+' Reopen a plan to update skill or change recipes.</p>'+join(journal.map((j,i)=>'<div class="craftLine">'+E(j.name)+' '+btn('open','Resume',i)+btn('duplicate','Duplicate',i)+btn('delete','Delete',i)+'</div>'))+'<a href="'+B+'ledger/">Create a plan</a>'
}
async function writePlan(v){
 if(H.csrf)return action('save',v);
 if(journal.length>=50)return alert('Journal full');
 journal.push(v);if(!save('plans',journal))return alert('Storage unavailable.');
 location.href=B+'journal/'
}
async function copy(s){try{await navigator.clipboard.writeText(s);alert('Copied')}catch{prompt('Copy',s)}}
app.onclick=async ev=>{
 const a=ev.target.dataset.act,k=ev.target.dataset.id;if(!a)return;
 try{
 switch(a){
 case 'swap':break;
 case 'reset':planPage({p:current.p,start:1,rank:1,goal:max});break;
 case 'done':planPage({...current,start:+k,rank:Math.max(+current.rank,Math.ceil(+k/75)),over:{}});break;
 case 'known':manual[k]=!manual[k];compute();break;
 case 'share':await copy(location.origin+B+'ledger/?'+new URLSearchParams({p:num(current.p),start:num(current.start),goal:num(current.goal)}));break;
 case 'save':await writePlan({hero:H.g||0,name:$('name').value,plan:current});break;
 case 'list':case 'remove':if(confirm(a==='list'?'Publish this character, profession and skill in the volunteer directory?':'Remove your listing?'))await action(a,{p:+k,hero:H.g});break;
 case 'open':if(H.csrf)location.href=B+'ledger/?resume='+journal[k].id+(journal[k].hero?'&hero='+journal[k].hero:'');else location.href=B+'ledger/?local='+k;break;
 case 'duplicate':await writePlan({...journal[k],name:journal[k].name+' copy'});break;
 case 'delete':if(confirm('Delete this plan?')){if(H.csrf)await action('delete',{id:journal[k].id});else{journal.splice(+k,1);save('plans',journal);journalPage()}}break;
 case 'single':pending={name:I[k].n,m:{[k]:num($('quantity').value,1)},use:{},margin:0};storeList();break;
 case 'add':storeList();break;
 case 'drop':cart.splice(+k,1);save('cart',cart);basket();break;
 case 'check':{let row=lines.find(r=>r.k===k);owned[k]=row.left?row.n:0;save('owned',owned);basket();break}
 case 'clear':if(confirm('Clear all manual owned quantities?')){owned={};save('owned',owned);basket()}break;
 case 'print':window.print();break;
 case 'copy':await copy(lines.map(r=>r.left+' × '+r.i.n).join('\n'));break;
 case 'csv':{let csv='Material,Needed,Owned,Remaining\r\n'+lines.map(r=>'"'+r.i.n.replace(/^[=+@-]/,"'$&").replaceAll('"','""')+'",'+[r.n,r.have,r.left].join(',')).join('\r\n');const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv'}));a.download='shopping.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);break}
 }
 }catch(err){alert(err.message)}
};
app.addEventListener('change',ev=>{if(ev.target.dataset.swap){over[ev.target.dataset.swap]=+ev.target.value;compute()}});
if(mode==='shopping-list')shopping();else if(mode==='calculator')calc();else if(mode==='pairings')pairs();else if(mode==='journal')journalPage();else{
 const j=H.csrf?journal.find(j=>j.id===params.get('resume')):params.has('local')?journal[num(params.get('local'))]:null;
 planPage(j?.plan||{})
}
}catch(e){console.error(e);app.textContent='This workshop could not load its recipe records. Reload or use the encyclopedia links.'}
})();
