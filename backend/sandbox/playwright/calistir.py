"""CodeGuard Playwright sandbox'ı: kapsayıcının İÇİNDE çalışan betik (K5, K11; belge 33).

Backend (app/motor/arayuz/tarayici.py) kapsayıcıyı şu klasörlerle başlatır:

    /testler   ajanın yazdığı Playwright testleri (salt okunur; yalnızca "test" kipinde)
    /cikti     sonuç dosyaları (yazılabilir)
    /site      yüklenen koddaki statik site (salt okunur; yalnızca koddan başlatmada, belge 40)

Hedef sitenin adresi CODEGUARD_HEDEF_URL ortam değişkenindedir. Koddan başlatmada (CODEGUARD_SITE_KLASORU) betik
/site'ı kapsayıcının içinde 127.0.0.1:8765'te sunar ve hedef o adres olur; kapsayıcının ağı kapalıdır. İki kip vardır:

    kesif   Siteyi gezer (aynı köken, sınırlı derinlik), hiçbir forma dokunmadan her sayfanın etkileşimli
            öğelerini, formlarını, bağlantılarını ve hatalarını çıkarır → /cikti/sayfa_haritasi.json (Sayfa Haritası, K11)
    test    /testler'deki testleri pytest + pytest-playwright ile çalıştırır →
            /cikti/junit.xml, etkilesim.jsonl, hatalar.jsonl, test_olaylari.jsonl, durum.json
"""
import json
import os
import subprocess
import sys
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from codeguard_ui import CIKTI, baglami_hazirla, izinli, koken, yol_normalle  # noqa: E402

HEDEF = os.environ.get("CODEGUARD_HEDEF_URL", "")
TESTLER = Path(os.environ.get("CODEGUARD_TESTLER", "/testler"))
DERINLIK = int(os.environ.get("CODEGUARD_DERINLIK", "2"))
EN_FAZLA_SAYFA = int(os.environ.get("CODEGUARD_EN_FAZLA_SAYFA", "15"))
TEST_BASINA_SURE_SN = int(os.environ.get("CODEGUARD_TEST_SURE_SN", "30"))
SITE_KLASORU = os.environ.get("CODEGUARD_SITE_KLASORU", "")  # koddan başlatma: statik sitenin klasörü
SITE_PORTU = 8765
GIRIS_DENE = os.environ.get("CODEGUARD_GIRIS", "1") != "0"  # giriş isteyen sayfalar için kayıt / giriş dene
METIN_SINIRI = 2500  # Keşif: sayfa başına metin (aria snapshot) sınırı
ATLANAN_UZANTILAR = (".pdf", ".zip", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".ico", ".css", ".js",
                     ".json", ".xml", ".txt", ".csv", ".mp3", ".mp4", ".woff", ".woff2")

FORMLAR_JS = """() => [...document.forms].map((f) => ({
  id: f.id || null,
  ad: f.getAttribute('aria-label') || f.getAttribute('name') || null,
  yontem: (f.getAttribute('method') || 'get').toLowerCase(),
  alanlar: [...f.elements].filter((e) => e.type !== 'hidden' && !['submit', 'button'].includes(e.type)
            && e.tagName !== 'BUTTON' && e.tagName !== 'FIELDSET').map((e) => window.__cg.anahtar(e)),
  gonder: [...f.querySelectorAll('button, input[type=submit]')].filter((e) => (e.type || 'submit') === 'submit')
            .map((e) => window.__cg.anahtar(e))[0] || null,
}))"""
BAGLANTILAR_JS = "() => [...document.querySelectorAll('a[href]')].map((a) => a.href)"
BASLIK_JS = "() => { const h = document.querySelector('h1'); return h ? h.innerText.trim().slice(0, 120) : null; }"


def _temiz_url(url: str) -> str:
    parca = urlsplit(url)
    return urlunsplit((parca.scheme, parca.netloc, parca.path or "/", parca.query, ""))


def _sayfa_anahtari(url: str) -> str:
    """Aynı sayfanın farklı yazılışları ("/" ve "/index.html") bir kez gezilsin."""
    parca = urlsplit(url)
    return yol_normalle(parca.path) + (f"?{parca.query}" if parca.query else "")


def _izlenecek(url: str, hedef_koken) -> bool:
    parca = urlsplit(url)
    return (parca.scheme in ("http", "https") and izinli(url, hedef_koken)
            and not parca.path.lower().endswith(ATLANAN_UZANTILAR))


def _icerik(sayfa, kayit: dict) -> None:
    kayit["baslik"] = sayfa.title()
    kayit["h1"] = sayfa.evaluate(BASLIK_JS)
    kayit["ogeler"] = sayfa.evaluate("() => window.__cg.etkilesimli()")
    kayit["formlar"] = sayfa.evaluate(FORMLAR_JS)
    # Sayfanın görünen metni (erişilebilirlik ağacı): ipuçları, zorunlu alan işaretleri, sayaçlar. Ajan
    # beklenen davranışı buradan çıkarır (kahin; belge 36).
    try:
        kayit["metin"] = sayfa.locator("body").aria_snapshot(timeout=3000)[:METIN_SINIRI]
    except Exception:  # noqa: BLE001
        kayit["metin"] = None


# ── Giriş (belge 38): giriş isteyen sayfalar için Keşif uydurma bir hesapla kayıt olup giriş yapar ──
KESIF_EPOSTA = "kesif.codeguard@ornek.com"
KESIF_SIFRE = "Kesif12345!"
KESIF_AD = "Keşif Kullanıcı"


def _formu_doldur(sayfa, form) -> list[str]:
    """Formdaki görünür alanları türlerine göre doldurur, gönderir. Doldurulan alanların listesi."""
    doldurulan = []
    for alan in form.locator("input, select, textarea").all():
        try:
            if not alan.is_visible() or not alan.is_enabled():
                continue
            etiket = alan.evaluate("e => e.tagName.toLowerCase()")
            tur = (alan.get_attribute("type") or "text").lower()
            if etiket == "select":
                secenekler = alan.locator("option").all()
                if len(secenekler) > 1:
                    alan.select_option(index=1)
                doldurulan.append("select")
            elif tur in ("submit", "button", "reset", "hidden", "image", "file"):
                continue
            elif tur in ("checkbox", "radio"):
                alan.check()
                doldurulan.append(tur)
            else:
                deger = {"email": KESIF_EPOSTA, "password": KESIF_SIFRE, "tel": "5551234567", "number": "1",
                         "date": "2000-01-01", "url": "https://ornek.com"}.get(tur)
                if deger is None:
                    ad = ((alan.get_attribute("name") or "") + (alan.get_attribute("id") or "")).lower()
                    deger = KESIF_EPOSTA if ("mail" in ad or "posta" in ad) else KESIF_AD
                alan.fill(deger)
                doldurulan.append(tur)
        except Exception:  # noqa: BLE001
            continue
    gonder = form.locator("button:not([type=button]):not([type=reset]), input[type=submit]")
    if gonder.count():
        gonder.first.click()
    else:
        form.evaluate("f => f.requestSubmit ? f.requestSubmit() : f.submit()")
    try:
        sayfa.wait_for_load_state("load", timeout=5000)
        sayfa.wait_for_load_state("networkidle", timeout=3000)
    except Exception:  # noqa: BLE001
        pass
    return doldurulan


def _sifre_formlari(sayfa) -> list[tuple[int, int]]:
    """(form sırası, şifre alanı sayısı) — şifre alanı olan formlar."""
    return [(i, n) for i, n in enumerate(sayfa.evaluate(
        "() => [...document.forms].map(f => f.querySelectorAll('input[type=password]').length)")) if n]


def giris_yap(sayfa, aday_sayfalar: list[str], hedef_url: str) -> dict:
    """Önce kayıt formunu (2+ şifre alanı ya da adı kayıt/register/signup), sonra giriş formunu (1 şifre alanı) dener.
    Başarı: hedef adres artık yönlendirmiyor."""
    from playwright.sync_api import Error as PlaywrightHatasi

    def hedefe_ulasildi() -> bool:
        try:
            sayfa.goto(hedef_url, wait_until="load")
        except PlaywrightHatasi:
            return False
        return yol_normalle(urlsplit(sayfa.url).path) == yol_normalle(urlsplit(hedef_url).path)

    sonuc = {"durum": "basarisiz", "eposta": KESIF_EPOSTA, "sifre": KESIF_SIFRE, "ad": KESIF_AD, "adimlar": []}
    kayitlar, girisler = [], []
    for url in aday_sayfalar:
        try:
            sayfa.goto(url, wait_until="load")
        except PlaywrightHatasi:
            continue
        yol = yol_normalle(urlsplit(url).path)
        for i, n in _sifre_formlari(sayfa):
            kayit_gibi = n >= 2 or any(k in yol.lower() for k in ("kayit", "register", "signup", "uye"))
            (kayitlar if kayit_gibi else girisler).append((url, i))
    for tur, liste in (("kayit", kayitlar), ("giris", girisler)):
        for url, i in liste[:2]:
            try:
                sayfa.goto(url, wait_until="load")
                alanlar = _formu_doldur(sayfa, sayfa.locator("form").nth(i))
            except PlaywrightHatasi:
                continue
            sonuc["adimlar"].append({"tur": tur, "sayfa": yol_normalle(urlsplit(url).path), "alanlar": len(alanlar),
                                     "sonra": yol_normalle(urlsplit(sayfa.url).path)})
            if hedefe_ulasildi():
                sonuc["durum"] = "basarili"
                return sonuc
    if not kayitlar and not girisler:
        sonuc["durum"] = "form_yok"
    return sonuc


def kesif() -> int:
    from playwright.sync_api import Error as PlaywrightHatasi
    from playwright.sync_api import sync_playwright

    baslangic = time.monotonic()
    hedef_koken = koken(HEDEF)
    sayfalar, kirik, konsol, ag = [], {}, [], []
    kaynaklar: dict[str, set] = {}
    engellenen: set = set()
    kuyruk = [(_temiz_url(HEDEF), 0)]
    gorulen = {_sayfa_anahtari(HEDEF)}
    with sync_playwright() as p:
        tarayici = p.chromium.launch()
        baglam = tarayici.new_context()
        baglami_hazirla(baglam, HEDEF, engellenen=engellenen)
        sayfa = baglam.new_page()
        simdiki = {"yol": "/"}
        sayfa.on("console", lambda m: konsol.append({"yol": simdiki["yol"], "mesaj": m.text[:300]})
                 if m.type == "error" else None)
        sayfa.on("pageerror", lambda h: konsol.append({"yol": simdiki["yol"], "mesaj": str(h)[:300]}))
        sayfa.on("response", lambda y: ag.append({"yol": simdiki["yol"], "adres": y.url[:200], "durum": y.status})
                 if y.status >= 400 and izinli(y.url, hedef_koken) else None)
        while kuyruk and len(sayfalar) < EN_FAZLA_SAYFA:
            url, derinlik = kuyruk.pop(0)
            yol = yol_normalle(urlsplit(url).path)
            simdiki["yol"] = yol
            kayit = {"yol": yol, "url": url, "derinlik": derinlik}
            try:
                yanit = sayfa.goto(url, wait_until="load")
                try:
                    sayfa.wait_for_load_state("networkidle", timeout=3000)
                except PlaywrightHatasi:
                    pass
            except PlaywrightHatasi as hata:
                kayit["hata"] = str(hata).splitlines()[0][:300]
                sayfalar.append(kayit)
                continue
            kayit["durum"] = yanit.status if yanit else None
            son_yol = yol_normalle(urlsplit(sayfa.url).path)
            kayit["yonlendirme"] = son_yol if son_yol != yol else None
            if kayit["durum"] and kayit["durum"] >= 400:
                kirik[yol] = kayit["durum"]
                sayfalar.append(kayit)
                continue
            if kayit["yonlendirme"]:
                # Ör. giriş gerektiren sayfa giriş sayfasına gönderiyor: öğeler hedef sayfanınkidir, o ayrıca gezilir
                kayit["not"] = "Bu adres başka bir sayfaya yönlendiriyor (giriş gerekiyor olabilir)."
                sayfalar.append(kayit)
                anahtar = _sayfa_anahtari(sayfa.url)
                if anahtar not in gorulen and _izlenecek(sayfa.url, hedef_koken):
                    gorulen.add(anahtar)
                    kuyruk.append((_temiz_url(sayfa.url), derinlik))
                continue
            _icerik(sayfa, kayit)
            baglantilar = []
            for adres in sayfa.evaluate(BAGLANTILAR_JS):
                adres = _temiz_url(urljoin(sayfa.url, adres))
                if not _izlenecek(adres, hedef_koken):
                    continue
                hedef_yol = yol_normalle(urlsplit(adres).path)
                kaynaklar.setdefault(hedef_yol, set()).add(son_yol)
                if hedef_yol not in baglantilar:
                    baglantilar.append(hedef_yol)
                if _sayfa_anahtari(adres) not in gorulen and derinlik < DERINLIK:
                    gorulen.add(_sayfa_anahtari(adres))
                    kuyruk.append((adres, derinlik + 1))
            kayit["baglantilar"] = baglantilar
            sayfalar.append(kayit)
        giris = None
        kapali = [s for s in sayfalar if s.get("yonlendirme")]
        if kapali and GIRIS_DENE:
            adaylar = [s["url"] for s in sayfalar if s.get("formlar") and not s.get("yonlendirme")]
            simdiki["yol"] = "(giriş)"
            giris = giris_yap(sayfa, adaylar, kapali[0]["url"])
            if giris["durum"] == "basarili":
                for s in kapali:
                    if len(sayfalar) >= EN_FAZLA_SAYFA + len(kapali):
                        break
                    simdiki["yol"] = s["yol"]
                    kayit = {"yol": s["yol"], "url": s["url"], "derinlik": s["derinlik"], "giris_sonrasi": True}
                    try:
                        yanit = sayfa.goto(s["url"], wait_until="load")
                        try:
                            sayfa.wait_for_load_state("networkidle", timeout=3000)
                        except PlaywrightHatasi:
                            pass
                    except PlaywrightHatasi as hata:
                        kayit["hata"] = str(hata).splitlines()[0][:300]
                        sayfalar.append(kayit)
                        continue
                    kayit["durum"] = yanit.status if yanit else None
                    if yol_normalle(urlsplit(sayfa.url).path) != s["yol"]:
                        continue  # hâlâ yönlendiriyor
                    _icerik(sayfa, kayit)
                    sayfalar.append(kayit)
        tarayici.close()
    harita = {
        "hedef": HEDEF,
        "sayfalar": sayfalar,
        "kirik_baglantilar": [{"yol": y, "durum": d, "kaynaklar": sorted(kaynaklar.get(y, []))} for y, d in kirik.items()],
        "konsol_hatalari": [k for k in konsol if k["yol"] not in kirik][:50],
        "ag_hatalari": [a for a in ag if a["durum"] != kirik.get(a["yol"])][:50],
        "engellenen_istekler": sorted(engellenen)[:50],
        "giris": giris,  # Keşif'in kayıt / giriş denemesi (None: giriş isteyen sayfa yoktu)
        "kesilen": len(kuyruk),  # sayfa sınırı yüzünden gezilmeyen adres sayısı
        "sure_sn": round(time.monotonic() - baslangic, 2),
    }
    CIKTI.mkdir(parents=True, exist_ok=True)
    (CIKTI / "sayfa_haritasi.json").write_text(json.dumps(harita, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Keşif bitti: {len(sayfalar)} sayfa, {len(kirik)} kırık bağlantı, {harita['sure_sn']} sn.")
    return 0


def test() -> int:
    baslangic = time.monotonic()
    komut = [
        sys.executable, "-m", "pytest", str(TESTLER),
        f"--rootdir={TESTLER}",
        "-p", "codeguard_ui",
        "-p", "no:cacheprovider",
        "--continue-on-collection-errors",
        f"--base-url={HEDEF}",
        "--browser=chromium",
        "--output=/tmp/playwright-sonuclari",
        f"--junitxml={CIKTI / 'junit.xml'}",
        f"--timeout={TEST_BASINA_SURE_SN}",
        "-q", "--tb=short",
    ]
    kod = subprocess.run(komut).returncode
    durum = {"pytest_cikis_kodu": kod, "pytest_sure_sn": round(time.monotonic() - baslangic, 2)}
    (CIKTI / "durum.json").write_text(json.dumps(durum, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0  # geçip kalma junit.xml'den okunur


class _SessizSunucu(SimpleHTTPRequestHandler):
    """Statik dosya sunucusu: istek satırlarını yazmaz (kapsayıcı günlüğü pytest çıktısına kalsın)."""

    def log_message(self, *args) -> None:  # noqa: D401
        pass


def site_sunucusu_ac(klasor: str, port: int = SITE_PORTU) -> str:
    """Yüklenen statik siteyi kapsayıcının içinde sunar (arka plan iş parçacığı; betik bitince kapanır).
    Adres her kapsayıcıda aynıdır: Keşif'in haritası ile testlerin göreli adresleri uyuşur."""
    if not Path(klasor).is_dir():
        raise SystemExit(f"Site klasörü yok: {klasor}")
    sunucu = ThreadingHTTPServer(("127.0.0.1", port), partial(_SessizSunucu, directory=klasor))
    threading.Thread(target=sunucu.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{port}/"


def main() -> int:
    global HEDEF
    if SITE_KLASORU:
        HEDEF = site_sunucusu_ac(SITE_KLASORU)
    if not HEDEF:
        print("CODEGUARD_HEDEF_URL boş.", file=sys.stderr)
        return 2
    kip = sys.argv[1] if len(sys.argv) > 1 else ""
    if kip == "kesif":
        return kesif()
    if kip == "test":
        return test()
    print("Kullanım: calistir.py kesif | test", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
