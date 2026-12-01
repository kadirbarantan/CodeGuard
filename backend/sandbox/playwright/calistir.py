"""CodeGuard Playwright sandbox'ı: kapsayıcının İÇİNDE çalışan betik (K5, K11; belge 33).

Backend (app/motor/arayuz/tarayici.py) kapsayıcıyı şu klasörlerle başlatır:

    /testler   ajanın yazdığı Playwright testleri (salt okunur; yalnızca "test" kipinde)
    /cikti     sonuç dosyaları (yazılabilir)

Hedef sitenin adresi CODEGUARD_HEDEF_URL ortam değişkenindedir. İki kip vardır:

    kesif   Siteyi gezer (aynı köken, sınırlı derinlik), hiçbir forma dokunmadan her sayfanın etkileşimli
            öğelerini, formlarını, bağlantılarını ve hatalarını çıkarır → /cikti/sayfa_haritasi.json (Sayfa Haritası, K11)
    test    /testler'deki testleri pytest + pytest-playwright ile çalıştırır →
            /cikti/junit.xml, etkilesim.jsonl, hatalar.jsonl, test_olaylari.jsonl, durum.json
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from codeguard_ui import CIKTI, baglami_hazirla, izinli, koken, yol_normalle  # noqa: E402

HEDEF = os.environ.get("CODEGUARD_HEDEF_URL", "")
TESTLER = Path(os.environ.get("CODEGUARD_TESTLER", "/testler"))
DERINLIK = int(os.environ.get("CODEGUARD_DERINLIK", "2"))
EN_FAZLA_SAYFA = int(os.environ.get("CODEGUARD_EN_FAZLA_SAYFA", "15"))
TEST_BASINA_SURE_SN = int(os.environ.get("CODEGUARD_TEST_SURE_SN", "30"))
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
            kayit["baslik"] = sayfa.title()
            kayit["h1"] = sayfa.evaluate(BASLIK_JS)
            kayit["ogeler"] = sayfa.evaluate("() => window.__cg.etkilesimli()")
            kayit["formlar"] = sayfa.evaluate(FORMLAR_JS)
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
        tarayici.close()
    harita = {
        "hedef": HEDEF,
        "sayfalar": sayfalar,
        "kirik_baglantilar": [{"yol": y, "durum": d, "kaynaklar": sorted(kaynaklar.get(y, []))} for y, d in kirik.items()],
        "konsol_hatalari": [k for k in konsol if k["yol"] not in kirik][:50],
        "ag_hatalari": [a for a in ag if a["durum"] != kirik.get(a["yol"])][:50],
        "engellenen_istekler": sorted(engellenen)[:50],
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


def main() -> int:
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
