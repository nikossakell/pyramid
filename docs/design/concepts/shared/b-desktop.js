/* Direction Β · Άλμπουμ · desktop (≥ 1280) concepts. Uses helpers defined by b-album.html at call time. */
document.head.insertAdjacentHTML('beforeend', `<style>
.b-side { background: var(--navy); color: #fff; padding: 20px 16px; display: flex; flex-direction: column; gap: 4px; }
.b-side .lk { display: block; margin: 6px 0 26px 6px; }
.b-side .lk img { width: 172px; display: block; }
.b-side .logbtn { height: 56px; border-radius: 16px; background: var(--action); color: var(--ink); display: flex; align-items: center; justify-content: center; gap: 8px; font: italic 900 22px/1 var(--cond); text-transform: uppercase; text-decoration: none; margin-bottom: 14px; transform: rotate(-2deg); box-shadow: 0 8px 16px -8px rgba(0,0,0,.6); }
.b-side a.it { height: 48px; border-radius: 14px; display: flex; align-items: center; gap: 12px; padding: 0 14px; color: rgba(255,255,255,.75); text-decoration: none; font: 600 15.5px/1 var(--ui); position: relative; }
.b-side a.it[aria-current="page"] { background: var(--action); color: var(--ink); font-weight: 800; }
.b-side a.it .bd { width: 10px; height: 10px; border-radius: 99px; background: var(--card); box-shadow: 0 0 0 2px var(--navy); margin-left: auto; }
.b-side .me { margin-top: auto; display: flex; align-items: center; gap: 10px; padding: 8px 10px; font: 700 15px/1 var(--ui); }
.b-side .me i { width: 40px; height: 40px; border-radius: 12px; background: var(--card); display: grid; place-items: center; }
.bd-cover { flex: none; background: var(--navy); color: #fff; padding: 0 36px 18px 28px; display: flex; flex-direction: column; gap: 10px; }
.bd-cover .cover-row { height: 76px; gap: 16px; }
.bd-cover .headline { font-size: 44px; }
.bd-cover .strip { gap: 14px; }
.bd-cover .mini { width: 66px; height: 66px; } .bd-cover .mini .food { width: 52px; height: 52px; }
.bd-cover h1 { margin: 0; font: italic 900 52px/1 var(--cond); text-transform: uppercase; }
.bd-page { flex: 1; min-height: 0; background: var(--page); padding: 28px 36px 28px 28px; display: grid; gap: 24px; align-items: start; }
.bd-08 { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) 320px; }
.bd-08 .slot-big { height: 420px; }
.bd-08 .slot-big .food { width: 300px; height: 300px; }
.bd-08 .det { display: flex; flex-direction: column; gap: 14px; padding-top: 6px; }
.bd-08 .food-name { font-size: 64px; }
.bd-08 .portion button { height: 116px; }
.bd-08 .kbd { font: 600 13px/1.4 var(--ui); color: var(--muted); }
.bd-08 .kbd kbd { font: 700 12px/1 var(--ui); border: 1.5px solid var(--slot-line); border-bottom-width: 3px; border-radius: 6px; padding: 3px 6px; background: #fff; }
.bpanel { border-radius: 20px; background: var(--slot); padding: 18px; display: flex; flex-direction: column; gap: 12px; }
.bpanel h3 { margin: 0; font: italic 900 22px/1 var(--cond); text-transform: uppercase; }
.bpanel .li { display: grid; grid-template-columns: 40px 1fr auto; gap: 10px; align-items: center; background: #fff; border-radius: 12px; padding: 6px 10px 6px 6px; font: 700 14.5px/1.2 var(--ui); }
.bpanel .li .food { width: 40px; height: 40px; }
.bpanel .li small { font: 700 12.5px/1 var(--ui); color: var(--muted); display: inline-flex; align-items: center; gap: 4px; }
.bpanel .li small.need { color: var(--ink); } .bpanel .li small.need::before { content: ''; width: 9px; height: 9px; border-radius: 99px; background: var(--action); }
.bpanel .li.cur { box-shadow: 0 0 0 2px var(--action); }
.bpanel .addrow { height: 48px; border-radius: 12px; border: 2px dashed var(--slot-line); background: transparent; font: 800 14.5px/1 var(--ui); display: flex; align-items: center; justify-content: center; gap: 6px; }
.bpanel .cta.wait { background: #fff; }
.bd-12 { grid-template-columns: minmax(0, 1fr) 320px; padding-top: 24px; }
.wk7 { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 8px; }
.dcol { min-height: 600px; border-radius: 16px; background: #fff; box-shadow: 0 0 0 1.5px var(--slot-line); display: flex; flex-direction: column; overflow: hidden; }
.dcol .h { padding: 10px 10px 8px; display: flex; flex-direction: column; gap: 6px; border-bottom: 1px solid var(--slot); }
.dcol .h .caps { font-size: 23px; line-height: 1; }
.dcol .h small { font: 700 12px/1 var(--ui); color: var(--muted); }
.dcol .done { margin-left: 0; align-self: flex-start; height: 22px; font-size: 10.5px; padding: 0 6px; }
.dcol .m { border: 0; background: transparent; color: inherit; font: inherit; padding: 9px 10px 10px; border-bottom: 1px solid var(--slot); display: flex; flex-direction: column; gap: 5px; text-align: left; }
.dcol .m b { font: 800 13px/1.15 var(--ui); overflow-wrap: anywhere; }
.dcol .m .thumbs .food { width: 40px; height: 40px; margin-left: -8px; } .dcol .m .thumbs .food:first-child { margin-left: -2px; }
.dcol .m.on { background: var(--navy); color: #fff; }
.dcol .gs { margin-top: auto; padding: 10px; display: flex; flex-wrap: wrap; gap: 4px; }
.dcol.quiet { background: var(--slot); box-shadow: none; }
.dcol.quiet .none { padding: 10px; font: 600 13px/1.3 var(--ui); color: var(--muted); }
.dcol.future { background: transparent; box-shadow: inset 0 0 0 1.5px var(--slot); }
.dcol.today { box-shadow: 0 0 0 2.5px var(--navy); }
.bd-12 .detail { border-radius: 20px; box-shadow: 0 0 0 1.5px var(--slot-line); padding: 18px; display: flex; flex-direction: column; gap: 12px; }
.bd-12 .detail .stk-cell .food { width: 62px; height: 62px; }
.bd-12 .detail .stk-cell b { font-size: 16px; }
.bd-14 { grid-template-columns: minmax(0, 1fr) 360px; }
.bd-14 .deck { grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 16px 14px; }
.bd-14 .ccard, .bd-14 .recess { height: 196px; }
.bd-14 .ccard .pic .food { width: 96px; height: 96px; }
.bd-14 .ccard .nm { font-size: 22px; }
.bd-14 .ccard.sel { box-shadow: 0 0 0 3px #fff, 0 0 0 6px var(--navy); }
.bd-cover .fchips { mask: none; -webkit-mask: none; flex-wrap: wrap; }
.bd-cover .play { width: 200px; }
.bigcard { width: 300px; height: 420px; margin: 0 auto; border-radius: 22px; padding: 8px; background: var(--foil); display: flex; flex-direction: column; transform: rotate(-2deg); box-shadow: 0 24px 40px -20px rgba(13,18,32,.45); }
.bigcard .pic { height: 230px; border-radius: 16px 16px 6px 6px; background: rgba(255,255,255,.55); display: grid; place-items: center; }
.bigcard .pic .food { width: 170px; height: 170px; }
.bigcard .nm { padding: 12px 10px 6px; font: italic 900 40px/1 var(--cond); text-transform: uppercase; }
.bigcard .gp { margin: 0 10px; align-self: flex-start; height: 30px; display: inline-flex; align-items: center; gap: 6px; padding: 0 12px 0 8px; border-radius: 99px; background: var(--navy); color: #fff; font: 700 13px/1 var(--ui); }
.bigcard p { margin: 10px; font: 500 13.5px/1.4 var(--ui); color: var(--ink); }
.bd-14 .side-col { display: flex; flex-direction: column; gap: 20px; }
</style>`);

function bSide(active) {
  return `<aside class="b-side" aria-label="Κύρια πλοήγηση"><span class="lk"><img src="assets/logo_full_dark.png" alt="pyramid"></span><a class="logbtn" href="#log">${icon('plus', 22, 2.8)}Καταγραφή</a>${NAV_ITEMS.map(([k, ic, l]) => `<a class="it" href="#${k}" ${active === k ? 'aria-current="page"' : ''}>${icon(ic, 22, 2)}${l}${k === 'cards' && active !== 'cards' ? '<span class="bd" aria-label="νέα κάρτα"></span>' : ''}</a>`).join('')}<div class="me"><i>${icon('user', 22, 2)}</i>Προφίλ</div></aside>`;
}

function desktopB() {
  const li = (k, n, st, cur) => `<div class="li ${cur ? 'cur' : ''}">${stk(k)}<span>${n}</span>${st === 'need' ? '<small class="need">μερίδα;</small>' : `<small>${heapSvg(st, 18)}${['', 'Μικρή', 'Μεσαία', 'Μεγάλη'][st]}</small>`}</div>`;
  const D08 = shot('b-d-s08', 'S08 α · Επιβεβαίωση σε desktop (1440 × 900)', 'Ένα φαγητό τη φορά σε μεγάλο μέγεθος· δεξιά η λίστα του γεύματος με το τι λείπει · ← → αλλάζουν φαγητό, 1 2 3 διαλέγουν μερίδα', `
    ${bSide('none')}
    <div class="desk-main">
      <header class="bd-cover"><div class="cover-row"><button class="iconbtn" aria-label="Πίσω">${icon('back', 26)}</button><h2 class="headline" style="flex:1">Βρήκα αυτά. Είναι σωστά;</h2><button class="meal-sel" aria-label="Γεύμα: Μεσημεριανό">Μεσημεριανό ${icon('down', 16, 2.4)}</button>${help}</div>
        <div class="strip" role="list" aria-label="Φαγητά αυτού του γεύματος">${mini('lentils', 'ok')}${mini('bread', 'ok')}${mini('salad', 'cur')}${addMini}</div></header>
      <div class="bd-page bd-08">
        <div class="slot-big"><span class="pager">3 από 3</span>${stk('salad')}<button class="rm">${icon('close', 16, 2.4)}Δεν το έφαγα</button></div>
        <div class="det">
          <h2 class="food-name">Χωριάτικη σαλάτα</h2>
          <div class="meta"><span class="ai-chip">${icon('sparkle', 12, 2.4)}πρόταση AI</span>ίσως</div>
          <span class="q-label">Πόσο μεγάλη ήταν η μερίδα;</span>
          ${portion(0, true)}
          <span class="kbd"><kbd>1</kbd> <kbd>2</kbd> <kbd>3</kbd> μερίδα · <kbd>←</kbd> <kbd>→</kbd> άλλο φαγητό</span>
        </div>
        <aside class="bpanel" aria-label="Αποθήκευση γεύματος">
          <h3>Σε αυτό το γεύμα</h3>
          ${li('lentils', 'Φακές', 2)}${li('bread', 'Ψωμί', 1)}${li('salad', 'Χωριάτικη σαλάτα', 'need', true)}
          <button class="addrow">${icon('plus', 18, 2.4)}Πρόσθεσε κάτι που λείπει</button>
          <button class="cta wait"><span class="dot"></span>Διάλεξε μερίδα για τη σαλάτα</button>
          <button class="linkbtn">Ακύρωση</button>
        </aside>
      </div>
    </div>`, 'desk light-bottom');

  const col = (w) => `<section class="dcol ${w.today ? 'today' : ''} ${w.empty ? 'quiet' : ''} ${w.future ? 'future' : ''}"><div class="h"><span class="caps">${w.d}</span>${w.today ? '<small>σήμερα</small>' : ''}${w.done ? '<span class="done">ολοκληρωμένη</span>' : ''}</div>
    ${w.meals.map(m => `<button class="m ${m.sel ? 'on' : ''}" aria-pressed="${!!m.sel}"><b>${m.m}</b><span class="thumbs">${m.k.map(stk).join('')}</span></button>`).join('')}
    ${w.empty ? '<span class="none">Καμία καταγραφή</span>' : ''}
    ${w.groups.length ? `<span class="gs" aria-label="Ομάδες: ${w.groups.map(k => GROUPS[k].el).join(', ')}">${w.groups.map(k => `<span class="g">${groupSvg(k, 15, 2.3)}</span>`).join('')}</span>` : ''}</section>`;
  const D12 = shot('b-d-s12', 'S12 α · Ιστορικό σε desktop', 'Κάθε μέρα μια σελίδα του άλμπουμ με τα αυτοκόλλητά της · λεπτομέρεια δεξιά · Πέμπτη ήσυχη', `
    ${bSide('history')}
    <div class="desk-main">
      <header class="bd-cover" style="padding-bottom:0"><div class="cover-row"><h1>Ιστορικό</h1><span class="weeknav" style="gap:6px;margin-left:24px"><button class="iconbtn" aria-label="Προηγούμενη εβδομάδα">${icon('back', 22)}</button>Αυτή η εβδομάδα<button class="iconbtn" disabled aria-label="Επόμενη εβδομάδα" style="opacity:.4">${icon('next', 22)}</button></span>${help}</div>
        <div class="tabs" role="tablist" style="margin:0 -36px 0 -28px;padding:0 28px"><button role="tab" aria-selected="false">Ημέρα</button><button role="tab" aria-selected="true">Εβδομάδα</button></div></header>
      <div class="bd-page bd-12">
        <div class="wk7">${WEEK.map(col).join('')}</div>
        <aside class="detail" aria-label="Λεπτομέρεια γεύματος">
          <div><div class="caps" style="font-size:34px">Μεσημεριανό</div><div class="meta" style="margin-top:6px">Δευτέρα · με φωτογραφία</div></div>
          <div class="stk-grid">${cell('lentils', 'Φακές', 2, 'Μεσαία')}${cell('bread', 'Ψωμί', 1, 'Μικρή')}${cell('salad', 'Σαλάτα', 2, 'Μεσαία')}</div>
          <p style="margin:0;font:500 15px/1.45 var(--ui)">Το μεσημεριανό σου είχε όσπρια, δημητριακά και λαχανικά.</p>
          <div style="display:flex;flex-wrap:wrap;gap:6px">${['legumes', 'grains', 'veg'].map(k => `<span class="gchip">${groupSvg(k, 16)}${GROUPS[k].el}</span>`).join('')}</div>
          <button class="btn-out">${icon('edit', 20, 2)}Διόρθωσε</button><button class="btn-quiet">${icon('trash', 20, 2)}Διαγραφή γεύματος</button>
        </aside>
      </div>
    </div>`, 'desk light-bottom');

  const D14 = shot('b-d-s14', 'S14 α · Κάρτες σε desktop', 'Το άλμπουμ σε 5 στήλες, η επιλεγμένη κάρτα μεγάλη δεξιά με την πίσω όψη · foil μόνο η νέα', `
    ${bSide('cards')}
    <div class="desk-main">
      <header class="bd-cover"><div class="cover-row"><h1>Κάρτες</h1><a href="#game" class="play">${icon('play', 18)}Παίξε</a>${help}</div>
        <div class="fchips" role="tablist">${['Όλες', 'Φρούτα', 'Λαχανικά', 'Όσπρια', 'Δημητριακά ολικής', 'Γαλακτοκομικά', 'Ψάρι', 'Ξηροί καρποί', 'Κρέας', 'Αυγά'].map((f, i) => `<button role="tab" aria-selected="${i === 0}">${f}</button>`).join('')}</div></header>
      <div class="bd-page bd-14">
        <div style="display:flex;flex-direction:column;gap:14px;min-width:0">
          <div class="sec-h"><i>${icon('cards', 15, 2.2)}</i>Οι κάρτες σου</div>
          <ul class="deck">${ccard('orange', 'Πορτοκάλι', true, 'fruit').replace('class="ccard foil"', 'class="ccard foil sel"')}${ccard('lentils', 'Φακές', false, 'legumes')}${ccard('yogurt', 'Γιαούρτι', false, 'dairy')}${ccard('sardine', 'Σαρδέλα', false, 'fish')}${ccard('banana', 'Μπανάνα', false, 'fruit')}${ccard('tomato', 'Ντομάτα', false, 'veg')}${recess}${recess}${recess}${recess}</ul>
        </div>
        <div class="side-col">
          <div class="bigcard"><span class="pic">${stk('orange')}</span><span class="nm">Πορτοκάλι</span><span class="gp">${groupSvg('fruit', 15)}Φρούτα</span><p>[*Εκπαιδευτικό κείμενο κάρτας, εγκεκριμένο από τον διαιτολόγο. Χωρίς αριθμούς.]</p></div>
          ${howto}
        </div>
      </div>
    </div>`, 'desk light-bottom');
  return `<section class="row"><div class="row-head"><b>Desktop</b>1440 × 900 · SideNav 240px αντί για BottomNav<span>ίδιο περιεχόμενο, ίδιοι κανόνες· η Βοήθεια πάντα πάνω δεξιά (R7)</span></div><div class="phones desk-row">${D08}${D12}${D14}</div></section>`.replaceAll('<figure class="shot"', '<figure class="shot wide"');
}
