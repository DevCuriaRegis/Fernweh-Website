(()=>{
 const root=document.getElementById('lineage');
 if(!root)return;
 const group=k=>Array.from(root.querySelectorAll('[data-'+k+']'));
 const races=group('race'),classes=group('class'),sides=group('side');
 const output=root.querySelector('output'), links=root.querySelector('.rbDest');
 let side='',race='',job='';
 const belongs=r=>!side||r.dataset.faction===side;
 const fits=(r,k)=>!k||r.dataset.jobs.split(' ').includes(k);
 const mark=(b,selected,ok)=>{
   b.setAttribute('aria-pressed',String(selected));
   b.disabled=!ok;
   b.title=b.textContent+(ok?'':' · Unavailable with this selection');
 };
 function render(){
   const current=races.find(r=>r.dataset.race===race);
   const choices=races.filter(r=>belongs(r)&&fits(r,job));
   const jobs=classes.filter(c=>races.some(r=>belongs(r)&&(!current||current===r)&&fits(r,c.dataset.class)));
   sides.forEach(b=>mark(b,b.dataset.side===side,true));
   races.forEach(b=>mark(b,b===current,choices.includes(b)));
   classes.forEach(b=>mark(b,b.dataset.class===job,jobs.includes(b)));
   const names=list=>list.map(b=>b.textContent).join(', ');
   output.textContent=current&&job?current.textContent+' · '+classes.find(b=>b.dataset.class===job).textContent+' is playable.':current?current.textContent+' can play '+names(jobs)+'.':job?'Compatible races · '+names(choices):choices.length+' races · '+jobs.length+' classes';
   links.replaceChildren();
   function link(label,url){
     const a=document.createElement('a');a.href=url;a.textContent=label;links.append(a)
   }
   if(race)link(current.textContent+' guide','/guide/races/'+race+'/');
   if(job){
     link(classes.find(b=>b.dataset.class===job).textContent+' guide','/guide/classes/'+job+'/');
     link('Talent Calculator','/guide/talents/#'+job+'.70.0.0.0')
   }
 }
 for(const b of sides)b.onclick=()=>{side=b.dataset.side;if(!races.some(r=>belongs(r)&&race===r.dataset.race))race='';render()};
 for(const b of races)b.onclick=()=>{race=race===b.dataset.race?'':b.dataset.race;render()};
 for(const b of classes)b.onclick=()=>{job=job===b.dataset.class?'':b.dataset.class;render()};
 root.querySelector('#clearRace').onclick=()=>{side=race=job='';render()};
 render();root.hidden=false
})();
