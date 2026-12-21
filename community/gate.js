(() => {
  const button = document.querySelector('.showpass');
  const field = document.getElementById('gate-password');
  button.hidden = false;
  button.addEventListener('click', () => {
    const show = field.type === 'password';
    field.type = show ? 'text' : 'password';
    button.setAttribute('aria-label', show ? 'Hide password' : 'Show password');
  });
})();
