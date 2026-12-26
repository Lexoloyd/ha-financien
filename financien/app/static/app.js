// Toast na een paar seconden verbergen
const toast = document.querySelector('.toast');
if (toast) setTimeout(() => { toast.style.display = 'none'; }, 5000);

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
document.querySelectorAll('[data-copy]').forEach((b) => {
  b.addEventListener('click', () => {
    navigator.clipboard?.writeText(b.dataset.copy);
    b.textContent = 'Gekopieerd ✓';
  });
});

// Bevestiging voor verwijderknoppen
document.querySelectorAll('form[data-confirm]').forEach((f) => {
  f.addEventListener('submit', (e) => { if (!confirm(f.dataset.confirm)) e.preventDefault(); });
});

// Gedeeld-schakelaar toont het percentage
document.querySelectorAll('[data-toggle]').forEach((cb) => {
  const target = document.getElementById(cb.dataset.toggle);
  const sync = () => { if (target) target.style.display = cb.checked ? '' : 'none'; };
  cb.addEventListener('change', sync); sync();
});

// Schuifregelaar voor de verdeling met de partner
document.querySelectorAll('[data-split]').forEach((box) => {
  const range = box.querySelector('input[type=range]');
  const me = box.querySelector('[data-me]');
  const other = box.querySelector('[data-other]');
  const sync = () => { me.textContent = range.value; other.textContent = 100 - Number(range.value); };
  range.addEventListener('input', sync);
  box.querySelectorAll('[data-preset]').forEach((b) => b.addEventListener('click', () => { range.value = b.dataset.preset; sync(); }));
  sync();
});
