(() => {
  const form = document.getElementById('loginForm');
  const error = document.getElementById('loginError');
  const submit = document.getElementById('loginSubmit');
  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    error.hidden = true;
    submit.disabled = true;
    submit.textContent = 'Connexion…';
    try {
      await window.HomeIQApi.post('/api/login', {
        username: document.getElementById('username').value.trim(),
        password: document.getElementById('password').value,
      });
      window.location.href = '/';
    } catch (err) {
      error.textContent = err.message;
      error.hidden = false;
      submit.disabled = false;
      submit.textContent = 'Se connecter';
    }
  });
})();
