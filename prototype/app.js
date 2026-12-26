{
/* Voorbeeldgegevens: verzonnen, ronde bedragen. */
const PERIOD = { name: 'januari', end: '31 januari', day: 3, days: 31 };
const FREE_BUDGET = 300;

const CATS = [
  { id: 'boodschappen', name: 'Boodschappen', icon: 'cart', budget: 250 },
  { id: 'uiteten', name: 'Uit eten', icon: 'food', budget: 100 },
  { id: 'kleding', name: 'Kleding', icon: 'shirt', budget: 60 },
  { id: 'auto', name: 'Auto', icon: 'car', budget: 150 },
  { id: 'abo', name: 'Abonnementen', icon: 'sub' },
  { id: 'wonen', name: 'Wonen', icon: 'home' },
  { id: 'gezond', name: 'Gezondheid', icon: 'heart' },
  { id: 'vrijetijd', name: 'Vrije tijd', icon: 'sun', budget: 80 },
  { id: 'overig', name: 'Overig', icon: 'tag' },
  { id: 'inkomen', name: 'Inkomen', icon: 'cash' },
  { id: 'bijdrage', name: 'Bijdrage', icon: 'users' },
];
const cat = id => CATS.find(c => c.id === id);

const POTS = [
  { id: 'reis-april', name: 'Reis april', icon: 'plane', saved: 640, goal: 1000, when: 'april 2027', month: 24, tint: '--p-mon' },
  { id: 'reis-zomer', name: 'Reis zomer', icon: 'sun', saved: 900, goal: 2000, when: 'juli 2027', month: 61, tint: '--p-tue' },
  { id: 'nood', name: 'Noodbuffer', icon: 'shield', saved: 1800, goal: 5000, when: 'december 2031', month: 45, tint: '--p-fri' },
  { id: 'badkamer', name: 'Badkamer', icon: 'bath', saved: 600, goal: 5000, when: 'december 2031', month: 62, tint: '--p-thu' },
  { id: 'jaarlijks', name: 'Jaarlijkse kosten', icon: 'cal', saved: 420, goal: 0, when: 'doorlopend', month: 108, tint: '--p-sat' },
];

let TX = [
  { id: 1, date: '2025-01-03', who: 'Werkgever NV', what: 'Loon januari', amount: 2400, cat: 'inkomen', acc: 'Zichtrekening' },
  { id: 2, date: '2025-01-03', who: 'Naar gezamenlijke rekening', what: 'Maandelijkse bijdrage', amount: -1400, cat: 'bijdrage', acc: 'Zichtrekening' },
  { id: 3, date: '2025-01-02', who: 'Delhaize', what: 'Betaling met kaart', amount: -64.30, cat: null, guess: 'boodschappen', acc: 'Zichtrekening', isNew: true },
  { id: 4, date: '2025-01-02', who: 'Bol.com', what: 'Bestelling online', amount: -29.99, cat: null, guess: null, acc: 'Zichtrekening', isNew: true },
  { id: 5, date: '2025-01-02', who: 'Shell', what: 'Tankstation', amount: -58.00, cat: null, guess: 'auto', acc: 'Zichtrekening', isNew: true },
  { id: 6, date: '2025-01-01', who: 'Café De Markt', what: 'Betaling met kaart', amount: -42.50, cat: null, guess: 'uiteten', acc: 'Zichtrekening', isNew: true },
  { id: 7, date: '2025-01-01', who: 'Spotify', what: 'Abonnement', amount: -11.99, cat: 'abo', acc: 'Zichtrekening' },
  { id: 8, date: '2024-12-31', who: 'Colruyt', what: 'Betaling met kaart', amount: -23.40, cat: 'boodschappen', acc: 'Zichtrekening', share: 50 },
  { id: 9, date: '2024-12-30', who: 'Apotheek', what: 'Betaling met kaart', amount: -12.50, cat: 'gezond', acc: 'Zichtrekening' },
];

const SLIP = [
  { label: 'Gezamenlijke rekening', amount: 1400 },
  { label: 'Eigen vaste kosten', amount: 75 },
  { label: 'Spaarrekening kinderen', amount: 25 },
  { label: 'Potjes', amount: 300, pots: true },
  { label: 'Beleggen', amount: 300 },
  { label: 'Vrij te besteden', amount: 300 },
];
const SALARY = 2400;

const ACCOUNTS = [
  { name: 'Zichtrekening', note: 'Dagelijks', amount: 1240 },
  { name: 'Spaarrekening', note: 'Volledig verdeeld over potjes', amount: 4360 },
  { name: 'Gezamenlijke rekening', note: 'Jouw helft van 1.660', amount: 830 },
  { name: 'Kredietkaart', note: 'Nog niet gekoppeld, schatting', amount: -180 },
];
const FUNDS = [
  { name: 'All-World ETF', cost: 6000, now: 6940 },
  { name: 'S&P 500 ETF', cost: 3000, now: 3410 },
  { name: 'Europa ETF', cost: 1500, now: 1590 },
];
const KIDS = [
  { name: 'Spaarrekening kinderen', cost: null, now: 3250 },
  { name: 'Wereld ETF kinderen', cost: 2000, now: 2260 },
];
const LOAN = { total: 150000, left: 117600, end: 'november 2044', monthly: 520 };

/* Kleur per potje: vaste volgorde, gecontroleerd op kleurenblindheid (zie --viz-* in app.css). */
POTS.forEach((p, i) => { p.viz = `--viz-${i + 1}`; });
const TINT = { boodschappen: '--p-thu', uiteten: '--p-tue', kleding: '--p-sun', auto: '--p-fri', abo: '--p-sat', wonen: '--p-wed', gezond: '--p-mon', vrijetijd: '--p-wed', inkomen: '--p-thu', bijdrage: '--p-fri' };

const BILLS = [
  { date: '2025-01-08', who: 'Telenet', what: 'Internet en gsm', amount: 45, icon: 'sub' },
  { date: '2025-01-12', who: 'Netflix', what: 'Abonnement', amount: 13.99, icon: 'sub' },
  { date: '2025-01-15', who: 'Ziekenfonds', what: 'Ledenbijdrage', amount: 12.5, icon: 'heart' },
  { date: '2025-02-14', who: 'Autoverzekering', what: 'Uit potje Jaarlijkse kosten', amount: 420, icon: 'car', pot: true },
];

/* Saldo zichtrekening: 30 dagen terug, en wat er volgens plan nog afgaat tot eind januari. */
const BAL = (() => {
  const spend = [0, 22, 8, 64, 14, 31, 12, 0, 45, 18, 0, 9, 72, 15, 0, 28, 11, 40, 0, 16, 55, 0, 23, 12, 8, 30, 0, 19, 42, 64];
  const bills = { 8: 45, 12: 13.99, 15: 12.5 };
  const xs = [], act = [], proj = [];
  let b = 240 + spend.reduce((a, v) => a + v, 0);
  const start = new Date('2024-12-04T12:00:00');
  for (let i = 0; i < 59; i++) {
    const d = new Date(start); d.setDate(d.getDate() + i);
    xs.push({ iso: d.toISOString().slice(0, 10), short: d.toLocaleDateString('nl-BE', { day: 'numeric', month: 'short' }) });
    if (i < 30) { b -= spend[i]; act.push(b); proj.push(null); }
    else if (i === 30) { b = 1240; act.push(b); proj.push(b); }
    else {
      const day = d.getDate();
      b -= (i === 31 ? 700 : 0) + 300 / 28 + (bills[day] || 0);
      act.push(null); proj.push(Math.round(b * 100) / 100);
    }
  }
  return { xs, act, proj, today: 30 };
})();

/* Beleggingen: waarde en wat je erin stak, per maand. */
const ETF = (() => {
  const f = [1.01, 1.03, 1.05, 1.04, 1.07, 1.08, 1.06, 1.09, 1.11, 1.10, 1.12, 1.15, 1.1371];
  const xs = [], cost = [], value = [];
  for (let i = 0; i < 13; i++) {
    const d = new Date(2024, i, 1, 12);
    xs.push({ iso: d.toISOString().slice(0, 7), short: d.toLocaleDateString('nl-BE', { month: 'short' }), long: d.toLocaleDateString('nl-BE', { month: 'long', year: 'numeric' }) });
    const c = 6900 + 300 * i;
    cost.push(c); value.push(Math.round(c * f[i]));
  }
  return { xs, cost, value };
})();

const LOOKS = {
  a: 'Rustig: een open pagina op papier, lijnen in plaats van kaders, een cirkel voor de potjes.',
  b: 'Kaarten: elk blok een witte kaart, een groene kop met je vrij budget, gekleurde categorieën.',
  c: 'Overzicht: compact, drie kolommen op de laptop, één balk in plaats van een cirkel.',
};

/* Toestand */
const S = { view: 'vandaag', state: 'vol', filter: 'alles', q: '', paid: false, openTx: null, openPot: null, split: 50, look: 'a', range: '1j' };

/* Hulpjes */
const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
const esc = v => String(v).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fmt0 = new Intl.NumberFormat('nl-BE', { style: 'currency', currency: 'EUR', maximumFractionDigits: 0 });
const fmt2 = new Intl.NumberFormat('nl-BE', { style: 'currency', currency: 'EUR', minimumFractionDigits: 2 });
const eur = (n, d = 0) => (d ? fmt2 : fmt0).format(n).replace(/\s/g, '\u00a0');
const pct = n => new Intl.NumberFormat('nl-BE', { maximumFractionDigits: 1 }).format(n) + '\u00a0%';
const icon = (name, cls = 'ic') => `<svg class="${cls}" aria-hidden="true"><use href="#i-${name}"/></svg>`;
const dayName = iso => {
  const d = new Date(iso + 'T12:00:00');
  const s = d.toLocaleDateString('nl-BE', { weekday: 'long', day: 'numeric', month: 'long' });
  return s.charAt(0).toUpperCase() + s.slice(1);
};
const shortDate = iso => new Date(iso + 'T12:00:00').toLocaleDateString('nl-BE', { day: 'numeric', month: 'short' });
const parseEur = s => {
  const n = parseFloat(String(s).replace(/\s|€/g, '').replace(/\./g, '').replace(',', '.'));
  return Number.isFinite(n) ? n : null;
};

const splitOut = (me, amount) => {
  const part = v => amount ? ` <span class="split-eur num">${eur(amount * v / 100, 2)}</span>` : '';
  return `<span><i class="sw sw-me" aria-hidden="true"></i>Jij <b class="num">${me}&nbsp;%</b>${part(me)}</span><span><i class="sw sw-other" aria-hidden="true"></i>Partner <b class="num">${100 - me}&nbsp;%</b>${part(100 - me)}</span>`;
};
const daysUntil = iso => Math.round((new Date(iso + 'T12:00:00') - new Date('2025-01-03T12:00:00')) / 864e5);

/* Berekend */
const isFree = t => t.amount < 0 && ['boodschappen', 'uiteten', 'kleding', 'vrijetijd', 'overig'].includes(t.cat || t.guess) && !t.pot;
const myPart = t => t.amount * (1 - (t.share || 0) / 100);
const freeSpent = () => -TX.filter(t => t.date >= '2025-01-01' && isFree(t)).reduce((a, t) => a + myPart(t), 0);
const daysLeft = () => PERIOD.days - PERIOD.day + 1;
const partnerOwes = () => 46 + TX.filter(t => t.id !== 8 && t.share).reduce((a, t) => a - t.amount * t.share / 100, 0);
const newCount = () => TX.filter(t => t.isNew).length;

/* Blokken met vier toestanden */
const STATES = {
  free: { empty: 'Nog geen budget ingesteld. Stel in Plan in hoeveel je vrij wilt besteden.', err: 'De bank gaf geen antwoord. Je ziet de cijfers van vanmorgen 07:00.' },
  payday: { empty: '', err: '' },
  inbox: { title: 'Nog te bekijken', empty: 'Alles is bekeken. Nieuwe betalingen verschijnen hier na de volgende synchronisatie.', err: 'Kon nieuwe betalingen niet ophalen.' },
  balance: { title: 'Zichtrekening', empty: 'Nog geen saldo. Koppel je zichtrekening om het verloop te zien.', err: 'Het saldo kon niet geladen worden.' },
  bills: { title: 'Binnenkort', empty: 'Geen vaste betalingen meer deze maand.', err: 'Kon de komende betalingen niet laden.' },
  budgets: { title: 'Budgetten', empty: 'Nog geen budgetten. Geef een categorie een bedrag in Plan.', err: 'Budgetten konden niet geladen worden.' },
  partner: { title: 'Afrekening', empty: 'Jullie staan quitte.', err: 'Afrekening kon niet geladen worden.' },
  signals: { title: 'Meldingen', empty: 'Geen meldingen. De bankkoppeling werkt.', err: 'Meldingen konden niet geladen worden.' },
  txlist: { empty: 'Geen transacties die hierop passen. Kies een ander filter of zoek op iets anders.', err: 'Transacties konden niet geladen worden.' },
  slip: { title: 'Loondag', empty: 'Nog geen loon binnen deze maand. Zodra het er is, staat het verdeelplan hier klaar.', err: 'Het verdeelplan kon niet geladen worden.' },
  pots: { title: 'Potjes', empty: 'Nog geen potjes. Maak er een voor je volgende doel.', err: 'Potjes konden niet geladen worden.' },
  catbudgets: { title: 'Budget per categorie', empty: 'Nog geen budgetten per categorie.', err: 'Budgetten konden niet geladen worden.' },
  worth: { empty: 'Koppel je bank om je vermogen te zien.', err: 'Saldi konden niet geladen worden.' },
  accounts: { title: 'Rekeningen', empty: 'Nog geen rekeningen gekoppeld.', err: 'Saldi konden niet geladen worden.' },
  invest: { title: 'Beleggingen', empty: 'Nog geen beleggingen. Laad je DEGIRO-overzicht op in Instellingen.', err: 'Beleggingen konden niet geladen worden.' },
  loan: { title: 'Hypotheek', empty: 'Nog geen aflossingstabel opgeladen.', err: 'Hypotheek kon niet geladen worden.' },
  kids: { title: 'Voor de kinderen', empty: 'Nog geen rekeningen voor de kinderen.', err: 'Kon de kinderrekeningen niet laden.' },
};
const HEAD_IDS = { balance: 'h-balance', bills: 'h-bills', inbox: 'h-inbox', budgets: 'h-budgets', partner: 'h-partner', signals: 'h-signals', slip: 'h-slip', pots: 'h-pots', catbudgets: 'h-catb', accounts: 'h-acc', invest: 'h-inv', loan: 'h-loan', kids: 'h-kids' };

function head(name, extra = '') {
  const t = STATES[name].title;
  return t ? `<div class="region-head"><h2 id="${HEAD_IDS[name]}">${t}</h2>${extra}</div>` : '';
}
function skeleton(rows = 3) {
  return `<div class="skel" aria-hidden="true">${'<span></span>'.repeat(rows)}</div><p class="visually-hidden">Laden…</p>`;
}
function fill(name, fullFn, headExtra = '') {
  const el = $(`[data-region="${name}"]`);
  if (!el) return;
  const st = S.state;
  el.setAttribute('aria-busy', st === 'laden' ? 'true' : 'false');
  if (name === 'payday' && st !== 'vol') { el.innerHTML = ''; return; }
  const h = head(name, st === 'vol' ? headExtra : '');
  if (st === 'laden') el.innerHTML = h + skeleton(name === 'txlist' ? 6 : 3);
  else if (st === 'leeg') el.innerHTML = h + `<p class="state-msg">${STATES[name].empty}</p>`;
  else if (st === 'fout') el.innerHTML = h + `<div class="state-msg state-err">${icon('alert')}<p>${STATES[name].err}</p><button type="button" class="btn btn-small" data-retry>Opnieuw proberen</button></div>`;
  else el.innerHTML = h + fullFn();
}

/* Vandaag */
function renderFree() {
  fill('free', () => {
    const spent = freeSpent();
    const left = FREE_BUDGET - spent;
    const per = left / daysLeft();
    const leftPct = Math.max(0, Math.min(100, left / FREE_BUDGET * 100));
    const pacePct = 100 - (PERIOD.day - 1) / PERIOD.days * 100;
    return `
      <p class="free-label">Vrij te besteden tot ${PERIOD.end}</p>
      <p class="free-figure figure">${eur(left)}</p>
      <div class="meter" role="img" aria-label="${eur(left)} van ${eur(FREE_BUDGET)} over">
        <span class="meter-fill" style="--w:${leftPct}%"></span>
        <span class="meter-pace" style="--x:${pacePct}%"></span>
      </div>
      <dl class="stats">
        <div><dt>Per dag</dt><dd class="num">${eur(per, 2)}</dd></div>
        <div><dt>Dagen over</dt><dd class="num">${daysLeft()}</dd></div>
        <div><dt>Uitgegeven</dt><dd class="num">${eur(spent, 2)}</dd></div>
      </dl>
      <p class="pace-note">${leftPct >= pacePct ? 'Het streepje is waar je volgens schema zou staan. Je zit erboven: goed bezig.' : 'Het streepje is waar je volgens schema zou staan. Je geeft sneller uit dan gepland.'}</p>`;
  });
  updateCheck();
}
function updateCheck() {
  const out = $('#check-out');
  const raw = $('#check-amount').value.trim();
  const n = parseEur(raw);
  out.className = 'check-out';
  if (!raw) { out.textContent = 'Typ een bedrag en je ziet meteen of het past.'; return; }
  if (n === null || n <= 0) { out.textContent = 'Dat is geen bedrag. Typ bijvoorbeeld 25 of 25,50.'; return; }
  const left = FREE_BUDGET - freeSpent();
  const after = left - n;
  const per = after / daysLeft();
  if (after < 0) {
    out.classList.add('is-no');
    out.textContent = `Past niet: je komt ${eur(-after, 2)} tekort. Wil je het toch, haal het dan uit een potje in Plan.`;
  } else if (per < 3) {
    out.classList.add('is-tight');
    out.textContent = `Kan, maar daarna heb je nog ${eur(per, 2)} per dag tot ${PERIOD.end}.`;
  } else {
    out.classList.add('is-yes');
    out.textContent = `Past. Daarna nog ${eur(after)} over, ${eur(per, 2)} per dag.`;
  }
}

function slipHTML(stamped) {
  const potRows = POTS.map(p => `<li><span>${esc(p.name)}</span><span class="num">${eur(p.month)}</span></li>`).join('');
  const rows = SLIP.map(r => `
    <li class="${r.pots ? 'has-sub' : ''}"><span>${r.label}</span><span class="num">${eur(r.amount)}</span>
      ${r.pots ? `<ul class="slip-sub">${potRows}</ul>` : ''}
    </li>`).join('');
  const total = SLIP.reduce((a, r) => a + r.amount, 0);
  return `
    <div class="slip ${stamped ? 'is-stamped' : ''}">
      <div class="slip-top"><span>Loon ${PERIOD.name}</span><span class="num">${eur(SALARY)}</span></div>
      <ul class="slip-rows">${rows}</ul>
      <div class="slip-foot"><span>Niet verdeeld</span><span class="num">${eur(SALARY - total)}</span></div>
      ${stamped ? `<p class="stamp" role="status">Verdeeld<br>3 jan 09:12</p>` : ''}
    </div>`;
}
function renderPayday() {
  fill('payday', () => S.paid
    ? `<div class="plastic pay pay-done">${icon('check')}<div><p class="pay-title">Loon van ${PERIOD.name} is verdeeld</p><p class="pay-sub">De overschrijvingen staan klaar in je bankapp. Bekijk het in Plan.</p></div></div>`
    : `<div class="plastic pay">${icon('cash')}<div><p class="pay-title">Je loon is binnen: ${eur(SALARY)}</p><p class="pay-sub">Op je zichtrekening sinds vanmorgen. Het verdeelplan staat klaar.</p></div><button type="button" class="btn btn-primary" data-pay>Verdeel loon</button></div>`);
}

function txRow(t) {
  const c = cat(t.cat);
  const g = !t.cat && t.guess ? cat(t.guess) : null;
  const ic = (c || g || { icon: 'tag' }).icon;
  const shared = t.share ? `<span class="tag">${t.share === 100 ? 'Voor partner' : `Gedeeld ${100 - t.share}/${t.share}`}</span>` : '';
  const tint = TINT[t.cat || t.guess] || '--p-wed';
  const catLabel = c ? c.name : g ? `${g.name}?` : 'Kies categorie';
  return `
    <button type="button" class="tx" data-tx="${t.id}">
      <span class="tx-ic ${t.cat ? '' : 'is-open'}" style="--t: var(${tint})">${icon(ic)}</span>
      <span class="tx-main"><span class="tx-who">${esc(t.who)}</span><span class="tx-sub">${esc(catLabel)}</span></span>
      <span class="tx-right"><span class="tx-amt num ${t.amount > 0 ? 'is-in' : ''}">${eur(t.amount, 2)}</span>${shared}</span>
    </button>`;
}
function renderInbox() {
  const items = TX.filter(t => t.isNew);
  const extra = items.length ? `<span class="count-badge">${items.length}</span>` : '';
  const el = $('[data-region="inbox"]');
  if (S.state === 'vol' && !items.length) { el.innerHTML = head('inbox') + `<p class="state-msg">${STATES.inbox.empty}</p>`; return; }
  fill('inbox', () => `<ul class="inbox">${items.map(t => {
    const g = t.guess ? cat(t.guess) : null;
    return `<li>
      ${txRow(t)}
      <div class="inbox-actions">
        ${g ? `<button type="button" class="btn btn-small" data-accept="${t.id}">${icon('check')}${esc(g.name)}</button>` : `<button type="button" class="btn btn-small" data-tx="${t.id}">${icon('tag')}Kies categorie</button>`}
        <button type="button" class="btn btn-small" data-share="${t.id}" aria-pressed="${t.share === 100 - S.split}">${icon('split')}Deel ${S.split}/${100 - S.split}</button>
      </div>
    </li>`;
  }).join('')}</ul>`, extra);
}
function renderBudgets() {
  fill('budgets', () => `<ul class="bars">${CATS.filter(c => c.budget).map(c => {
    const spent = -TX.filter(t => (t.cat || t.guess) === c.id && t.amount < 0 && t.date >= '2025-01-01').reduce((a, t) => a + myPart(t), 0);
    const left = c.budget - spent;
    const w = Math.max(0, Math.min(100, spent / c.budget * 100));
    return `<li><div class="bar-line"><span>${icon(c.icon)}${c.name}</span><span class="num"><b>${eur(left)}</b> over van ${eur(c.budget)}</span></div><span class="bar"><span style="--w:${w}%"></span></span></li>`;
  }).join('')}</ul>`);
}
function renderPartner() {
  fill('partner', () => {
    const owes = partnerOwes();
    return `<div class="owe"><p><span class="owe-figure num">${eur(Math.abs(owes), 2)}</span><span>${owes >= 0 ? 'krijg je nog van je partner' : 'ben je je partner schuldig'}</span></p><button type="button" class="btn btn-small" data-settle>Afrekenen</button></div>
      <div class="split split-default">
        <label for="split-default">Standaard verdelen</label>
        <input class="range" type="range" id="split-default" min="0" max="100" step="5" value="${S.split}" style="--v:${S.split}%" aria-describedby="split-default-out">
        <p class="split-out" id="split-default-out">${splitOut(S.split)}</p>
      </div>
      <p class="hint">Geldt voor nieuwe gedeelde betalingen. Per betaling kun je het nog aanpassen. Gedeelde betalingen tellen alleen voor jouw deel mee in je budget.</p>`;
  });
}
function renderSignals() {
  fill('signals', () => `<ul class="signals">
    <li>${icon('alert')}<span>Bankkoppeling verloopt over 12 dagen.</span><a href="#vandaag" class="link">Vernieuwen</a></li>
    <li>${icon('cal')}<span>Verzekering auto, ${eur(420)}, wordt half februari afgeschreven. Potje jaarlijkse kosten dekt het.</span></li>
  </ul>`);
}

function renderBalance() {
  const end = BAL.proj[BAL.proj.length - 1];
  fill('balance', () => `<div class="chart" data-chart="balance" role="img" aria-label="Saldo zichtrekening: ${eur(BAL.act[0])} op 4 december, ${eur(BAL.act[29])} op 2 januari, ${eur(1240)} vandaag na je loon, verwacht ${eur(end)} op 31 januari."></div>
    <p class="hint">Volle lijn: je saldo. Stippellijn: wat er volgens je plan nog afgaat.</p>`,
    `<span class="region-note">verwacht <b class="num">${eur(end)}</b> op 31 jan</span>`);
}
function renderBills() {
  const month = BILLS.filter(b => b.date < '2025-02-01' && !b.pot).reduce((a, b) => a + b.amount, 0);
  fill('bills', () => `<ul class="bills">${BILLS.map(b => {
    const d = new Date(b.date + 'T12:00:00');
    const n = daysUntil(b.date);
    return `<li>
      <span class="bill-date" aria-hidden="true"><b>${d.getDate()}</b><span>${d.toLocaleDateString('nl-BE', { month: 'short' })}</span></span>
      <span class="bill-main"><span class="row-name">${esc(b.who)}</span><span class="row-sub">${esc(b.what)}, over ${n} dagen</span></span>
      <span class="num">${eur(b.amount, 2)}</span>
    </li>`;
  }).join('')}</ul>`, `<span class="region-note"><b class="num">${eur(month, 2)}</b> nog deze maand</span>`);
}

/* Transacties */
function renderTxList() {
  const q = S.q.toLowerCase();
  const list = TX.filter(t => {
    if (S.filter === 'nieuw' && !t.isNew) return false;
    if (S.filter === 'gedeeld' && !t.share) return false;
    if (S.filter === 'in' && t.amount <= 0) return false;
    if (q && !(t.who + ' ' + t.what).toLowerCase().includes(q)) return false;
    return true;
  });
  $$('[data-count="nieuw"]').forEach(e => e.textContent = newCount() || '');
  const el = $('[data-region="txlist"]');
  if (S.state === 'vol' && !list.length) { el.innerHTML = `<p class="state-msg">${STATES.txlist.empty}</p>`; return; }
  fill('txlist', () => {
    const days = [...new Set(list.map(t => t.date))];
    return days.map(d => {
      const rows = list.filter(t => t.date === d);
      const sum = rows.reduce((a, t) => a + t.amount, 0);
      return `<section class="day"><h2 class="day-head"><span>${dayName(d)}</span><span class="num">${eur(sum, 2)}</span></h2><ul class="tx-list">${rows.map(t => `<li>${txRow(t)}</li>`).join('')}</ul></section>`;
    }).join('');
  });
}

/* Plan */
function renderSlip() {
  fill('slip', () => `${slipHTML(S.paid)}
    <div class="slip-actions">${S.paid ? `<p class="hint">Verdeeld op 3 januari. Volgende loon verwacht rond 3 februari.</p>` : `<button type="button" class="btn btn-primary" data-pay>Verdeel loon</button><p class="hint">Elke maand hetzelfde plan, tenzij je het aanpast.</p>`}</div>`);
}
function renderPots() {
  fill('pots', () => potsViz() + `<div class="tray">${POTS.map(p => {
    const lvl = p.goal ? Math.min(100, p.saved / p.goal * 100) : 60;
    return `<button type="button" class="plastic pot" data-pot="${p.id}" style="--t: var(${p.tint}); --lvl:${lvl}%">
      <span class="pot-level" aria-hidden="true"></span>
      <span class="pot-top">${icon(p.icon)}<span class="pot-name">${esc(p.name)}</span></span>
      <span class="pot-saved num">${eur(p.saved)}</span>
      <span class="pot-goal">${p.goal ? `van ${eur(p.goal)}, ${p.when}` : 'Buffer voor verzekeringen en taksen'}</span>
      <span class="pot-month num">+${eur(p.month)} per maand</span>
    </button>`;
  }).join('')}</div>`, `<span class="region-note num">${eur(POTS.reduce((a, p) => a + p.saved, 0))} gespaard</span>`);
}
function potsViz() {
  const total = POTS.reduce((a, p) => a + p.saved, 0);
  const share = p => Math.round(p.saved / total * 100);
  const legend = `<ul class="legend">${POTS.map(p => `<li data-hl="${p.id}"><i class="sw" style="background: var(${p.viz})" aria-hidden="true"></i><span class="legend-name">${esc(p.name)}</span><span class="num legend-amt">${eur(p.saved)}</span><span class="num legend-pct">${share(p)}&nbsp;%</span></li>`).join('')}</ul>`;
  if (S.look === 'c') {
    return `<div class="pots-viz is-bar">
      <div class="segbar" role="img" aria-label="Verdeling van ${eur(total)} over ${POTS.length} potjes">${POTS.map(p => `<span class="segbar-part" tabindex="0" data-tip-n="${esc(p.name)}" data-tip-v="${eur(p.saved)}, ${share(p)} %" data-tip-k="${p.viz}" data-id="${p.id}" style="flex-grow:${p.saved}; background: var(${p.viz})"></span>`).join('')}</div>
      ${legend}</div>`;
  }
  const R = 78, T = 20, C = 90;
  let a = -Math.PI / 2;
  const arcs = POTS.map(p => {
    const a2 = a + p.saved / total * Math.PI * 2;
    const big = a2 - a > Math.PI ? 1 : 0;
    const pt = (r, t) => `${(C + r * Math.cos(t)).toFixed(2)} ${(C + r * Math.sin(t)).toFixed(2)}`;
    const d = `M${pt(R, a)} A${R} ${R} 0 ${big} 1 ${pt(R, a2)} L${pt(R - T, a2)} A${R - T} ${R - T} 0 ${big} 0 ${pt(R - T, a)} Z`;
    a = a2;
    return `<path class="arc" d="${d}" style="fill: var(${p.viz})" tabindex="0" data-id="${p.id}" data-tip-n="${esc(p.name)}" data-tip-v="${eur(p.saved)}, ${share(p)} %" data-tip-k="${p.viz}"></path>`;
  }).join('');
  return `<div class="pots-viz">
    <div class="donut">
      <svg viewBox="0 0 180 180" role="img" aria-label="Verdeling van ${eur(total)} over ${POTS.length} potjes, details in de lijst ernaast">${arcs}</svg>
      <p class="donut-center"><span class="figure">${eur(total)}</span><span>gespaard</span></p>
    </div>
    ${legend}</div>`;
}
function renderCatBudgets() {
  fill('catbudgets', () => `<table class="tbl">
    <thead><tr><th scope="col">Categorie</th><th scope="col" class="num">Budget</th><th scope="col" class="num">Vorige maand</th></tr></thead>
    <tbody>${CATS.filter(c => c.budget).map((c, i) => `<tr><td>${icon(c.icon)}${c.name}</td><td class="num">${eur(c.budget)}</td><td class="num">${eur([231, 118, 25, 140, 64][i] || 0)}</td></tr>`).join('')}</tbody>
  </table>`);
}

/* Vermogen */
function renderWorth() {
  const inv = FUNDS.reduce((a, f) => a + f.now, 0);
  const total = ACCOUNTS.reduce((a, x) => a + x.amount, 0) + inv;
  fill('worth', () => `<p class="free-label">Jouw vermogen, zonder huis en zonder de kinderen</p>
    <p class="free-figure figure">${eur(total)}</p>
    <dl class="stats">
      <div><dt>Op rekeningen</dt><dd class="num">${eur(total - inv)}</dd></div>
      <div><dt>Belegd</dt><dd class="num">${eur(inv)}</dd></div>
      <div><dt>Deze maand</dt><dd class="num is-in">+${eur(410)}</dd></div>
    </dl>`);
}
function renderAccounts() {
  fill('accounts', () => `<ul class="rows">${ACCOUNTS.map(a => `<li><span><span class="row-name">${a.name}</span><span class="row-sub">${a.note}</span></span><span class="num ${a.amount < 0 ? 'is-neg' : ''}">${eur(a.amount)}</span></li>`).join('')}</ul>`);
}
function fundTable(rows) {
  return `<table class="tbl">
    <thead><tr><th scope="col">Fonds</th><th scope="col" class="num">Ingelegd</th><th scope="col" class="num">Nu</th><th scope="col" class="num">Verschil</th></tr></thead>
    <tbody>${rows.map(f => {
      const d = f.cost ? (f.now - f.cost) / f.cost * 100 : null;
      return `<tr><td>${f.name}</td><td class="num">${f.cost ? eur(f.cost) : ''}</td><td class="num">${eur(f.now)}</td><td class="num ${d > 0 ? 'is-in' : ''}">${d === null ? '' : (d > 0 ? '+' : '') + pct(d)}</td></tr>`;
    }).join('')}</tbody>
  </table>`;
}
function renderInvest() {
  const gain = ETF.value[12] - ETF.cost[12];
  fill('invest', () => `
    <div class="chips chips-tight" role="group" aria-label="Periode">
      <button type="button" class="chip" data-range="6m" aria-pressed="${S.range === '6m'}">6 maanden</button>
      <button type="button" class="chip" data-range="1j" aria-pressed="${S.range === '1j'}">1 jaar</button>
    </div>
    <div class="chart" data-chart="etf" role="img" aria-label="Waarde van je beleggingen: ${eur(ETF.value[12])}, ingelegd ${eur(ETF.cost[12])}. Maandcijfers in de tabel eronder."></div>
    <details class="tbl-toggle"><summary>Toon als tabel</summary>
      <table class="tbl"><thead><tr><th scope="col">Maand</th><th scope="col" class="num">Ingelegd</th><th scope="col" class="num">Waarde</th></tr></thead>
      <tbody>${ETF.xs.map((x, i) => `<tr><td>${x.long}</td><td class="num">${eur(ETF.cost[i])}</td><td class="num">${eur(ETF.value[i])}</td></tr>`).join('')}</tbody></table>
    </details>
    ${fundTable(FUNDS)}
    <p class="hint">Bijgewerkt met je DEGIRO-overzicht van 1 januari.</p>`,
    `<span class="region-note is-in num">+${eur(gain)} winst</span>`);
}
function renderLoan() {
  fill('loan', () => {
    const paid = (LOAN.total - LOAN.left) / LOAN.total * 100;
    return `<p class="loan-line"><span class="owe-figure num">${eur(LOAN.left)}</span><span>nog af te lossen, jouw helft</span></p>
      <span class="bar bar-loan" role="img" aria-label="${pct(paid)} afgelost"><span style="--w:${paid}%"></span></span>
      <dl class="stats">
        <div><dt>Afgelost</dt><dd class="num">${pct(paid)}</dd></div>
        <div><dt>Per maand</dt><dd class="num">${eur(LOAN.monthly)}</dd></div>
        <div><dt>Laatste aflossing</dt><dd>${LOAN.end}</dd></div>
      </dl>`;
  });
}
function renderKids() { fill('kids', () => fundTable(KIDS) + `<p class="hint">Telt niet mee in jouw vermogen.</p>`); }

function renderAll() {
  renderFree(); renderPayday(); renderBalance(); renderInbox(); renderBills(); renderBudgets(); renderPartner(); renderSignals();
  renderTxList(); renderSlip(); renderPots(); renderCatBudgets();
  renderWorth(); renderAccounts(); renderInvest(); renderLoan(); renderKids();
  mountCharts();
}

/* Navigatie via de hash */
const VIEWS = ['vandaag', 'transacties', 'plan', 'vermogen'];
const FILTERS = { 'te-bekijken': 'nieuw', gedeeld: 'gedeeld', inkomsten: 'in' };
function route() {
  const h = location.hash.slice(1);
  let view = VIEWS.includes(h) ? h : 'vandaag';
  if (FILTERS[h]) { view = 'transacties'; S.filter = FILTERS[h]; }
  else if (view === 'transacties' && h === 'transacties') S.filter = 'alles';
  S.view = view;
  $$('[data-view]').forEach(v => v.hidden = v.dataset.view !== view);
  $$('[data-tab]').forEach(a => a.dataset.tab === view ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'));
  $$('[data-filter]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.filter === S.filter)));
  renderTxList();
  mountCharts();
}

/* Dialogen */
function openTx(id) {
  const t = TX.find(x => x.id === id);
  S.openTx = id;
  $('#d-tx-title').textContent = t.who;
  const amt = $('#d-tx-amount');
  amt.textContent = eur(t.amount, 2);
  amt.classList.toggle('is-in', t.amount > 0);
  $('#d-tx-meta').innerHTML = `<div><dt>Datum</dt><dd>${dayName(t.date)}</dd></div><div><dt>Rekening</dt><dd>${esc(t.acc)}</dd></div><div><dt>Omschrijving</dt><dd>${esc(t.what)}</dd></div>`;
  const cur = t.cat || t.guess;
  $('#d-tx-cats').innerHTML = CATS.map(c => `<label class="catopt"><input type="radio" name="cat" value="${c.id}" ${c.id === cur ? 'checked' : ''}>${icon(c.icon)}<span>${c.name}</span></label>`).join('');
  $('#d-tx-shared').checked = !!t.share;
  $('#d-tx-range').value = t.share ? 100 - t.share : S.split;
  syncTxSplit();
  $('#d-tx-pot').innerHTML = `<option value="">Niet uit een potje</option>` + POTS.map(p => `<option value="${p.id}" ${t.pot === p.id ? 'selected' : ''}>${esc(p.name)}</option>`).join('');
  $('#d-tx-rule').checked = false;
  $('#d-tx-rule-text').textContent = `Voortaan alles van ${t.who} zo indelen`;
  $('#d-tx').showModal();
}
$('#d-tx').addEventListener('close', () => {
  const d = $('#d-tx');
  if (d.returnValue !== 'save') return;
  const t = TX.find(x => x.id === S.openTx);
  const f = $('#f-tx');
  const c = f.querySelector('[name="cat"]:checked');
  if (c) { t.cat = c.value; t.isNew = false; }
  t.share = $('#d-tx-shared').checked ? 100 - Number($('#d-tx-range').value) : 0;
  t.pot = $('#d-tx-pot').value || null;
  renderAll();
});

function openPay() {
  $('#d-pay-slip').innerHTML = slipHTML(S.paid);
  $('#d-pay-actions').innerHTML = S.paid
    ? `<button type="submit" value="done" class="btn btn-primary">Klaar</button>`
    : `<button type="submit" value="cancel" class="btn">Later</button><button type="button" class="btn btn-primary" id="d-pay-go">Bevestig verdeling</button>`;
  $('#d-pay').showModal();
}
$('#d-pay').addEventListener('click', e => {
  if (e.target.closest('#d-pay-go')) {
    S.paid = true;
    openPay();
    renderAll();
    $('#d-pay-actions .btn-primary').focus();
  }
});

function openPot(id) {
  const p = POTS.find(x => x.id === id);
  S.openPot = id;
  $('#d-pot-title').textContent = p.name;
  $('#d-pot-meta').innerHTML = `<div><dt>Gespaard</dt><dd class="num">${eur(p.saved)}</dd></div>${p.goal ? `<div><dt>Doel</dt><dd class="num">${eur(p.goal)}, ${p.when}</dd></div>` : ''}<div><dt>Per maand</dt><dd class="num">${eur(p.month)}</dd></div>`;
  $('#d-pot-amount').value = '';
  $('#d-pot').showModal();
}
$('#d-pot').addEventListener('close', () => {
  if ($('#d-pot').returnValue !== 'save') return;
  const p = POTS.find(x => x.id === S.openPot);
  const n = parseEur($('#d-pot-amount').value);
  if (!n) return;
  const dir = $('#f-pot [name="dir"]:checked').value;
  p.saved = Math.max(0, p.saved + (dir === 'in' ? n : -n));
  renderPots();
});

/* Verdeling in de transactie */
function syncTxSplit() {
  const t = TX.find(x => x.id === S.openTx);
  const r = $('#d-tx-range');
  const on = $('#d-tx-shared').checked;
  $('#d-tx-splitbox').hidden = !on;
  r.style.setProperty('--v', r.value + '%');
  $('#d-tx-splitout').innerHTML = splitOut(Number(r.value), t ? Math.abs(t.amount) : 0);
  $$('#d-tx-splitbox [data-preset]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.preset === r.value)));
}
$('#d-tx-shared').addEventListener('change', syncTxSplit);
$('#d-tx-range').addEventListener('input', syncTxSplit);
$('#d-tx-splitbox').addEventListener('click', e => {
  const b = e.target.closest('[data-preset]');
  if (b) { $('#d-tx-range').value = b.dataset.preset; syncTxSplit(); }
});

/* Grafieken: lijnen met kruisdraad, tooltip ook met het toetsenbord */
const tip = $('#tip');
function showTip(x, y, head, rows) {
  tip.replaceChildren();
  if (head) { const h = document.createElement('p'); h.className = 'tip-head'; h.textContent = head; tip.append(h); }
  rows.forEach(([val, name, key, dash]) => {
    const r = document.createElement('p'); r.className = 'tip-row';
    const k = document.createElement('i'); k.className = 'tip-key' + (dash ? ' is-dash' : ''); k.style.setProperty('--k', `var(${key})`);
    const v = document.createElement('b'); v.textContent = val;
    const n = document.createElement('span'); n.textContent = name;
    r.append(k, v, n); tip.append(r);
  });
  tip.hidden = false;
  const w = tip.offsetWidth, h = tip.offsetHeight;
  const left = Math.min(innerWidth - w - 8, Math.max(8, x + 14));
  const top = Math.max(8, y - h - 12);
  tip.style.transform = `translate(${left}px, ${top}px)`;
}
const hideTip = () => { tip.hidden = true; };

function niceTicks(min, max, n = 4) {
  const span = max - min || 1;
  const mag = 10 ** Math.floor(Math.log10(span / n));
  const step = [1, 2, 2.5, 5, 10].map(m => m * mag).find(s => span / s <= n);
  const lo = Math.floor(min / step) * step, hi = Math.ceil(max / step) * step;
  const ticks = [];
  for (let v = lo; v <= hi + step / 2; v += step) ticks.push(v);
  return { lo, hi, ticks };
}
const axisEur = v => v === 0 ? '0' : Math.abs(v) >= 1000 ? `${(v / 1000).toLocaleString('nl-BE', { maximumFractionDigits: 1 })}k` : String(v);

function lineChart(host, cfg) {
  const w = Math.max(260, host.clientWidth);
  const h = S.look === 'c' ? 150 : 190;
  const pl = 36, pr = cfg.labels ? 86 : 12, pt = 14, pb = 24;
  const all = cfg.series.flatMap(s => s.values.filter(v => v != null));
  const { lo, hi, ticks } = niceTicks(cfg.zero ? Math.min(0, ...all) : Math.min(...all), Math.max(...all));
  const n = cfg.xs.length;
  const X = i => pl + i * (w - pl - pr) / (n - 1);
  const Y = v => pt + (hi - v) / (hi - lo) * (h - pt - pb);
  const path = vals => { let d = '', pen = false; vals.forEach((v, i) => { if (v == null) { pen = false; return; } d += `${pen ? 'L' : 'M'}${X(i).toFixed(1)} ${Y(v).toFixed(1)}`; pen = true; }); return d; };
  const grid = ticks.map(t => `<line class="grid" x1="${pl}" x2="${w - pr}" y1="${Y(t)}" y2="${Y(t)}"/><text class="axis" x="${pl - 6}" y="${Y(t) + 4}" text-anchor="end">${axisEur(t)}</text>`).join('');
  const xl = cfg.xTicks.map(i => `<text class="axis" x="${X(i)}" y="${h - 6}" text-anchor="${i === 0 ? 'start' : i === n - 1 ? 'end' : 'middle'}">${esc(cfg.xs[i].short)}</text>`).join('');
  let area = '';
  if (cfg.area) {
    const s = cfg.series[0].values; const idx = s.map((v, i) => v == null ? -1 : i).filter(i => i >= 0);
    area = `<path class="area" d="${path(s)} L${X(idx[idx.length - 1])} ${Y(lo)} L${X(idx[0])} ${Y(lo)} Z"/>`;
  }
  const lines = cfg.series.map(s => `<path class="ln ${s.cls}" d="${path(s.values)}"/>`).join('');
  // eindlabels, uit elkaar geduwd als ze te dicht staan
  let labs = '';
  if (cfg.labels) {
    const L = cfg.series.filter(s => s.label).map(s => { const i = s.values.map((v, j) => v == null ? -1 : j).filter(j => j >= 0).pop(); return { s, i, y: Y(s.values[i]) }; });
    L.sort((p, q) => p.y - q.y);
    for (let k = 1; k < L.length; k++) if (L[k].y - L[k - 1].y < 30) L[k].y = L[k - 1].y + 30;
    labs = L.map(o => `<text class="endlab" x="${X(o.i) + 8}" y="${o.y - 2}"><tspan class="endlab-n">${esc(o.s.name)}</tspan><tspan x="${X(o.i) + 8}" dy="14" class="endlab-v">${eur(o.s.values[o.i])}</tspan></text>`).join('');
  }
  const mark = cfg.mark != null ? `<line class="today" x1="${X(cfg.mark)}" x2="${X(cfg.mark)}" y1="${pt}" y2="${h - pb}"/><text class="axis axis-strong" x="${X(cfg.mark) + 4}" y="${pt + 8}">vandaag</text>` : '';
  host.innerHTML = `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" tabindex="0" aria-hidden="true" focusable="true">
    ${grid}${xl}${area}${mark}${lines}${labs}
    <g class="xh" hidden><line x1="0" x2="0" y1="${pt}" y2="${h - pb}"/>${cfg.series.map(s => `<circle r="4" class="dot ${s.cls}"/>`).join('')}</g>
    <rect class="hit" x="${pl}" y="0" width="${w - pl - pr}" height="${h}"/>
  </svg>`;
  const svg = host.firstElementChild, g = svg.querySelector('.xh');
  let cur = n - 1;
  const show = i => {
    cur = Math.max(0, Math.min(n - 1, i));
    g.hidden = false;
    const x = X(cur);
    g.querySelector('line').setAttribute('x1', x); g.querySelector('line').setAttribute('x2', x);
    const rows = [];
    cfg.series.forEach((s, k) => {
      const c = g.querySelectorAll('circle')[k], v = s.values[cur];
      c.style.display = v == null ? 'none' : '';
      if (v != null) { c.setAttribute('cx', x); c.setAttribute('cy', Y(v)); rows.push([eur(v, cfg.cents ? 2 : 0), s.name, s.key, s.dash]); }
    });
    const r = svg.getBoundingClientRect();
    showTip(r.left + x, r.top + pt + 20, cfg.xs[cur].long || cfg.xs[cur].short, rows);
  };
  const hide = () => { g.hidden = true; hideTip(); };
  svg.addEventListener('pointermove', e => { const r = svg.getBoundingClientRect(); show(Math.round((e.clientX - r.left - pl) / ((w - pl - pr) / (n - 1)))); });
  svg.addEventListener('pointerleave', hide);
  svg.addEventListener('focus', () => show(cur));
  svg.addEventListener('blur', hide);
  svg.addEventListener('keydown', e => {
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault(); show(cur + (e.key === 'ArrowLeft' ? -1 : 1)); }
    if (e.key === 'Escape') hide();
  });
}

function mountCharts() {
  if (S.state !== 'vol') return;
  const bal = $('[data-chart="balance"]');
  if (bal && bal.offsetParent) lineChart(bal, {
    xs: BAL.xs, xTicks: [0, 14, 28, 58], zero: true, area: true, mark: BAL.today, cents: true,
    series: [
      { name: 'Saldo', values: BAL.act, cls: 'ln-main', key: '--color-accent' },
      { name: 'Verwacht', values: BAL.proj, cls: 'ln-proj', key: '--color-accent', dash: true },
    ],
  });
  const etf = $('[data-chart="etf"]');
  if (etf && etf.offsetParent) {
    const from = S.range === '6m' ? 6 : 0;
    const xs = ETF.xs.slice(from);
    lineChart(etf, {
      xs, xTicks: xs.map((_, i) => i).filter(i => i % (S.range === '6m' ? 2 : 3) === 0 || i === xs.length - 1).filter((i, _, a) => i === xs.length - 1 || xs.length - 1 - i > 1),
      labels: true,
      series: [
        { name: 'Waarde', values: ETF.value.slice(from), cls: 'ln-main', key: '--color-accent', label: true },
        { name: 'Ingelegd', values: ETF.cost.slice(from), cls: 'ln-ghost', key: '--color-muted', dash: true, label: true },
      ],
    });
  }
}
new ResizeObserver(() => mountCharts()).observe($('#main'));

/* Tooltip op potjes (cirkel, balk) */
function markTip(el) {
  const r = el.getBoundingClientRect();
  showTip(r.left + r.width / 2, r.top, null, [[el.dataset.tipV, el.dataset.tipN, el.dataset.tipK]]);
  const id = el.dataset.id;
  $$('.legend [data-hl]').forEach(li => li.classList.toggle('is-hl', li.dataset.hl === id));
}
function markOff() { hideTip(); $$('.legend .is-hl').forEach(li => li.classList.remove('is-hl')); }
document.addEventListener('pointerover', e => { const m = e.target.closest('[data-tip-v]'); if (m) markTip(m); });
document.addEventListener('pointerout', e => { const m = e.target.closest('[data-tip-v]'); if (m) markOff(); });
document.addEventListener('focusin', e => { if (e.target.matches('[data-tip-v]')) markTip(e.target); });
document.addEventListener('focusout', e => { if (e.target.matches('[data-tip-v]')) markOff(); });

/* Standaardverdeling met de partner */
document.addEventListener('input', e => {
  if (e.target.id !== 'split-default') return;
  S.split = Number(e.target.value);
  e.target.style.setProperty('--v', S.split + '%');
  $('#split-default-out').innerHTML = splitOut(S.split);
});
document.addEventListener('change', e => { if (e.target.id === 'split-default') { renderInbox(); } });

/* Ontwerp kiezen */
function setLook(v) {
  S.look = v;
  document.documentElement.dataset.look = v;
  $('#look-note').textContent = LOOKS[v];
  renderAll();
}
$('#look-switch').addEventListener('change', e => setLook(e.target.value));

/* Klikken */
document.addEventListener('click', e => {
  const b = e.target.closest('button, a');
  if (!b) return;
  if (b.dataset.tx) { openTx(Number(b.dataset.tx)); return; }
  if (b.dataset.accept) { const t = TX.find(x => x.id === Number(b.dataset.accept)); t.cat = t.guess; t.isNew = false; renderAll(); return; }
  if (b.dataset.share) { const t = TX.find(x => x.id === Number(b.dataset.share)); t.share = t.share === 100 - S.split ? 0 : 100 - S.split; renderAll(); $(`[data-share="${t.id}"]`)?.focus(); return; }
  if ('pay' in b.dataset) { openPay(); return; }
  if (b.dataset.pot) { openPot(b.dataset.pot); return; }
  if (b.dataset.filter) {
    S.filter = b.dataset.filter;
    const back = Object.entries(FILTERS).find(([, v]) => v === S.filter);
    history.replaceState(null, '', '#' + (back ? back[0] : 'transacties'));
    route(); return;
  }
  if (b.dataset.range) { S.range = b.dataset.range; renderInvest(); mountCharts(); return; }
  if ('retry' in b.dataset) { S.state = 'vol'; $('#state-switch [value="vol"]').checked = true; renderAll(); return; }
});
$('#check-amount').addEventListener('input', updateCheck);
$('#check').addEventListener('submit', e => e.preventDefault());
$('#tx-search').addEventListener('input', e => { S.q = e.target.value; renderTxList(); });
$('#state-switch').addEventListener('change', e => { S.state = e.target.value; renderAll(); });
addEventListener('hashchange', route);

setLook('a');
route();
}
