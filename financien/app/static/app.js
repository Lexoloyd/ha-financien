(() => {
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const PARTNER = window.PARTNER || 'Partner';
const fmt0 = new Intl.NumberFormat('nl-BE', { style: 'currency', currency: 'EUR', maximumFractionDigits: 0 });
const fmt2 = new Intl.NumberFormat('nl-BE', { style: 'currency', currency: 'EUR', minimumFractionDigits: 2 });
const eur = (cents, d = 0) => (d ? fmt2 : fmt0).format(cents / 100).replace(/\s/g, '\u00a0');
const parseEur = s => {
  const n = parseFloat(String(s).replace(/\s|€/g, '').replace(/\.(?=\d{3}(\D|$))/g, '').replace(',', '.'));
  return Number.isFinite(n) ? Math.round(n * 100) : null;
};
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };

// Melding na een paar seconden verbergen
const toast = $('.toast');
if (toast) setTimeout(() => toast.remove(), 5000);

// Terugkeer van de bank: de terugkeerpagina bewaart de code in localStorage (zelfde domein als HA)
(function () {
  const KEY = 'financien_bank_callback';
  function check() {
    let raw;
    try { raw = localStorage.getItem(KEY); } catch (e) { return; }
    if (!raw) return;
    try {
      const data = JSON.parse(raw);
      localStorage.removeItem(KEY);
      if (!data.code || Date.now() - (data.at || 0) > 15 * 60 * 1000) return;
      const p = new URLSearchParams({ code: data.code, state: data.state || '' });
      window.location.href = 'bank/terug?' + p.toString();
    } catch (e) { /* negeren */ }
  }
  check();
  if (document.body.dataset.waitBank) setInterval(check, 2000);
})();

// Kopieerknoppen
$$('[data-copy]').forEach(b => b.addEventListener('click', () => {
  navigator.clipboard?.writeText(b.dataset.copy);
  b.textContent = 'Gekopieerd';
}));

// Bevestiging voor verwijderknoppen
$$('form[data-confirm]').forEach(f => f.addEventListener('submit', e => { if (!confirm(f.dataset.confirm)) e.preventDefault(); }));

// Vinkje toont of verbergt een blok
$$('[data-toggle]').forEach(cb => {
  const target = document.getElementById(cb.dataset.toggle);
  const sync = () => { if (target) target.hidden = !cb.checked; };
  cb.addEventListener('change', sync);
  sync();
});

// Voorstelknoppen vullen een veld in
document.addEventListener('click', e => {
  const b = e.target.closest('[data-fill]');
  if (!b) return;
  const f = document.getElementById(b.dataset.fill);
  if (f) { f.value = b.dataset.value; f.focus(); }
});

/* ---------- Verdeling met de partner ---------- */
function splitHTML(out, me, cents) {
  out.replaceChildren();
  const part = (label, pct, cls) => {
    const s = el('span');
    s.append(el('i', 'sw ' + cls), document.createTextNode(label + ' '), el('b', 'num', pct + '\u00a0%'));
    if (cents) s.append(document.createTextNode(' '), el('span', 'split-eur num', eur(cents * pct / 100, 2)));
    return s;
  };
  out.append(part('Jij', me, 'sw-me'), part(PARTNER, 100 - me, 'sw-other'));
}
function paintRange(r) {
  const v = Number(r.value);
  r.style.setProperty('--v', v + '%');
  r.classList.toggle('is-solo', r.classList.contains('range-sm') && v >= 100);
  r.classList.toggle('is-all', v <= 0);
}

// Grote regelaars met uitleg eronder (standaard, betaling van partner, transactiedetail)
$$('input.range:not(.range-sm)').forEach(r => {
  const out = document.getElementById(r.getAttribute('aria-describedby'));
  const amountInput = r.dataset.splitAmount ? $(r.dataset.splitAmount) : null;
  const fixed = r.dataset.cents ? Number(r.dataset.cents) : 0;
  const sync = () => { paintRange(r); if (out) splitHTML(out, Number(r.value), amountInput ? parseEur(amountInput.value) || 0 : fixed); };
  r.addEventListener('input', sync);
  amountInput?.addEventListener('input', sync);
  sync();
});
document.addEventListener('click', e => {
  const b = e.target.closest('[data-preset]');
  if (!b) return;
  const r = document.getElementById(b.dataset.for);
  if (!r) return;
  r.value = b.dataset.preset;
  r.dispatchEvent(new Event('input', { bubbles: true }));
  r.dispatchEvent(new Event('change', { bubbles: true }));
});

// Standaardverdeling: meteen bewaren
const def = $('#split-default');
def?.addEventListener('change', () => {
  fetch('api/standaardverdeling', { method: 'POST', body: new URLSearchParams({ my_share: def.value }) });
});

// Regelaar per betaling: meteen bewaren
function lineText(out, v) {
  out.replaceChildren();
  if (v >= 100) out.append('Alleen jij');
  else if (v <= 0) out.append('Alles voor ' + PARTNER);
  else out.append('Jij ', el('b', '', String(v)), ' / ' + PARTNER + ' ', el('b', '', String(100 - v)));
}
function updateBalance(cents, text) {
  $$('[data-partner-balance]').forEach(e => { e.textContent = text; });
  $$('[data-partner-text]').forEach(e => {
    e.textContent = cents > 0 ? `krijg je nog van ${PARTNER}` : cents < 0 ? `ben je ${PARTNER} schuldig` : 'jullie staan quitte';
  });
}
$$('form[data-share-tx]').forEach(f => {
  const r = $('input', f), out = $('output', f);
  let timer;
  const sync = () => { paintRange(r); lineText(out, Number(r.value)); };
  r.addEventListener('input', () => { sync(); f.classList.remove('is-saved'); });
  r.addEventListener('change', () => {
    clearTimeout(timer);
    f.classList.add('is-saving');
    fetch(f.getAttribute('action'), { method: 'POST', body: new URLSearchParams({ my_share: r.value }) })
      .then(res => res.ok ? res.json() : Promise.reject(res))
      .then(d => {
        f.classList.remove('is-saving'); f.classList.add('is-saved');
        updateBalance(d.balance, d.balance_text);
        timer = setTimeout(() => f.classList.remove('is-saved'), 1800);
      })
      .catch(() => { f.classList.remove('is-saving'); out.textContent = 'Niet bewaard, probeer opnieuw'; });
  });
  f.addEventListener('submit', e => e.preventDefault());
  sync();
});

/* ---------- Past een aankoop? ---------- */
const fit = $('#fit');
if (fit) {
  const input = $('#fit-amount'), out = $('#fit-out');
  const left = Number(fit.dataset.left), days = Math.max(1, Number(fit.dataset.days)), end = fit.dataset.end;
  const update = () => {
    const raw = input.value.trim();
    const n = parseEur(raw);
    out.className = 'fit-out';
    if (!raw) { out.textContent = 'Typ een bedrag en je ziet meteen of het past.'; return; }
    if (n === null || n <= 0) { out.textContent = 'Dat is geen bedrag. Typ bijvoorbeeld 25 of 25,50.'; return; }
    const after = left - n, per = after / days;
    if (after < 0) { out.classList.add('is-no'); out.textContent = `Past niet: je komt ${eur(-after, 2)} tekort. Wil je het toch, haal het dan uit een potje.`; }
    else if (per < 300) { out.classList.add('is-tight'); out.textContent = `Kan, maar daarna heb je nog ${eur(per, 2)} per dag tot ${end}.`; }
    else { out.classList.add('is-yes'); out.textContent = `Past. Daarna nog ${eur(after)} over, ${eur(per, 2)} per dag.`; }
  };
  input.addEventListener('input', update);
  fit.addEventListener('submit', e => e.preventDefault());
}

/* ---------- Grafieken ---------- */
const tip = $('#tip');
function showTip(x, y, head, rows) {
  tip.replaceChildren();
  if (head) tip.append(el('p', 'tip-head', head));
  rows.forEach(([val, name, key, dash]) => {
    const r = el('p', 'tip-row');
    const k = el('i', 'tip-key' + (dash ? ' is-dash' : '')); k.style.setProperty('--k', `var(${key})`);
    r.append(k, el('b', '', val), el('span', '', name));
    tip.append(r);
  });
  tip.hidden = false;
  const w = tip.offsetWidth, h = tip.offsetHeight;
  tip.style.transform = `translate(${Math.min(innerWidth - w - 8, Math.max(8, x + 14))}px, ${Math.max(8, y - h - 12)}px)`;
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
const axisEur = c => { const v = c / 100; return v === 0 ? '0' : Math.abs(v) >= 1000 ? `${(v / 1000).toLocaleString('nl-BE', { maximumFractionDigits: 1 })}k` : String(Math.round(v)); };
const MONTHS = ['jan', 'feb', 'mrt', 'apr', 'mei', 'jun', 'jul', 'aug', 'sep', 'okt', 'nov', 'dec'];
const shortDate = iso => `${Number(iso.slice(8, 10))} ${MONTHS[Number(iso.slice(5, 7)) - 1]}`;
const esc = v => String(v).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

function lineChart(host, cfg) {
  const w = Math.max(260, host.clientWidth), h = 190;
  const pl = 38, pr = 12, pt = 14, pb = 24;
  const all = cfg.series.flatMap(s => s.values.filter(v => v != null));
  if (!all.length) return;
  const { lo, hi, ticks } = niceTicks(Math.min(0, ...all), Math.max(...all));
  const n = cfg.xs.length;
  const X = i => pl + (n > 1 ? i * (w - pl - pr) / (n - 1) : 0);
  const Y = v => pt + (hi - v) / (hi - lo) * (h - pt - pb);
  const path = vals => { let d = '', pen = false; vals.forEach((v, i) => { if (v == null) { pen = false; return; } d += `${pen ? 'L' : 'M'}${X(i).toFixed(1)} ${Y(v).toFixed(1)}`; pen = true; }); return d; };
  const grid = ticks.map(t => `<line class="grid" x1="${pl}" x2="${w - pr}" y1="${Y(t)}" y2="${Y(t)}"/><text class="axis" x="${pl - 6}" y="${Y(t) + 4}" text-anchor="end">${axisEur(t)}</text>`).join('');
  const xt = cfg.xTicks.map(i => `<text class="axis" x="${X(i)}" y="${h - 6}" text-anchor="${i === 0 ? 'start' : i === n - 1 ? 'end' : 'middle'}">${esc(shortDate(cfg.xs[i]))}</text>`).join('');
  const s0 = cfg.series[0].values, idx = s0.map((v, i) => v == null ? -1 : i).filter(i => i >= 0);
  const area = idx.length ? `<path class="area" d="${path(s0)} L${X(idx[idx.length - 1])} ${Y(lo)} L${X(idx[0])} ${Y(lo)} Z"/>` : '';
  const lines = cfg.series.map(s => `<path class="ln ${s.cls}" d="${path(s.values)}"/>`).join('');
  const mark = cfg.mark != null ? `<line class="today" x1="${X(cfg.mark)}" x2="${X(cfg.mark)}" y1="${pt}" y2="${h - pb}"/><text class="axis axis-strong" x="${X(cfg.mark) + 4}" y="${pt + 8}">vandaag</text>` : '';
  host.querySelector('svg')?.remove();
  host.insertAdjacentHTML('beforeend', `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" tabindex="0" aria-hidden="true">
    ${grid}${xt}${area}${mark}${lines}
    <g class="xh" style="display:none"><line x1="0" x2="0" y1="${pt}" y2="${h - pb}"/>${cfg.series.map(s => `<circle r="4" class="dot ${s.cls}"/>`).join('')}</g>
    <rect class="hit" x="${pl}" y="0" width="${w - pl - pr}" height="${h}"/></svg>`);
  const svg = host.querySelector('svg'), g = svg.querySelector('.xh'), dots = g.querySelectorAll('circle'), vline = g.querySelector('line');
  let cur = cfg.mark ?? n - 1;
  const show = i => {
    cur = Math.max(0, Math.min(n - 1, i));
    g.style.display = '';
    const x = X(cur);
    vline.setAttribute('x1', x); vline.setAttribute('x2', x);
    const rows = [];
    cfg.series.forEach((s, k) => {
      const v = s.values[cur];
      dots[k].style.display = v == null ? 'none' : '';
      if (v != null) { dots[k].setAttribute('cx', x); dots[k].setAttribute('cy', Y(v)); rows.push([eur(v), s.name, s.key, s.dash]); }
    });
    const r = svg.getBoundingClientRect();
    showTip(r.left + x, r.top + pt + 20, shortDate(cfg.xs[cur]), rows);
  };
  const hide = () => { g.style.display = 'none'; hideTip(); };
  svg.addEventListener('pointermove', e => { const r = svg.getBoundingClientRect(); show(Math.round((e.clientX - r.left - pl) / ((w - pl - pr) / Math.max(1, n - 1)))); });
  svg.addEventListener('pointerleave', hide);
  svg.addEventListener('focus', () => show(cur));
  svg.addEventListener('blur', hide);
  svg.addEventListener('keydown', e => {
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault(); show(cur + (e.key === 'ArrowLeft' ? -1 : 1)); }
    if (e.key === 'Escape') hide();
  });
}
const pickTicks = n => n <= 1 ? [0] : [...new Set([0, Math.round((n - 1) / 3), Math.round(2 * (n - 1) / 3), n - 1])];

function mountCharts() {
  $$('[data-chart]').forEach(host => {
    const data = JSON.parse(host.querySelector('script[type="application/json"]').textContent);
    const act = data.act || [], proj = (data.proj || []).slice(1);
    const xs = [...act.map(p => p.date), ...proj.map(p => p.date)];
    const series = [{ name: host.dataset.chart === 'worth' ? 'Vermogen' : 'Saldo', values: [...act.map(p => p.cents), ...proj.map(() => null)], cls: 'ln-main', key: '--color-accent' }];
    if (proj.length) {
      const pv = act.map(() => null); pv[act.length - 1] = act[act.length - 1].cents;
      series.push({ name: 'Verwacht', values: [...pv, ...proj.map(p => p.cents)], cls: 'ln-proj', key: '--color-accent', dash: true });
    }
    lineChart(host, { xs, series, xTicks: pickTicks(xs.length), mark: proj.length ? act.length - 1 : null });
  });
}
mountCharts();
let rz; addEventListener('resize', () => { clearTimeout(rz); rz = setTimeout(mountCharts, 150); });

// Tooltip op de cirkel van de potjes
function markTip(m) {
  const r = m.getBoundingClientRect();
  showTip(r.left + r.width / 2, r.top, null, [[m.dataset.tipV, m.dataset.tipN, m.dataset.tipK]]);
  $$('.legend [data-hl]').forEach(li => li.classList.toggle('is-hl', li.dataset.hl === m.dataset.id));
}
function markOff() { hideTip(); $$('.legend .is-hl').forEach(li => li.classList.remove('is-hl')); }
document.addEventListener('pointerover', e => { const m = e.target.closest('[data-tip-v]'); if (m) markTip(m); });
document.addEventListener('pointerout', e => { if (e.target.closest('[data-tip-v]')) markOff(); });
document.addEventListener('focusin', e => { if (e.target.matches('[data-tip-v]')) markTip(e.target); });
document.addEventListener('focusout', e => { if (e.target.matches('[data-tip-v]')) markOff(); });
})();
