// CodeGuard: sayfadaki etkileşimli öğeleri tanıyan betik (Keşif ve test kaydı ortak kullanır; belge 33).
//
// Her öğeye "rol:ad" biçiminde bir anahtar verilir (ör. "button:hesap oluştur", "textbox:e-posta").
// Keşif bu anahtarlarla Sayfa Haritası'nı çıkarır; testler çalışırken aynı anahtarla hangi öğelere
// dokunulduğu kaydedilir. Etkileşim kapsamı = dokunulan anahtarlar / haritadaki anahtarlar.
// Aynı anahtarlı öğeler tek öğe sayılır. Liste ve tablo satırlarındaki öğeler (ör. her görevin onay kutusu ve
// "Sil" düğmesi) satırdaki sırasıyla anahtarlanır ("checkbox:[satır] 1"): veri değişse de aynı öğe sayılır.
// Bunun için satırda en az iki etkileşimli öğe olmalı; menülerdeki tek bağlantılı <li>'ler ayrı ayrı sayılır.
(() => {
  if (window.__cg) {
    return;
  }
  const SECICI = [
    'a[href]', 'button', 'input:not([type=hidden])', 'select', 'textarea', 'summary',
    '[role=button]', '[role=link]', '[role=checkbox]', '[role=tab]', '[role=menuitem]', '[role=switch]',
    '[contenteditable=""]', '[contenteditable=true]',
  ].join(',');
  const AD_ETIKETTEN = ['textbox', 'combobox', 'checkbox', 'radio', 'slider', 'switch', 'searchbox', 'spinbutton'];

  const kisalt = (metin) => (metin || '').replace(/\s+/g, ' ').trim().slice(0, 60);

  function rol(el) {
    const acik = el.getAttribute('role');
    if (acik) {
      return acik;
    }
    const etiket = el.tagName.toLowerCase();
    if (etiket === 'a') return 'link';
    if (etiket === 'button' || etiket === 'summary') return 'button';
    if (etiket === 'select') return 'combobox';
    if (etiket === 'textarea') return 'textbox';
    if (etiket === 'input') {
      const tur = (el.getAttribute('type') || 'text').toLowerCase();
      if (['submit', 'button', 'reset', 'image'].includes(tur)) return 'button';
      if (['checkbox', 'radio'].includes(tur)) return tur;
      if (tur === 'range') return 'slider';
      if (tur === 'number') return 'spinbutton';
      if (tur === 'search') return 'searchbox';
      return 'textbox';
    }
    return etiket;
  }

  function etiketMetni(el) {
    if (el.getAttribute('aria-label')) {
      return el.getAttribute('aria-label');
    }
    if (el.id) {
      const etiket = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
      if (etiket) return etiket.innerText;
    }
    const sarmalayan = el.closest('label');
    if (sarmalayan) {
      const kopya = sarmalayan.cloneNode(true);
      kopya.querySelectorAll('input, select, textarea').forEach((n) => n.remove());
      return kopya.innerText;
    }
    return '';
  }

  function ad(el) {
    if (AD_ETIKETTEN.includes(rol(el))) {
      return kisalt(etiketMetni(el) || el.getAttribute('placeholder') || el.getAttribute('name') || el.id);
    }
    return kisalt(el.getAttribute('aria-label') || el.innerText || el.value || el.title || el.getAttribute('name') || el.id);
  }

  function satir(el) {
    const s = el.closest('li, tr');
    if (!s || s.closest('nav, header, footer, [role=navigation], [role=menu], [role=menubar]')) return null;
    const ogeler = [...s.querySelectorAll(SECICI)].filter((o) => o.closest('li, tr') === s);
    return ogeler.length >= 2 ? ogeler : null;
  }

  function anahtar(el) {
    const satirOgeleri = satir(el);
    if (satirOgeleri) {
      return `${rol(el)}:[satır] ${satirOgeleri.indexOf(el) + 1}`;
    }
    return `${rol(el)}:${ad(el).toLocaleLowerCase('tr')}`;
  }

  function gorunur(el) {
    const stil = getComputedStyle(el);
    return stil.visibility !== 'hidden' && stil.display !== 'none' && el.getClientRects().length > 0;
  }

  function etkilesimli() {
    const sonuc = [];
    const gorulen = new Set();
    for (const el of document.querySelectorAll(SECICI)) {
      if (!gorunur(el) || el.disabled) continue;
      const k = anahtar(el);
      if (gorulen.has(k)) continue;
      gorulen.add(k);
      sonuc.push({
        anahtar: k,
        rol: rol(el),
        ad: ad(el),
        etiket: el.tagName.toLowerCase(),
        tur: el.getAttribute('type'),
        id: el.id || null,
        name: el.getAttribute('name'),
        href: el.tagName === 'A' ? el.getAttribute('href') : null,
        form: el.form ? el.form.id || null : null,
        satirda: Boolean(satir(el)),
      });
    }
    return sonuc;
  }

  const hedef = (el) => (el && el.closest ? el.closest(SECICI) : null);

  function kaydet(olay, e) {
    const el = hedef(e.target);
    if (el && typeof window.__cgKaydet === 'function') {
      window.__cgKaydet({ yol: location.pathname, anahtar: anahtar(el), olay });
    }
  }

  // Test sırasında görünen öğeler de bildirilir (ör. giriş yaptıktan sonra açılan sayfa, eklenen görevin
  // "Sil" düğmesi): Keşif'in göremediği öğeler de kapsamanın paydasına girer.
  let gorunenZamanlayici = null;
  function gorunenleriBildir() {
    clearTimeout(gorunenZamanlayici);
    gorunenZamanlayici = setTimeout(() => {
      if (typeof window.__cgKaydet === 'function') {
        window.__cgKaydet({ yol: location.pathname, olay: 'gorunen', ogeler: etkilesimli() });
      }
    }, 300);
  }

  for (const olay of ['click', 'input', 'change']) {
    document.addEventListener(olay, (e) => {
      kaydet(olay, e);
      if (olay !== 'input') gorunenleriBildir();
    }, true);
  }
  window.addEventListener('load', gorunenleriBildir);
  window.__cg = { anahtar, etkilesimli, rol, ad };
})();
