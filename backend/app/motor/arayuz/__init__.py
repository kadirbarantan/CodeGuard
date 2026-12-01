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

Şimdilik desteklenmiyor() her zaman mesaj döndürür; Arayüz testi hazır olunca desteklediği seçimlerde None döner.

Dosyalar (belge 33):
    tarayici.py   Playwright sandbox'ı (backend/sandbox/playwright): Keşif ve test kapsayıcıları, ağ sınırı (K5)
    kapsama.py    etkileşim kapsamı: testlerin dokunduğu öğeler / Sayfa Haritası'ndaki ve testlerde görünen öğeler
Deneme: python araclar/arayuz_dene.py <adres> [test klasörü] (geliştirme sitesi: ornekler/gorev-panosu).
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from app.motor.sandbox import SandboxHatasi

from . import tarayici

DESTEKLENMIYOR = "Bu seçim henüz desteklenmiyor"
# Anahtarsız deneme (AJAN_LLM=sahte) için UI ajanlarının hazır yanıtları (biçim: app/motor/birim/sahte_senaryo.py).
# Klasör yoksa sahte modelle Arayüz testi başlamaz (503).
SAHTE_SENARYO = Path(__file__).resolve().parent / "sahte-senaryo"


def desteklenmiyor(secim) -> str | None:
    """Arayüz testinin yapamadığı seçimde kullanıcıya gösterilecek mesaj (400); yapabiliyorsa None.
    secim: app.calistirma.secim.Secim (kaynak, url, dil, tur, ornek, baslatmaKomutu …).
    Birim kısmını gercek_motor denetler; burası yalnızca Arayüz kısmına bakar."""
    if secim.kaynak == "url":
        return (f"{DESTEKLENMIYOR}: site adresiyle Arayüz testi sonraki adımlarda eklenecek. "
                "Şimdilik kod yükleyerek, GitHub'dan ya da örnek projeyle Python birim testi yapılabiliyor.")
    ek = " Arayüz seçimini kaldırıp yalnızca Birim ile deneyebilirsin." if "birim" in secim.tur else ""
    return f"{DESTEKLENMIYOR}: Arayüz testi sonraki adımlarda eklenecek.{ek}"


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
    return {"durum": "hata", "hata": f"{DESTEKLENMIYOR}: Arayüz testi sonraki adımlarda eklenecek."}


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
    }
