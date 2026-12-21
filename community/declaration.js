(() => {
  const gate = document.getElementById('proclamation');
  const site = document.getElementById('realm-pages');
  const link = document.getElementById('read-declaration');
  const enter = gate.querySelector('button');
  const cookie = '__Host-fernweh-declaration=v1';
  let reviewing = gate.hasAttribute('data-review'), closing = false;
  function focusGate() {
    gate.scrollTop = 0;
    gate.focus({preventScroll:true});
  }
  function dismiss() {
    if (gate.hidden || closing) return;
    closing = true;
    gate.classList.add('depart');
    setTimeout(() => {
      gate.hidden = true;
      site.inert = false;
      gate.classList.remove('depart');
      closing = false;
      const target = reviewing ? link : document.querySelector('main');
      (target || site).focus({preventScroll:true});
    }, matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 165);
  }
  gate.addEventListener('keydown', event => {
    if (event.key === 'Escape') event.preventDefault();
    if (event.key === 'Tab') {
      event.preventDefault();
      if (document.activeElement === enter && event.shiftKey) focusGate();
      else enter.focus();
    }
  });
  gate.querySelector('form').addEventListener('submit', event => {
    event.preventDefault();
    try { document.cookie = cookie + '; Path=/; Secure; SameSite=Lax'; } catch {}
    dismiss();
  });
  link?.addEventListener('click', event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    reviewing = true;
    site.inert = true;
    gate.hidden = false;
    focusGate();
  });
  function sync() {
    if (reviewing || gate.hidden) return;
    try { if (document.cookie.split(/;\s*/).includes(cookie)) dismiss(); } catch {}
  }
  window.addEventListener('pageshow', sync);
  window.addEventListener('focus', sync);
  document.addEventListener('visibilitychange', sync);
  if (!gate.hidden) focusGate();
})();
