(() => {
  const panel = document.querySelector('.equipment');
  if (!panel || !HTMLElement.prototype.showPopover) return;
  let active, timer;
  function place() {
    if (!active) return;
    const {tip, slot} = active;
    const rect = slot.getBoundingClientRect();
    const width = document.documentElement.clientWidth;
    const height = window.innerHeight;
    const w = tip.offsetWidth, h = tip.offsetHeight;
    const x = rect.right + w + 10 < width ? rect.right + 4 :
      rect.left > w + 10 ? rect.left - w - 4 : (width - w) / 2;
    tip.style.inset = 'auto';
    tip.style.margin = '0';
    tip.style.left = Math.max(4, Math.min(width - w - 4, x)) + 'px';
    tip.style.top = Math.max(4, Math.min(height - h - 4, rect.top)) + 'px';
  }
  function closeLater() {
    clearTimeout(timer);
    timer = setTimeout(() => {
      if (active && !active.pinned && !active.tip.matches(':hover,:focus-within') &&
          !active.slot.matches(':hover,:focus-visible')) active.tip.hidePopover();
    }, 200);
  }
  for (const slot of panel.querySelectorAll('.slot')) {
    const tip = slot.nextElementSibling;
    function open(pin) {
      clearTimeout(timer);
      if (active?.tip === tip) {
        active.pinned ||= pin;
        return;
      }
      if (active) active.tip.hidePopover();
      active = {slot, tip, pinned: pin};
      tip.showPopover();
      tip.scrollTop = 0;
      place();
    }
    tip.addEventListener('beforetoggle', e => {
      if (e.newState === 'closed' && active?.tip === tip) active = null;
    });
    slot.addEventListener('pointerenter', e => {
      if (e.pointerType === 'mouse' && !active?.pinned) open(false);
    });
    slot.addEventListener('focus', () => {
      if (slot.matches(':focus-visible')) open(false);
    });
    slot.addEventListener('click', e => {
      e.preventDefault();
      if (active?.tip === tip && active.pinned) tip.hidePopover();
      else open(true);
    });
    for (const node of [slot, tip]) {
      node.addEventListener('pointerleave', closeLater);
      node.addEventListener('focusout', () => {
        if (active?.tip === tip) active.pinned = false;
        closeLater();
      });
    }
    tip.addEventListener('pointerenter', () => clearTimeout(timer));
  }
  window.addEventListener('resize', place);
  window.addEventListener('scroll', place, {passive:true});
})();
