"""Gerçek motor: sitenin "Testi Başlat"ını birim test ajanına bağlar (belge 18 adım 11, belge 27).

Sahte motorla (app/sahte_motor/motor.py) aynı sırayla aynı kayıt fonksiyonlarını çağırır; uçlar ve site değişmez:

    bekliyor → calisiyor → (ajanın gerçek adımları, veritabanına) → rapor → tamamlandi
                         ↘ durduruldu (Durdur)   ↘ kurulumHatasi (bağımlılıklar kurulamadı)   ↘ hata

`.env`'de MOTOR=gercek iken router.py bunu kullanır. Şimdilik yalnızca Python + Birim testi (desteklenmiyor()).
Ajan senkron çalışır (LangGraph, Docker); ayrı bir iş parçacığında koşar, olaylar oradan veritabanına yazılır.
Aynı anda tek test çalışır (sandbox ve Gemini'nin dakikalık sınırı paylaşılmasın); sonraki test sırada bekler.
"""
from __future__ import annotations

import asyncio
import itertools
import json
import logging
import re
import threading
import time
from pathlib import Path

from app import ayarlar
from app.analiz.kod_haritasi import HaritaHatasi, harita_cikar
from app.calistirma import kayit
from app.motor import sandbox
from app.motor.birim import birim_testi
from app.motor.birim.sahte_senaryo import arac_yanitlari_yukle, senaryo_yukle
from app.motor.icgoru import AJAN as ICGORU_AJANI
from app.motor.icgoru import icgoru_yaz
from app.motor.llm import Durduruldu, GeminiSaglayici, LLMIstemcisi, SahteSaglayici
from app.motor.rapor import birim_raporu, gecmis_ozeti

log = logging.getLogger("codeguard.gercek_motor")

BACKEND = Path(__file__).resolve().parents[2]
ORNEKLER = BACKEND / "ornekler"
SAHTE_SENARYOLAR = ORNEKLER / "sahte-ajan"

DIL_ADLARI = {"csharp": "C#", "js": "JavaScript / TypeScript", "php": "PHP", "python": "Python"}
TUR_ADLARI = {"birim": "Birim", "arayuz": "Arayüz", "kullanilabilirlik": "Kullanılabilirlik", "erisilebilirlik": "Erişilebilirlik"}
DESTEKLENMIYOR = "Bu seçim henüz desteklenmiyor"
# Docker denetiminin en uzun süresi: POST /runs sitenin 30 sn'lik bekleme sınırından önce yanıt versin
HAZIRLIK_SURE_SN = 20

_gorevler: set[asyncio.Task] = set()
# Aynı anda tek gerçek test (sandbox kapsayıcıları ve Gemini'nin dakikalık sınırı paylaşılmasın)
_sira = asyncio.Semaphore(1)


# ── Test başlamadan önce (router.py) ──────────────────────────────────────

def desteklenmiyor(secim) -> str | None:
    """Gerçek motorun yapamadığı seçimlerde kullanıcıya gösterilecek mesaj (POST /runs 400 döner)."""
    if secim.kaynak == "url":
        return (f"{DESTEKLENMIYOR}: site adresiyle test sonraki adımlarda eklenecek. "
                "Şimdilik kod yükleyerek, GitHub'dan ya da örnek projeyle Python birim testi yapılabiliyor.")
    if secim.dil != "python":
        return (f"{DESTEKLENMIYOR}: gerçek test motoru şimdilik yalnızca Python kodunu test ediyor; "
                f"{DIL_ADLARI.get(secim.dil, secim.dil)} sonraki adımlarda eklenecek.")
    digerleri = [TUR_ADLARI[t] for t in secim.tur if t != "birim"]
    if digerleri:
        ek = f" {' ve '.join(digerleri)} seçimini kaldırıp yalnızca Birim ile deneyebilirsin." if "birim" in secim.tur else ""
        return (f"{DESTEKLENMIYOR}: gerçek test motoru şimdilik yalnızca Birim testi yapıyor; "
                f"{' ve '.join(digerleri)} sonraki adımlarda eklenecek.{ek}")
    return None


def hazirlik_eksigi(secim) -> str | None:
    """Sunucu tarafında eksik kurulum (Docker, imaj, anahtar). Mesaj kullanıcıya gösterilir (POST /runs 503)."""
    if ayarlar.AJAN_LLM == "sahte":
        if not secim.ornek or not (SAHTE_SENARYOLAR / secim.ornek).is_dir():
            return ("Sunucu anahtarsız sahte modelle çalışıyor (AJAN_LLM=sahte); bu ayarla yalnızca "
                    "\"Örnek projeyle dene\" çalışır.")
    elif not ayarlar.GEMINI_API_KEY:
        return "Gerçek test motoru için sunucuda Gemini anahtarı ayarlı değil (backend/.env: GEMINI_API_KEY)."
    return docker_hazirligi()


def docker_hazirligi(sure_sn: float = HAZIRLIK_SURE_SN) -> str | None:
    """sandbox.hazirlik_denetle'yi en fazla sure_sn bekler; sorun varsa kullanıcıya gösterilecek mesaj.
    Docker Desktop uyanıyor ya da takılmışsa istek sitede sessizce zaman aşımına düşmesin, 503 ile söylensin.
    Süre dolarsa denetim arka planda (daemon iş parçacığında) kendi kendine biter."""
    sonuc: list[str | None] = []

    def denetle():
        try:
            sandbox.hazirlik_denetle()
            sonuc.append(None)
        except sandbox.SandboxHatasi as hata:
            sonuc.append(str(hata))
        except Exception as hata:  # noqa: BLE001 — hazirlik_denetle yalnızca SandboxHatasi fırlatmalı; yine de
            sonuc.append(f"Docker denetlenemedi ({type(hata).__name__}). Docker Desktop açık mı?")

    is_parcacigi = threading.Thread(target=denetle, name="docker-hazirlik", daemon=True)
    is_parcacigi.start()
    is_parcacigi.join(sure_sn)
    if not sonuc:
        return (f"Docker {sure_sn:g} saniyede yanıt vermedi. Docker Desktop'ın açık olduğunu ve "
                "'Engine running' yazdığını kontrol edip yeniden dene.")
    return sonuc[0]


def kaynak_klasoru(run_id: str, secim: dict) -> Path:
    """Test edilen projenin klasörü: örnek proje sunucuda hazır; yükleme ve GitHub çalıştırmanın klasöründe."""
    if secim.get("ornek"):
        return ORNEKLER / secim["ornek"]
    return ayarlar.YUKLEME_KLASORU / run_id / "kaynak"


def dosya_kaynagi(run_id: str, secim: dict, rapor: dict, yol: str) -> str | None:
    """Kod sekmesindeki dosyanın içeriği. Yalnızca raporda listelenen dosyalar verilir (yol dışarı çıkamaz)."""
    if yol not in {d["yol"] for d in rapor.get("dosyalar", [])}:
        return None
    kok = kaynak_klasoru(run_id, secim).resolve()
    dosya = (kok / yol).resolve()
    if not dosya.is_relative_to(kok) or not dosya.is_file():
        return None
    return dosya.read_text(encoding="utf-8", errors="replace")


# ── Çalıştırma ────────────────────────────────────────────────────────────

def baslat(run_id: str) -> None:
    gorev = asyncio.create_task(calistir(run_id))
    _gorevler.add(gorev)
    gorev.add_done_callback(_gorevler.discard)


class _DurduMu:
    """Durdur'a basıldı mı? Ajan sık sorar; veritabanına en fazla saniyede bir bakılır."""

    def __init__(self, run_id: str):
        self.run_id, self.son, self.durdu = run_id, 0.0, False

    def __call__(self) -> bool:
        if not self.durdu and time.monotonic() - self.son >= 1.0:
            self.son = time.monotonic()
            self.durdu = kayit.durum_oku(self.run_id) != "calisiyor"
        return self.durdu


class _Ilerleme:
    """Sitedeki plan çubuğu için 0–1 arası ilerleme (olayın ajanına ve turuna göre; hiç geri gitmez)."""

    def __init__(self, en_fazla_tur: int):
        self.t, self.deger, self.tur_basladi = max(1, en_fazla_tur), 0.0, False

    def __call__(self, olay: dict) -> float:
        ajan, tur = olay.get("agent", ""), olay.get("round") or 1
        tur_olayi = "Tur" in (olay.get("kind") or "")
        if ajan == "Raporlayıcı":  # son adım
            self.deger = 1.0
            return self.deger
        if ajan == ICGORU_AJANI:
            self.deger = max(self.deger, 0.97)
            return self.deger
        if ajan.startswith("Planlayıcı"):
            yeni = 0.08 if (olay.get("kind") or "").startswith("Analiz") else 0.2
        elif ajan.startswith("Test Yazıcı"):
            yeni = 0.2 + 0.7 * (tur - 0.5) / self.t
        elif ajan.startswith("Doğrulayıcı") and tur_olayi:
            yeni = 0.2 + 0.7 * tur / self.t
        elif ajan.startswith("Doğrulayıcı"):
            yeni = 0.93 if self.tur_basladi else 0.12  # son 3 çalıştırma ya da en baştaki kurulum
        else:
            yeni = self.deger
        self.tur_basladi = self.tur_basladi or tur_olayi
        self.deger = round(max(self.deger, min(yeni, 0.95)), 3)
        return self.deger


async def _is_parcaciginda(ad: str, fn, *args, **kwargs):
    """Uzun ve senkron işi (ajan) ayrı bir iş parçacığında çalıştırır.
    asyncio.to_thread yerine daemon iş parçacığı: Ctrl+C ile kapatırken sunucu ajanın bitmesini beklemesin."""
    loop = asyncio.get_running_loop()
    gelecek = loop.create_future()

    def koy(sonuc, hata):
        if gelecek.done():
            return
        if hata:
            gelecek.set_exception(hata)
        else:
            gelecek.set_result(sonuc)

    def calis():
        try:
            sonuc, hata = fn(*args, **kwargs), None
        except BaseException as h:  # noqa: BLE001
            sonuc, hata = None, h
        try:
            loop.call_soon_threadsafe(koy, sonuc, hata)
        except RuntimeError:
            pass  # sunucu kapanmış

    threading.Thread(target=calis, name=ad, daemon=True).start()
    return await gelecek


def _llm_istemcisi(secim: dict, durdu: _DurduMu, klasor: Path) -> LLMIstemcisi:
    if ayarlar.AJAN_LLM == "sahte":
        klasor_ = SAHTE_SENARYOLAR / secim["ornek"]
        saglayici = SahteSaglayici(senaryo_yukle(klasor_), arac_yanitlari_yukle(klasor_))
        return LLMIstemcisi(saglayici, dakika_istek=0, token_tavani=ayarlar.AJAN_TOKEN_TAVANI, durdu_mu=durdu,
                            ayrintili_klasor=klasor / "istemler")
    saglayici = GeminiSaglayici(ayarlar.GEMINI_MODEL, ayarlar.GEMINI_API_KEY, dusunme=ayarlar.GEMINI_DUSUNME)
    return LLMIstemcisi(saglayici, dakika_istek=ayarlar.GEMINI_DAKIKA_ISTEK, token_tavani=ayarlar.AJAN_TOKEN_TAVANI,
                        durdu_mu=durdu, ayrintili_klasor=klasor / "istemler")


def _kurulum_mesaji(sonuc: dict) -> str:
    """"Projenin bağımlılıkları kurulamadı: ERROR: …" (pip çıktısındaki son hata satırı, kısaltılmış)."""
    satirlar = [s.strip() for s in (sonuc.get("ayrinti") or "").splitlines() if s.strip()]
    hata = next((s for s in reversed(satirlar) if re.search(r"(?i)\berror\b", s)), satirlar[-1] if satirlar else "")
    return f"{sonuc.get('hata') or 'Projenin bağımlılıkları kurulamadı.'}" + (f" {hata[:220]}" if hata else "")


def _calistir_senkron(run_id: str, b: dict, sira, ilerleme: _Ilerleme) -> dict:
    """İş parçacığında: harita → ajan → (tamamlandıysa) rapor. Sonucu sözlük olarak döndürür."""
    secim, klasor = b["secim"], ayarlar.YUKLEME_KLASORU / run_id
    klasor.mkdir(parents=True, exist_ok=True)
    kaynak = kaynak_klasoru(run_id, secim)
    hedefler = (secim.get("github") or {}).get("secilenler") if secim.get("kaynak") == "github" else None
    durdu = _DurduMu(run_id)

    def bildir(olay: dict) -> None:
        if durdu():
            return  # Durdur'dan sonra canlı akışa adım eklenmez
        s = next(sira)
        kayit.olay_ekle(run_id, s, {**olay, "ilerleme": ilerleme(olay), "sira": s})

    try:
        harita = harita_cikar(kaynak, "python", hedefler)
    except HaritaHatasi as hata:
        return {"durum": "hata", "hata": str(hata)}
    if not any(x["tur"] != "sinif" and x.get("hedef") and x.get("test_edilebilir") for x in harita["birimler"]):
        return {"durum": "hata", "hata": "Projede test edilebilir bir Python fonksiyonu ya da metodu bulunamadı."}

    llm = _llm_istemcisi(secim, durdu, klasor)
    sonuc = birim_testi(
        kaynak, llm=llm, calisma=klasor / "calisma", secim=secim,
        hedefler=hedefler, bildir=bildir, durdu_mu=durdu, en_fazla_tur=ayarlar.AJAN_EN_FAZLA_TUR,
        kurulum_agi=ayarlar.SANDBOX_KURULUM_AGI,
    )
    if sonuc["durum"] == "tamamlandi":
        son = sonuc["olaylar"][-1] if sonuc.get("olaylar") else {}
        adim = {"type": "agent_step", "round": son.get("round", sonuc.get("tur_sayisi") or 1),
                "maxRounds": son.get("maxRounds", ayarlar.AJAN_EN_FAZLA_TUR), "metrics": son.get("metrics", {})}
        # İçgörü Ajanı: tek istekle Kod Yorumu ve içgörüler. Başarısız olursa rapor Kod Haritası'ndaki içerikle kalır.
        yorum, mesaj = None, None
        try:
            yorum = icgoru_yaz(llm, kaynak, harita, sonuc, b["proje"])
            mesaj = (f"Kod yorumlandı: {len(yorum['birimler'])} birim, {len(yorum['dosyalar'])} dosya; testlerin ulaşamadığı "
                     f"{len(set(yorum['icgoruler'].values()))} yer açıklandı."
                     if yorum else "Kod Yorumu alınamadı; Kod Haritası'ndaki bilgiler kullanıldı.")
        except Durduruldu:
            sonuc["durum"] = "durduruldu"
        except Exception as hata:  # noqa: BLE001 (yorum alınamasa da test sonucu rapora geçer)
            log.warning("İçgörü Ajanı başarısız (run %s): %s", run_id, hata)
            mesaj = f"Kod Yorumu alınamadı ({str(hata)[:120]}); Kod Haritası'ndaki bilgiler kullanıldı."
        sonuc["icgoru"] = yorum
        sonuc["token"], sonuc["llm_cagrilari"] = llm.ozet(), list(llm.kayitlar)
        if sonuc["durum"] == "tamamlandi":
            bildir({**adim, "agent": ICGORU_AJANI, "kind": "LLM", "message": mesaj})
            sonuc["_rapor"] = birim_raporu(sonuc, harita, secim, run_id=run_id, proje=b["proje"], tarih=b["tarih"], yorum=yorum)
            t = sonuc["testler"]
            bildir({**adim, "agent": "Raporlayıcı", "kind": "Analiz",
                    "message": f"Rapor hazır: {t['toplam']} test, {t['olasi_hata']} olası hata."})
    # Ölçüm (K7) ve hata ayıklama için çalıştırmanın klasörüne (yuklemeler/, GitHub'a gitmez)
    (klasor / "sonuc.json").write_text(json.dumps({k: v for k, v in sonuc.items() if k != "_rapor"}, ensure_ascii=False, indent=2),
                                       encoding="utf-8")
    return sonuc


async def calistir(run_id: str) -> None:
    sira = itertools.count()
    ilerleme = _Ilerleme(ayarlar.AJAN_EN_FAZLA_TUR)
    try:
        b = await asyncio.to_thread(kayit.bilgi, run_id)
        if not b:
            return
        if _sira.locked():
            s = next(sira)
            await asyncio.to_thread(kayit.olay_ekle, run_id, s, {
                "type": "agent_step", "sira": s, "agent": "Sıra", "kind": "Bekliyor",
                "message": "Başka bir test çalışıyor; o bitince bu test kendiliğinden başlayacak.",
                "round": 1, "maxRounds": ayarlar.AJAN_EN_FAZLA_TUR, "ilerleme": 0,
                "metrics": {"coverage": 0, "uiCovered": 0, "uiTotal": 0, "passed": 0, "bugs": 0, "calistirilamadi": 0},
            })
        async with _sira:
            if not await asyncio.to_thread(kayit.durum_degistir, run_id, "calisiyor", yalnizca={"bekliyor"}):
                return  # sırada beklerken durduruldu
            sonuc = await _is_parcaciginda(f"birim-ajani-{run_id[:8]}", _calistir_senkron, run_id, b, sira, ilerleme)

        durum = sonuc["durum"]
        if durum == "tamamlandi":
            rapor = sonuc["_rapor"]
            await asyncio.to_thread(kayit.bitir, run_id, rapor, gecmis_ozeti(rapor))
        elif durum == "kurulumHatasi":
            await asyncio.to_thread(kayit.durum_degistir, run_id, "kurulumHatasi", yalnizca={"calisiyor"}, hata=_kurulum_mesaji(sonuc))
        elif durum == "hata":
            await asyncio.to_thread(kayit.durum_degistir, run_id, "hata", yalnizca={"calisiyor"}, hata=sonuc.get("hata") or "Test tamamlanamadı.")
        # durduruldu: durum zaten Durdur ucunda değişti
    except asyncio.CancelledError:
        raise
    except Exception:
        log.exception("Gerçek motor hatası (run %s)", run_id)
        await asyncio.to_thread(kayit.durum_degistir, run_id, "hata", yalnizca={"bekliyor", "calisiyor"}, hata="Beklenmeyen bir hata oluştu.")
