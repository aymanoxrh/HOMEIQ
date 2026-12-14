const clamp01 = (value) => Math.max(0, Math.min(1, value));
const lerp = (from, to, amount) => from + (to - from) * amount;
const fmt = (value, digits = 1) => value === null || value === undefined || Number.isNaN(Number(value)) ? '--' : Number(value).toFixed(digits);

function setLed(mesh, online) {
  mesh.material.color.set(online ? 0x123b31 : 0x351b1b);
  mesh.material.emissive.set(online ? 0x2ee59d : 0xff2d2d);
  mesh.material.emissiveIntensity = online ? 1.8 : 0.35;
}

export function createStateSync(refs) {
  const target = { light: 0, heat: 0, door: 0, presence: false, alarm: false, deadline: null };
  const current = { light: 0, heat: 0, door: 0, avatar: 0 };
  let lastCountdownSecond = null;
  function apply(state) {
    if (!state) return;
    const devices = state.devices || {};
    const temp = devices.temp_room || {};
    const motion = devices.mvt_couloir || {};
    const door = devices.door_entree || {};
    const heating = devices.heating_room || {};
    const light = devices.room_light || {};
    target.light = light.state === 'ON' ? 1 : 0;
    target.heat = heating.state === 'ON' ? 1 : 0;
    target.door = door.door === 'open' ? 1 : 0;
    target.presence = motion.presence === true;
    target.deadline = door.door === 'open' && door.auto_close ? door.auto_close_deadline : null;
    const alertText = String(state.alert?.message || '').toUpperCase();
    target.alarm = Boolean(state.alert?.active && (state.alert.level === 'critical' || alertText.includes('INTRUSION')))
      || (state.mode === 'absence' && door.door === 'open');
    setLed(refs.tempLed, Boolean(temp.online));
    setLed(refs.motionLed, Boolean(motion.online));
    setLed(refs.doorLed, Boolean(door.online));
    setLed(refs.radiatorLed, Boolean(heating.online));
    setLed(refs.lampLed, Boolean(light.online));
    refs.tempBadge.userData.setText(`${fmt(temp.temperature)} °C\n${fmt(temp.humidity)} % · ${fmt(temp.co2, 0)} ppm`);
  }
  function tick(time, delta) {
    const fast = 1 - Math.exp(-delta * 7);
    const slow = 1 - Math.exp(-delta * 3.2);
    current.light = lerp(current.light, target.light, fast);
    current.heat = lerp(current.heat, target.heat, slow);
    current.door = lerp(current.door, target.door, 1 - Math.exp(-delta * 4.2));
    current.avatar = lerp(current.avatar, target.presence ? 1 : 0, slow);
    refs.lampLight.intensity = 46 * current.light;
    refs.bulbMaterial.emissiveIntensity = 0.1 + 2.8 * current.light;
    refs.ambient.intensity = 0.16 + 0.42 * current.light;
    refs.sun.intensity = 0.42 + 0.95 * current.light;
    refs.radiatorMaterial.emissiveIntensity = 1.55 * current.heat;
    refs.heatLight.intensity = 15 * current.heat;
    refs.heatParticles.material.opacity = 0.72 * current.heat;
    refs.heatParticles.visible = current.heat > 0.03;
    if (refs.heatParticles.visible) {
      const positions = refs.heatParticles.geometry.attributes.position;
      for (let i = 0; i < positions.count; i += 1) {
        let y = positions.getY(i) + delta * (0.42 + (i % 7) * 0.035) * current.heat;
        if (y > 2.85) y = 0.55;
        positions.setY(i, y);
        positions.setX(i, positions.getX(i) + Math.sin(time * 2.2 + i) * delta * 0.035);
      }
      positions.needsUpdate = true;
    }
    refs.doorHinge.rotation.y = -1.62 * current.door;
    const pulse = 0.5 + 0.5 * Math.sin(time * 5.2);
    refs.radarMaterial.opacity = target.presence ? 0.16 + pulse * 0.2 : 0.045;
    refs.radar.scale.setScalar(target.presence ? 0.94 + pulse * 0.12 : 1);
    refs.avatar.visible = current.avatar > 0.02;
    refs.avatar.traverse((child) => { if (child.material?.transparent) child.material.opacity = clamp01(current.avatar); });
    if (refs.avatar.visible) {
      const walk = Math.sin(time * 0.62);
      refs.avatar.position.z = walk * 2.45;
      refs.avatar.position.y = Math.abs(Math.sin(time * 7)) * 0.045;
      refs.avatar.rotation.y = Math.cos(time * 0.62) >= 0 ? 0 : Math.PI;
      const swing = Math.sin(time * 7) * 0.62;
      refs.avatarParts.armL.rotation.x = swing;
      refs.avatarParts.armR.rotation.x = -swing;
      refs.avatarParts.legL.rotation.x = -swing;
      refs.avatarParts.legR.rotation.x = swing;
    }
    const flash = target.alarm && Math.sin(time * 11) > -0.15;
    refs.alarmLight.intensity = flash ? 70 : 0;
    refs.beaconMaterial.emissiveIntensity = flash ? 3.2 : target.alarm ? 0.35 : 0.08;
    const remaining = target.deadline ? Math.max(0, Math.ceil((new Date(target.deadline).getTime() - Date.now()) / 1000)) : null;
    const showCountdown = remaining !== null && target.door > 0.5;
    refs.countdownRing.visible = showCountdown;
    refs.countdownBadge.visible = showCountdown;
    if (showCountdown) {
      refs.countdownRing.rotation.z = -time * 1.8;
      refs.countdownRing.scale.setScalar(0.72 + (remaining / 10) * 0.38);
      if (remaining !== lastCountdownSecond) {
        lastCountdownSecond = remaining;
        refs.countdownBadge.userData.setText(`${remaining} s`, '#ffb454');
      }
    } else lastCountdownSecond = null;
    return target;
  }
  return { apply, tick, target };
}
