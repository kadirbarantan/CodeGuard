"""CodeGuard Kullanılabilirlik (UX) ölçümü (belge 58): Keşif'in gezdiği sayfalarda okuma deseni ve renk için ham ölçüm.

Arayüz ajanı donduruldu (belge 41); bu betik de erisim.py gibi calistir.py'ye dokunmadan onun Keşif fonksiyonunu
kullanır. Kapsayıcıda çalışır (imaj :5), ortam değişkenleri calistir.py ile aynıdır:
    CODEGUARD_HEDEF_URL     hedef site (URL ile test)
    CODEGUARD_SITE_KLASORU  yüklenen statik site (/site; kapsayıcı içinde 127.0.0.1:8765, ağ kapalı)
    CODEGUARD_CIKTI         sonuç klasörü (/cikti)

Her sayfada iki genişlikte (masaüstü 1440 × 900, mobil 390 × 844):
  - ilk ekranın görüntüsü (JPEG; UX Yorumcu'ya gider);
  - öğeler: logo, ana menü, sayfa başlığı (h1), ana eylem butonu (CTA) konumu; başlık hizaları; paragraf satır sayıları;
    ilk iki ekranda metin / görsel alanı;
  - renkler: ızgarada örneklenen arka plan renkleri (alanla ağırlıklı), metin renkleri (karakterle ağırlıklı),
    doygun renklerin hangi rolde kullanıldığı (buton, uyarı, rozet, bağlantı).
Çıktı: /cikti/ux.json (ham ölçüm; puanı app/motor/ux hesaplar). LLM kullanılmaz.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import calistir  # noqa: E402  (Keşif; davranışı değişmez)
from codeguard_ui import CIKTI, baglami_hazirla  # noqa: E402

GENISLIKLER = {"masaustu": {"width": 1440, "height": 900}, "mobil": {"width": 390, "height": 844}}
EN_FAZLA_SAYFA = 8

OLCUM_JS = r"""() => {
  const W = innerWidth, H = innerHeight;
  const gorunur = (e) => {
    const s = getComputedStyle(e);
    if (s.display === 'none' || s.visibility === 'hidden' || +s.opacity === 0) return false;
    const r = e.getBoundingClientRect();
    return r.width > 2 && r.height > 2;
  };
  const kutu = (e) => {
    if (!e) return null;
    const r = e.getBoundingClientRect();
    return {x: Math.round(r.left + scrollX), y: Math.round(r.top + scrollY), w: Math.round(r.width), h: Math.round(r.height)};
  };
  const renk = (c) => {
    const m = (c || '').match(/rgba?\(([\d.]+),\s*([\d.]+),\s*([\d.]+)(?:,\s*([\d.]+))?/);
    if (!m) return null;
    const a = m[4] === undefined ? 1 : +m[4];
    if (a < 0.5) return null;
    return '#' + [m[1], m[2], m[3]].map((v) => (+v).toString(16).padStart(2, '0')).join('');
  };
  const arkaPlan = (e) => {
    for (let x = e; x && x.nodeType === 1; x = x.parentElement) {
      const c = renk(getComputedStyle(x).backgroundColor);
      if (c) return c;
      if (getComputedStyle(x).backgroundImage !== 'none') return null;
    }
    return '#ffffff';
  };
  const metin = (e) => (e.innerText || e.getAttribute('aria-label') || e.getAttribute('alt') || '').trim().replace(/\s+/g, ' ').slice(0, 80);
  const tumu = (s) => [...document.querySelectorAll(s)].filter(gorunur);

  // Logo: adı / sınıfı / alt metni "logo" olan öğe; yoksa sayfanın üstündeki, ana sayfaya giden görselli bağlantı
  let logo = tumu('[class*="logo" i], [id*="logo" i], img[alt*="logo" i]')[0] || null;
  if (!logo) logo = tumu('header a, a').find((a) => a.querySelector('img, svg') && a.getBoundingClientRect().top < 200) || null;
  if (logo && logo.tagName === 'IMG' && logo.closest('a')) logo = logo.closest('a');

  // Ana menü: üstteki nav ya da role=navigation (en çok bağlantı içeren)
  const menuler = tumu('nav, [role="navigation"]').filter((n) => n.getBoundingClientRect().top + scrollY < 300);
  menuler.sort((a, b) => b.querySelectorAll('a').length - a.querySelectorAll('a').length);
  const menu = menuler[0] || null;

  const h1 = tumu('h1')[0] || null;

  // Ana eylem butonu (CTA): menü ve logo dışındaki, dolgulu arka planı olan en büyük buton / bağlantı
  const adaylar = tumu('button, a, input[type="submit"], input[type="button"], [role="button"]').filter((e) =>
    !(menu && menu.contains(e)) && !(logo && (logo === e || logo.contains(e))));
  let cta = null, ctaPuan = 0;
  for (const e of adaylar) {
    const s = getComputedStyle(e), r = e.getBoundingClientRect();
    const dolgu = renk(s.backgroundColor);
    const sinif = /btn|button|cta|buton/i.test(e.className || '') || e.tagName === 'BUTTON' || e.type === 'submit';
    if (!dolgu && !sinif) continue;
    const puan = r.width * r.height * (dolgu ? 2 : 1) * (sinif ? 1.5 : 1) / (1 + (r.top + scrollY) / (H * 3));
    if (puan > ctaPuan) { ctaPuan = puan; cta = e; }
  }

  // Başlıklar (h1–h3): hiza ve sol kenar
  const basliklar = tumu('h1, h2, h3').slice(0, 30).map((e) => {
    const s = getComputedStyle(e);
    // Satır içi metnin gerçek sol kenarı (sağa yaslı başlık kutusu geniş olsa da metin sağda başlar)
    const aralik = document.createRange(); aralik.selectNodeContents(e);
    const m = aralik.getBoundingClientRect();
    return {etiket: e.tagName.toLowerCase(), metin: metin(e), hiza: s.textAlign, kutu: kutu(e),
            metinSol: Math.round(m.left + scrollX), metinSag: Math.round(m.right + scrollX)};
  });

  // Paragraflar: satır sayısı = yükseklik / satır yüksekliği
  const paragraflar = tumu('p').map((e) => {
    const s = getComputedStyle(e);
    const lh = parseFloat(s.lineHeight) || parseFloat(s.fontSize) * 1.2;
    return {satir: Math.round(e.getBoundingClientRect().height / lh), karakter: (e.innerText || '').length, y: kutu(e).y};
  }).filter((p) => p.karakter > 40);

  // Metin / görsel alanı (ilk iki ekran)
  const sinirY = H * 2;
  let metinAlani = 0, gorselAlani = 0;
  for (const e of tumu('p, li, h1, h2, h3, h4, h5, h6, td, blockquote')) {
    const r = e.getBoundingClientRect();
    if (r.top + scrollY > sinirY) continue;
    metinAlani += r.width * Math.min(r.height, sinirY - (r.top + scrollY));
  }
  for (const e of [...tumu('img, svg, picture, video, canvas, [role="img"]'), ...tumu('div, section, header, figure').filter((d) => getComputedStyle(d).backgroundImage.includes('url('))]) {
    if (e.closest('a.logo, [class*="logo" i]') || e.closest('svg') !== e && e.tagName.toLowerCase() === 'svg' && e.parentElement.closest('svg')) continue;
    const r = e.getBoundingClientRect();
    if (r.top + scrollY > sinirY || r.width * r.height < 4000) continue;
    gorselAlani += r.width * Math.min(r.height, sinirY - (r.top + scrollY));
  }

  // Renkler: ilk iki ekranda 24 × 32 ızgara (arka plan, alanla ağırlıklı)
  const arkaplanlar = {};
  const toplamY = Math.min(document.documentElement.scrollHeight, sinirY);
  for (let i = 0; i < 24; i++) for (let j = 0; j < 32; j++) {
    const x = (i + 0.5) * W / 24, yBelge = (j + 0.5) * toplamY / 32;
    scrollTo(0, Math.max(0, yBelge - H / 2));
    const e = document.elementFromPoint(x, yBelge - scrollY);
    if (!e) continue;
    const c = arkaPlan(e);
    if (c) arkaplanlar[c] = (arkaplanlar[c] || 0) + 1;
  }
  scrollTo(0, 0);
  const metinRenkleri = {};
  for (const e of tumu('p, li, h1, h2, h3, h4, a, span, button, label, td')) {
    const t = [...e.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent.trim()).join('');
    if (!t) continue;
    const c = renk(getComputedStyle(e).color);
    if (c) metinRenkleri[c] = (metinRenkleri[c] || 0) + t.length;
  }

  // Doygun renklerin rolleri (aynı renk farklı anlamlarda mı?)
  const rol = (e) => {
    const s = (e.className || '') + ' ' + (e.getAttribute('role') || '');
    if (/alert|warn|uyari|error|hata|danger/i.test(s)) return 'uyarı';
    if (/badge|rozet|tag|etiket|chip|pill/i.test(s)) return 'rozet';
    if (e.tagName === 'BUTTON' || /btn|button|cta|buton/i.test(s) || e.type === 'submit') return 'buton';
    if (e.tagName === 'A') return 'bağlantı';
    return null;
  };
  const roller = [];
  for (const e of tumu('*')) {
    const r = rol(e);
    if (!r) continue;
    const s = getComputedStyle(e);
    const bg = renk(s.backgroundColor), fg = renk(s.color);
    roller.push({rol: r, arka: bg, on: fg, metin: metin(e).slice(0, 40)});
    if (roller.length > 200) break;
  }

  const oge = (e) => e ? {...kutu(e), metin: metin(e), arka: arkaPlan(e)} : null;
  return {
    genislik: W, yukseklik: H, belgeYuksekligi: document.documentElement.scrollHeight,
    yatayTasma: document.documentElement.scrollWidth > W + 1,
    logo: oge(logo), menu: menu ? {...kutu(menu), baglanti: menu.querySelectorAll('a').length} : null,
    h1: h1 ? {...kutu(h1), metin: metin(h1), hiza: getComputedStyle(h1).textAlign} : null,
    cta: cta ? {...oge(cta), on: renk(getComputedStyle(cta).color)} : null,
    basliklar, paragraflar, metinAlani: Math.round(metinAlani), gorselAlani: Math.round(gorselAlani),
    arkaplanlar, metinRenkleri, roller,
  };
}"""


def sayfayi_olc(sayfa, kayit: dict, sira: int) -> dict:
    from playwright.sync_api import Error as PlaywrightHatasi
    sonuc = {"yol": kayit["yol"], "url": kayit["url"], "giris_sonrasi": bool(kayit.get("giris_sonrasi"))}
    for ad, boyut in GENISLIKLER.items():
        try:
            sayfa.set_viewport_size(boyut)
            sayfa.goto(kayit["url"], wait_until="load")
            try:
                sayfa.wait_for_load_state("networkidle", timeout=3000)
            except PlaywrightHatasi:
                pass
            sayfa.wait_for_timeout(300)
            olcum = sayfa.evaluate(OLCUM_JS)
            goruntu = f"ux-{sira:02d}-{ad}.jpg"
            sayfa.screenshot(path=str(CIKTI / goruntu), type="jpeg", quality=55)
            olcum["goruntu"] = goruntu
            sonuc[ad] = olcum
        except PlaywrightHatasi as hata:
            sonuc[ad] = {"hata": str(hata).splitlines()[0][:300]}
    return sonuc


def ux() -> int:
    from playwright.sync_api import sync_playwright

    baslangic = time.monotonic()
    calistir.kesif()  # sayfa_haritasi.json
    harita = json.loads((CIKTI / "sayfa_haritasi.json").read_text(encoding="utf-8"))
    gezilecek, gorulen = [], set()
    for s in harita["sayfalar"]:
        if s.get("hata") or s.get("yonlendirme") or (s.get("durum") or 200) >= 400 or s["yol"] in gorulen:
            continue
        if s.get("giris_sonrasi"):
            continue  # giriş sonrası sayfalar 1. aşamada yok (yerleşim çoğunlukla aynı şablon)
        gorulen.add(s["yol"])
        gezilecek.append(s)
    gezilecek = gezilecek[:EN_FAZLA_SAYFA]
    sonuclar = []
    with sync_playwright() as p:
        tarayici = p.chromium.launch()
        baglam = tarayici.new_context(viewport=GENISLIKLER["masaustu"])
        baglami_hazirla(baglam, calistir.HEDEF)
        sayfa = baglam.new_page()
        for i, s in enumerate(gezilecek, 1):
            sonuclar.append(sayfayi_olc(sayfa, s, i))
            print(f"Ölçüldü: {s['yol']}", flush=True)
        tarayici.close()
    cikti = {"hedef": calistir.HEDEF, "sayfalar": sonuclar, "kesilen": harita.get("kesilen"),
             "sure_sn": round(time.monotonic() - baslangic, 2)}
    (CIKTI / "ux.json").write_text(json.dumps(cikti, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Kullanılabilirlik ölçümü bitti: {len(sonuclar)} sayfa, {cikti['sure_sn']} sn.")
    return 0


def main() -> int:
    if calistir.SITE_KLASORU:
        calistir.HEDEF = calistir.site_sunucusu_ac(calistir.SITE_KLASORU)
    if not calistir.HEDEF:
        print("CODEGUARD_HEDEF_URL ya da CODEGUARD_SITE_KLASORU gerekli.", file=sys.stderr)
        return 2
    return ux()


if __name__ == "__main__":
    sys.exit(main())
