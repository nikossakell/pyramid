/* ---------- sound ---------- */
let AC = null, MUTE = false;
function snd(k) {
  if (MUTE) return; try {
    AC = AC || new (window.AudioContext || window.webkitAudioContext)(); if (AC.state === 'suspended') AC.resume();
    const n = AC.currentTime, tone = (ty, a, b, d, v, w) => { const o = AC.createOscillator(), g = AC.createGain(); o.type = ty; o.frequency.setValueAtTime(a, n + (w || 0)); o.frequency.exponentialRampToValueAtTime(b, n + (w || 0) + d); g.gain.setValueAtTime(v, n + (w || 0)); g.gain.exponentialRampToValueAtTime(0.001, n + (w || 0) + d); o.connect(g); g.connect(AC.destination); o.start(n + (w || 0)); o.stop(n + (w || 0) + d + 0.02); };
    const noise = (d, v, f) => { const b = AC.createBuffer(1, AC.sampleRate * d, AC.sampleRate), q = b.getChannelData(0); for (let i = 0; i < q.length; i++) q[i] = (Math.random() * 2 - 1) * (1 - i / q.length); const s = AC.createBufferSource(), l = AC.createBiquadFilter(), g = AC.createGain(); l.type = 'lowpass'; l.frequency.value = f; g.gain.value = v; s.buffer = b; s.connect(l); l.connect(g); g.connect(AC.destination); s.start(); };
    if (k === 'place') { tone('sine', 260, 130, 0.12, 0.2); noise(0.06, 0.15, 1200); }
    if (k === 'shot') tone('triangle', 420, 240, 0.07, 0.05);
    if (k === 'hit') tone('square', 170, 90, 0.05, 0.035);
    if (k === 'die') { tone('sawtooth', 240, 60, 0.18, 0.07); noise(0.12, 0.12, 700); }
    if (k === 'ice') { tone('sine', 1250, 1750, 0.09, 0.1); tone('sine', 1900, 2300, 0.09, 0.06, 0.05); }
    if (k === 'snap' || k === 'save') { noise(0.07, 0.4, 2500); tone('square', 150, 70, 0.1, 0.12, 0.02); }
    if (k === 'boom') { noise(0.4, 0.5, 500); tone('sine', 130, 35, 0.35, 0.3); }
    if (k === 'roll') tone('sine', 70, 110, 0.9, 0.16);
    if (k === 'thud' || k === 'eaten') { tone('sine', 150, 55, 0.14, 0.2); }
    if (k === 'up') { tone('triangle', 440, 440, 0.09, 0.1); tone('triangle', 660, 660, 0.14, 0.1, 0.09); }
    if (k === 'whoosh') noise(0.3, 0.12, 1600);
    if (k === 'spew') tone('sawtooth', 90, 200, 0.35, 0.08);
    if (k === 'door') { noise(0.18, 0.5, 260); tone('sine', 85, 40, 0.25, 0.35); }
    if (k === 'win') { noise(0.1, 0.2, 900); [523, 659, 784].forEach((f, i) => tone('triangle', f, f, 0.22, 0.12, 0.15 + i * 0.12)); }
    if (k === 'lose') { tone('sawtooth', 220, 70, 0.7, 0.1); }
  } catch (x) { MUTE = true; }
}

