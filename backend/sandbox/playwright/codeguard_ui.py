"""CodeGuard Arayüz testi eklentisi: kapsayıcının İÇİNDE, pytest ile birlikte yüklenir (-p codeguard_ui; belge 33).

Ajanın yazdığı Playwright testleri (pytest-playwright, `page` fikstürü) çalışırken:

- **Ağ sınırı (K5):** tarayıcı yalnızca hedef sitenin adresine (aynı şema + alan adı + port) istek atabilir;
  diğer istekler durdurulur ve test_olaylari.jsonl'a yazılır.
- **Etkileşim kaydı:** anahtar.js her tıklama / yazma / seçim olayını "rol:ad" anahtarıyla bildirir →
  etkilesim.jsonl. Test sırasında görünen öğeler de (giriş sonrası sayfalar, eklenen satırlar) → gorunen.jsonl.
  Backend bunları Sayfa Haritası'yla birleştirip etkileşim kapsamını hesaplar.
- **Hata süzme (UI Doğrulayıcı):** kalan her test için {test, satır, hata, adres, yakın DOM} → hatalar.jsonl.
  "Yakın DOM" sayfanın erişilebilirlik ağacının kısa hâlidir (aria snapshot); ajan bununla doğru öğeyi bulur.
- Konsol hataları ve sayfa hataları da test başına kaydedilir.

Keşif (calistir.py kesif) aynı yardımcıları kullanır.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

import pytest

CIKTI = Path(os.environ.get("CODEGUARD_CIKTI", "/cikti"))
ANAHTAR_JS = Path(__file__).with_name("anahtar.js").read_text(encoding="utf-8")
ADIM_SURE_MS = int(os.environ.get("CODEGUARD_ADIM_SURE_MS", "5000"))  # tek bir tıklama / bekleme
SAYFA_SURE_MS = int(os.environ.get("CODEGUARD_SAYFA_SURE_MS", "15000"))  # sayfa yükleme
DOM_SINIRI = 3000


def yol_normalle(yol: str) -> str:
    """"/index.html" ve "/" aynı sayfadır; yol her zaman "/" ile başlar."""
    yol = yol or "/"
    if not yol.startswith("/"):
        yol = "/" + yol
    if yol.endswith("/index.html"):
        yol = yol[: -len("index.html")]
    return yol


def koken(url: str) -> tuple[str, str]:
    parca = urlsplit(url)
    return parca.scheme, parca.netloc


def izinli(url: str, hedef_koken: tuple[str, str]) -> bool:
    parca = urlsplit(url)
    if parca.scheme in ("data", "blob", "about"):
        return True
    return (parca.scheme, parca.netloc) == hedef_koken


def baglami_hazirla(context, hedef_url: str, *, kayit=None, engellenen: set | None = None) -> None:
    """Tarayıcı bağlamına ağ sınırını, anahtar betiğini ve (varsa) etkileşim kaydını ekler."""
    hedef_koken = koken(hedef_url)

    def yonlendir(route):
        if izinli(route.request.url, hedef_koken):
            route.continue_()
        else:
            if engellenen is not None:
                engellenen.add(route.request.url[:200])
            route.abort("blockedbyclient")

    context.route("**/*", yonlendir)
    if kayit is not None:
        context.expose_binding("__cgKaydet", lambda _kaynak, veri: kayit(veri))
    context.add_init_script(ANAHTAR_JS)
    context.set_default_timeout(ADIM_SURE_MS)
    context.set_default_navigation_timeout(SAYFA_SURE_MS)


def satir_yaz(dosya: str, kayit: dict) -> None:
    CIKTI.mkdir(parents=True, exist_ok=True)
    with open(CIKTI / dosya, "a", encoding="utf-8") as f:
        f.write(json.dumps(kayit, ensure_ascii=False) + "\n")


@pytest.fixture(autouse=True)
def _codeguard(request, context, base_url):
    """Her testten önce bağlamı hazırlar (autouse olduğu için `page`'den önce kurulur)."""
    test = request.node.nodeid

    def kayit(veri: dict) -> None:
        yol = yol_normalle(str(veri.get("yol") or "/"))
        if veri.get("olay") == "gorunen":
            ogeler = [{k: o.get(k) for k in ("anahtar", "rol", "ad")} for o in veri.get("ogeler") or []]
            satir_yaz("gorunen.jsonl", {"test": test, "yol": yol, "ogeler": ogeler})
        else:
            satir_yaz("etkilesim.jsonl", {"test": test, "yol": yol, "anahtar": veri.get("anahtar"), "olay": veri.get("olay")})

    engellenen: set = set()
    konsol: list[str] = []
    baglami_hazirla(context, base_url, kayit=kayit, engellenen=engellenen)

    def sayfa_dinle(page):
        page.on("console", lambda m: konsol.append(m.text[:300]) if m.type == "error" else None)
        page.on("pageerror", lambda h: konsol.append(str(h)[:300]))

    context.on("page", sayfa_dinle)
    yield
    if konsol or engellenen:
        satir_yaz("test_olaylari.jsonl", {"test": test, "konsol": konsol[:10], "engellenen": sorted(engellenen)[:10]})


def _kalan_satir(item, excinfo) -> str | None:
    """Testin kaldığı satır: hata izinde test klasöründeki en derin kayıt ("dosya:satır: kod")."""
    if excinfo is None:
        return None
    kok = Path(str(item.config.rootpath))
    for giris in reversed(excinfo.traceback):
        yol = Path(str(giris.path))
        if yol.is_relative_to(kok):
            try:
                kod = str(giris.statement).strip()
            except Exception:  # noqa: BLE001
                kod = ""
            return f"{yol.relative_to(kok)}:{giris.lineno + 1}: {kod}"[:300]
    return None


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    sonuc = yield
    rapor = sonuc.get_result()
    if rapor.when != "call" or not rapor.failed:
        return
    metin = rapor.longreprtext or ""
    hata = str(call.excinfo.value) if call.excinfo else metin
    kayit = {"test": item.nodeid, "satir": _kalan_satir(item, call.excinfo),
             "hata": re.sub(r"\x1b\[[0-9;]*m", "", hata)[:1500]}
    page = item.funcargs.get("page")
    if page is not None:
        try:
            kayit["adres"] = page.url
            kayit["baslik"] = page.title()
            kayit["dom"] = page.locator("body").aria_snapshot(timeout=2000)[:DOM_SINIRI]
        except Exception as hata_:  # noqa: BLE001 — sayfa kapanmış olabilir
            kayit["dom_hatasi"] = f"{type(hata_).__name__}: {str(hata_)[:200]}"
    satir_yaz("hatalar.jsonl", kayit)
