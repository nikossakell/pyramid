/* Direction Α · Λαϊκή · desktop (≥ 1280) concepts. Uses helpers defined by a-laiki.html at call time. */
document.head.insertAdjacentHTML('beforeend', `<style>
.desk { position: relative; width: 1440px; height: 900px; border-radius: 14px; overflow: hidden; display: grid; grid-template-columns: 240px minmax(0, 1fr); box-shadow: 0 0 0 1px rgba(0,0,0,.12), 0 30px 70px -30px rgba(16,24,40,.4); isolation: isolate; }
figure.shot.wide { width: 1440px; }
body.solo .desk { border-radius: 0; box-shadow: none; }
.desk .home-ind { display: none; }
.a-side { border-right: 2px solid var(--ink); background: var(--paper); padding: 20px 16px 20px; display: flex; flex-direction: column; gap: 4px; }
.a-side .lk { width: 168px; display: block; margin: 0 0 14px 4px; }
.a-side .logbtn { height: 52px; border-radius: 999px; border: 2px solid var(--ink); background: var(--action); display: flex; align-items: center; justify-content: center; gap: 8px; font: 700 16px/1 var(--ui); margin-bottom: 12px; text-decoration: none; color: var(--ink); }
.a-side a.it { height: 48px; border-radius: 999px; display: flex; align-items: center; gap: 12px; padding: 0 16px; color: var(--muted); text-decoration: none; font: 500 15px/1 var(--ui); position: relative; }
.a-side a.it[aria-current="page"] { background: var(--action); color: var(--ink); font-weight: 700; }
.a-side .me { margin-top: auto; display: flex; align-items: center; gap: 10px; padding: 8px 12px; font: 600 15px/1 var(--ui); }
.a-side .me i { width: 40px; height: 40px; border-radius: 99px; background: var(--card); color: #fff; display: grid; place-items: center; }
.a-main { min-width: 0; display: flex; flex-direction: column; overflow: hidden; background: var(--paper); }
.a-head { height: 96px; flex: none; display: flex; align-items: center; gap: 14px; padding: 0 40px 0 28px; }
.a-head .hand-h { font-size: 38px; flex: 1; }
.dk-body { flex: 1; min-height: 0; padding: 4px 40px 40px; display: grid; grid-template-columns: repeat(12, minmax(0, 1fr)); gap: 24px; align-items: start; }
.dk-list { grid-column: 1 / span 8; display: flex; flex-direction: column; gap: 12px; }
.crow { border: 2px solid var(--ink); border-radius: 16px; padding: 12px 8px 12px 12px; display: grid; grid-template-columns: 64px minmax(0, 1fr) 310px 44px; gap: 14px; align-items: center; }
.crow.pending { border-color: var(--tarp); box-shadow: 0 0 0 3px var(--tarp-tint); }
.crow .produce { width: 64px; height: 64px; } .crow .produce .food { width: 56px; height: 56px; }
.crow .crate-name { gap: 8px; }
.crow .portion { padding: 0; }
.crow .ask { grid-column: 3; margin-bottom: -8px; }
.dk-panel { grid-column: 9 / span 4; border: 2px solid var(--ink); border-radius: 20px; padding: 20px; display: flex; flex-direction: column; gap: 12px; background: var(--paper); }
.dk-panel .lbl { font: 600 13px/1 var(--ui); color: var(--muted); }
.dk-panel .miss { display: flex; gap: 10px; align-items: flex-start; font: 500 15px/1.4 var(--ui); padding: 12px 14px; border-radius: 12px; background: var(--tarp-tint); }
.dk-panel .miss i { width: 10px; height: 10px; border-radius: 99px; background: var(--tarp); flex: none; margin-top: 6px; }
.a-aw { flex: none; position: relative; background: var(--tarp); color: #fff; padding: 0 40px 0 32px; z-index: 2; }
.a-aw.cards { background: var(--card); }
.a-aw .row1 { height: 96px; display: flex; align-items: center; gap: 20px; }
.a-aw h1 { margin: 0; font: 400 46px/1 var(--hand); transform: rotate(-1.5deg); }
.a-aw .seg { width: 260px; }
.a-aw .wk { display: flex; align-items: center; gap: 4px; font: 700 16px/1 var(--ui); margin-left: 8px; }
.a-aw .wk .iconbtn[disabled] { opacity: .45; }
.a-aw .valance { bottom: -13px; }
.a-aw.cards .valance { background-image: radial-gradient(circle at 12px 0, var(--card) 12px, transparent 12.6px); }
.wk-body { flex: 1; min-height: 0; padding: 34px 24px 28px 24px; display: grid; grid-template-columns: minmax(0, 1fr) 300px; gap: 18px; align-items: start; }
.week7 { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 8px; }
.col { border: 2px solid var(--ink); border-radius: 16px; padding: 10px 6px; min-height: 560px; display: flex; flex-direction: column; gap: 8px; }
.col.today { box-shadow: 0 0 0 4px var(--tarp-tint); border-color: var(--tarp); }
.col.empty, .col.future { border-color: transparent; background: var(--surface); }
.col.future { background: transparent; border: 2px dashed var(--hair); }
.col h3 { margin: 0; font: 700 14.5px/1.2 var(--ui); padding: 2px 2px 8px; border-bottom: 1px solid var(--hair); display: flex; flex-direction: column; gap: 6px; }
.col h3 small { font: 500 12.5px/1 var(--ui); color: var(--muted); }
.col .stamp { align-self: flex-start; font-size: 10.5px; height: 22px; padding: 0 6px; gap: 0; transform: rotate(-3deg); }
.mc { border: 0; border-bottom: 1px solid var(--hair); border-radius: 8px; padding: 7px 5px 8px; display: flex; flex-direction: column; gap: 3px; background: var(--paper); text-align: left; }
.mc b { font: 700 12.5px/1.2 var(--ui); overflow-wrap: anywhere; hyphens: auto; }
.mc span { font: 400 12.5px/1.3 var(--ui); color: var(--muted); }
.mc.on { background: var(--tarp-tint); box-shadow: inset 0 0 0 2px var(--tarp); border-bottom-color: transparent; }
.col .gs { margin-top: auto; display: flex; flex-wrap: wrap; gap: 4px; }
.col .gs .g { width: 26px; height: 26px; }
.col .none { font: 400 13px/1.3 var(--ui); color: var(--muted); padding: 2px; }
.dpanel { border: 2px solid var(--ink); border-radius: 20px; padding: 20px; display: flex; flex-direction: column; gap: 12px; background: var(--paper); }
.cards-body { flex: 1; min-height: 0; padding: 36px 32px 32px; display: grid; grid-template-columns: minmax(0, 1fr) 380px; gap: 28px; align-items: start; }
.cards-body .deck { grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 16px 14px; }
.cards-body .sign, .cards-body .locked { height: 178px; }
.cards-body .sign .pic { height: 108px; }
.cards-body .sign .pic .food { width: 84px; height: 84px; }
.cards-body .sign .nm { font-size: 22px; }
.cards-body .sign.sel { box-shadow: 0 0 0 4px var(--card-tint), 0 0 0 6px var(--card); }
.cpanel { display: flex; flex-direction: column; gap: 18px; align-items: center; padding-top: 14px; }
.cpanel .big-sign { width: 300px; }
.cpanel .big-sign .pic { height: 170px; } .cpanel .big-sign .pic .food { width: 140px; height: 140px; }
.cpanel .big-sign .nm { font-size: 40px; }
.cpanel .howto { width: 100%; }
</style>`);

function aSide(active) {
  return `<aside class="a-side" aria-label="Κύρια πλοήγηση"><img class="lk" src="../logo_full.png" alt="pyramid"><a class="logbtn" href="#log">${icon('plus', 20, 2.6)}Καταγραφή</a>${NAV_ITEMS.map(([k, ic, l]) => `<a class="it" href="#${k}" ${active === k ? 'aria-current="page"' : ''}>${icon(ic, 22, 2)}${l}${k === 'cards' && active !== 'cards' ? '' : ''}</a>`).join('')}<div class="me"><i>${icon('user', 22, 2)}</i>Προφίλ</div></aside>`;
}

const crow = ({ food, name, sel, conf, pending }) => `<section class="crow ${pending ? 'pending' : ''}"><span class="produce">${foodSvg(food)}</span><div class="crate-name"><span class="tag ai">${name}</span><span class="meta"><span class="ai-chip">${icon('sparkle', 12, 2.4)}πρόταση AI</span>${conf}</span>${pending ? '<b style="color:var(--tarp);font:700 14px/1.2 var(--ui)">Πόσο μεγάλη ήταν η μερίδα;</b>' : ''}</div>${portion(sel, name)}${close(name)}</section>`;
function desktopA() {
  const D08 = shot('a-d-s08', 'S08 α · Επιβεβαίωση σε desktop (1440 × 900)', 'Αριστερά (8) τα τελάρα σε δύο στήλες, δεξιά (4) το πάνελ αποθήκευσης με το «τι λείπει», όπως ορίζει το ConfirmView', `
    ${aSide('none')}
    <div class="a-main">
      <header class="a-head"><button class="iconbtn" aria-label="Πίσω">${icon('back', 26)}</button><h2 class="hand-h">Βρήκα αυτά. Είναι σωστά<span class="q">;</span></h2>${help}</header>
      <div class="dk-body">
        <div class="dk-list">
          ${crow({ food: 'lentils', name: 'Φακές', sel: 2, conf: 'σίγουρο' })}
          ${crow({ food: 'bread', name: 'Ψωμί', sel: 1, conf: 'σίγουρο' })}
          ${crow({ food: 'salad', name: 'Χωριάτικη σαλάτα', sel: 0, conf: 'ίσως', pending: true })}
        </div>
        <aside class="dk-panel" aria-label="Αποθήκευση γεύματος">
          <span class="lbl">Γεύμα</span><button class="select" style="align-self:stretch;justify-content:space-between">Μεσημεριανό ${icon('down', 16, 2.4)}</button>
          <button class="addbtn">${icon('plus', 18, 2.4)}Πρόσθεσε κάτι που λείπει</button>
          <div class="miss"><i></i>Διάλεξε μερίδα για τη σαλάτα για να αποθηκευτεί το γεύμα.</div>
          <button class="cta wait"><span class="dot"></span>Διάλεξε μερίδα για τη σαλάτα</button>
          <button class="linkbtn">Ακύρωση</button>
        </aside>
      </div>
    </div>`, 'desk');

  const col = (w) => `<section class="col ${w.today ? 'today' : ''} ${w.empty ? 'empty' : ''} ${w.future ? 'future' : ''}"><h3>${w.d}${w.today ? '<small>σήμερα</small>' : ''}${w.done ? `<span class="stamp">ολοκληρωμένη</span>` : ''}</h3>
    ${w.meals.map(m => `<button class="mc ${m.sel ? 'on' : ''}" aria-pressed="${!!m.sel}"><b>${m.m}</b><span>${m.f}</span></button>`).join('')}
    ${w.empty ? '<span class="none">Καμία καταγραφή</span>' : ''}
    ${w.groups.length ? `<span class="gs" aria-label="Ομάδες: ${w.groups.map(k => GROUPS[k].el).join(', ')}">${w.groups.map(k => `<span class="g">${groupSvg(k, 15, 2.3)}</span>`).join('')}</span>` : ''}</section>`;
  const D12 = shot('a-d-s12', 'S12 α · Ιστορικό σε desktop', 'Εβδομάδα σε 7 στήλες-πάγκους, λεπτομέρεια του επιλεγμένου γεύματος δεξιά (≥ 1280) · Πέμπτη ήσυχη, Σάββατο–Κυριακή μπροστά μας', `
    ${aSide('history')}
    <div class="a-main">
      <header class="a-aw"><div class="row1"><h1>Ιστορικό</h1><div class="seg" role="tablist"><button role="tab" aria-selected="false">Ημέρα</button><button role="tab" aria-selected="true">Εβδομάδα</button></div><span class="wk"><button class="iconbtn" aria-label="Προηγούμενη εβδομάδα">${icon('back', 22)}</button>Αυτή η εβδομάδα<button class="iconbtn" disabled aria-label="Επόμενη εβδομάδα">${icon('next', 22)}</button></span><span style="flex:1"></span>${help}</div><div class="valance"></div></header>
      <div class="wk-body">
        <div class="week7">${WEEK.map(col).join('')}</div>
        <aside class="dpanel" aria-label="Λεπτομέρεια γεύματος">
          <div><h2 class="hand-h" style="font-size:34px">Μεσημεριανό</h2><p class="lead" style="margin-top:6px">Δευτέρα · καταγράφηκε με φωτογραφία</p></div>
          <div>${item('lentils', 'Φακές', 2, 'Μεσαία')}${item('bread', 'Ψωμί', 1, 'Μικρή')}${item('salad', 'Χωριάτικη σαλάτα', 2, 'Μεσαία')}</div>
          <p style="margin:0;font:400 15px/1.45 var(--ui)">Το μεσημεριανό σου είχε όσπρια, δημητριακά και λαχανικά.</p>
          <div style="display:flex;flex-wrap:wrap;gap:6px">${['legumes', 'grains', 'veg'].map(k => `<span class="gchip">${groupSvg(k, 16)}${GROUPS[k].el}</span>`).join('')}</div>
          <button class="btn-out">${icon('edit', 20, 2)}Διόρθωσε</button><button class="btn-quiet">${icon('trash', 20, 2)}Διαγραφή γεύματος</button>
        </aside>
      </div>
    </div>`, 'desk');

  const D14 = shot('a-d-s14', 'S14 α · Κάρτες σε desktop', 'Συλλογή σε 5 στήλες, η επιλεγμένη κάρτα κρεμασμένη στο πάνελ δεξιά · η νέα κυκλωμένη', `
    ${aSide('cards')}
    <div class="a-main">
      <header class="a-aw cards"><div class="row1"><h1>Κάρτες</h1><a href="#game" class="play" style="width:180px;background:#fff;color:var(--card)">${icon('play', 18)}Παίξε</a><span style="flex:1"></span>${help}</div><div class="valance"></div></header>
      <div class="cards-body">
        <div style="display:flex;flex-direction:column;gap:18px;min-width:0">
          <div class="filters" role="tablist" style="mask:none;-webkit-mask:none;flex-wrap:wrap">${['Όλες', 'Φρούτα', 'Λαχανικά', 'Όσπρια', 'Δημητριακά ολικής', 'Γαλακτοκομικά', 'Ψάρι', 'Ξηροί καρποί', 'Κρέας', 'Αυγά'].map((f, i) => `<button role="tab" aria-selected="${i === 0}">${f}</button>`).join('')}</div>
          <ul class="deck">${sign('orange', 'Πορτοκάλι', 'Φρούτα', true).replace('class="sign"', 'class="sign sel"')}${sign('lentils', 'Φακές', 'Όσπρια')}${sign('yogurt', 'Γιαούρτι', 'Γαλακτοκομικά')}${sign('sardine', 'Σαρδέλα', 'Ψάρι')}${sign('banana', 'Μπανάνα', 'Φρούτα')}${sign('tomato', 'Ντομάτα', 'Λαχανικά')}${locked}${locked}${locked}${locked}</ul>
        </div>
        <aside class="cpanel" aria-label="Η κάρτα">
          <div class="big-sign" style="transform:rotate(-1.5deg)"><span class="pic">${foodSvg('orange')}</span><div class="txt"><span class="nm">Πορτοκάλι</span><span class="grp-out">${groupSvg('fruit', 16)}Φρούτα</span><span class="fact">[*Εκπαιδευτικό κείμενο κάρτας, εγκεκριμένο από τον διαιτολόγο. Χωρίς αριθμούς.]</span></div></div>
          ${howto()}
        </aside>
      </div>
    </div>`, 'desk');
  return (`<section class="row"><div class="row-head"><b>Desktop</b>1440 × 900 · SideNav 240px αντί για BottomNav<span>ίδιο περιεχόμενο, ίδιοι κανόνες· η Βοήθεια πάντα πάνω δεξιά (R7)</span></div><div class="phones" style="flex-direction:column;gap:56px">${D08}${D12}${D14}</div></section>`).replaceAll('<figure class="shot"', '<figure class="shot wide"');
}
