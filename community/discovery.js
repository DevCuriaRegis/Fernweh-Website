(() => {
  const form = document.querySelector('.find7');
  if (form) {
    const kind = form.elements.kind;
    const sort = form.elements.sort;
    const orders = {characters:['name','level','class','guild'], guilds:['name','members','founded'], arena:['name','rating','bracket']};
    function update() {
      for (const box of form.querySelectorAll('[data-for]')) {
        const enabled = box.dataset.for.split(' ').includes(kind.value);
        box.hidden = !enabled;
        for (const field of box.querySelectorAll('input,select')) field.disabled = !enabled;
      }
      const current = sort.value;
      sort.replaceChildren(...orders[kind.value].map(k => new Option(k[0].toUpperCase()+k.slice(1), k, false, k===current)));
    }
    kind.addEventListener('change', update);
    window.addEventListener('pageshow', update);
    update();
  }
  const copy = document.querySelector('[data-copy]');
  if (copy) copy.addEventListener('click', async () => {
    const status = copy.nextElementSibling;
    try {
      await navigator.clipboard.writeText(copy.dataset.copy);
      status.textContent = 'Link copied';
    } catch {
      const input = document.createElement('input');
      input.readOnly = true;
      input.value = copy.dataset.copy;
      input.setAttribute('aria-label','Profile link');
      status.replaceChildren(input);
      input.select();
    }
  });
})();
(()=>{
  for(const btn of document.querySelectorAll('[data-build]')){
    btn.addEventListener('click',async()=>{
      const value=new URL(btn.dataset.build,location.origin).href;
      try{await navigator.clipboard.writeText(value);btn.nextElementSibling.textContent='Build link copied';}
      catch{const field=document.createElement('input');field.readOnly=true;field.value=value;field.setAttribute('aria-label','Build link');btn.nextElementSibling.replaceChildren(field);field.select();}
    });
  }
  document.querySelectorAll('.find7 input[name=q],input[data-suggest]').forEach((input,index)=>{
    const list=document.createElement('datalist');
    list.id='armory-suggestions-'+index;
    input.setAttribute('list',list.id); input.after(list);
    let timer,request;
    function suggest(){
      clearTimeout(timer);if(request)request.abort();list.replaceChildren();
      const q=input.value.trim(), kind=input.form.elements.kind?.value||'characters';
      if(q.length<2)return;
      timer=setTimeout(async()=>{
        request=new AbortController();
        try{
          const response=await fetch('/armory/_suggest/?'+new URLSearchParams({kind,q}),{signal:request.signal});
          const labels=await response.json();
          if(input.value.trim()===q)list.replaceChildren(...labels.map(x=>new Option(x,x)));
        }catch{}
      },270);
    }
    input.addEventListener('input',suggest);
    input.form.elements.kind?.addEventListener('change',suggest);
  });
})();
