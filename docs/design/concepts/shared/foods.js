/* PYRAMID concepts · shared food illustrations and food-group pictograms.
   One flat source drawing per food (viewBox 0 0 120 120). Each direction renders it in its own technique:
   A (Λαϊκή) adds a brush outline to shapes marked .o, B (Άλμπουμ) die-cuts it as a sticker,
   C (Κάναβος) samples it into a cell mosaic. Concept material only, not production assets. */

const FOODS = {
  orange: `
    <circle class="o" cx="60" cy="68" r="40" fill="#F5841F"/>
    <path d="M38 56c4-9 11-14 19-15" stroke="#FFC17A" stroke-width="6" fill="none" stroke-linecap="round"/>
    <circle cx="74" cy="84" r="2.4" fill="#D9690F"/><circle cx="82" cy="72" r="2.4" fill="#D9690F"/><circle cx="66" cy="94" r="2.4" fill="#D9690F"/>
    <path d="M60 30v-9" stroke="#6B3B1F" stroke-width="5" stroke-linecap="round"/>
    <path class="o" d="M62 28C68 13 86 9 98 13C94 27 79 33 62 28Z" fill="#3F9A45"/>`,
  lentils: `
    <path class="o" d="M14 60h92c0 24-20 42-46 42S14 84 14 60Z" fill="#F4F6FA"/>
    <path d="M17 70h86" stroke="#2A5DC8" stroke-width="6"/>
    <ellipse class="o" cx="60" cy="58" rx="44" ry="13" fill="#9A4E22"/>
    <g fill="#C8702F"><ellipse cx="38" cy="55" rx="4" ry="2.6"/><ellipse cx="52" cy="61" rx="4" ry="2.6"/><ellipse cx="66" cy="53" rx="4" ry="2.6"/><ellipse cx="80" cy="60" rx="4" ry="2.6"/><ellipse cx="90" cy="54" rx="4" ry="2.6"/><ellipse cx="28" cy="60" rx="4" ry="2.6"/></g>
    <g fill="#F07A1E"><rect x="44" y="51" width="6" height="5" rx="1.5"/><rect x="72" y="58" width="6" height="5" rx="1.5"/></g>
    <path d="M60 44c-2-8 4-14 10-15" stroke="#3F9A45" stroke-width="4" fill="none" stroke-linecap="round"/>`,
  bread: `
    <path class="o" d="M22 96V52c0-16 14-28 38-28s38 12 38 28v44Z" fill="#C7843A"/>
    <path d="M30 90V54c0-11 11-20 30-20s30 9 30 20v36Z" fill="#F3D59B"/>
    <g fill="#E2B56E"><circle cx="46" cy="58" r="2.5"/><circle cx="62" cy="66" r="2.5"/><circle cx="74" cy="52" r="2.5"/><circle cx="52" cy="78" r="2.5"/><circle cx="72" cy="80" r="2.5"/></g>`,
  salad: `
    <path class="o" d="M10 58h100c0 26-22 44-50 44S10 84 10 58Z" fill="#F4F6FA"/>
    <path d="M13 68h94" stroke="#2A5DC8" stroke-width="6"/>
    <path class="o" d="M22 58c2-12 12-20 22-18 2 10-6 18-22 18Z" fill="#E33B2B"/>
    <path class="o" d="M78 58c0-12 8-20 20-20 2 10-6 20-20 20Z" fill="#E33B2B"/>
    <circle class="o" cx="50" cy="50" r="10" fill="#79B648"/><circle cx="50" cy="50" r="5" fill="#D8EDB4"/>
    <rect class="o" x="56" y="34" width="22" height="18" rx="2" transform="rotate(-10 67 43)" fill="#FFFFFF"/>
    <circle cx="36" cy="46" r="5" fill="#3A2233"/><circle cx="86" cy="46" r="5" fill="#3A2233"/>
    <path d="M58 56c6-6 16-6 20 0" stroke="#9B4C9B" stroke-width="3" fill="none"/>`,
  potatoes: `
    <ellipse class="o" cx="60" cy="74" rx="50" ry="24" fill="#5F6876"/>
    <ellipse cx="60" cy="72" rx="42" ry="18" fill="#8A93A1"/>
    <path class="o" d="M26 70c0-12 14-18 26-12 4 10-14 18-26 12Z" fill="#E7AE45"/>
    <path class="o" d="M52 62c2-14 18-18 28-8 0 12-18 16-28 8Z" fill="#EDBB55"/>
    <path class="o" d="M66 78c4-12 20-14 28-4-2 12-20 12-28 4Z" fill="#E2A23C"/>
    <path class="o" d="M40 80c4-8 16-10 22-2-2 8-16 8-22 2Z" fill="#EDBB55"/>
    <path d="M58 50l6 6M64 48l2 8M70 50l-4 6" stroke="#3F7F3A" stroke-width="2.6" stroke-linecap="round"/>`,
  meatballs: `
    <ellipse class="o" cx="60" cy="78" rx="50" ry="22" fill="#F4F6FA"/>
    <ellipse cx="60" cy="76" rx="38" ry="14" fill="#E4E8EF"/>
    <circle class="o" cx="42" cy="66" r="14" fill="#8C4A2A"/><circle class="o" cx="70" cy="62" r="14" fill="#7E4123"/><circle class="o" cx="58" cy="80" r="14" fill="#93502E"/>
    <g fill="#B66A3E"><circle cx="38" cy="61" r="3"/><circle cx="66" cy="57" r="3"/><circle cx="54" cy="75" r="3"/></g>
    <path d="M82 76c4-4 10-4 12 0" stroke="#3F9A45" stroke-width="4" fill="none" stroke-linecap="round"/>`,
  moussaka: `
    <ellipse class="o" cx="60" cy="92" rx="50" ry="14" fill="#F4F6FA"/>
    <path class="o" d="M24 46l58-10 18 14v38l-58 8-18-14Z" fill="#E7C36A"/>
    <path d="M24 60l58-9 18 13" stroke="#5B2C52" stroke-width="7" fill="none"/>
    <path d="M24 72l58-9 18 13" stroke="#8C4A2A" stroke-width="7" fill="none"/>
    <path class="o" d="M24 46l58-10 18 14-58 9Z" fill="#F4DBA1"/>
    <g fill="#C9822C"><ellipse cx="50" cy="48" rx="5" ry="2.5"/><ellipse cx="70" cy="46" rx="4" ry="2"/><ellipse cx="80" cy="52" rx="5" ry="2.5"/></g>`,
  yogurt: `
    <path class="o" d="M28 44h64l-8 54H36Z" fill="#FFFFFF"/>
    <path d="M31 62h58l-2 14H33Z" fill="#2A5DC8"/>
    <ellipse class="o" cx="60" cy="44" rx="32" ry="9" fill="#FBF8EE"/>
    <path class="o" d="M46 42c0-10 8-16 14-12 6-6 16 0 14 10Z" fill="#FFFDF5"/>
    <path d="M58 32c4 6 2 14-2 22" stroke="#F0AE25" stroke-width="5" fill="none" stroke-linecap="round"/>`,
  sardine: `
    <path class="o" d="M16 62c14-18 42-24 66-12l18-12-4 24 4 24-18-12C58 86 30 80 16 62Z" fill="#9DB4C8"/>
    <path d="M18 60c14-16 40-20 62-10" stroke="#4E6C88" stroke-width="7" fill="none" stroke-linecap="round"/>
    <circle cx="30" cy="60" r="4" fill="#14202E"/><circle cx="31" cy="59" r="1.3" fill="#FFFFFF"/>
    <path d="M44 56v14M50 54v16" stroke="#7F98AF" stroke-width="2"/>
    <path class="o" d="M66 92c6-10 22-12 30-2-8 8-22 8-30 2Z" fill="#F5D33B"/>`,
  banana: `
    <path class="o" d="M20 46c10 34 46 48 80 30 2-4 0-8-4-8-28 12-56 2-68-26-2-4-8-2-8 4Z" fill="#F6CF33"/>
    <path d="M30 52c12 20 36 30 60 22" stroke="#E2B21C" stroke-width="4" fill="none" stroke-linecap="round"/>
    <path d="M20 46l-4-6" stroke="#5A3A1C" stroke-width="5" stroke-linecap="round"/>`,
  tomato: `
    <circle class="o" cx="60" cy="68" r="38" fill="#E33B2B"/>
    <path d="M38 58c4-8 10-12 18-13" stroke="#FF8A7A" stroke-width="6" fill="none" stroke-linecap="round"/>
    <path class="o" d="M60 32l6 8 10-4-4 10 10 4-12 2 0 10-10-8-10 8 0-10-12-2 10-4-4-10 10 4Z" fill="#3F9A45"/>`,
  milk: `
    <path class="o" d="M34 24h52l-6 74H40Z" fill="#E6F0FA"/>
    <path d="M37 46h46l-4 50H41Z" fill="#FFFFFF"/>
    <path d="M37 46c8 4 16-4 23 0s15 4 23 0" stroke="#D3E2F2" stroke-width="3" fill="none"/>`,
  toast: `
    <path class="o" d="M18 92L60 26l42 66Z" fill="#C7843A"/>
    <path d="M28 86L60 36l32 50Z" fill="#F3D59B"/>
    <path class="o" d="M30 70h60l-4 8c-4 6-8-2-12 4s-8 0-12 4-8-2-12 0-8 2-10-6Z" fill="#F6C432"/>`,
  omelette: `
    <ellipse class="o" cx="60" cy="80" rx="50" ry="20" fill="#F4F6FA"/>
    <path class="o" d="M20 76c0-24 18-38 40-38s40 14 40 38Z" fill="#F5C842"/>
    <g fill="#3F9A45"><circle cx="44" cy="60" r="3"/><circle cx="62" cy="52" r="3"/><circle cx="74" cy="64" r="3"/><circle cx="54" cy="68" r="3"/></g>`
};

/* 24px line pictograms for the nine food groups served by GET /food-groups */
const GROUPS = {
  fruit:   { el: 'Φρούτα',            d: '<path d="M12 8c-2-1.5-7-1-7 4.5 0 4 3 8 5 8 1 0 1.3-.5 2-.5s1 .5 2 .5c2 0 5-4 5-8 0-5.5-5-6-7-4.5z"/><path d="M12 8c0-2 1-4 3-5"/>' },
  veg:     { el: 'Λαχανικά',          d: '<path d="M4 20l10-11a3 3 0 0 1 4 4L7 23z" transform="translate(0 -2)"/><path d="M15 7l2-4M16.5 8.5L21 7M15.8 7.6l3-3"/>' },
  legumes: { el: 'Όσπρια',            d: '<path d="M7 4c3 0 4 3 4 5s-1 5-4 5-4-3-4-5 1-5 4-5z"/><path d="M16 10c3 0 4 3 4 5s-1 5-4 5-4-3-4-5 1-5 4-5z"/>' },
  grains:  { el: 'Δημητριακά ολικής', d: '<path d="M12 22V8"/><path d="M12 13c-2-1-4-2-4-4 2 0 4 1 4 4zM12 13c2-1 4-2 4-4-2 0-4 1-4 4zM12 8c-1.5-1-2.5-2-2.5-4 1.5 0 2.5 1 2.5 4zM12 8c1.5-1 2.5-2 2.5-4-1.5 0-2.5 1-2.5 4zM12 18c-2-1-4-2-4-4 2 0 4 1 4 4zM12 18c2-1 4-2 4-4-2 0-4 1-4 4z"/>' },
  dairy:   { el: 'Γαλακτοκομικά',     d: '<path d="M8 2h8v3l2 3v14H6V8l2-3z"/><path d="M6 8h12"/>' },
  fish:    { el: 'Ψάρι',              d: '<path d="M2 7l4 5-4 5"/><path d="M6 12c3-5 8-6 12-4 2 1 3 3 4 4-1 1-2 3-4 4-4 2-9 1-12-4z"/><circle cx="17" cy="11" r="1"/>' },
  nuts:    { el: 'Ξηροί καρποί',      d: '<path d="M12 3c4 4 6 8 6 11a6 6 0 0 1-12 0c0-3 2-7 6-11z"/><path d="M12 8v10"/>' },
  meat:    { el: 'Κρέας',             d: '<path d="M14.5 3.5a6 6 0 0 1 3 10l-3 1-4.5 4.5"/><path d="M14.5 3.5a6 6 0 0 0-6 8l1 2"/><circle cx="7" cy="19" r="2"/><circle cx="5" cy="16" r="1.6"/>' },
  eggs:    { el: 'Αυγά',              d: '<path d="M12 3c4 0 7 6 7 11a7 7 0 0 1-14 0c0-5 3-11 7-11z"/>' }
};

const ICONS = {
  back: '<path d="M15 18l-6-6 6-6"/>', next: '<path d="M9 6l6 6-6 6"/>', down: '<path d="M6 9l6 6 6-6"/>', up: '<path d="M6 15l6-6 6 6"/>',
  close: '<path d="M18 6L6 18M6 6l12 12"/>', plus: '<path d="M12 5v14M5 12h14"/>', search: '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>',
  help: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4"/><path d="M5.6 5.6l3.6 3.6M14.8 14.8l3.6 3.6M18.4 5.6l-3.6 3.6M9.2 14.8l-3.6 3.6"/>',
  today: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  history: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
  chat: '<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z"/>',
  cards: '<rect x="8" y="3" width="12" height="16" rx="2"/><path d="M5 7v12a2 2 0 0 0 2 2h9"/>',
  edit: '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="M13.5 6.5l4 4"/>', trash: '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/>',
  lock: '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>', play: '<path d="M7 4l13 8-13 8z" fill="currentColor"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>', camera: '<path d="M4 8h3l2-3h6l2 3h3v12H4z"/><circle cx="12" cy="13" r="4"/>',
  user: '<circle cx="12" cy="12" r="9"/><path d="M12 7l4 3-1.5 4.5h-5L8 10z"/>', flip: '<path d="M4 9a8 8 0 0 1 14-3l2 2M20 15a8 8 0 0 1-14 3l-2-2"/><path d="M20 4v4h-4M4 20v-4h4"/>',
  sparkle: '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/>'
};

function foodSvg(key, cls = '') {
  return `<svg class="food ${cls}" viewBox="0 0 120 120" aria-hidden="true">${FOODS[key]}</svg>`;
}
function groupSvg(key, size = 16, sw = 2.2) {
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${GROUPS[key].d}</svg>`;
}
function icon(key, size = 22, sw = 2.2) {
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[key]}</svg>`;
}

/* Portion glyph: a heap that grows. size: 1 small, 2 medium, 3 large. No numbers anywhere. */
function heapSvg(size, w = 30) {
  const h = [null, 'M9 19c1-4 3.5-6 6-6s5 2 6 6Z', 'M6 19c1.5-6 5-9 9-9s7.5 3 9 9Z', 'M2.5 19c2-8.5 7-12.5 12.5-12.5S25.5 10.5 27.5 19Z'][size];
  return `<svg width="${w}" height="${w * 0.7}" viewBox="0 0 30 21" aria-hidden="true"><path d="${h}" fill="currentColor"/><path d="M1 19.5h28" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>`;
}

/* Cell mosaic (direction C): rasterise a food drawing to an n×n grid and draw each covered cell. */
function mosaic(el) {
  const key = el.dataset.food, n = +(el.dataset.cells || 14);
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="120" height="120">${FOODS[key]}</svg>`;
  const img = new Image();
  return new Promise((resolve) => {
    img.onload = () => {
      const c = document.createElement('canvas'); c.width = n; c.height = n;
      const x = c.getContext('2d'); x.imageSmoothingQuality = 'high'; x.drawImage(img, 0, 0, n, n);
      const px = x.getImageData(0, 0, n, n).data; let rects = '';
      for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) {
        const k = (j * n + i) * 4; if (px[k + 3] < 110) continue;
        const light = 0.299 * px[k] + 0.587 * px[k + 1] + 0.114 * px[k + 2] > 222; /* white china and milk would vanish on a white grid */
        const fill = light ? (el.dataset.light || '#C3CAD5') : `rgb(${px[k]},${px[k + 1]},${px[k + 2]})`;
        rects += `<rect x="${i + 0.08}" y="${j + 0.08}" width="0.84" height="0.84" rx="0.18" fill="${fill}"/>`;
      }
      el.innerHTML = `<svg viewBox="0 0 ${n} ${n}" aria-hidden="true" style="width:100%;height:100%;display:block">${rects}</svg>`;
      resolve();
    };
    img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
  });
}

/* Render helpers shared by every board */
function statusBar(tone = 'dark') {
  return `<div class="sb sb-${tone}"><span>9:41</span><span class="sb-r"><svg width="18" height="11" viewBox="0 0 18 11"><rect x="0" y="7" width="3" height="4" rx="1"/><rect x="5" y="5" width="3" height="6" rx="1"/><rect x="10" y="2.5" width="3" height="8.5" rx="1"/><rect x="15" y="0" width="3" height="11" rx="1"/></svg><svg width="25" height="12" viewBox="0 0 25 12"><rect x=".5" y=".5" width="21" height="11" rx="3" fill="none" stroke="currentColor" opacity=".45"/><rect x="2" y="2" width="16" height="8" rx="1.6"/><rect x="23" y="4" width="1.6" height="4" rx=".8" opacity=".45"/></svg></span></div>`;
}

async function settle() {
  await document.fonts.ready;
  await Promise.all([...document.querySelectorAll('[data-food].mosaic')].map(mosaic));
  document.documentElement.dataset.ready = '1';
}
