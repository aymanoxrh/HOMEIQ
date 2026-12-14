window.HomeIQApi = (() => {
  async function request(path, options = {}) {
    const response = await fetch(path, {
      headers: { 'Content-Type': 'application/json' },
      ...options,
    });
    let data = {};
    try { data = await response.json(); } catch (_) { data = {}; }
    if (!response.ok) {
      if (response.status === 401 && window.location.pathname !== '/login') {
        window.location.href = '/login';
      }
      throw new Error(data.detail || `Erreur ${response.status}`);
    }
    return data;
  }
  return {
    get: (path) => request(path),
    post: (path, body = {}) => request(path, { method: 'POST', body: JSON.stringify(body) }),
  };
})();
