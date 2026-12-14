(() => {
  const api = window.HomeIQApi;
  const chart = window.HomeIQChart;
  const $ = (id) => document.getElementById(id);
  let homeState = null;
  let historyPoints = [];
  let toastTimer = null;
  let reconnectTimer = null;
  let pingTimer = null;
  window.homeState = null;
  const number = (value, digits = 1) => value === null || value === undefined || Number.isNaN(Number(value)) ? '--' : Number(value).toFixed(digits);
  const dateTime = (value) => {
    if (!value) return '—';
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? '—' : date.toLocaleString('fr-FR');
  };
  function toast(message, isError = false) {
    const element = $('toast');
    element.textContent = message;
    element.className = isError ? 'toast error' : 'toast';
    element.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { element.hidden = true; }, 3600);
  }
  function setBadge(id, online, onlineText = 'Online', offlineText = 'Offline') {
    const element = $(id);
    element.textContent = online ? onlineText : offlineText;
    element.className = `badge ${online ? 'online' : 'offline'}`;
  }
  function renderEvents(events) {
    const list = $('eventsList');
    list.replaceChildren();
    if (!events || !events.length) {
      const item = document.createElement('li');
      item.className = 'empty'; item.textContent = 'Aucun événement enregistré pour le moment.';
      list.append(item); return;
    }
    events.slice(0, 50).forEach((event) => {
      const item = document.createElement('li');
      const time = document.createElement('time'); time.textContent = dateTime(event.timestamp);
      const level = document.createElement('span'); level.className = `event-level ${event.level || 'info'}`; level.textContent = event.level || 'info';
      const message = document.createElement('span'); message.textContent = event.message || '';
      item.append(time, level, message); list.append(item);
    });
  }
  function appendLivePoint(temp) {
    if (!temp || !temp.last_seen || temp.temperature === null) return;
    const last = historyPoints[historyPoints.length - 1];
    if (last && last.timestamp === temp.last_seen) return;
    historyPoints.push({ timestamp: temp.last_seen, temperature: temp.temperature, humidity: temp.humidity, co2: temp.co2 });
    historyPoints = historyPoints.slice(-2000);
    chart.setPoints(historyPoints);
    $('historyMeta').textContent = `${historyPoints.length} mesure(s) · dernières 24 h · SQLite`;
  }
  function updateCountdown() {
    const door = homeState?.devices?.door_entree;
    const wrap = $('countdownWrap');
    if (!door || door.door !== 'open' || !door.auto_close || !door.auto_close_deadline) { wrap.hidden = true; return; }
    const remaining = Math.max(0, Math.ceil((new Date(door.auto_close_deadline).getTime() - Date.now()) / 1000));
    wrap.hidden = false;
    $('countdownText').textContent = `${remaining} s`;
    $('countdownBar').style.width = `${Math.min(100, (remaining / 10) * 100)}%`;
  }
  function render(state) {
    homeState = state;
    window.homeState = state;
    window.dispatchEvent(new CustomEvent('homeiq:state', { detail: state }));
    const devices = state.devices || {};
    const temp = devices.temp_room || {};
    const motion = devices.mvt_couloir || {};
    const door = devices.door_entree || {};
    const heating = devices.heating_room || {};
    const light = devices.room_light || {};
    setBadge('mqttBadge', Boolean(state.mqtt_connected), 'MQTT connecté', 'MQTT déconnecté');
    $('modeLabel').textContent = state.mode === 'absence' ? 'Absence' : 'Maison';
    $('updatedAt').textContent = dateTime(state.updated_at);
    $('tempValue').textContent = number(temp.temperature);
    $('humidityValue').textContent = number(temp.humidity);
    $('co2Value').textContent = number(temp.co2, 0);
    $('tempFact').textContent = `${number(temp.temperature)} °C`;
    $('humidityFact').textContent = `${number(temp.humidity)} %`;
    $('co2Fact').textContent = `${number(temp.co2, 0)} ppm`;
    $('tempLast').textContent = dateTime(temp.last_seen);
    $('heatingSummary').textContent = heating.state === 'ON' ? 'Chauffage actif : la température du salon remonte.' : heating.state === 'OFF' ? 'Chauffage arrêté : Node-RED surveille les seuils.' : 'Chauffage en attente d’état.';
    setBadge('tempBadge', Boolean(temp.online));
    setBadge('motionBadge', Boolean(motion.online));
    setBadge('doorBadge', Boolean(door.online));
    setBadge('heatingBadge', Boolean(heating.online));
    setBadge('lightBadge', Boolean(light.online));
    const presenceText = motion.presence === true ? 'Présence' : motion.presence === false ? 'Aucune présence' : 'En attente';
    $('motionState').textContent = presenceText;
    $('motionSummary').textContent = presenceText;
    $('motionLast').textContent = dateTime(motion.last_seen);
    $('motionCard').classList.toggle('present', motion.presence === true);
    const doorText = door.door === 'open' ? 'Ouverte' : door.door === 'closed' ? 'Fermée' : 'Inconnue';
    $('doorState').textContent = doorText;
    $('doorSummary').textContent = doorText;
    $('doorLast').textContent = dateTime(door.last_seen);
    $('autoCloseToggle').checked = Boolean(door.auto_close);
    $('doorOpenBtn').classList.toggle('active', door.door === 'open');
    $('doorCloseBtn').classList.toggle('active', door.door === 'closed');
    $('heatingState').textContent = heating.state || '—';
    $('lightState').textContent = light.state || '—';
    $('heatingOnBtn').classList.toggle('active', heating.state === 'ON');
    $('heatingOffBtn').classList.toggle('active', heating.state === 'OFF');
    $('lightOnBtn').classList.toggle('active', light.state === 'ON');
    $('lightOffBtn').classList.toggle('active', light.state === 'OFF');
    const absence = state.mode === 'absence';
    $('modePresenceBtn').classList.toggle('active', !absence);
    $('modeAbsenceBtn').classList.toggle('active', absence);
    $('securityBadge').textContent = absence ? 'Absence' : 'Maison';
    $('securityBadge').className = `badge ${absence ? 'offline' : 'online'}`;
    $('securityDescription').textContent = absence ? 'Mode absence : une ouverture de porte déclenche une alerte critique INTRUSION.' : 'Mode maison : les automatisations de présence sont actives.';
    if (document.activeElement !== $('tempLow')) $('tempLow').value = state.settings?.temp_low ?? 19;
    if (document.activeElement !== $('tempHigh')) $('tempHigh').value = state.settings?.temp_high ?? 22;
    document.querySelectorAll('.command').forEach((element) => { element.disabled = !state.mqtt_connected; });
    const alert = state.alert || {};
    $('alertBanner').hidden = !alert.active;
    if (alert.active) {
      $('alertTitle').textContent = String(alert.message || '').toUpperCase().includes('INTRUSION') ? 'INTRUSION!' : alert.level === 'critical' ? 'Alerte critique' : 'Alerte';
      $('alertMessage').textContent = alert.message || '';
      $('alertTime').textContent = dateTime(alert.timestamp);
    }
    renderEvents(state.recent_events || []);
    appendLivePoint(temp);
    updateCountdown();
  }
  async function command(path, body, success) {
    try { await api.post(path, body); toast(success); }
    catch (error) { toast(error.message, true); }
  }
  async function loadHistory() {
    try {
      const data = await api.get('/api/history?hours=24&limit=2000');
      historyPoints = data.points || [];
      chart.setPoints(historyPoints);
      $('historyMeta').textContent = `${historyPoints.length} mesure(s) · dernières 24 h · SQLite`;
    } catch (error) { $('historyMeta').textContent = error.message; }
  }
  async function loadEvents() {
    try { const data = await api.get('/api/events?limit=100'); renderEvents(data.events || []); }
    catch (error) { toast(error.message, true); }
  }
  function connectWebSocket() {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const socket = new WebSocket(`${protocol}//${window.location.host}/ws`);
    socket.addEventListener('open', () => {
      setBadge('wsBadge', true, 'Temps réel connecté', 'Temps réel déconnecté');
      clearInterval(pingTimer);
      pingTimer = setInterval(() => { if (socket.readyState === WebSocket.OPEN) socket.send('ping'); }, 25000);
    });
    socket.addEventListener('message', (event) => {
      if (event.data === 'pong') return;
      try { const payload = JSON.parse(event.data); if (payload.homeState) render(payload.homeState); } catch (_) {}
    });
    socket.addEventListener('close', (event) => {
      setBadge('wsBadge', false, 'Temps réel connecté', 'Temps réel déconnecté');
      clearInterval(pingTimer);
      if (event.code === 4401) { window.location.href = '/login'; return; }
      clearTimeout(reconnectTimer); reconnectTimer = setTimeout(connectWebSocket, 2500);
    });
    socket.addEventListener('error', () => socket.close());
  }
  document.querySelectorAll('.control-btn').forEach((button) => button.addEventListener('click', () => command(`/api/controls/${button.dataset.control}`, { state: button.dataset.state }, `Commande ${button.dataset.state} envoyée.`)));
  document.querySelectorAll('.mode-btn').forEach((button) => button.addEventListener('click', () => command('/api/mode', { mode: button.dataset.mode }, button.dataset.mode === 'absence' ? 'Mode absence envoyé à Node-RED.' : 'Mode maison envoyé à Node-RED.')));
  document.querySelectorAll('.metric-btn').forEach((button) => button.addEventListener('click', () => { document.querySelectorAll('.metric-btn').forEach((item) => item.classList.toggle('active', item === button)); chart.setMetric(button.dataset.metric); }));
  $('simulateMotionBtn').addEventListener('click', () => command('/api/motion/simulate', {}, 'Présence simulée dans le couloir.'));
  $('doorOpenBtn').addEventListener('click', () => command('/api/door', { door: 'open' }, 'Commande d’ouverture envoyée.'));
  $('doorCloseBtn').addEventListener('click', () => command('/api/door', { door: 'closed' }, 'Commande de fermeture envoyée.'));
  $('autoCloseToggle').addEventListener('change', (event) => command('/api/door', { auto_close: event.target.checked }, event.target.checked ? 'Fermeture automatique activée.' : 'Fermeture automatique désactivée.'));
  $('thresholdForm').addEventListener('submit', (event) => { event.preventDefault(); command('/api/settings', { temp_low: Number($('tempLow').value), temp_high: Number($('tempHigh').value) }, 'Seuils envoyés à Node-RED.'); });
  $('ackAlertBtn').addEventListener('click', () => command('/api/alerts/acknowledge', {}, 'Alerte acquittée.'));
  $('refreshHistoryBtn').addEventListener('click', loadHistory);
  $('refreshEventsBtn').addEventListener('click', loadEvents);
  $('logoutBtn').addEventListener('click', async () => { try { await api.post('/api/logout'); } finally { window.location.href = '/login'; } });
  window.HomeIQDashboard = { command, getState: () => homeState };
  window.addEventListener('resize', () => chart.draw());
  setInterval(updateCountdown, 250);
  (async () => {
    await loadHistory();
    try { const data = await api.get('/api/state'); render(data.homeState); } catch (error) { toast(error.message, true); }
    connectWebSocket();
  })();
})();
