/*ENGINE*/
const W = 390, H = 456, X0 = 62, CW = 62, TOP = 44, RH = 100;
const cx = (c) => X0 + c * CW + CW / 2, fy = (r) => TOP + (r + 1) * RH;
const CARD = {
  yogurt: { n: 'Γιαούρτι', cost: 50, cd: 5, hp: 6, up: 75, s: 'Βγάζει παγάκια' },
  reb: { n: 'Ρεβίθια', cost: 100, cd: 4, hp: 6, up: 100, s: 'Ρίχνουν στο ράφι τους' },
  feta: { n: 'Φέτα', cost: 50, cd: 12, hp: 40, up: 50, s: 'Φράζει τον δρόμο' },
  onion: { n: 'Κρεμμύδι', cost: 75, cd: 7, hp: 8, up: 75, s: 'Τους κάνει να κλαίνε και αργούν' },
  rodi: { n: 'Ρόδι', cost: 125, cd: 18, hp: 99, s: 'Σκάει και παίρνει ό,τι έχει γύρω' },
  octo: { n: 'Χταπόδι', cost: 200, cd: 10, hp: 8, up: 125, s: 'Ρίχνει μελάνι σε 3 ράφια' },
  melon: { n: 'Καρπούζι', cost: 125, cd: 16, hp: 99, s: 'Κυλάει και τους παίρνει σβάρνα' },
};
const KEYS = Object.keys(CARD);
const FOE = {
  mold: { hp: 7, sp: 12, bite: 1.6 },
  foil: { hp: 16, sp: 12, bite: 1.6 },
  smell: { hp: 5, sp: 25, bite: 1.2 },
  tiny: { hp: 3, sp: 15, bite: 1 },
  boss: { hp: 90, sp: 8.6, bite: 7 },
};
const NIGHT = [
  { dur: 62, lanes: [1, 2], deck: ['reb', 'yogurt', 'feta'], w: '5m 15m 23m 30m 37m 42m 47m 50m 53m' },
  { dur: 105, lanes: [0, 1, 2, 3], deck: ['yogurt', 'reb', 'feta', 'onion', 'rodi'], w: '9m 20m 29m 36s 42m 47m 53f 57s 62m 66m 70f 73s 77m 80m 82f 85s 87m 89m 91f 94s' },
  { dur: 135, lanes: [0, 1, 2, 3], deck: ['yogurt', 'reb', 'feta', 'onion', 'octo'], w: '10m 21m 30s 38m 45f 51m 56s 61m 66f 71m 75s 80m 86b 93m 99s 104m 109f 114m 119s 124m' },
];
const TYPE = { m: 'mold', f: 'foil', s: 'smell', b: 'boss' };
function mk(n, deck, o) {
  o = o || {};
  const N = NIGHT[n], q = N.w.split(' ').map((x) => ({ t: parseFloat(x), k: TYPE[x.slice(-1)] }));
  return { n, deck, dur: N.dur, lanes: N.lanes, q, t: 0, clock: 0, held: n === 0, ice: n === 0 ? 100 : (o.ice || 150), sp: o.sp || 1, u: [], e: [], s: [], c: [], cds: {}, lids: 3, tcd: 0, drop: 3, last: -1, state: 'play', ev: [], id: 1 };
}
const at = (G, c, r) => G.u.find((u) => u.c === c && u.r === r);
function can(G, k) { return G.ice >= CARD[k].cost && !(G.cds[k] > 0); }
function place(G, k, c, r) {
  if (!can(G, k) || c < 0 || c > 4 || G.lanes.indexOf(r) < 0 || at(G, c, r)) return false;
  G.ice -= CARD[k].cost; G.cds[k] = CARD[k].cd; G.held = false;
  G.u.push({ id: G.id++, k, c, r, hp: CARD[k].hp, mx: CARD[k].hp, cd: k === 'yogurt' ? 6 : 0.5, lv: 1, born: G.t, act: -9, hit: -9 });
  G.ev.push({ k: 'place', x: cx(c), y: fy(r) });
  return true;
}
function up(G, u) {
  const p = CARD[u.k].up; if (!p || u.lv > 1 || G.ice < p) return false;
  G.ice -= p; u.lv = 2; u.born = G.t;
  if (u.k === 'feta') u.mx = 75;
  u.hp = u.mx; G.ev.push({ k: 'up', x: cx(u.c), y: fy(u.r) }); return true;
}
function foe(G, k, r, x) { const f = FOE[k]; const e = { id: G.id++, k, r, x: x === undefined ? 408 : x, hp: f.hp, mx: f.hp, born: G.t, hit: -9, cry: -9, hop: 0, spew: 5, eat: false }; G.e.push(e); return e; }
function hurt(G, e, d) { if (e.hp <= 0) return; e.hp -= d; e.hit = G.t; if (e.hp <= 0) G.ev.push({ k: 'die', f: e.k, x: e.x, y: fy(e.r) }); }
function cube(G, x, y, to) { G.c.push({ id: G.id++, x, y, to, t: 0 }); }
function grab(G, c) { if (c.got) return; c.got = 1; G.ice += 25; G.ev.push({ k: 'ice', x: c.x, y: c.y }); }
function trap(G, e) {
  if (G.tcd > 0 || e.hp <= 0) return false;
  G.tcd = 22; G.ev.push({ k: 'snap', x: e.x, y: fy(e.r), r: e.r });
  if (e.k === 'boss') hurt(G, e, 26); else { e.hp = 0; e.gone = 1; }
  return true;
}
function step(G, dt) {
  if (G.state !== 'play') return;
  G.t += dt;
  for (const k in G.cds) if (G.cds[k] > 0) G.cds[k] -= dt;
  if (G.tcd > 0) G.tcd -= dt;
  if (!G.held) G.clock += dt;
  if (!G.held) { G.drop -= dt; if (G.drop <= 0) { G.drop = G.n ? 5 : 6; const r = G.lanes[Math.floor(Math.random() * G.lanes.length)]; cube(G, X0 + 20 + Math.random() * 270, -14, fy(r) - 16); } }
  while (G.q.length && G.q[0].t <= G.clock) {
    const q = G.q.shift(); let r, i = 0;
    do { r = G.lanes[Math.floor(Math.random() * G.lanes.length)]; } while (r === G.last && i++ < 3);
    if (q.k === 'boss') r = Math.random() < 0.5 ? 1 : 2;
    const own = G.n === 0 && G.q.length > 6 && G.u.find((u) => u.k === 'reb'); if (own) r = own.r;
    G.last = r; foe(G, q.k, r); G.ev.push({ k: 'come', f: q.k });
  }
  for (const c of G.c) { c.t += dt; if (c.y < c.to) c.y = Math.min(c.to, c.y + 95 * dt); }
  G.c = G.c.filter((c) => !c.got && c.t < 13);
  for (const u of G.u) {
    const x = cx(u.c); u.cd -= dt;
    if (u.k === 'yogurt' && u.cd <= 0) { u.cd = u.lv > 1 ? 5.5 : 10; u.act = G.t; cube(G, x + 14, fy(u.r) - 50, fy(u.r) - 16); }
    if (u.k === 'reb') {
      const see = G.e.some((e) => e.r === u.r && e.hp > 0 && e.x > x && e.x < 392);
      if (u.b2 !== undefined && u.b2 > 0) { u.b2 -= dt; if (u.b2 <= 0) { G.s.push({ k: 'reb', r: u.r, x: x + 20, y: fy(u.r) - 38, d: 1 }); u.act = G.t; } }
      if (see && u.cd <= 0) { u.cd = 1.3; u.act = G.t; G.s.push({ k: 'reb', r: u.r, x: x + 20, y: fy(u.r) - 38, d: 1 }); if (u.lv > 1) u.b2 = 0.18; G.ev.push({ k: 'shot' }); }
    }
    if (u.k === 'octo') {
      const rs = [u.r - 1, u.r, u.r + 1].filter((r) => G.lanes.indexOf(r) >= 0);
      if (u.cd <= 0 && G.e.some((e) => rs.indexOf(e.r) >= 0 && e.hp > 0 && e.x > x && e.x < 392)) { u.cd = u.lv > 1 ? 0.95 : 1.6; u.act = G.t; rs.forEach((r) => G.s.push({ k: 'ink', r, x: x + 12, y: fy(u.r) - 34, d: 1 })); G.ev.push({ k: 'shot' }); }
    }
    if (u.k === 'onion') { const far = CW * (u.lv > 1 ? 3 : 1.9); for (const e of G.e) if (e.r === u.r && e.x > x - 20 && e.x < x + far) { e.cry = G.t; e.hp > 0 && (e.tick = (e.tick || 0) + dt) > 1 && (e.tick = 0, hurt(G, e, 0.5)); } }
    if (u.k === 'rodi' && G.t - u.born > 0.9) {
      u.hp = 0; u.gone = 1; G.ev.push({ k: 'boom', x, y: fy(u.r) - 30 });
      for (const e of G.e) if (Math.abs(e.r - u.r) <= 1 && Math.abs(e.x - x) < CW * 1.65) hurt(G, e, 22);
    }
    if (u.k === 'melon' && G.t - u.born > 0.45) { u.hp = 0; u.gone = 1; G.s.push({ k: 'melon', r: u.r, x, y: fy(u.r) - 25, d: 14, h: {} }); G.ev.push({ k: 'roll' }); }
  }
  for (const s of G.s) {
    s.x += (s.k === 'melon' ? 165 : 210) * dt;
    const ty = fy(s.r) - (s.k === 'melon' ? 25 : 34); if (s.k === 'ink') s.y += (ty - s.y) * Math.min(1, dt * 9);
    for (const e of G.e) {
      if (e.r !== s.r || e.hp <= 0 || s.dead) continue;
      const w = e.k === 'boss' ? 34 : 18;
      if (s.x > e.x - w && s.x < e.x + w) {
        if (s.k === 'melon') { if (!s.h[e.id]) { s.h[e.id] = 1; hurt(G, e, s.d); if (e.k === 'boss') { s.dead = 1; G.ev.push({ k: 'boom', x: s.x, y: s.y }); } else { e.x += 34; G.ev.push({ k: 'thud', x: s.x, y: s.y }); } } }
        else { s.dead = 1; hurt(G, e, s.d); G.ev.push({ k: 'hit', x: s.x, y: s.y, c: s.k }); }
      }
    }
  }
  G.s = G.s.filter((s) => !s.dead && s.x < 420);
  for (const e of G.e) {
    if (e.hp <= 0) continue;
    const f = FOE[e.k], slow = G.t - e.cry < 0.3 ? (e.k === 'boss' ? 0.65 : 0.42) : 1, w = e.k === 'boss' ? 34 : 18;
    const b = G.u.find((u) => u.r === e.r && u.hp > 0 && u.k !== 'melon' && u.k !== 'rodi' && u.id !== e.over && e.x - w < cx(u.c) + 24 && e.x > cx(u.c) - 12);
    e.eat = false;
    if (b && e.k === 'smell' && !e.over) { e.over = b.id; e.hop = 1; G.ev.push({ k: 'whoosh' }); }
    else if (b) { e.eat = true; b.hp -= f.bite * dt; b.hit = G.t; if (b.hp <= 0) G.ev.push({ k: 'eaten', x: cx(b.c), y: fy(b.r) }); }
    else e.x -= f.sp * (e.hop > 0 ? 3 : 1) * slow * G.sp * dt;
    if (e.hop > 0) e.hop -= dt;
    if (e.k === 'boss') { e.spew -= dt; if (e.spew <= 0 && e.x < 370) { e.spew = 8; e.sp0 = G.t; [e.r - 1, e.r + 1].forEach((r) => { if (G.lanes.indexOf(r) >= 0) foe(G, 'tiny', r, e.x - 8); }); G.ev.push({ k: 'spew', x: e.x, y: fy(e.r) - 60 }); } }
    if (e.x < 44) {
      if (e.k !== 'boss' && G.lids > 0) { G.lids--; e.hp = 0; e.gone = 1; G.ev.push({ k: 'save', x: 40, y: fy(e.r), r: e.r }); }
      else { G.state = 'lose'; G.why = e.k; G.ev.push({ k: 'lose' }); return; }
    }
  }
  G.e = G.e.filter((e) => e.hp > 0); G.u = G.u.filter((u) => u.hp > 0);
  if (G.clock >= G.dur) { G.state = 'win'; G.ev.push({ k: 'win' }); }
}
