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
