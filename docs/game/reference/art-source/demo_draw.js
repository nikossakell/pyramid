/* ---------- drawing ---------- */
const O = '#0B1230', PC = {};
const P = (c, d, f, lw) => { const p = PC[d] || (PC[d] = new Path2D(d)); if (f) { c.fillStyle = f; c.fill(p); } if (lw !== 0) { c.strokeStyle = O; c.lineWidth = lw || 3.5; c.stroke(p); } };
const LN = (c, d, col, lw) => { const p = PC[d] || (PC[d] = new Path2D(d)); c.strokeStyle = col; c.lineWidth = lw; c.stroke(p); };
const E = (c, x, y, a, b, f, lw) => { c.beginPath(); c.ellipse(x, y, a, b, 0, 0, 6.2832); if (f) { c.fillStyle = f; c.fill(); } if (lw) { c.strokeStyle = O; c.lineWidth = lw; c.stroke(); } };
const RR = (c, x, y, w, h, r, f, lw) => { c.beginPath(); c.roundRect(x, y, w, h, r); if (f) { c.fillStyle = f; c.fill(); } if (lw) { c.strokeStyle = O; c.lineWidth = lw; c.stroke(); } };
const mix = (a, b, t) => { const p = (h, i) => parseInt(h.substr(i, 2), 16); return 'rgb(' + [1, 3, 5].map((i) => Math.round(p(a, i) + (p(b, i) - p(a, i)) * t)).join(',') + ')'; };
function eyes(c, x, y, g, m) {
  [-1, 1].forEach((s) => {
    const ex = x + s * g;
    if (m === 'flat') { LN2(c, ex - 4, y, ex + 4, y, 3); return; }
    if (m === 'happy') { c.beginPath(); c.arc(ex, y + 2, 4, 3.4, 6.0); c.strokeStyle = O; c.lineWidth = 3; c.stroke(); return; }
    E(c, ex, y, 3.2, 4.4, O); E(c, ex + 1, y - 1.6, 1.2, 1.2, '#fff');
    if (m === 'angry') LN2(c, ex - 5, y - 8 + (s < 0 ? 0 : 4), ex + 5, y - 8 + (s < 0 ? 4 : 0), 3);
    if (m === 'half') LN2(c, ex - 4, y - 4, ex + 4, y - 4, 3);
  });
}
const LN2 = (c, a, b, d, e, w, col) => { c.beginPath(); c.moveTo(a, b); c.lineTo(d, e); c.strokeStyle = col || O; c.lineWidth = w; c.stroke(); };
const band = (c, y, w) => { RR(c, -w, y, w * 2, 8, 3, '#FF5A1F', 3); };
const FOOD = {
  yogurt(c, t, a, lv) {
    const k = Math.max(0, 1 - a * 2.5);
    c.save(); c.translate(0, -46); c.rotate(-0.15 - k * 0.7); P(c, 'M-20 0 Q-8 -16 16 -13 Q24 -12 22 -3 Z', '#B9C8E6'); c.restore();
    P(c, 'M-21 -44 L21 -44 L16 -1 Q0 3 -16 -1 Z', '#FFFFFF');
    P(c, 'M-17.9 -18 Q0 -13.5 17.9 -18 L16 -1 Q0 3 -16 -1 Z', '#4F7BE8', 0); P(c, 'M-21 -44 L21 -44 L16 -1 Q0 3 -16 -1 Z', null, 3.5);
    RR(c, -24, -49, 48, 9, 4.5, '#FFFFFF', 3.5);
    eyes(c, 1, -30, 8, k > 0 ? 'happy' : 'dot'); LN(c, 'M-2 -23 q3 3 6 0', O, 2.5);
    if (lv > 1) band(c, -14, 18);
  },
  reb(c, t, a, lv) {
    const k = Math.max(0, 1 - a * 5);
    c.save(); c.translate(-k * 5, 0); c.scale(1 + k * 0.08, 1 - k * 0.06);
    [[-12, -47], [0, -51], [12, -47], [-6, -43], [7, -43]].forEach((p) => { E(c, p[0], p[1], 7.5, 7, '#EBC57A', 3); });
    P(c, 'M-20 -42 L-20 -4 Q0 4 20 -4 L20 -42 Q0 -35 -20 -42 Z', '#C9D3E2');
    P(c, 'M-20 -33 Q0 -26 20 -33 L20 -9 Q0 -2 -20 -9 Z', '#F08A24', 0);
    LN(c, 'M-20 -33 Q0 -26 20 -33 M-20 -9 Q0 -2 20 -9', O, 2.5); P(c, 'M-20 -42 L-20 -4 Q0 4 20 -4 L20 -42 Q0 -35 -20 -42 Z', null, 3.5);
    eyes(c, 5, -20, 7, 'angry'); E(c, 6, -11, 3 + k * 2, 2.4 + k * 2, O);
    c.restore(); if (lv > 1) band(c, -34, 21);
  },
  feta(c, t, a, lv, h) {
    const d = h > 0.66 ? 0 : h > 0.33 ? 1 : 2;
    const top = ['M-24 -44 L-10 -55 L26 -51 L24 -40 Z', 'M-24 -44 L-10 -55 L10 -53 L12 -44 L24 -36 L6 -40 Z', 'M-24 -34 L-12 -42 L4 -38 L2 -28 L18 -24 L4 -26 Z'][d];
    const fr = ['M-24 -44 L24 -40 L24 -1 L-24 -1 Z', 'M-24 -44 L6 -41 L10 -33 L24 -35 L20 -22 L24 -14 L24 -1 L-24 -1 Z', 'M-24 -34 L-8 -31 L0 -25 L16 -23 L12 -12 L20 -8 L24 -1 L-24 -1 Z'][d];
    P(c, top, '#FFFFFF'); P(c, fr, '#EDF1F7');
    [[-15, -8, 3], [13, -8, 2.5], [-17, -27, 2]].forEach((p) => E(c, p[0], p[1], p[2], p[2], '#C5CEDD'));
    eyes(c, d === 2 ? -4 : 0, d === 2 ? -17 : -24, 9, d === 2 ? 'dot' : 'flat'); LN2(c, -5, d === 2 ? -9 : -14, 5, d === 2 ? -9 : -14, 2.5);
    if (lv > 1) band(c, d === 2 ? -29 : -37, 23);
  },
  onion(c, t, a, lv) {
    const w = Math.sin(t * 3) * 2;
    c.save(); c.translate(0, -40); c.rotate(w * 0.03); P(c, 'M-4 0 Q-10 -14 -14 -19 Q-4 -16 0 -8 Q2 -20 10 -23 Q8 -10 5 0 Z', '#7DBB5A'); c.restore();
    P(c, 'M0 -46 Q8 -38 18 -31 Q28 -20 20 -8 Q12 1 0 1 Q-12 1 -20 -8 Q-28 -20 -18 -31 Q-8 -38 0 -46 Z', '#B45AA0');
    LN(c, 'M-2 -40 Q-16 -24 -12 -3 M4 -40 Q16 -26 14 -4', '#8A3B7C', 2.5);
    eyes(c, 2, -20, 7, 'half'); LN(c, 'M-3 -10 q5 -3 10 0', O, 2.5);
    if (lv > 1) band(c, -33, 17);
  },
  rodi(c, t, a, lv, h, f) {
    const s = 1 + (f || 0) * 0.35 + (f ? Math.sin(t * 40) * 0.04 : 0); c.save(); c.scale(s, s);
    P(c, 'M-9 -40 L-13 -53 L-4 -47 L0 -56 L5 -47 L13 -53 L9 -40 Z', '#E8622C');
    E(c, 0, -21, 23, 21, '#D42F45', 3.5); P(c, 'M10 -34 Q20 -28 17 -14 Q8 -16 10 -34 Z', '#FFD9DE', 2.5);
    [[13, -28], [15, -21], [12, -20]].forEach((p) => E(c, p[0], p[1], 2.2, 2.2, '#A3162E'));
    eyes(c, -5, -21, 7, 'angry'); LN2(c, -9, -10, 0, -10, 2.5); c.restore();
  },
  octo(c, t, a, lv) {
    const k = Math.max(0, 1 - a * 4);
    [-20, -11, 0, 11, 20].forEach((x, i) => { const w = Math.sin(t * 4 + i) * 4; c.lineCap = 'round'; const q = new Path2D('M' + x * 0.5 + ' -18 Q' + (x + w) + ' -10 ' + (x * 1.15 + w) + ' -3'); c.strokeStyle = O; c.lineWidth = 12; c.stroke(q); c.strokeStyle = '#E0709C'; c.lineWidth = 6.5; c.stroke(q); });
    c.save(); c.translate(0, -16); c.scale(1 + k * 0.12, 1 - k * 0.1);
    P(c, 'M-17 0 Q-24 -42 0 -42 Q24 -42 17 0 Q0 6 -17 0 Z', '#E0709C'); E(c, -9, -30, 4, 3, '#F3A6C3'); E(c, -13, -22, 2.5, 2, '#F3A6C3');
    eyes(c, 3, -16, 7, 'half'); E(c, 5, -6, 3 + k * 3, 2.5 + k * 3, O); if (lv > 1) band(c, -32, 17); c.restore();
  },
  melon(c, t, a, lv, h, f, rot) {
    c.save(); c.translate(0, -25); c.rotate(rot || 0); E(c, 0, 0, 24, 24, '#3F9A4B', 0);
    LN(c, 'M-12.6 -17.4 Q-4 0 -12.6 17.4 M0 -21.5 Q8 0 0 21.5 M12.6 -17.4 Q20 0 12.6 17.4', '#1F6432', 5); E(c, 0, 0, 24, 24, null, 3.5);
    eyes(c, -1, -3, 8, 'happy'); LN(c, 'M-7 6 q6 6 12 0', O, 2.5); c.restore();
  },
};
function fuzz(c, r, col, t, n) { c.beginPath(); for (let i = 0; i <= n * 2; i++) { const a = i / (n * 2) * 6.2832, q = (i % 2 ? r * 1.0 : r * 1.2) + Math.sin(t * 5 + i * 1.7) * 0.8; c.lineTo(Math.cos(a) * q, Math.sin(a) * q * 0.94); } c.closePath(); c.fillStyle = col; c.fill(); c.strokeStyle = O; c.lineWidth = 3.5; c.lineJoin = 'round'; c.stroke(); }
const badEye = (c, x, y, r, cry) => { E(c, x, y, r, r, '#FFF7D6', 3); E(c, x - r * 0.35, y + (cry ? -1 : 0.5), r * 0.42, r * 0.5, O); };
const BAD = {
  mold(c, t, e) {
    c.save(); c.translate(0, -23); fuzz(c, e.k === 'tiny' ? 14 : 20, '#6FA84F', t, 11);
    if (e.k === 'tiny') { badEye(c, -4, -2, 5.5); LN2(c, -8, 6, 1, 6, 2.5); c.restore(); return; }
    E(c, 9, 8, 5, 4, '#4E8537'); E(c, 12, -9, 3.5, 3, '#4E8537'); badEye(c, -9, -5, 7, e.cryN); badEye(c, 5, -7, 5, e.cryN);
    const o = e.eat ? 3 + Math.abs(Math.sin(t * 9)) * 5 : 3; c.beginPath(); c.ellipse(-6, 9, 8, o, 0, 0, 6.2832); c.fillStyle = O; c.fill();
    P(c, 'M-11 ' + (9 - o + 1) + ' l3 4 l3 -4 z', '#FFF7D6', 0);
    c.restore();
  },
  foil(c, t, e) {
    BAD.mold(c, t, e);
    if (e.hp > 7) { c.save(); c.translate(1, -37); c.rotate(0.12); P(c, 'M-20 3 L-12 -9 L-6 -12 L-1 -29 L5 -13 L12 -9 L20 1 L8 5 L-2 2 L-10 6 Z', '#CDD6E3'); LN(c, 'M-8 -2 L-1 -20 L6 -4 M-13 -2 L-4 -10', '#8F9DB4', 2); c.restore(); }
  },
  smell(c, t, e) {
    c.save(); c.translate(0, -30 - Math.sin(t * 4) * 4); c.globalAlpha *= 0.9;
    const w = Math.sin(t * 6) * 4; const p = new Path2D('M-14 4 Q-18 -20 2 -20 Q20 -20 18 0 Q16 10 26 ' + (12 + w) + ' Q14 ' + (22 - w) + ' 6 12 Q2 22 -6 ' + (22 + w) + ' Q-4 12 -14 4 Z');
    c.fillStyle = '#D5CF5A'; c.fill(p); c.strokeStyle = O; c.lineWidth = 3.5; c.stroke(p);
    E(c, -6, -5, 5, 5, '#FFF7D6', 2.5); E(c, 7, -5, 5, 5, '#FFF7D6', 2.5); E(c, -8, -4, 2, 2.4, O); E(c, 5, -4, 2, 2.4, O); LN2(c, -12, -9, -1, -8, 3.5); LN2(c, 2, -8, 13, -9, 3.5); LN(c, 'M-5 6 q5 -4 9 0', O, 2.5);
    c.restore(); LN(c, 'M24 -34 q6 -5 0 -10 M32 -26 q6 -5 0 -10', '#D5CF5A', 3);
  },
  boss(c, t, e) {
    const o = Math.max(0, 1 - (t - (e.sp0 || -9)) * 1.4), b = Math.sin(t * 2.4) * 0.04;
    P(c, 'M-37 -52 L37 -52 L32 -3 Q0 4 -32 -3 Z', '#C9BE8C'); P(c, 'M-35 -36 Q-18 -30 0 -36 Q18 -42 35.5 -36 L32 -4 Q0 3 -32 -4 Z', '#6E8F3C', 0); P(c, 'M-37 -52 L37 -52 L32 -3 Q0 4 -32 -3 Z', null, 4);
    badEye(c, -15, -24, 9, e.cryN); badEye(c, 7, -26, 6.5, e.cryN); const m = e.eat ? 4 + Math.abs(Math.sin(t * 7)) * 5 : 3; E(c, -8, -8, 13, m, O);
    c.save(); c.translate(24, -24); c.rotate(-0.12); RR(c, -13, -8, 27, 15, 2, '#F6F0DC', 2.5); c.fillStyle = O; c.font = '700 10px "Fira Sans",sans-serif'; c.textAlign = 'center'; c.fillText('ΑΥΓ', 0.5, 3.5); c.restore();
    c.save(); c.translate(38, -54); c.rotate(o * 0.7 + b); P(c, 'M-82 0 Q-76 -14 -38 -15 Q0 -14 4 0 Z', '#A9573A', 4); RR(c, -84, -5, 90, 11, 5, '#A9573A', 4); c.restore();
    P(c, 'M-30 -50 q-1 14 4 15 q5 -1 4 -15 z', '#8DB54B', 3);
  },
};
BAD.tiny = BAD.mold;
function TAP(c, s, lid, face) {
  c.save(); c.scale(s, s); c.translate(-100, -178);
  if (lid) RR(c, 38, 80, 124, 18, 9, '#1A2350');
  RR(c, 32, 84, 136, 92, 24, '#E8ECF6', 7); RR(c, 46, 98, 9, 42, 4.5, '#FFFFFF');
  E(c, 62, 146, 9, 5, '#F7B5A5'); E(c, 138, 146, 9, 5, '#F7B5A5');
  if (face === 'yum') { LN(c, 'M71 131 q9 -12 18 0 M111 131 q9 -12 18 0', O, 6); E(c, 100, 149, 7, 6, O); }
  else if (face === 'dizzy') { LN(c, 'M73 122 l14 14 M87 122 l-14 14 M113 122 l14 14 M127 122 l-14 14', O, 5); LN(c, 'M92 152 q4 -5 8 0 q4 5 8 0', O, 4); }
  else { E(c, 85, 128, 8, 11, O); E(c, 88, 123, 3, 3, '#fff'); E(c, 125, 128, 8, 11, O); E(c, 128, 123, 3, 3, '#fff'); LN(c, 'M99 148 q6 5 12 0', O, 4); }
  c.translate(30, 88); c.rotate(-lid * 0.8); c.translate(-30, -88);
  RR(c, 84, 56, 32, 12, 6, '#FF5A1F', 6); RR(c, 18, 76, 16, 28, 6, '#FF5A1F', 6); RR(c, 166, 76, 16, 28, 6, '#FF5A1F', 6); RR(c, 24, 64, 152, 26, 13, '#FF5A1F', 7); RR(c, 40, 70, 40, 5, 2.5, '#FFB08F');
  c.restore();
}
