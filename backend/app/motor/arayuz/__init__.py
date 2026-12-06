"""Arayüz (E2E) testi: UI Planlayıcı → UI Test Yazıcı → UI Doğrulayıcı (K9, K11).

Bu klasör Hümeyra'nın (belge 29). Gerçek motor (app/motor/gercek_motor.py) yalnızca aşağıdaki dört fonksiyonu ve
SAHTE_SENARYO'yu kullanır. Arayüz testinin bütün kodu (Keşif, Sayfa Haritası, ajanlar, rapor) bu klasörde, Playwright
imajı backend/sandbox/playwright/ altında yazılır; gercek_motor.py'ye dokunmak gerekmez.

Akış (.env'de MOTOR=gercek ve seçilen türler içinde "arayuz" varsa):
    POST /runs   desteklenmiyor(secim)    mesaj dönerse 400, test başlamaz
                 hazirlik_eksigi(secim)   mesaj dönerse 503 (ör. Playwright imajı yok)
    çalıştırma   arayuz_testi(...)        ayrı iş parçacığında; Birim de seçildiyse birim testi bittikten sonra
                 arayuz_raporu(...)       sitenin raporu; Birim de seçildiyse birim raporuyla tek parça (K22)

Seçimler:
    yalnızca Arayüz, kaynak "url"     site adresi secim["url"]'de
    yalnızca Arayüz, kaynak "kod"     uygulama yüklenen koddan başlatılır (K11; secim["baslatmaKomutu"] boş olabilir)
    Birim + Arayüz (kaynak "kod")     önce birim testi, sonra aynı çalıştırmada arayüz testi

Ortak işleri gercek_motor yapar: sıra (aynı anda tek test), Durdur, canlı akış, plan çubuğu, Gemini istemcisi,
Docker denetimi, sonuc.json. Birim + Arayüz'de plan çubuğunun ilk yarısı birim, ikinci yarısı arayüz; arayüz adımlarının
metriklerine birim sonuçları (kod kapsaması, geçen test, olası hata) gercek_motor tarafından eklenir, burası yalnızca
kendi sayılarını gönderir. "Rapor hazır" (Raporlayıcı) adımı da gercek_motor'dan gelir.

Desteklenen seçimler (06.12, belge 40): kaynak "url"; kaynak "kod" / "github" ile statik site (index.html; Birim + Arayüz
dahil). Başlatma komutu ya da derleme gerektiren uygulamalar henüz desteklenmiyor. Statik site kapsayıcının içinde,
ağ kapalıyken sunulur (tarayici.py).

Dosyalar (belge 33, 36):
    tarayici.py     Playwright sandbox'ı (backend/sandbox/playwright): Keşif ve test kapsayıcıları, ağ sınırı (K5)
    kapsama.py      etkileşim kapsamı: testlerin dokunduğu öğeler / Sayfa Haritası'ndaki ve testlerde görünen öğeler
    graf.py         LangGraph: UI Keşif → UI Planlayıcı → UI Test Yazıcı → UI Doğrulayıcı döngüsü, sonuç
    istemler.py     Planlayıcı ve Test Yazıcı istemleri (kahin: sayfada yazan metin)
    araclar.py      save_plan, write_tests (birimdeki adlarla: sahte senaryo okuyucusu aynen çalışır)
    denetim.py      dosya adı, sözdizimi, hile denetimi, "Akış: …" etiketi, test anahtarları
    dogrulayici.py  testleri çalıştırma, ortam hatasında yeniden deneme, "çalıştırılamadı", geri bildirim
    sahte-senaryo/  anahtarsız deneme (AJAN_LLM=sahte) için geliştirme sitesine (gorev-panosu) hazır yanıtlar
Deneme: python araclar/arayuz_dene.py <adres> [test klasörü] (yalnızca sandbox) ve
        python araclar/arayuz_ajan_dene.py <adres> [--sahte] (ajanlar; geliştirme sitesi: ornekler/gorev-panosu).
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable
from urllib.parse import urlsplit

from app.motor.sandbox import SandboxHatasi

from . import graf, tarayici

DESTEKLENMIYOR = "Bu seçim henüz desteklenmiyor"
# Anahtarsız deneme (AJAN_LLM=sahte) için UI ajanlarının hazır yanıtları (biçim: app/motor/birim/sahte_senaryo.py).
# Klasör yoksa sahte modelle Arayüz testi başlamaz (503).
SAHTE_SENARYO = Path(__file__).resolve().parent / "sahte-senaryo"
EN_FAZLA_TUR = 3  # Arayüz'de bir tur ~1 dk (birimin AJAN_EN_FAZLA_TUR'u 4'ten büyükse bile en fazla 3; belge 36)


# Statik sitenin aranacağı klasörler (sırayla). Derleme çıktıları (dist, build) da burada: derlenmiş site yüklenebilir.
SITE_KLASORLERI = (".", "public", "dist", "build", "site", "www", "docs", "static")
ATLANAN_KLASORLER = {"node_modules", ".git", "venv", ".venv", "__pycache__", "tests", "test"}


def statik_site_bul(kok: Path) -> tuple[Path | None, str | None]:
    """Yüklenen kodda statik sitenin kök klasörü (index.html'i olan). Dönen: (klasör, None) ya da (None, mesaj).
    Önce SITE_KLASORLERI, sonra en fazla iki düzey derinde index.html (en kısa yol). Bulunamazsa nedeni söyler."""
    kok = Path(kok)
    for ad in SITE_KLASORLERI:
        if (kok / ad / "index.html").is_file():
            return (kok / ad).resolve(), None
    adaylar = sorted((p for p in kok.glob("*/index.html") if p.parent.name not in ATLANAN_KLASORLER),
                     key=lambda p: (len(p.parts), str(p)))
    adaylar += sorted((p for p in kok.glob("*/*/index.html")
                       if not ATLANAN_KLASORLER & {p.parent.name, p.parent.parent.name}),
                      key=lambda p: str(p))
    if adaylar:
        return adaylar[0].parent.resolve(), None
    paket = kok / "package.json"
    if paket.is_file() and '"build"' in paket.read_text(encoding="utf-8", errors="replace"):
        return None, ("Yüklenen kodda index.html yok; proje derleme gerektiriyor (package.json'da build betiği). "
                      "Derleme gerektiren siteler henüz desteklenmiyor: projeyi derleyip çıkan klasörü (dist ya da build) "
                      "yükle ya da sitenin adresiyle (URL) dene.")
    return None, ("Yüklenen kodda index.html bulunamadı. Koddan Arayüz testi şimdilik statik sitelerle (HTML + CSS + JS) "
                  "yapılabiliyor; sunucu gerektiren bir uygulamaysa çalıştırıp adresiyle (URL) dene.")


def desteklenmiyor(secim) -> str | None:
    """Arayüz testinin yapamadığı seçimde kullanıcıya gösterilecek mesaj (400); yapabiliyorsa None.
    secim: app.calistirma.secim.Secim (kaynak, url, dil, tur, ornek, baslatmaKomutu …).
    Birim kısmını gercek_motor denetler; burası yalnızca Arayüz kısmına bakar."""
    if secim.kaynak == "url":
        parca = urlsplit(secim.url or "")
        if parca.scheme not in ("http", "https") or not parca.netloc:
            return "Site adresi http:// ya da https:// ile başlamalı (ör. http://localhost:8080)."
        return None
    if (secim.baslatmaKomutu or "").strip():
        ek = " ya da Arayüz seçimini kaldırıp yalnızca Birim ile dene." if "birim" in secim.tur else "."
        return (f"{DESTEKLENMIYOR}: başlatma komutuyla çalışan uygulamalar Arayüz testine sonraki adımda eklenecek. "
                "Statik siteler (index.html) için komut alanını boş bırak; sunucu gerektiren uygulamayı çalıştırıp "
                f"adresiyle (URL) dene{ek}")
    return None  # kod / github: statik site arayuz_testi'nde aranır (yoksa kurulumHatasi ile nedeni söylenir)


def hazirlik_eksigi(secim) -> str | None:
    """Arayüz testine özgü eksik kurulum (ör. Playwright sandbox imajı); mesaj 503 ile gösterilir.
    Docker'ın çalıştığını ve Gemini anahtarını gercek_motor bundan önce denetler."""
    try:
        tarayici.hazirlik_denetle()
    except SandboxHatasi as hata:
        return str(hata)
    return None


def arayuz_testi(secim: dict, *, kaynak: Path | None, llm, calisma: Path, bildir: Callable[[dict], None],
                 durdu_mu: Callable[[], bool], en_fazla_tur: int) -> dict:
    """Arayüz testinin ajanları (senkron; gercek_motor ayrı bir iş parçacığında çağırır).

    secim     kayıttaki seçim sözlüğü: "kaynak", "url", "tur", "baslatmaKomutu" …
    kaynak    yüklenen kodun klasörü (kaynak "kod" ya da "github"); URL ile testte None
    llm       app.motor.llm.LLMIstemcisi: Gemini ya da sahte model; dakikalık sınır ve token tavanı (birimden ayrı, K6).
              Durdur'a basılınca Durduruldu fırlatır; gercek_motor yakalar.
    calisma   bu çalıştırmanın arayüz klasörü (yuklemeler/<runId>/arayuz); istemler ve ham çıktılar buraya
    bildir    canlı akışa bir adım ekler. Biçim sözleşmede (docs/api-sozlesmesi.md, bölüm 2.2), ör.:
                  {"type": "agent_step", "agent": "UI Test Yazıcı Ajan", "kind": "LLM · Tur 1", "message": "…",
                   "round": 1, "maxRounds": en_fazla_tur,
                   "metrics": {"uiCovered": 9, "uiTotal": 24, "passed": 5, "bugs": 0, "calistirilamadi": 0}}
              Ajan adı "UI Planlayıcı", "UI Test Yazıcı" ya da "UI Doğrulayıcı" ile başlarsa plan çubuğu birimdeki
              gibi ilerler. Olay "ilerleme" (0–1: arayüz testinin ne kadarı bitti) taşırsa o kullanılır.
    durdu_mu  Durdur'a basıldıysa True; uzun işlerde sık sorulur

    Dönüş: {"durum": "tamamlandi" | "kurulumHatasi" | "hata" | "durduruldu", "hata": "kullanıcıya gösterilecek mesaj", …}
      - Diğer alanlar serbest: arayuz_raporu'na aynen gelir ve calisma/sonuc.json'a yazılır (ölçüm, K7).
      - "kurulumHatasi": uygulama başlatılamadı ya da bağımlılıklar kurulamadı (K5); "ayrinti" alanının son hata
        satırı mesaja eklenir.
      - Yakalanmayan bir hata testi "hata" ile bitirir (gercek_motor yakalar, uvicorn penceresine yazar).
    """
    calisma = Path(calisma)
    calisma.mkdir(parents=True, exist_ok=True)
    site = None
    if secim.get("kaynak") == "url":
        if not secim.get("url"):
            return {"durum": "hata", "hata": "Site adresi boş."}
        url = secim["url"]
    else:
        if kaynak is None or not Path(kaynak).is_dir():
            return {"durum": "hata", "hata": "Yüklenen kodun klasörü bulunamadı."}
        site, mesaj = statik_site_bul(Path(kaynak))
        if site is None:
            return {"durum": "kurulumHatasi", "hata": mesaj}
        url = tarayici.SITE_ADRESI
        yol = site.relative_to(Path(kaynak).resolve()).as_posix()
        bildir({"type": "agent_step", "agent": "UI Keşif", "kind": "Hazırlık",
                "message": f"Yüklenen koddan statik site bulundu ({'kök klasör' if yol == '.' else yol + '/'}); "
                           "site, ağı kapalı kapsayıcının içinde açılıyor.",
                "round": 1, "maxRounds": max(1, min(en_fazla_tur, EN_FAZLA_TUR)),
                "metrics": {"uiCovered": 0, "uiTotal": 0, "passed": 0, "bugs": 0, "calistirilamadi": 0}})
    b = graf.Baglam(url=url, secim=secim, istemci=llm, calisma=calisma, bildir=bildir, durdu_mu=durdu_mu,
                    en_fazla_tur=max(1, min(en_fazla_tur, EN_FAZLA_TUR)), site=site)
    try:
        sonuc = graf.calistir(b)
    except graf.KesifHatasi as hata:
        if site is not None:
            return {"durum": "kurulumHatasi", "hata": str(hata)}
        return {"durum": "hata", "hata": str(hata)}
    except SandboxHatasi as hata:
        return {"durum": "hata", "hata": f"Playwright sandbox'ı çalışmadı: {hata}"}
    return sonuc  # gercek_motor calisma/sonuc.json'a yazar


def arayuz_raporu(sonuc: dict, secim: dict, *, birim: dict | None, run_id: str, proje: str, tarih: str) -> dict:
    """Sitenin raporu (sözleşme bölüm 2.3, frontend/src/mock/report.js). Yalnızca durum "tamamlandi" iken çağrılır.

    sonuc  arayuz_testi'nin dönüşü. Bu ilk sürüm şu alanları okur (hepsi isteğe bağlı; ad ve biçim değiştirilebilir):
           tur_sayisi, ilk_etkilesim, etkilesim {kapsanan, toplam}, akislar [], sayfalar [], test_sayisi,
           olasi_hatalar [{baslik, konum, gerekce, …}], test_dosyalari [{yol, kod, …}], model
    birim  aynı çalıştırmadaki birim raporu (Birim + Arayüz); yalnızca Arayüz'de None
    """
    arayuz = {
        "ilkEtkilesim": sonuc.get("ilk_etkilesim"),
        "etkilesim": sonuc.get("etkilesim") or {"kapsanan": 0, "toplam": 0},
        "akislar": sonuc.get("akislar") or [],
        "sayfalar": sonuc.get("sayfalar") or [],
    }
    olasi = [{**h, "tur": "arayuz"} for h in sonuc.get("olasi_hatalar") or []]
    testler = [{**t, "tur": "arayuz"} for t in sonuc.get("test_dosyalari") or []]
    test_sayisi = sonuc.get("test_sayisi") or 0
    if birim:
        # Birim + Arayüz: birim raporu olduğu gibi kalır, arayüz alanları eklenir
        return {
            **birim, **arayuz,
            "tur": secim["tur"],
            "turSayisi": max(birim.get("turSayisi") or 0, sonuc.get("tur_sayisi") or 0) or None,
            "testSayisi": {**(birim.get("testSayisi") or {}), "arayuz": test_sayisi},
            "olasiHatalar": [*(birim.get("olasiHatalar") or []), *olasi],
            "testDosyalari": [*(birim.get("testDosyalari") or []), *testler],
        }
    # Yalnızca Arayüz: kod kapsaması ve Kod sekmesi yok (sahte motorun URL raporundaki gibi)
    s = {k: secim[k] for k in ("alan", "dil", "tur", "digerMetin", "kaynak", "url") if secim.get(k) not in (None, "")}
    return {
        **s, **arayuz,
        "proje": proje, "runId": run_id, "tarih": tarih,
        "turSayisi": sonuc.get("tur_sayisi"),
        "ilkCoverage": None, "coverage": None,
        "testSayisi": {"birim": 0, "arayuz": test_sayisi},
        "kaliteSkoru": None, "kaliteDurumu": "yok",
        "dosyalar": [], "icgoruler": {},
        "olasiHatalar": olasi, "testDosyalari": testler,
        "motor": "gercek", "model": sonuc.get("model"),
        "bitisNedeni": sonuc.get("bitis_nedeni"),
        "eksik": sonuc.get("eksik", False),  # model (kota, bağlantı) yüzünden erken bitti
        "uyari": sonuc.get("uyari"),
        # Son turda kalıp Olası Hata denmeyen testler (rapordan çıkarıldı; gizli bir hatayı gösterebilir)
        "incelenecekTestler": sonuc.get("incelenecek_testler") or [],
    }
