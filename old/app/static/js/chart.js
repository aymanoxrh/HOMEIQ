window.HomeIQChart = (() => {
  const configs = {
    temperature: { label: 'Température', unit: ' °C', color: '#5ee0b8', digits: 1 },
    humidity: { label: 'Humidité', unit: ' %', color: '#72c8ff', digits: 1 },
    co2: { label: 'CO₂', unit: ' ppm', color: '#ffb454', digits: 0 },
  };
  let points = [];
  let metric = 'temperature';
  function setPoints(next) { points = Array.isArray(next) ? next : []; draw(); }
  function setMetric(next) { if (configs[next]) metric = next; draw(); }
  function draw() {
    const canvas = document.getElementById('historyChart');
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const ratio = window.devicePixelRatio || 1;
    canvas.width = Math.max(320, Math.floor(rect.width * ratio));
    canvas.height = Math.max(220, Math.floor(rect.height * ratio));
    const ctx = canvas.getContext('2d');
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    const width = rect.width;
    const height = rect.height;
    const pad = { left: 58, right: 18, top: 22, bottom: 38 };
    const config = configs[metric];
    const values = points.map((point) => Number(point[metric])).filter(Number.isFinite);
    ctx.clearRect(0, 0, width, height);
    ctx.font = '12px Avenir Next, Segoe UI, sans-serif';
    if (!values.length) {
      ctx.fillStyle = '#9fb8b0';
      ctx.textAlign = 'center';
      ctx.fillText('Aucune mesure historique pour le moment.', width / 2, height / 2);
      return;
    }
    let min = Math.min(...values);
    let max = Math.max(...values);
    if (min === max) { min -= 1; max += 1; }
    const margin = (max - min) * 0.12;
    min -= margin; max += margin;
    const plotWidth = width - pad.left - pad.right;
    const plotHeight = height - pad.top - pad.bottom;
    const x = (index) => pad.left + (values.length === 1 ? plotWidth / 2 : (index / (values.length - 1)) * plotWidth);
    const y = (value) => pad.top + ((max - value) / (max - min)) * plotHeight;
    ctx.strokeStyle = 'rgba(255,255,255,.09)';
    ctx.fillStyle = '#9fb8b0';
    ctx.lineWidth = 1;
    for (let i = 0; i <= 4; i += 1) {
      const value = min + ((max - min) * i) / 4;
      const yy = y(value);
      ctx.beginPath(); ctx.moveTo(pad.left, yy); ctx.lineTo(width - pad.right, yy); ctx.stroke();
      ctx.textAlign = 'right';
      ctx.fillText(`${value.toFixed(config.digits)}${config.unit}`, pad.left - 8, yy + 4);
    }
    const validPoints = points.filter((point) => Number.isFinite(Number(point[metric])));
    ctx.beginPath();
    validPoints.forEach((point, index) => {
      const xx = x(index); const yy = y(Number(point[metric]));
      if (index === 0) ctx.moveTo(xx, yy); else ctx.lineTo(xx, yy);
    });
    ctx.strokeStyle = config.color; ctx.lineWidth = 2.5; ctx.lineJoin = 'round'; ctx.lineCap = 'round'; ctx.stroke();
    ctx.lineTo(x(validPoints.length - 1), height - pad.bottom);
    ctx.lineTo(x(0), height - pad.bottom); ctx.closePath();
    ctx.fillStyle = `${config.color}22`; ctx.fill();
    const last = validPoints[validPoints.length - 1];
    ctx.beginPath(); ctx.arc(x(validPoints.length - 1), y(Number(last[metric])), 4.5, 0, Math.PI * 2);
    ctx.fillStyle = config.color; ctx.fill();
    ctx.fillStyle = '#9fb8b0'; ctx.textAlign = 'left';
    ctx.fillText(formatTime(validPoints[0].timestamp), pad.left, height - 12);
    ctx.textAlign = 'right';
    ctx.fillText(formatTime(last.timestamp), width - pad.right, height - 12);
    ctx.textAlign = 'left'; ctx.fillStyle = config.color;
    ctx.fillText(`${config.label} · dernière valeur ${Number(last[metric]).toFixed(config.digits)}${config.unit}`, pad.left, 14);
  }
  function formatTime(value) {
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? '' : date.toLocaleString('fr-FR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });
  }
  return { setPoints, setMetric, draw };
})();
