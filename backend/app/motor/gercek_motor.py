"""Gerçek motor: sitenin "Testi Başlat"ını test ajanlarına bağlar (belge 18 adım 11, belge 27).

Sahte motorla (app/sahte_motor/motor.py) aynı sırayla aynı kayıt fonksiyonlarını çağırır; uçlar ve site değişmez:

    bekliyor → calisiyor → (ajanın gerçek adımları, veritabanına) → rapor → tamamlandi
                         ↘ durduruldu (Durdur)   ↘ kurulumHatasi (bağımlılıklar kurulamadı)   ↘ hata

`.env`'de MOTOR=gercek iken router.py bunu kullanır.
- Birim testi app/motor/birim'de: Python (pytest) ve JavaScript / TypeScript (Jest).
- Arayüz testi app/motor/arayuz'da (Hümeyra, belge 29). Birim + Arayüz birlikte seçilirse önce birim, sonra arayüz
  çalışır ve rapor tek parça olur (K22).
- Yapılamayan seçim test başlamadan söylenir (desteklenmiyor()).
Ajanlar senkron çalışır (LangGraph, Docker); ayrı bir iş parçacığında koşar, olaylar oradan veritabanına yazılır.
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
from app.motor import arayuz, erisim, sandbox, ux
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
BIRIM_DILLERI = ("python", "js", "csharp", "php")  # gerçek motorun birim testi yapabildiği diller (sandbox imajı olanlar)
TUR_ADLARI = {"birim": "Birim", "arayuz": "Arayüz", "kullanilabilirlik": "Kullanılabilirlik", "erisilebilirlik": "Erişilebilirlik"}
DESTEKLENMIYOR = "Bu seçim henüz desteklenmiyor"
# Docker denetiminin en uzun süresi: POST /runs sitenin 30 sn'lik bekleme sınırından önce yanıt versin
HAZIRLIK_SURE_SN = 20

_gorevler: set[asyncio.Task] = set()
# Aynı anda tek gerçek test (sandbox kapsayıcıları ve Gemini'nin dakikalık sınırı paylaşılmasın)
_sira = asyncio.Semaphore(1)


# ── Test başlamadan önce (router.py) ──────────────────────────────────────

def desteklenmiyor(secim) -> str | None:
    """Gerçek motorun yapamadığı seçimlerde kullanıcıya gösterilecek mesaj (POST /runs 400 döner).
    Birim kısmına bu dosya, Arayüz kısmına app/motor/arayuz, Erişilebilirlik'e app/motor/erisim bakar."""
    if "erisilebilirlik" in secim.tur and (eksik := erisim.desteklenmiyor(secim)):
        return eksik
    if "kullanilabilirlik" in secim.tur and (eksik := ux.desteklenmiyor(secim)):
        return eksik
    kod_turleri = [t for t in secim.tur if t in ("birim", "arayuz")]
    digerleri = [TUR_ADLARI[t] for t in secim.tur if t not in kod_turleri and t not in DENETIM_TURLERI]
    if digerleri:
        ek = (f" {' ve '.join(digerleri)} seçimini kaldırıp {' + '.join(TUR_ADLARI[t] for t in kod_turleri)} ile "
              "deneyebilirsin." if kod_turleri else "")
        return f"{DESTEKLENMIYOR}: {' ve '.join(digerleri)} testi gerçek motora sonraki adımlarda eklenecek.{ek}"
    if "birim" in secim.tur and secim.dil not in BIRIM_DILLERI:
        return (f"{DESTEKLENMIYOR}: gerçek test motoru birim testini Python, JavaScript / TypeScript, C# ve PHP "
                f"kodunda yapıyor; {DIL_ADLARI.get(secim.dil, secim.dil)} sonraki adımlarda eklenecek.")
    if "arayuz" in secim.tur:
        return arayuz.desteklenmiyor(secim)
    return None


def hazirlik_eksigi(secim) -> str | None:
    """Sunucu tarafında eksik kurulum (Docker, imaj, anahtar). Mesaj kullanıcıya gösterilir (POST /runs 503)."""
    if "erisilebilirlik" in secim.tur:  # kurala dayalı tarama: Gemini anahtarı gerekmez (belge 53)
        if eksik := docker_hazirligi() or erisim.hazirlik_eksigi(secim):
            return eksik
    if "kullanilabilirlik" in secim.tur:  # anahtar yoksa UX Yorumcu atlanır, bulgular şablonla (belge 58)
        if eksik := docker_hazirligi() or ux.hazirlik_eksigi(secim):
            return eksik
    if not any(t in secim.tur for t in ("birim", "arayuz")):
        return None
    if ayarlar.AJAN_LLM == "sahte":
        if "birim" in secim.tur and (not secim.ornek or not (SAHTE_SENARYOLAR / secim.ornek).is_dir()):
            return ("Sunucu anahtarsız sahte modelle çalışıyor (AJAN_LLM=sahte); bu ayarla yalnızca "
                    "\"Örnek projeyle dene\" çalışır.")
        if "arayuz" in secim.tur and not arayuz.SAHTE_SENARYO.is_dir():
            return ("Sunucu anahtarsız sahte modelle çalışıyor (AJAN_LLM=sahte); Arayüz testinin sahte senaryosu "
                    "henüz yok (app/motor/arayuz/sahte-senaryo).")
    elif not ayarlar.GEMINI_API_KEY:
        return "Gerçek test motoru için sunucuda Gemini anahtarı ayarlı değil (backend/.env: GEMINI_API_KEY)."
    # Birim testi seçilen dilin sandbox imajını ister; yalnızca Arayüz'de Python imajı denetlenir (eskisi gibi)
    if eksik := docker_hazirligi(dil=secim.dil if "birim" in secim.tur and secim.dil in BIRIM_DILLERI else "python"):
        return eksik
    return arayuz.hazirlik_eksigi(secim) if "arayuz" in secim.tur else None


def docker_hazirligi(sure_sn: float = HAZIRLIK_SURE_SN, dil: str = "python") -> str | None:
    """sandbox.hazirlik_denetle'yi en fazla sure_sn bekler; sorun varsa kullanıcıya gösterilecek mesaj.
    Docker Desktop uyanıyor ya da takılmışsa istek sitede sessizce zaman aşımına düşmesin, 503 ile söylensin.
    Süre dolarsa denetim arka planda (daemon iş parçacığında) kendi kendine biter."""
    sonuc: list[str | None] = []

    def denetle():
        try:
            sandbox.hazirlik_denetle(dil=dil)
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
    """Sitedeki plan çubuğu için 0–1 arası ilerleme (olayın ajanına ve turuna göre; hiç geri gitmez).
    Birim + Arayüz'de her biri çubuğun bir bölümünü kullanır (bas–son: birim 0–0,5, arayüz 0,5–1).
    UI ajanları ("UI Test Yazıcı Ajan") birimdeki karşılıkları gibi sayılır; olay kendi "ilerleme"sini (0–1)
    getirirse o kullanılır."""

    def __init__(self, en_fazla_tur: int, bas: float = 0.0, son: float = 1.0):
        self.t, self.deger, self.tur_basladi = max(1, en_fazla_tur), 0.0, False
        self.bas, self.son = bas, son

    def __call__(self, olay: dict) -> float:
        return round(self.bas + (self.son - self.bas) * self._oran(olay), 3)

    def _oran(self, olay: dict) -> float:
        if isinstance(olay.get("ilerleme"), (int, float)):
            self.deger = max(self.deger, min(max(float(olay["ilerleme"]), 0.0), 1.0))
            return self.deger
        ajan, tur = (olay.get("agent") or "").removeprefix("UI "), olay.get("round") or 1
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


def _llm_istemcisi(durdu: _DurduMu, klasor: Path, sahte_senaryo: Path) -> LLMIstemcisi:
    """Gemini ya da (AJAN_LLM=sahte) sahte_senaryo'daki hazır yanıtlar. Birim ve arayüz ayrı istemci alır: token
    tavanları ayrı (K6). İstemler klasor/istemler'e yazılır."""
    if ayarlar.AJAN_LLM == "sahte":
        saglayici = SahteSaglayici(senaryo_yukle(sahte_senaryo), arac_yanitlari_yukle(sahte_senaryo))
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


def _metrik_birlestir(birim: dict, arayuz_: dict) -> dict:
    """Birim + Arayüz: sitede son adımın metrikleri gösterilir; arayüz adımlarında birim sonuçları da kalsın.
    Kod kapsaması birimden, etkileşim kapsaması arayüzden; geçen test, olası hata ve çalıştırılamayan sayıları toplanır."""
    m = {**birim, **arayuz_}
    m["coverage"] = birim.get("coverage", 0)
    for k in ("passed", "bugs", "calistirilamadi"):
        m[k] = (birim.get(k) or 0) + (arayuz_.get(k) or 0)
    return m


class _Bildirici:
    """Canlı akışa adım ekler (veritabanına). temel_metrik: Birim + Arayüz'de birim testinin son metrikleri;
    arayüz adımlarının metriklerine eklenir (_metrik_birlestir)."""

    def __init__(self, run_id: str, sira, durdu: _DurduMu, ilerleme: _Ilerleme, temel_metrik: dict | None = None):
        self.run_id, self.sira, self.durdu, self.ilerleme, self.temel = run_id, sira, durdu, ilerleme, temel_metrik
        self.son: dict = {}  # son eklenen adım (en sondaki "Rapor hazır" adımı için)

    def __call__(self, olay: dict, *, birlestir: bool = True) -> None:
        if self.durdu():
            return  # Durdur'dan sonra canlı akışa adım eklenmez
        if birlestir and self.temel is not None:
            olay = {**olay, "metrics": _metrik_birlestir(self.temel, olay.get("metrics") or {})}
        s = next(self.sira)
        self.son = {**olay, "ilerleme": self.ilerleme(olay), "sira": s}
        kayit.olay_ekle(self.run_id, s, self.son)


def _calistir_senkron(run_id: str, b: dict, sira) -> dict:
    """İş parçacığında: seçildiyse Birim, ardından seçildiyse Arayüz; sonra seçildiyse Kullanılabilirlik ve
    Erişilebilirlik (site denetimleri). Sonucu sözlük olarak döndürür.
    Birim + Arayüz'de birim başarısız olursa arayüz çalışmaz; ikisi de bitince kod raporu tek parça olur (K22).
    Site denetimi de seçildiyse rapor parçalara ayrılır (`parcalar`, belge 56 ve 58)."""
    secim, klasor = b["secim"], ayarlar.YUKLEME_KLASORU / run_id
    klasor.mkdir(parents=True, exist_ok=True)
    durdu = _DurduMu(run_id)
    kod_var = any(t in secim["tur"] for t in ("birim", "arayuz"))
    denetimler = [t for t in DENETIM_TURLERI if t in secim["tur"]]
    if not denetimler:
        return _kod_senkron(run_id, b, klasor, durdu, sira)
    if not kod_var and len(denetimler) == 1:
        return DENETIMLER[denetimler[0]](run_id, b, klasor, durdu, _Bildirici(run_id, sira, durdu, _Ilerleme(1)))
    kod = None
    if kod_var:
        # Kod testleri çubuğun %80'i, site denetimleri kalanı (belge 56)
        b2 = {**b, "secim": {**secim, "tur": [t for t in secim["tur"] if t not in DENETIM_TURLERI]}}
        kod = _kod_senkron(run_id, b2, klasor, durdu, sira, ust=ERISIM_PAYI)
        if kod["durum"] != "tamamlandi":
            return kod
    return _denetimleri_ekle(run_id, b, klasor, durdu, sira, kod, denetimler)


ERISIM_PAYI = 0.8  # Kod testleri + site denetimlerinde plan çubuğunun kod testlerine ayrılan kısmı
DENETIM_TURLERI = ("kullanilabilirlik", "erisilebilirlik")  # çalışan site üzerinde tek geçişte ölçülen testler
PARCA_KIMLIGI = {"kullanilabilirlik": "ux", "erisilebilirlik": "erisim"}


def _denetimleri_ekle(run_id: str, b: dict, klasor: Path, durdu: _DurduMu, sira, kod: dict | None,
                      denetimler: list[str]) -> dict:
    """Kod testleri (varsa) bitti; site denetimlerini sırayla yapıp parçalı rapor kurar (belge 56, 58).
    Bir denetim başarısız olursa öbür parçalar yine verilir; o parça nedeni gösterir. Hepsi başarısızsa ve kod testi
    yoksa test hata ile biter."""
    secim = b["secim"]
    temel = (kod or {}).get("_son_metrik") or {}
    bas = ERISIM_PAYI if kod else 0.0
    pay = (1.0 - bas) / len(denetimler)
    parcalar, ozetler, ek = [], [], {}
    if kod:
        kod_turleri = [t for t in secim["tur"] if t in ("birim", "arayuz")]
        parcalar.append({"id": "kod", "ad": " + ".join(TUR_ADLARI[t] for t in kod_turleri), "rapor": kod["_rapor"]})
        kr = kod["_rapor"]
        ts = kr.get("testSayisi") or {}
        testler = " ve ".join(f"{ts.get(t, 0)} {TUR_ADLARI[t].lower()}" for t in kod_turleri)
        ozetler.append(f"{testler} testi, {len(kr.get('olasiHatalar') or [])} olası hata")
    bildir = None
    for i, tur in enumerate(denetimler):
        bildir = _Bildirici(run_id, sira, durdu, _Ilerleme(1, bas + i * pay, bas + (i + 1) * pay), temel or None)
        d = DENETIMLER[tur](run_id, b, klasor, durdu, bildir)
        if d["durum"] == "durduruldu":
            return d
        temel = (bildir.son or {}).get("metrics") or temel
        if d["durum"] == "tamamlandi":
            r = d["_rapor"]
            ozetler.append(f"erişilebilirlik uyumu %{r['ozet']['uyum']}, {len(r['ihlaller'])} ihlal" if tur == "erisilebilirlik"
                           else f"UX skoru {r['ux']['skor']}, {len(r['bulgular'])} UX bulgusu")
        else:
            r = {"tur": tur, "durum": "hata", "runId": run_id, "proje": b["proje"],
                 "hata": d.get("hata") or f"{TUR_ADLARI[tur]} testi tamamlanamadı."}
            log.warning("%s parçası tamamlanamadı (run %s): %s", TUR_ADLARI[tur], run_id, r["hata"])
            ozetler.append(f"{TUR_ADLARI[tur].lower()} testi tamamlanamadı")
        parcalar.append({"id": PARCA_KIMLIGI[tur], "ad": TUR_ADLARI[tur], "rapor": r})
        ek[PARCA_KIMLIGI[tur]] = {k: v for k, v in d.items() if k != "_rapor"}
    if not kod and all(p["rapor"].get("durum") == "hata" for p in parcalar):
        return {"durum": "hata", "hata": " ".join(p["rapor"]["hata"] for p in parcalar)}
    bildir({"type": "agent_step", "agent": "Raporlayıcı", "kind": "Analiz", "round": 1, "maxRounds": 1,
            "message": f"Rapor hazır: {'; '.join(ozetler)}.", "metrics": temel}, birlestir=False)
    ilk = next(p["rapor"] for p in parcalar if p["rapor"].get("durum") != "hata")
    birlesik = {k: ilk.get(k) for k in ("proje", "runId", "tarih", "alan", "kaynak", "url", "dil", "motor", "turSayisi")}
    birlesik.update({"tur": list(secim["tur"]), "parcalar": parcalar})
    return {**(kod or {"durum": "tamamlandi"}), **ek, "_rapor": birlesik}


def _kod_senkron(run_id: str, b: dict, klasor: Path, durdu: _DurduMu, sira, ust: float = 1.0) -> dict:
    """Birim ve / veya Arayüz (eskiden _calistir_senkron'un gövdesi). ust: plan çubuğunda kod testlerinin bittiği yer."""
    secim, n = b["secim"], ayarlar.AJAN_EN_FAZLA_TUR
    birim_var, arayuz_var = "birim" in secim["tur"], "arayuz" in secim["tur"]

    birim, temel = None, None
    if birim_var:
        bildir = _Bildirici(run_id, sira, durdu, _Ilerleme(n, 0.0, ust / 2 if arayuz_var else ust))
        sonuc = _birim_senkron(run_id, b, klasor, durdu, bildir, son_adim=not arayuz_var and ust == 1.0)
        if not arayuz_var or sonuc["durum"] != "tamamlandi":
            sonuc["_son_metrik"] = bildir.son.get("metrics") or {}
            return sonuc
        birim, temel = sonuc["_rapor"], bildir.son.get("metrics") or {}

    bildir = _Bildirici(run_id, sira, durdu, _Ilerleme(n, ust / 2 if birim_var else 0.0, ust), temel)
    sonuc = _arayuz_senkron(run_id, b, klasor, durdu, bildir, birim)
    if birim is not None:
        sonuc = _birim_arayuz_birlestir(sonuc, birim)
    if sonuc["durum"] == "tamamlandi" and ust == 1.0:  # Erişilebilirlik de seçildiyse "Rapor hazır" en sonda
        r, son = sonuc["_rapor"], bildir.son
        ts = r.get("testSayisi") or {}
        testler = (f"{ts.get('birim', 0)} birim ve {ts.get('arayuz', 0)} arayüz testi" if birim_var
                   else f"{ts.get('arayuz', 0)} arayüz testi")
        bildir({"type": "agent_step", "agent": "Raporlayıcı", "kind": "Analiz",
                "message": f"Rapor hazır: {testler}, {len(r.get('olasiHatalar') or [])} olası hata.",
                "round": son.get("round", 1), "maxRounds": son.get("maxRounds", n),
                "metrics": son.get("metrics") or temel or {}}, birlestir=False)
    sonuc["_son_metrik"] = bildir.son.get("metrics") or temel or {}
    return sonuc


def _birim_arayuz_birlestir(sonuc: dict, birim: dict) -> dict:
    """Birim + Arayüz (belge 57): arayüz kurulamaz ya da hata verirse birim raporu kaybolmaz, rapora sarı "Sonuç eksik"
    kutusuyla arayüzün nedeni yazılır; arayüz model hatasıyla yarıda kaldıysa (`eksik`) bu da birleşik rapora geçer
    (donmuş Arayüz kodu birleşik raporda birim alanlarını korur, arayüzün eksik / uyarı alanlarını eklemez)."""
    if sonuc["durum"] in ("hata", "kurulumHatasi"):
        neden = _kurulum_mesaji(sonuc) if sonuc["durum"] == "kurulumHatasi" else (sonuc.get("hata") or "bilinmeyen hata")
        log.warning("Birim + Arayüz: arayüz testi tamamlanamadı, birim raporu veriliyor: %s", neden)
        uyari = f"Arayüz testi çalıştırılamadı: {neden} Birim testinin sonuçları aşağıda."
        if birim.get("uyari"):
            uyari = f"{birim['uyari']} {uyari}"
        return {**sonuc, "durum": "tamamlandi", "arayuz_hatasi": neden,
                "_rapor": {**birim, "eksik": True, "uyari": uyari}}
    if sonuc["durum"] == "tamamlandi" and sonuc.get("eksik"):
        r = sonuc["_rapor"]
        uyari = " ".join(x for x in (birim.get("uyari"), sonuc.get("uyari")) if x) or None
        sonuc["_rapor"] = {**r, "eksik": True, "uyari": uyari}
    return sonuc


def _arayuz_senkron(run_id: str, b: dict, klasor: Path, durdu: _DurduMu, bildir: _Bildirici, birim: dict | None) -> dict:
    """Arayüz testi (app/motor/arayuz): ajanlar → rapor (sonuc["_rapor"]). birim: aynı testteki birim raporu.
    Arayüz kodundaki yakalanmayan bir hata motoru düşürmez; test "hata" ile biter, ayrıntı uvicorn penceresine yazılır."""
    secim, calisma = b["secim"], klasor / "arayuz"
    calisma.mkdir(parents=True, exist_ok=True)
    llm = _llm_istemcisi(durdu, calisma, arayuz.SAHTE_SENARYO)
    kaynak = None if secim.get("kaynak") == "url" else kaynak_klasoru(run_id, secim)
    try:
        sonuc = arayuz.arayuz_testi(secim, kaynak=kaynak, llm=llm, calisma=calisma, bildir=bildir,
                                    durdu_mu=durdu, en_fazla_tur=ayarlar.AJAN_EN_FAZLA_TUR)
        if sonuc.get("durum") == "tamamlandi":
            sonuc["_rapor"] = arayuz.arayuz_raporu(sonuc, secim, birim=birim, run_id=run_id,
                                                   proje=b["proje"], tarih=b["tarih"])
    except Durduruldu:
        sonuc = {"durum": "durduruldu"}
    except Exception as hata:  # noqa: BLE001
        log.exception("Arayüz testi hatası (run %s)", run_id)
        sonuc = {"durum": "hata", "hata": f"Arayüz testi tamamlanamadı ({type(hata).__name__}: {str(hata)[:160]})."}
    sonuc["token"], sonuc["llm_cagrilari"] = llm.ozet(), list(llm.kayitlar)
    (calisma / "sonuc.json").write_text(json.dumps({k: v for k, v in sonuc.items() if k != "_rapor"}, ensure_ascii=False,
                                                   indent=2, default=str), encoding="utf-8")
    return sonuc


def _erisim_senkron(run_id: str, b: dict, klasor: Path, durdu: _DurduMu, bildir: _Bildirici) -> dict:
    """Erişilebilirlik testi (app/motor/erisim, belge 53): kurala dayalı tarama + Erişilebilirlik Yorumcu (Gemini;
    görme simülasyonu ve anlam, belge 61) → rapor. Anahtar yoksa Yorumcu atlanır, kurala dayalı rapor tam gelir."""
    secim, calisma = b["secim"], klasor / "erisim"
    calisma.mkdir(parents=True, exist_ok=True)
    kaynak = None if secim.get("kaynak") == "url" else kaynak_klasoru(run_id, secim)
    llm = None
    if ayarlar.AJAN_LLM == "sahte":
        from app.motor.erisim.yorumcu import sahte_yanit
        llm = LLMIstemcisi(SahteSaglayici([sahte_yanit]), dakika_istek=0, token_tavani=ayarlar.AJAN_TOKEN_TAVANI,
                           durdu_mu=durdu, ayrintili_klasor=calisma / "istemler")
    elif ayarlar.GEMINI_API_KEY:
        llm = _llm_istemcisi(durdu, calisma, arayuz.SAHTE_SENARYO)
    try:
        sonuc = erisim.erisim_testi(secim, kaynak=kaynak, calisma=calisma, bildir=bildir, durdu_mu=durdu, llm=llm)
        if sonuc.get("durum") == "tamamlandi":
            sonuc["_rapor"] = erisim.erisim_raporu(sonuc, secim, run_id=run_id, proje=b["proje"], tarih=b["tarih"])
    except Durduruldu:
        sonuc = {"durum": "durduruldu"}
    except Exception as hata:  # noqa: BLE001
        log.exception("Erişilebilirlik testi hatası (run %s)", run_id)
        sonuc = {"durum": "hata", "hata": f"Erişilebilirlik testi tamamlanamadı ({type(hata).__name__}: {str(hata)[:160]})."}
    if llm is not None:
        sonuc["token"] = llm.ozet()
    return sonuc


def _ux_senkron(run_id: str, b: dict, klasor: Path, durdu: _DurduMu, bildir: _Bildirici) -> dict:
    """Kullanılabilirlik testi (app/motor/ux, belge 58): kurala dayalı ölçüm + UX Yorumcu (Gemini) → rapor.
    Anahtar yoksa Yorumcu atlanır, bulgular ölçüm şablonlarıyla yazılır."""
    secim, calisma = b["secim"], klasor / "ux"
    calisma.mkdir(parents=True, exist_ok=True)
    kaynak = None if secim.get("kaynak") == "url" else kaynak_klasoru(run_id, secim)
    llm = None
    if ayarlar.AJAN_LLM == "sahte":
        from app.motor.ux.yorumcu import sahte_yanit
        llm = LLMIstemcisi(SahteSaglayici([sahte_yanit]), dakika_istek=0, token_tavani=ayarlar.AJAN_TOKEN_TAVANI,
                           durdu_mu=durdu, ayrintili_klasor=calisma / "istemler")
    elif ayarlar.GEMINI_API_KEY:
        llm = _llm_istemcisi(durdu, calisma, arayuz.SAHTE_SENARYO)
    try:
        sonuc = ux.ux_testi(secim, kaynak=kaynak, calisma=calisma, bildir=bildir, durdu_mu=durdu, llm=llm)
        if sonuc.get("durum") == "tamamlandi":
            sonuc["_rapor"] = ux.ux_raporu(sonuc, secim, run_id=run_id, proje=b["proje"], tarih=b["tarih"])
    except Durduruldu:
        sonuc = {"durum": "durduruldu"}
    except Exception as hata:  # noqa: BLE001
        log.exception("Kullanılabilirlik testi hatası (run %s)", run_id)
        sonuc = {"durum": "hata", "hata": f"Kullanılabilirlik testi tamamlanamadı ({type(hata).__name__}: {str(hata)[:160]})."}
    if llm is not None:
        sonuc["token"] = llm.ozet()
    (calisma / "sonuc.json").write_text(json.dumps({k: v for k, v in sonuc.items() if k != "_rapor"}, ensure_ascii=False,
                                                   indent=2, default=str), encoding="utf-8")
    return sonuc


def _birim_senkron(run_id: str, b: dict, klasor: Path, durdu: _DurduMu, bildir: _Bildirici, *, son_adim: bool) -> dict:
    """Birim testi: harita → ajan → İçgörü → birim raporu (sonuc["_rapor"]).
    son_adim: "Rapor hazır" (Raporlayıcı) adımı burada mı; Birim + Arayüz'de bu adım en sonda gelir."""
    secim = b["secim"]
    kaynak = kaynak_klasoru(run_id, secim)
    hedefler = (secim.get("github") or {}).get("secilenler") if secim.get("kaynak") == "github" else None

    dil = secim.get("dil") or "python"
    try:
        harita = harita_cikar(kaynak, dil, hedefler)
    except HaritaHatasi as hata:
        return {"durum": "hata", "hata": str(hata)}
    if not any(x["tur"] != "sinif" and x.get("hedef") and x.get("test_edilebilir") for x in harita["birimler"]):
        dil_adi = DIL_ADLARI.get(dil, "Python")
        return {"durum": "hata", "hata": f"Projede test edilebilir bir {dil_adi} fonksiyonu ya da metodu bulunamadı."}

    llm = _llm_istemcisi(durdu, klasor, SAHTE_SENARYOLAR / (secim.get("ornek") or ""))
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
            if son_adim:
                t = sonuc["testler"]
                bildir({**adim, "agent": "Raporlayıcı", "kind": "Analiz",
                        "message": f"Rapor hazır: {t['toplam']} test, {t['olasi_hata']} olası hata."})
    # Ölçüm (K7) ve hata ayıklama için çalıştırmanın klasörüne (yuklemeler/, GitHub'a gitmez)
    (klasor / "sonuc.json").write_text(json.dumps({k: v for k, v in sonuc.items() if k != "_rapor"}, ensure_ascii=False, indent=2),
                                       encoding="utf-8")
    return sonuc


DENETIMLER = {"kullanilabilirlik": _ux_senkron, "erisilebilirlik": _erisim_senkron}


async def calistir(run_id: str) -> None:
    sira = itertools.count()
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
            sonuc = await _is_parcaciginda(f"test-ajani-{run_id[:8]}", _calistir_senkron, run_id, b, sira)

        durum = sonuc["durum"]
        if durum == "tamamlandi":
            rapor = sonuc["_rapor"]
            await asyncio.to_thread(kayit.bitir, run_id, rapor, gecmis_ozeti(rapor))
        elif durum == "kurulumHatasi":
            await asyncio.to_thread(kayit.durum_degistir, run_id, "kurulumHatasi", yalnizca={"calisiyor"}, hata=_kurulum_mesaji(sonuc))
        elif durum == "hata":
            await asyncio.to_thread(kayit.durum_degistir, run_id, "hata", yalnizca={"calisiyor"}, hata=sonuc.get("hata") or "Test tamamlanamadı.")
        elif durum != "durduruldu":  # durduruldu: durum zaten Durdur ucunda değişti
            log.error("Bilinmeyen sonuç durumu (run %s): %r", run_id, durum)
            await asyncio.to_thread(kayit.durum_degistir, run_id, "hata", yalnizca={"calisiyor"}, hata="Test tamamlanamadı.")
    except asyncio.CancelledError:
        raise
    except Exception:
        log.exception("Gerçek motor hatası (run %s)", run_id)
        await asyncio.to_thread(kayit.durum_degistir, run_id, "hata", yalnizca={"bekliyor", "calisiyor"}, hata="Beklenmeyen bir hata oluştu.")
