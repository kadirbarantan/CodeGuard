"""CodeGuard Erişilebilirlik taraması (belge 53): Keşif'in gezdiği sayfalarda kurala dayalı WCAG 2.2 AA denetimi.

Arayüz ajanı donduruldu (belge 41); bu betik calistir.py'ye dokunmadan onun Keşif ve giriş fonksiyonlarını
içe aktarıp kullanır. Kapsayıcıda çalışır (imaj :4), ortam değişkenleri calistir.py ile aynıdır:
    CODEGUARD_HEDEF_URL   hedef site (URL ile test)
    CODEGUARD_SITE_KLASORU  yüklenen statik site (/site; kapsayıcı içinde 127.0.0.1:8765, ağ kapalı)
    CODEGUARD_CIKTI       sonuç klasörü (/cikti)

Adımlar (her sayfada):
  1. axe-core (WCAG 2.0/2.1/2.2 A ve AA etiketli kurallar): ihlaller, geçen kurallar, belirsizler, kontrast verisi.
  2. Klavye: Tab ile gezinti; odak görünür mü (odakta / odak dışında hesaplanan stil farkı), odak tuzağı,
     Tab ile ulaşılamayan etkileşimli öğeler.
  3. 320 px yeniden akış (1.4.10): yatay kaydırma ve taşan öğeler.
  4. Form hatası duyurusu (4.1.3): form boş gönderilir; görünen hata ekran okuyucuya duyuruluyor mu.
  5. Video altyazısı (1.2.2) ve kendiliğinden hareket (2.2.2; "hareketi azalt" açıkken de sürüyor mu).
Çıktı: /cikti/erisim.json (ham sonuç; rapora app/motor/erisim çevirir) ve Keşif'in sayfa_haritasi.json'ı.
LLM kullanılmaz.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))

import calistir  # noqa: E402  (Keşif ve giriş; davranışı değişmez)
from codeguard_ui import CIKTI, baglami_hazirla, yol_normalle  # noqa: E402

AXE_JS = Path(__file__).resolve().parent / "axe.min.js"
AXE_ETIKETLERI = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]
EN_FAZLA_DUGUM = 20       # kural başına sayfada en fazla öğe
EN_FAZLA_TAB = 80         # sayfa başına en fazla Tab
EN_FAZLA_FORM = 3         # sayfa başına denenen form
TUZAK_ESIGI = 4           # odak art arda kaç Tab aynı öğede kalırsa klavye tuzağı
GENIS = {"width": 1280, "height": 800}
DAR = {"width": 320, "height": 640}

AXE_CALISTIR_JS = """async (etiketler) => {
  const s = await axe.run(document, {runOnly: {type: 'tag', values: etiketler},
                                     resultTypes: ['violations', 'passes', 'incomplete']});
  const dugum = (n) => ({hedef: n.target.join(' '), html: (n.html || '').slice(0, 400),
                         ozet: (n.failureSummary || '').slice(0, 400),
                         veri: ((n.any || []).find((c) => c.data && c.data.contrastRatio) || {}).data || null});
  const kural = (r, tum) => ({id: r.id, etki: r.impact, etiketler: r.tags, yardim: r.help,
                              aciklama: r.description, adres: r.helpUrl,
                              dugumler: tum ? r.nodes.slice(0, %d).map(dugum) : [], adet: r.nodes.length});
  return {ihlaller: s.violations.map((r) => kural(r, true)),
          gecen: s.passes.map((r) => ({id: r.id, etiketler: r.tags})),
          belirsiz: s.incomplete.map((r) => kural(r, false))};
}""" % EN_FAZLA_DUGUM

# Etkileşimli öğeler: Tab ile ulaşılabilir olanlar ve ulaşılabilir olması gerekenler
KLAVYE_HAZIRLA_JS = r"""() => {
  const gorunur = (e) => !!(e.offsetWidth || e.offsetHeight || e.getClientRects().length)
                         && getComputedStyle(e).visibility !== 'hidden';
  const sec = (e) => {
    if (e.id) return '#' + e.id;
    let s = e.tagName.toLowerCase();
    if (e.classList.length) s += '.' + [...e.classList].slice(0, 2).join('.');
    return s;
  };
  const ad = (e) => (e.getAttribute('aria-label') || e.innerText || e.value || e.getAttribute('title')
                     || e.getAttribute('alt') || '').trim().replace(/\s+/g, ' ').slice(0, 60);
  const odaklanabilir = 'a[href], button:not([disabled]), input:not([disabled]):not([type=hidden]), '
    + 'select:not([disabled]), textarea:not([disabled]), summary, [tabindex]:not([tabindex="-1"]), '
    + '[contenteditable=""], [contenteditable="true"]';
  const tablar = [...document.querySelectorAll(odaklanabilir)].filter(gorunur);
  tablar.forEach((e, i) => e.setAttribute('data-cg-tab', String(i)));
  const roller = ['button', 'link', 'checkbox', 'radio', 'tab', 'menuitem', 'switch', 'option', 'slider'];
  const ulasilamayan = [...document.querySelectorAll('body *')].filter((e) => {
    if (!gorunur(e) || e.matches(odaklanabilir) || e.closest('[data-cg-tab]')) return false;
    const rol = e.getAttribute('role');
    const tik = e.hasAttribute('onclick') || (rol && roller.includes(rol));
    const imlec = getComputedStyle(e).cursor === 'pointer' && ['DIV', 'SPAN', 'LI', 'IMG', 'P', 'SVG'].includes(e.tagName)
                  && !(e.parentElement && getComputedStyle(e.parentElement).cursor === 'pointer');
    return tik || imlec;
  }).slice(0, 20).map((e) => ({secici: sec(e), ad: ad(e), html: e.outerHTML.slice(0, 300)}));
  return {odaklanabilir: tablar.length, ulasilamayan};
}"""

STIL_JS = r"""() => {
  const e = document.activeElement;
  if (!e || e === document.body || e === document.documentElement) return null;
  const st = (x) => { const c = getComputedStyle(x);
    return [c.outlineStyle, c.outlineWidth, c.outlineColor, c.boxShadow, c.borderTopColor, c.borderBottomColor,
            c.backgroundColor, c.color, c.textDecorationLine].join('|'); };
  const odakta = st(e);
  const ad = (e.getAttribute('aria-label') || e.innerText || e.value || e.getAttribute('title')
              || e.getAttribute('alt') || (e.labels && e.labels[0] && e.labels[0].innerText) || '')
              .trim().replace(/\s+/g, ' ').slice(0, 60);
  const sira = e.getAttribute('data-cg-tab');
  const secici = e.id ? '#' + e.id : e.tagName.toLowerCase() + (e.classList.length ? '.' + [...e.classList].slice(0, 2).join('.') : '');
  // Tarih / saat alanında odağı kaldırıp geri vermek alt kutucuğu (gün, ay, yıl) başa alır, Tab ilerlemez:
  // bu alanlarda odak görünürlüğü yalnızca çerçeve (outline / box-shadow) stilinden okunur.
  if (['date', 'time', 'datetime-local', 'month', 'week'].includes(e.type)) {
    const c = getComputedStyle(e);
    const cerceve = (c.outlineStyle !== 'none' && c.outlineWidth !== '0px') || c.boxShadow !== 'none';
    return {sira, secici, ad, html: e.outerHTML.slice(0, 300), gorunur: cerceve};
  }
  e.blur();
  const disinda = st(e);
  e.focus();  // odak geri verilir: sonraki Tab bu öğeden basılsın (klavye tuzağı ancak böyle görülür)
  return {sira, secici, ad, html: e.outerHTML.slice(0, 300), gorunur: odakta !== disinda};
}"""

YENIDEN_AKIS_JS = r"""() => {
  const g = document.documentElement.clientWidth;
  const kayma = document.documentElement.scrollWidth - g;
  const tasan = [...document.querySelectorAll('body *')].filter((e) => {
    const r = e.getBoundingClientRect();
    return r.width > 0 && r.right > g + 1 && getComputedStyle(e).position !== 'fixed';
  }).filter((e, _, h) => !h.some((u) => u !== e && u.contains(e))).slice(0, 5)
    .map((e) => (e.id ? '#' + e.id : e.tagName.toLowerCase() + (e.classList.length ? '.' + e.classList[0] : '')));
  return {kayma: Math.max(0, kayma), tasan};
}"""

FORM_DURUMU_JS = r"""() => {
  const canli = [...document.querySelectorAll('[role=alert], [role=status], [aria-live]:not([aria-live=off]), output')]
    .map((e) => (e.innerText || '').trim()).join(' || ');
  return {metin: document.body.innerText, canli,
          gecersiz: document.querySelectorAll('[aria-invalid=true]').length,
          yerel: [...document.querySelectorAll('form')].map((f) => !f.noValidate && f.querySelectorAll(':invalid').length > 0)};
}"""

MEDYA_JS = r"""() => {
  const videolar = [...document.querySelectorAll('video')].map((v) => ({
    secici: v.id ? '#' + v.id : 'video', html: v.outerHTML.slice(0, 300),
    altyazi: !!v.querySelector('track[kind=captions], track[kind=subtitles]')}));
  const sonsuz = (document.getAnimations ? document.getAnimations() : []).filter((a) => {
    try { return a.playState === 'running' && a.effect && a.effect.getComputedTiming().iterations === Infinity; }
    catch (e) { return false; } });
  const ogeler = [...new Set(sonsuz.map((a) => a.effect.target).filter(Boolean))].slice(0, 5).map((e) =>
    (e.id ? '#' + e.id : e.tagName.toLowerCase() + (e.classList.length ? '.' + e.classList[0] : '')));
  const marquee = document.querySelectorAll('marquee').length;
  const durdur = [...document.querySelectorAll('button, [role=button], a')].some((b) =>
    /durdur|duraklat|pause|stop/i.test((b.getAttribute('aria-label') || b.innerText || '')));
  return {videolar, hareket: sonsuz.length + marquee, hareketOgeler: ogeler, durdurDugmesi: durdur};
}"""


def _bekle(sayfa, ms: int = 300) -> None:
    sayfa.wait_for_timeout(ms)


def _git(sayfa, url: str) -> int | None:
    from playwright.sync_api import Error as PlaywrightHatasi
    yanit = sayfa.goto(url, wait_until="load")
    try:
        sayfa.wait_for_load_state("networkidle", timeout=3000)
    except PlaywrightHatasi:
        pass
    return yanit.status if yanit else None


def axe_tara(sayfa) -> dict:
    sayfa.add_script_tag(path=str(AXE_JS))
    return sayfa.evaluate(AXE_CALISTIR_JS, AXE_ETIKETLERI)


def klavye_tara(sayfa) -> dict:
    hazir = sayfa.evaluate(KLAVYE_HAZIRLA_JS)
    sayfa.evaluate("() => { document.activeElement && document.activeElement.blur(); window.scrollTo(0, 0); }")
    gezilen, adimlar, ust_uste, onceki = set(), [], 0, None
    tuzak = False
    sinir = min(EN_FAZLA_TAB, hazir["odaklanabilir"] * 3 + TUZAK_ESIGI + 2)
    for _ in range(sinir):
        sayfa.keyboard.press("Tab")
        bilgi = sayfa.evaluate(STIL_JS)
        if bilgi is None:  # odak sayfa dışına (adres çubuğuna) çıktı: döngü tamamlandı
            if len(gezilen) >= hazir["odaklanabilir"]:
                break
            continue
        anahtar = bilgi["sira"] or bilgi["secici"]
        if anahtar == onceki:
            # Tab'da odak aynı öğede kaldı. Tarih / saat alanlarında Tab alt kutucuklar (gün, ay, yıl) arasında
            # gezer, odak aynı öğede kalır; bu yüzden ancak art arda TUZAK_ESIGI kez kalırsa tuzak sayılır.
            ust_uste += 1
            if ust_uste >= TUZAK_ESIGI and len(gezilen) < hazir["odaklanabilir"]:
                tuzak = True
                break
            continue
        ust_uste, onceki = 0, anahtar
        if anahtar in gezilen:
            break  # başa döndü: bütün sıra gezildi
        gezilen.add(anahtar)
        adimlar.append(bilgi)
    odak_yok = [a for a in adimlar if not a["gorunur"]]
    return {"odaklanabilir": hazir["odaklanabilir"], "gezilen": len(adimlar), "adimlar": adimlar[:40],
            "odakGorunmuyor": odak_yok[:20], "odakGorunmuyorSayi": len(odak_yok),
            "ulasilamayan": hazir["ulasilamayan"], "tuzak": tuzak}


def yeniden_akis_tara(sayfa, url: str) -> dict:
    sayfa.set_viewport_size(DAR)
    try:
        _git(sayfa, url)
        _bekle(sayfa)
        return sayfa.evaluate(YENIDEN_AKIS_JS)
    finally:
        sayfa.set_viewport_size(GENIS)


def formlari_tara(sayfa, url: str) -> list[dict]:
    """Her formu boş gönderir: görünen yeni metin (hata) canlı bölgede mi, alanlar aria-invalid mi."""
    from playwright.sync_api import Error as PlaywrightHatasi
    sonuc = []
    adet = sayfa.evaluate("() => document.forms.length")
    for i in range(min(adet, EN_FAZLA_FORM)):
        try:
            _git(sayfa, url)
            form = sayfa.locator("form").nth(i)
            gonder = form.locator("button[type=submit], input[type=submit], button:not([type])").first
            if not gonder.count():
                continue
            once = sayfa.evaluate(FORM_DURUMU_JS)
            adres_once = sayfa.url
            gonder.click(no_wait_after=True, timeout=3000)
            _bekle(sayfa, 800)
            if yol_normalle(urlsplit(sayfa.url).path) != yol_normalle(urlsplit(adres_once).path):
                sonuc.append({"form": i, "durum": "gonderildi"})  # boş form kabul edildi (başka sayfaya geçti)
                continue
            sonra = sayfa.evaluate(FORM_DURUMU_JS)
            eski = set(s.strip() for s in once["metin"].splitlines() if s.strip())
            yeni = [s.strip() for s in sonra["metin"].splitlines() if s.strip() and s.strip() not in eski]
            canli_degisti = bool(sonra["canli"].strip()) and sonra["canli"] != once["canli"]
            yerel = bool(sonra["yerel"][i]) if i < len(sonra["yerel"]) else False
            if yerel and not yeni:
                durum = "yerel_dogrulama"  # tarayıcının kendi doğrulaması (erişilebilir)
            elif not yeni:
                durum = "tepki_yok"
            elif canli_degisti or sonra["gecersiz"] > once["gecersiz"]:
                durum = "duyuruluyor"
            else:
                durum = "duyurulmuyor"
            sonuc.append({"form": i, "durum": durum, "yeniMetin": yeni[:3],
                          "html": form.evaluate("(f) => f.outerHTML.slice(0, 200)")})
        except PlaywrightHatasi as hata:
            sonuc.append({"form": i, "durum": "hata", "hata": str(hata).splitlines()[0][:200]})
    return sonuc


def medya_tara(sayfa, url: str) -> dict:
    sonuc = sayfa.evaluate(MEDYA_JS)
    if sonuc["hareket"]:
        sayfa.emulate_media(reduced_motion="reduce")
        try:
            _git(sayfa, url)
            _bekle(sayfa, 500)
            sonuc["hareketAzaltilinca"] = sayfa.evaluate(MEDYA_JS)["hareket"]
        finally:
            sayfa.emulate_media(reduced_motion="no-preference")
    return sonuc


# ── 2. aşama (belge 60'tan sonraki K notu): Gemini'ye gidecek görme simülasyonu görüntüleri ve anlam verisi ──
EN_FAZLA_SIM_SAYFA = 3    # simülasyon görüntüsü alınan sayfa sayısı
EN_FAZLA_GORSEL_KIRP = 8  # sitede toplam kırpılan görsel
SIMULASYONLAR = {  # ad → CSS filtresi (renk körlüğü için SVG renk matrisi)
    "normal": None,
    "doteranopi": "url(#cg-doteranopi)", "protanopi": "url(#cg-protanopi)", "tritanopi": "url(#cg-tritanopi)",
    "akromatopsi": "grayscale(1)", "bulanik": "blur(2px)",
}
_MATRIS = {
    "protanopi": "0.567 0.433 0 0 0 0.558 0.442 0 0 0 0 0.242 0.758 0 0 0 0 0 1 0",
    "doteranopi": "0.625 0.375 0 0 0 0.7 0.3 0 0 0 0 0.3 0.7 0 0 0 0 0 1 0",
    "tritanopi": "0.95 0.05 0 0 0 0 0.433 0.567 0 0 0 0.475 0.525 0 0 0 0 0 1 0",
}
FILTRE_HAZIRLA_JS = """(matrisler) => {
  if (document.getElementById('cg-filtreler')) return;
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.id = 'cg-filtreler'; svg.setAttribute('style', 'position:absolute;width:0;height:0');
  for (const [ad, m] of Object.entries(matrisler)) {
    const f = document.createElementNS(ns, 'filter'); f.id = 'cg-' + ad;
    const c = document.createElementNS(ns, 'feColorMatrix'); c.setAttribute('type', 'matrix'); c.setAttribute('values', m);
    f.appendChild(c); svg.appendChild(f);
  }
  document.body.appendChild(svg);
}"""
ANLAM_JS = r"""() => {
  const gorunur = e => { const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const kisa = (t, n) => (t || '').replace(/\s+/g, ' ').trim().slice(0, n);
  const ad = e => kisa(e.getAttribute('aria-label') || e.innerText || e.value ||
    [...e.querySelectorAll('img[alt]')].map(i => i.alt).join(' ') || e.title, 80);
  const secici = e => e.id ? '#' + e.id : e.tagName.toLowerCase() + (e.className && typeof e.className === 'string'
    ? '.' + e.className.trim().split(/\s+/).slice(0, 2).join('.') : '');
  const gorseller = [...document.querySelectorAll('img, [role=img], svg[aria-label]')].filter(gorunur).map((e, i) => {
    const r = e.getBoundingClientRect();
    return { sira: i, secici: secici(e), alt: e.hasAttribute('alt') ? e.getAttribute('alt') : (e.getAttribute('aria-label')),
      dosya: (e.getAttribute('src') || '').split('/').pop().slice(0, 60), en: Math.round(r.width), boy: Math.round(r.height) };
  }).filter(g => g.en >= 24 && g.boy >= 24).slice(0, 12);
  const baglantilar = [...document.querySelectorAll('a[href]')].filter(gorunur).map(e => ({ secici: secici(e), ad: ad(e),
    hedef: kisa(e.getAttribute('href'), 60), baglam: kisa(e.parentElement && e.parentElement.innerText, 120) })).slice(0, 30);
  const dugmeler = [...document.querySelectorAll('button, [role=button], input[type=submit], input[type=button]')]
    .filter(gorunur).map(e => ({ secici: secici(e), ad: ad(e) })).slice(0, 20);
  const basliklar = [...document.querySelectorAll('h1,h2,h3,h4')].filter(gorunur)
    .map(e => ({ duzey: +e.tagName[1], metin: kisa(e.innerText, 80) })).slice(0, 20);
  const alanlar = [...document.querySelectorAll('input:not([type=hidden]):not([type=submit]):not([type=button]), select, textarea')]
    .filter(gorunur).map(e => { const l = e.labels && e.labels[0];
      return { secici: secici(e), etiket: kisa(l ? l.innerText : (e.getAttribute('aria-label') || ''), 60),
               ipucu: kisa(e.placeholder, 60), tur: e.type || e.tagName.toLowerCase() }; }).slice(0, 15);
  return { baslik: document.title, dil: document.documentElement.lang || null, gorseller, baglantilar, dugmeler, basliklar, alanlar };
}"""
_SAYAC = {"sim": 0, "kirp": 0}


def simulasyon_cek(sayfa, url: str, yol: str) -> dict:
    """İlk ekranın normal ve filtreli JPEG görüntüleri (/cikti/gorsel/); Gemini karşılaştırır."""
    if _SAYAC["sim"] >= EN_FAZLA_SIM_SAYFA:
        return {"atlandi": True}
    _SAYAC["sim"] += 1
    _git(sayfa, url)
    sayfa.evaluate(FILTRE_HAZIRLA_JS, _MATRIS)
    klasor = CIKTI / "gorsel"
    klasor.mkdir(exist_ok=True)
    dosyalar = {}
    for ad, filtre in SIMULASYONLAR.items():
        sayfa.evaluate("(f) => { document.documentElement.style.filter = f || ''; }", filtre)
        _bekle(sayfa, 150)
        dosya = f"sim{_SAYAC['sim']}_{ad}.jpg"
        sayfa.screenshot(path=str(klasor / dosya), type="jpeg", quality=55)
        dosyalar[ad] = f"gorsel/{dosya}"
    sayfa.evaluate("() => { document.documentElement.style.filter = ''; }")
    return {"yol": yol, "dosyalar": dosyalar}


def anlam_topla(sayfa, url: str) -> dict:
    """Alt metin, bağlantı, düğme, başlık ve etiket metinleri; görsellerin kırpılmış hâli (/cikti/gorsel/)."""
    _git(sayfa, url)
    veri = sayfa.evaluate(ANLAM_JS)
    klasor = CIKTI / "gorsel"
    klasor.mkdir(exist_ok=True)
    yer = sayfa.locator("img, [role=img], svg[aria-label]")
    for g in veri["gorseller"]:
        if _SAYAC["kirp"] >= EN_FAZLA_GORSEL_KIRP:
            break
        try:
            _SAYAC["kirp"] += 1
            dosya = f"gorsel{_SAYAC['kirp']}.jpg"
            yer.nth(g["sira"]).screenshot(path=str(klasor / dosya), type="jpeg", quality=60, timeout=3000)
            g["kirpim"] = f"gorsel/{dosya}"
        except Exception:  # noqa: BLE001 — görüntü alınamazsa yalnızca metin gider
            pass
    return veri


def sayfayi_tara(sayfa, kayit: dict) -> dict:
    from playwright.sync_api import Error as PlaywrightHatasi
    url, sonuc = kayit["url"], {"yol": kayit["yol"], "url": kayit["url"], "giris_sonrasi": bool(kayit.get("giris_sonrasi"))}
    for ad, is_ in (("axe", lambda: (_git(sayfa, url), axe_tara(sayfa))[1]),
                    ("klavye", lambda: (_git(sayfa, url), klavye_tara(sayfa))[1]),
                    ("yenidenAkis", lambda: yeniden_akis_tara(sayfa, url)),
                    ("medya", lambda: (_git(sayfa, url), medya_tara(sayfa, url))[1]),
                    ("formlar", lambda: formlari_tara(sayfa, url)),
                    ("anlam", lambda: anlam_topla(sayfa, url)),
                    ("simulasyon", lambda: simulasyon_cek(sayfa, url, kayit["yol"]))):
        try:
            sonuc[ad] = is_()
        except PlaywrightHatasi as hata:
            sonuc[ad] = {"hata": str(hata).splitlines()[0][:300]}
    return sonuc


def erisim() -> int:
    from playwright.sync_api import sync_playwright

    baslangic = time.monotonic()
    calistir.kesif()  # sayfa_haritasi.json (giriş isteyen sayfalar dahil)
    harita = json.loads((CIKTI / "sayfa_haritasi.json").read_text(encoding="utf-8"))
    gezilecek, gorulen = [], set()
    for s in harita["sayfalar"]:
        if s.get("hata") or s.get("yonlendirme") or (s.get("durum") or 200) >= 400 or s["yol"] in gorulen:
            continue
        gorulen.add(s["yol"])
        gezilecek.append(s)
    acik = [s for s in gezilecek if not s.get("giris_sonrasi")]
    kapali = [s for s in gezilecek if s.get("giris_sonrasi")]
    sonuclar = []
    with sync_playwright() as p:
        tarayici = p.chromium.launch()
        baglam = tarayici.new_context(viewport=GENIS)
        baglami_hazirla(baglam, calistir.HEDEF)
        sayfa = baglam.new_page()
        for s in acik:
            sonuclar.append(sayfayi_tara(sayfa, s))
            print(f"Tarandı: {s['yol']}", flush=True)
        if kapali and (harita.get("giris") or {}).get("durum") == "basarili":
            adaylar = [s["url"] for s in harita["sayfalar"] if s.get("formlar") and not s.get("yonlendirme")]
            giris = calistir.giris_yap(sayfa, adaylar, kapali[0]["url"])
            if giris.get("durum") == "basarili":
                for s in kapali:
                    sonuclar.append(sayfayi_tara(sayfa, s))
                    print(f"Tarandı (giriş sonrası): {s['yol']}", flush=True)
        tarayici.close()
    cikti = {"hedef": calistir.HEDEF, "sayfalar": sonuclar, "giris": harita.get("giris"),
             "kirik_baglantilar": harita.get("kirik_baglantilar"), "kesilen": harita.get("kesilen"),
             "sure_sn": round(time.monotonic() - baslangic, 2)}
    (CIKTI / "erisim.json").write_text(json.dumps(cikti, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Erişilebilirlik taraması bitti: {len(sonuclar)} sayfa, {cikti['sure_sn']} sn.")
    return 0


def main() -> int:
    if calistir.SITE_KLASORU:
        calistir.HEDEF = calistir.site_sunucusu_ac(calistir.SITE_KLASORU)
    if not calistir.HEDEF:
        print("CODEGUARD_HEDEF_URL ya da CODEGUARD_SITE_KLASORU gerekli.", file=sys.stderr)
        return 2
    return erisim()


if __name__ == "__main__":
    sys.exit(main())
