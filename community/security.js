(() => {
  for (const button of document.querySelectorAll('.pass7 button')) {
    const field = document.getElementById(button.getAttribute('aria-controls'));
    button.hidden = false;
    button.addEventListener('click', () => {
      const show = field.type === 'password';
      field.type = show ? 'text' : 'password';
      button.textContent = show ? 'Hide' : 'Show';
      button.setAttribute('aria-label', button.textContent + ' ' + field.labels[0].textContent.toLowerCase());
    });
  }
})();
