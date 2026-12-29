(() => {
  const panel = document.querySelector('.rw');
  if (panel && panel.querySelector('time')) {
    const b=document.createElement('button');
    b.type='button';
    b.textContent='Show my local time';
    let local=false;
    b.onclick=()=>{
      local=!local;
      for(const el of panel.querySelectorAll('time[datetime]')){
        if(!el.dataset.utc)el.dataset.utc=el.textContent;
        el.textContent=local?new Date(el.dateTime).toLocaleString(undefined,{dateStyle:'medium',timeStyle:'long'}):el.dataset.utc;
      }
      b.textContent=local?'Show UTC':'Show my local time';
    };
    panel.querySelector('nav')?.after(b);
  }
  const clocks = document.querySelectorAll('[data-uptime]');
  if (!clocks.length) return;
  const pad = n => String(n).padStart(2, '0');
  let sample = performance.now();
  let age = Number(clocks[0].dataset.uptime);
  let busy = false;
  function tick() {
    const delta = (performance.now() - sample) / 1000;
    if (delta>30) {
      for (const el of document.querySelectorAll('[data-realm]')) {
        if(el.dataset.realm==='state') el.textContent='Stale';
        else if(el.dataset.realm!=='checked')el.textContent='—';
      }
    }
    const s = Math.floor(age + delta);
    const value = age < 0 || delta > 30 ? 'Unavailable' :
      Math.floor(s / 86400) + 'd ' + pad(Math.floor(s / 3600) % 24) + ':' +
      pad(Math.floor(s / 60) % 60) + ':' + pad(s % 60);
    for (const clock of clocks) {
      if (clock.textContent !== value) clock.textContent = value;
    }
  }
  async function sync() {
    if (busy || document.hidden) return;
    busy = true;
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 7000);
    try {
      const response = await fetch('/realmstatus/live/', {
        cache: 'no-store', credentials: 'omit', signal: controller.signal
      });
      if (!response.ok) return;
      const data = await response.json();
      if (!Number.isInteger(data.seconds)) return;
      const now = performance.now();
      if (age < 0 || data.seconds < 0 ||
          Math.abs(age + (now - sample) / 1000 - data.seconds) > 1) {
        age = data.seconds;
      } else {
        age += (now - sample) / 1000;
      }
      sample = now;
      for (const node of document.querySelectorAll('[data-realm]')) {
        const value = data[node.dataset.realm];
        if (typeof value === 'string') node.textContent = value;
        if (node.hasAttribute("data-state") && typeof value === "string") node.dataset.state = value;
      }
      tick();
    } catch {
      // The clock expires after 30 seconds without a confirmed sample.
    } finally {
      clearTimeout(timeout);
      busy = false;
    }
  }
  tick();
  setInterval(tick, 1000);
  setInterval(sync, 10000);
  document.addEventListener('visibilitychange', sync);
  window.addEventListener('pageshow', e => { if (e.persisted) sync(); });
})();
