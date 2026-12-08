"""Birim alt grafı (K9): Planlayıcı → Test Yazıcı → Doğrulayıcı döngüsü, LangGraph ile.

    analiz → planla → yaz → doğrula ─┬─ devam  → yaz  (sonraki tur)
                                     ├─ düzelt → yaz  (aynı tur, hızlı düzeltme)
                                     └─ bitir  → son  (3 kez çalıştır, kararsızları ayıkla) → bitiş

Döngü kuralları (K6):
- İlk tur + en fazla 3 tekrar.
- Sözdizimi ve toplama (içe aktarma) hataları için tur başına en fazla 2 hızlı düzeltme; tur sayacından düşmez.
- 2 tur üst üste ilerleme yoksa erken durma. İlerleme: satır ya da dal kapsaması arttı, geçen test arttı ya da
  çözülmemiş kalan test azaldı.
- Çalıştırma başına token tavanı. Tavan ya da günlük kota dolarsa o ana kadarki testlerle rapora geçilir.

Tek atış (K7'deki karşılaştırma için, `tek_atis=True`): aynı Planlayıcı ve aynı ilk tur, ama çalıştırma sonucu
ajana hiç dönmez. Testler bir kez yazılır ve bir kez doğrulanır; düzeltme turu ve hızlı düzeltme yoktur
(sözdizimi hatalı dosya kaydedilmez). Son adım (3 kez çalıştırma, kararsızları ayıklama) iki kipte aynıdır.

Ajanlar yalnızca istemde verilenleri görür (K4): Planlayıcı Kod Haritası'nı, Test Yazıcı planlanan birimlerin
kaynağını, mevcut testleri ve geri bildirimi. Doğrulama deterministiktir; LLM tahmine değil sandbox'ın gerçek
çıktısına dayanır.

Dil haritadan gelir (Python ya da JS/TS): istemler, araçların örnekleri, test dosyası yolu kuralı ve test adları
(Python "TestSinif::test_x", Jest "describe › test") dile göre seçilir; graf ve döngü kuralları aynıdır.
"""
from __future__ import annotations

import difflib
import logging
import posixpath
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, TypedDict

from langgraph.graph import END, START, StateGraph

from app.analiz.kod_haritasi import birim_kaynagi
from app.motor.birim import istemler
from app.motor.birim import denetim_js, denetim_php
from app.motor.birim.araclar import kaynak_araci, plan_araci, yazma_araci
from app.motor.birim.denetim import ayni_test_mi, dosyayi_denetle, fonksiyon_kaynagi, fonksiyonu_koy, test_adlari, yol_duzelt
from app.motor.birim.dogrulayici import Dogrulayici, anahtar, anahtar_coz
from app.motor.llm import Durduruldu, LLMHatasi, LLMIstemcisi, Yanit

log = logging.getLogger("codeguard.motor.birim")

AJAN_PLANLAYICI = "Planlayıcı Ajan"
AJAN_YAZICI = "Test Yazıcı Ajan"
AJAN_DOGRULAYICI = "Doğrulayıcı · Standardizasyon Katmanı"
EN_FAZLA_SENARYO = 12
KAYNAK_ISTEK_SINIRI = 3  # tur başına get_source turu; sonra write_tests zorunlu
DOSYA_KAYNAK_SINIRI = 20_000  # get_source ile bütün bir dosya istendiğinde verilen en fazla karakter
PLAN_TAMAMLAMA_SINIRI = 40  # test edilebilir birim sayısı bunu aşmıyorsa planda olmayanlar da plana eklenir


class KurulumHatasi(Exception):
    """Projenin bağımlılıkları kurulamadı (K5: süreç durur, "kurulum hatası" raporlanır). C#'ta kullanıcının kodu
    derlenmediğinde de (mesaj farklı): testlerle düzeltilemez."""

    def __init__(self, ayrinti: str = "", mesaj: str = "Projenin bağımlılıkları kurulamadı."):
        super().__init__(ayrinti)
        self.mesaj = mesaj


class Durum(TypedDict, total=False):
    tur: int
    hizli_duzeltme: int
    ilerlemesiz: int
    plan: dict
    dosyalar: dict
    olasi_hatalar: dict
    reddedilenler: list
    yazim_sorunlari: dict
    geri_cekilenler: list
    duzeltilenler: list
    geri_alinan_toplam: int
    reddedilen_toplam: int
    duzeltme_hatalari: list
    dogrulama: dict
    turlar: list
    karar: str
    bitis_nedeni: str
    son: dict


@dataclass
class Baglam:
    kaynak: object  # Path
    secim: dict
    harita: dict
    istemci: LLMIstemcisi
    dogrulayici: Dogrulayici
    bildir: Callable[[dict], None]
    durdu_mu: Callable[[], bool]
    en_fazla_tur: int = 4
    hizli_duzeltme_siniri: int = 2
    tek_atis: bool = False  # K7 karşılaştırması: tek tur, geri bildirim yok (birim_testi ayarlar)
    metrik: dict = field(default_factory=lambda: {"coverage": 0, "uiCovered": 0, "uiTotal": 0, "passed": 0, "bugs": 0, "calistirilamadi": 0})

    @property
    def birimler(self) -> dict[str, dict]:
        return {b["id"]: b for b in self.harita["birimler"]}

    @property
    def dil(self) -> str:
        return self.harita.get("dil", "python")

    @property
    def kosucu(self) -> str:
        return {"js": "Jest", "csharp": "xUnit", "php": "PHPUnit"}.get(self.dil, "pytest")

    def test_edilebilirler(self) -> list[dict]:
        return [b for b in self.harita["birimler"] if b["tur"] != "sinif" and b.get("hedef") and b.get("test_edilebilir")]

    def olay(self, agent: str, kind: str, message: str, tur: int) -> None:
        """Canlı akış adımı: docs/api-sozlesmesi.md'deki agent_step biçimi (sahte motorla aynı)."""
        self.bildir({"type": "agent_step", "agent": agent, "kind": kind, "message": message,
                     "round": tur, "maxRounds": self.en_fazla_tur, "metrics": dict(self.metrik)})

    def kontrol(self) -> None:
        if self.durdu_mu():
            raise Durduruldu()


# ── Yardımcılar ──────────────────────────────────────────────────────────

_JS_UZANTILARI = (".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts")


def _modul_yolu(modul: str) -> list[str]:
    """"kutuphane.ceza" ya da "kutuphane/ceza" → olası dosya yolları (model birimi modül adıyla da yazabiliyor).
    JS'te uzantısız yol: "src/otopark" → src/otopark.js, src/otopark.ts, src/otopark/index.js …"""
    modul = modul.strip().replace("\\", "/")
    if modul.endswith(".py") or modul.endswith(_JS_UZANTILARI):
        return [modul.removeprefix("./")]
    yol = modul.replace(".", "/") if "/" not in modul else modul
    js = yol.removeprefix("./")
    return ([yol + ".py", yol + "/__init__.py"] + [js + u for u in _JS_UZANTILARI]
            + [f"{js}/index{u}" for u in (".js", ".ts")])


def _birim_bul(b: Baglam, metin: str) -> dict | None:
    return birim_coz(b.birimler, metin)


def birim_coz(birimler: dict[str, dict], metin: str) -> dict | None:
    """Modelin yazdığı birim kimliğini haritadaki birime çevirir (İçgörü Ajanı da kullanır). Kabul edilen biçimler:
    app/posts.py::create_post · app.posts::create_post · app.posts.create_post · create_post · Post.ozet"""
    metin = (metin or "").strip()
    if metin in birimler:
        return birimler[metin]
    adaylar = [x for x in birimler.values() if x["tam_ad"] == metin or x["ad"] == metin or x["id"].endswith("::" + metin)]
    if len(adaylar) == 1:
        return adaylar[0]
    # Modül adıyla yazılmış: "kutuphane.ceza::gecikme_cezasi" ya da "kutuphane.ceza.gecikme_cezasi"
    bolumler = [metin.split("::", 1)] if "::" in metin else [metin.rsplit(".", i) for i in (1, 2) if metin.count(".") >= i]
    for parca in bolumler:
        modul, ad = (parca[0], parca[1]) if len(parca) == 2 else (parca[0], ".".join(parca[1:]))
        for yol in _modul_yolu(modul):
            if f"{yol}::{ad}" in birimler:
                return birimler[f"{yol}::{ad}"]
    # PHP: "Desi::hesapla" / "KargoTakip\\Desi::hesapla" / "src/Desi.php::Desi::hesapla" → Desi.hesapla
    if "\\" in metin or re.search(r"(?:^|::)[A-Za-z_]\w*::[A-Za-z_]\w*$", metin):
        on, ayrac, son = metin.rpartition(".php::")
        govde = (son if ayrac else metin).replace("\\", "/")
        php_ad = ".".join(p.rsplit("/", 1)[-1] for p in govde.split("::"))
        if ayrac and (x := birimler.get(f"{on}.php::{php_ad}")):
            return x
        adaylar = [x for x in birimler.values() if x["tam_ad"] == php_ad]
        if len(adaylar) == 1:
            return adaylar[0]
    # C#: ad alanıyla yazılmış ("StokTakip.Depo.Dus" → Depo.Dus); öndeki parçalar atılarak aranır.
    # PHP ad alanlı fonksiyon da noktayla gelebilir ("src/f.php::KargoTakip.teslimTarihi" → teslimTarihi); tek ada
    # inildiğinde dosya yazılmışsa aday o dosyadan olmalı.
    dosya = metin.split("::", 1)[0] if "::" in metin else None
    parcalar = metin.split("::")[-1].split(".")
    for i in range(1, len(parcalar)):
        tam = ".".join(parcalar[i:])
        adaylar = [x for x in birimler.values() if x["tam_ad"] == tam
                   and (i < len(parcalar) - 1 or (dosya and x["id"] == f"{dosya}::{tam}"))]
        if len(adaylar) == 1:
            return adaylar[0]
    if "::" in metin:  # dosya yanlış ama ad tek: yalnızca adla
        ad = metin.split("::", 1)[1]
        adaylar = [x for x in birimler.values() if x["tam_ad"] == ad or x["ad"] == ad]
        if len(adaylar) == 1:
            return adaylar[0]
    return None


def _js_adi(metin: str) -> str:
    """Test adını karşılaştırma için düzene sokar: "A > b", "A::b", "A  ›  b" → "A › b"."""
    return " ".join(re.sub(r"\s*(?:›|>|::)\s*", " › ", metin).split())


def _js_test_bul(metin: str, dosyalar: dict[str, str]) -> str | None:
    """JS test adını anahtara çevirir. Kabul edilenler: "tests/x.test.js::A › b", "A › b", "A > b", test.each'in somut
    adı ("toplam › 3 + 4 = 7" → şablon), yalnızca test başlığı ("b") ya da Jest'in boşlukla birleşik tam adı ("A b")."""
    metin = (metin or "").strip()
    dosya_parcasi = ""
    if "::" in metin:
        on, _, son = metin.partition("::")
        if on.endswith(_JS_UZANTILARI):
            dosya_parcasi, metin = on.replace("\\", "/"), son
    aranan = _js_adi(metin)
    if not aranan:
        return None
    dosya_adlari = []
    for yol, icerik in dosyalar.items():
        if yol.endswith(".py") or (dosya_parcasi and posixpath.basename(yol) != posixpath.basename(dosya_parcasi)):
            continue
        dosya_adlari.append((yol, icerik, denetim_js.test_adlari(icerik, yol)))
    for yol, _, adlar in dosya_adlari:  # 1) tam ad
        for ad in adlar:
            if _js_adi(ad) == aranan:
                return anahtar(yol, ad)
    for yol, icerik, _ in dosya_adlari:  # 2) test.each ya da döngüyle üretilmiş testin somut adı
        ad = denetim_js.test_eslestirici(icerik, yol)(aranan)
        if ad:
            return anahtar(yol, ad)
    for kosul in (lambda ad: _js_adi(ad).split(" › ")[-1] == aranan,  # 3) yalnızca test başlığı
                  lambda ad: " ".join(_js_adi(ad).split(" › ")) == aranan):  # 4) Jest'in boşluklu tam adı
        adaylar = [(yol, ad) for yol, _, adlar in dosya_adlari for ad in adlar if kosul(ad)]
        if len(adaylar) == 1:
            return anahtar(*adaylar[0])
    return None


def _cs_test_bul(metin: str, dosyalar: dict[str, str]) -> str | None:
    """C# test adını anahtara çevirir. Kabul edilenler: "tests/DepoTests.cs::DepoTests.Dus", "DepoTests.Dus",
    ad alanlı "StokTakip.Tests.DepoTests.Dus", "DepoTests::Dus", "Dus" (tek eşleşmeyse), Theory parametreleriyle "Dus(adet: 1)"."""
    metin = re.sub(r"\(.*\)\s*$", "", (metin or "").strip())
    dosya_parcasi = ""
    if "::" in metin:
        on, _, son = metin.rpartition("::")
        if on.endswith(".cs"):
            dosya_parcasi, metin = on.replace("\\", "/"), son
        else:
            metin = f"{on}.{son}"
    metin = metin.replace("+", ".").strip(". ")
    if not metin:
        return None
    adlar = [(yol, ad) for yol, icerik in dosyalar.items() if yol.endswith(".cs")
             and (not dosya_parcasi or posixpath.basename(yol) == posixpath.basename(dosya_parcasi))
             for ad in test_adlari(icerik, yol)]
    for yol, ad in adlar:
        if ad == metin:
            return anahtar(yol, ad)
    # Ad alanı önde ya da sınıf zinciri eksik: sondan eşleşen ve tek olan
    adaylar = [(yol, ad) for yol, ad in adlar if metin.endswith("." + ad) or ad.endswith("." + metin)]
    if len(adaylar) == 1:
        return anahtar(*adaylar[0])
    return None


def _php_test_bul(metin: str, dosyalar: dict[str, str]) -> str | None:
    """PHP test adını anahtara çevirir. Kabul edilenler: "tests/DesiTest.php::DesiTest::testX", "DesiTest::testX",
    ad alanlı "KargoTakip\\Testler\\DesiTest::testX", "DesiTest.testX", "testX" (tek eşleşmeyse),
    data provider'lı "testX with data set #1"."""
    metin = re.sub(r"\s+with data set .*$|\(.*\)\s*$", "", (metin or "").strip())
    dosya_parcasi = ""
    if ".php::" in metin:
        dosya_parcasi, _, metin = metin.partition(".php::")
        dosya_parcasi += ".php"
    metin = metin.replace("\\", "/").split("/")[-1].strip()  # ad alanı atılır
    if "::" not in metin and "." in metin:
        sinif, _, yontem = metin.rpartition(".")
        metin = f"{sinif.rsplit('.', 1)[-1]}::{yontem}"
    adlar = [(yol, ad) for yol, icerik in dosyalar.items() if yol.endswith(".php")
             and (not dosya_parcasi or posixpath.basename(yol) == posixpath.basename(dosya_parcasi.replace("\\", "/")))
             for ad in test_adlari(icerik, yol)]
    for yol, ad in adlar:
        if ad == metin:
            return anahtar(yol, ad)
    # Sınıf yazılmamış ya da yanlış: metot adıyla tek eşleşme
    sinif, _, yontem = metin.rpartition("::")
    adaylar = [(yol, ad) for yol, ad in adlar if ad.split("::")[-1] == yontem and (not sinif or ad.split("::")[0] == sinif)]
    if len(adaylar) != 1:
        adaylar = [(yol, ad) for yol, ad in adlar if ad.split("::")[-1] == yontem]
    if len(adaylar) == 1:
        return anahtar(*adaylar[0])
    return None


def _test_bul(metin: str, dosyalar: dict[str, str]) -> str | None:
    """Ajanın yazdığı test adını anahtara çevirir: "test_x", "TestA::test_x", "tests/test_posts.py::test_x" …
    JS/TS test dosyalarında _js_test_bul, C#'ta _cs_test_bul."""
    if any(y.endswith(".cs") for y in dosyalar):
        return _cs_test_bul(metin, dosyalar)
    if any(y.endswith(".php") for y in dosyalar):
        return _php_test_bul(metin, dosyalar)
    if any(not y.endswith(".py") for y in dosyalar):
        return _js_test_bul(metin, dosyalar)
    metin = (metin or "").strip().split("[")[0]
    dosya_parcasi, _, ad = metin.rpartition("::") if "::" in metin else ("", "", metin)
    sinif = ""
    if dosya_parcasi and "::" in dosya_parcasi:  # tests/test_x.py::TestA::test_y
        dosya_parcasi, _, sinif = dosya_parcasi.rpartition("::")
    elif dosya_parcasi and not dosya_parcasi.endswith(".py") and "/" not in dosya_parcasi and dosya_parcasi.startswith("Test"):
        dosya_parcasi, sinif = "", dosya_parcasi
    for yol, icerik in dosyalar.items():
        if dosya_parcasi:
            kok = dosya_parcasi.replace("\\", "/").split("/")[-1].removesuffix(".py")
            if yol != f"tests/{kok}.py":
                continue
        for test in test_adlari(icerik):
            parcalar = test.split("::")
            if parcalar[-1] == ad and (not sinif or (len(parcalar) > 1 and parcalar[0] == sinif)):
                return anahtar(yol, test)
    return None


# Testin kendi hatası (içe aktarma, ad, çağrı biçimi): kalan test fixed_tests gerekçesiyle düzeltilebilir.
# Bunun dışındaki kalışlar beklenti uyuşmazlığıdır (assert / expect ya da koddan gelen istisna): beklenti koda uydurulamaz.
_KENDI_HATASI = re.compile(
    r"^(?:[\w.]+\.)?(?:ImportError|ModuleNotFoundError|NameError|UnboundLocalError|SyntaxError|IndentationError|TypeError"
    r"|AttributeError|ReferenceError)\b"
    r"|fixture '[^']*' not found|collection failure|Cannot find module|is not (?:a function|defined|a constructor|iterable)"
    # C#: derleme hatası; testin kendi kurulumundaki tür / üye hataları
    r"|\berror CS\d{4}\b|^System\.(?:MissingMethodException|MissingMemberException|TypeLoadException|InvalidCastException)\b"
    # PHP: tanımsız metot / fonksiyon / sınıf, eksik argüman, sözdizimi
    r"|^Error: (?:Call to undefined (?:method|function)|Class \"[^\"]*\" not found|Cannot instantiate)"
    r"|^(?:ArgumentCountError|ParseError)\b")


def testin_kendi_hatasi_mi(mesaj: str) -> bool:
    """Kalan testin mesajı testin kendi hatasını mı gösteriyor? Boş mesajda kilit uygulanmaz (True)."""
    satirlar = (mesaj or "").strip().splitlines()
    return not satirlar or bool(_KENDI_HATASI.search(satirlar[0].strip()))


def _yazimi_uygula(b: Baglam, yazmalar: list[dict], dosyalar: dict[str, str], olasi_hatalar: dict, tur: int,
                   kalanlar: set[str] = frozenset()) -> dict:
    """write_tests çağrılarını uygular: yol kuralı, sözdizimi, hile denetimi, Olası Hata işaretleri ve kilidi.

    Olası Hata kilidi (K6, "test koda uydurulmaz"): işaretlenen testin kaynağı saklanır. Ajan sonraki turlarda testi
    değiştirir ya da silerse eski hâli geri konur. Son turda kalan bir test işaretlenirken aynı çağrıda değiştirildiyse
    kalan (hatayı gösteren) hâli kilitlenir. İşaret yanlışsa ajan retracted_bugs ile gerekçesini yazarak geri çeker;
    ancak o zaman test değiştirilebilir. kalanlar: son turda kalan testlerin anahtarları.

    Kalan test kilidi: son turda kalan ve işaretlenmeyen bir test yalnızca fixed_tests'te gerekçesi yazılırsa
    değiştirilebilir (testin kendi hatası). Gerekçesiz değişiklik ya da silme geri alınır; böylece ajan beklentiyi
    kodun davranışına uyduramaz, senaryoyu ya da parametreyi sessizce silemez. Test beklenti uyuşmazlığıyla kaldıysa
    (testin_kendi_hatasi_mi değil) gerekçe de yetmez; yalnızca aynı çağrıda aynı dosyada bir Olası Hata işaretlenirse
    (ör. tablodaki hatalı durum ayrı teste alınıp işaretlenir) değişiklik kabul edilir. kalanlar sözlükse {anahtar: mesaj}.
    """
    sonuc = {"sozdizimi": [], "dosya_retleri": [], "reddedilenler": [], "yazilan": [], "silinen": [], "gecersiz_yol": [],
             "yeni_olasi_hata": [], "notlar": [], "geri_cekilen": [], "kilit_geri_alinan": [], "kalan_geri_alinan": [],
             "duzeltilen": [], "beklenti_geri_alinan": [], "bolunen": []}
    onceki = dict(dosyalar)
    # 1) Geri çekilen işaretler (testin kendisi yanlışsa)
    for arg in yazmalar:
        for oge in arg.get("retracted_bugs") or []:
            if not isinstance(oge, dict):
                continue
            k = _test_bul(str(oge.get("test", "")), onceki)
            if k and k in olasi_hatalar:
                olasi_hatalar.pop(k)
                sonuc["geri_cekilen"].append({"test": k, "gerekce": str(oge.get("reason") or "").strip()[:600], "tur": tur})
    # 2) Dosyalar
    for arg in yazmalar:
        for oge in _php_siniflari_bol(arg.get("files") or [], b.dil, sonuc["bolunen"]):
            if not isinstance(oge, dict):
                continue
            ham_yol, icerik = str(oge.get("path", "")), oge.get("content")
            yol = yol_duzelt(ham_yol, b.dil)
            if yol is None:
                sonuc["gecersiz_yol"].append(ham_yol)
                continue
            if not isinstance(icerik, str):
                continue
            if not icerik.strip():
                if dosyalar.pop(yol, None) is not None:
                    sonuc["silinen"].append(yol)
                continue
            denetim = dosyayi_denetle(yol, icerik)
            if denetim.sozdizimi_hatasi:
                sonuc["sozdizimi"].append({"path": yol, "hata": denetim.sozdizimi_hatasi})
                continue
            if denetim.dosya_reddi:
                sonuc["dosya_retleri"].append({"path": yol, "neden": denetim.dosya_reddi})
                continue
            dosyalar[yol] = denetim.icerik
            sonuc["yazilan"].append(yol)
            sonuc["reddedilenler"] += [{"test": anahtar(yol, r["test"]), "neden": r["neden"]} for r in denetim.reddedilenler]
        if arg.get("notes"):
            sonuc["notlar"].append(str(arg["notes"])[:500])
    # 3) Kilit: işaretli testler değişmişse ya da silinmişse eski hâline dön
    for k, bilgi in olasi_hatalar.items():
        dosya, ad = anahtar_coz(k)
        kilitli = bilgi.get("kod")
        if not kilitli:
            continue
        if dosya not in dosyalar:  # dosya silindiyse önceki hâli geri gelir
            if dosya in onceki:
                dosyalar[dosya] = onceki[dosya]
                sonuc["kilit_geri_alinan"].append(k)
            continue
        if ayni_test_mi(fonksiyon_kaynagi(dosyalar[dosya], ad, dosya), kilitli, dosya):
            continue
        yeni = fonksiyonu_koy(dosyalar[dosya], ad, kilitli, dosya)
        if yeni is not None:
            dosyalar[dosya] = yeni
            sonuc["kilit_geri_alinan"].append(k)
    # 3b) Kalan test kilidi: gerekçesiz değişiklik ya da silme geri alınır
    isaretlenecek = {k for arg in yazmalar for oge in (arg.get("suspected_bugs") or [])
                     if isinstance(oge, dict) and (k := _test_bul(str(oge.get("test", "")), dosyalar))}
    gerekceler: dict[str, str] = {}
    for arg in yazmalar:
        for oge in arg.get("fixed_tests") or []:
            if not isinstance(oge, dict) or not str(oge.get("reason") or "").strip():
                continue
            k = _test_bul(str(oge.get("test", "")), dosyalar) or _test_bul(str(oge.get("test", "")), onceki)
            if k:
                gerekceler[k] = str(oge["reason"]).strip()[:600]
    for k in sorted(kalanlar):
        if k in olasi_hatalar or k in isaretlenecek:
            continue
        dosya, ad = anahtar_coz(k)
        eski = fonksiyon_kaynagi(onceki[dosya], ad, dosya) if dosya in onceki else None
        if eski is None:
            continue
        if ayni_test_mi(fonksiyon_kaynagi(dosyalar[dosya], ad, dosya) if dosya in dosyalar else None, eski, dosya):
            continue
        if k in gerekceler:
            mesaj = kalanlar.get(k, "") if isinstance(kalanlar, dict) else ""
            if testin_kendi_hatasi_mi(mesaj) or any(anahtar_coz(i)[0] == dosya for i in isaretlenecek):
                sonuc["duzeltilen"].append({"test": k, "gerekce": gerekceler[k], "tur": tur})
                continue
            sonuc["beklenti_geri_alinan"].append(k)
        if dosya not in dosyalar:
            dosyalar[dosya] = onceki[dosya]
        else:
            yeni = fonksiyonu_koy(dosyalar[dosya], ad, eski, dosya)
            if yeni is None:
                continue
            dosyalar[dosya] = yeni
        sonuc["kalan_geri_alinan"].append(k)
    # 4) Yeni Olası Hata işaretleri (testin o anki hâli kilitlenir)
    for arg in yazmalar:
        for oge in arg.get("suspected_bugs") or []:
            if not isinstance(oge, dict):
                continue
            k = _test_bul(str(oge.get("test", "")), dosyalar)
            if k is None or k in olasi_hatalar:
                continue
            birim = _birim_bul(b, str(oge.get("unit", "")))
            satir = oge.get("line")
            if not isinstance(satir, int) or satir <= 0:
                satir = (birim.get("govde_satirlari") or birim["satirlar"])[0] if birim else None
            dosya, ad = anahtar_coz(k)
            kod = fonksiyon_kaynagi(dosyalar[dosya], ad, dosya)
            onceki_kod = fonksiyon_kaynagi(onceki[dosya], ad, dosya) if dosya in onceki else None
            if k in kalanlar and onceki_kod and not ayni_test_mi(onceki_kod, kod, dosya):
                # Kalan test işaretlenirken değiştirilmiş: hatayı gösteren önceki hâli kilitlenir
                yeni = fonksiyonu_koy(dosyalar[dosya], ad, onceki_kod, dosya)
                if yeni is not None:
                    dosyalar[dosya], kod = yeni, onceki_kod
                    sonuc["kilit_geri_alinan"].append(k)
            sonuc["yeni_olasi_hata"].append(k)
            olasi_hatalar[k] = {
                "test": k,
                "birim": birim["id"] if birim else str(oge.get("unit", ""))[:200],
                "dosya": birim["dosya"] if birim else None,
                "satir": satir,
                "baslik": (str(oge.get("title") or "").strip() or ad.split("::")[-1].split(" › ")[-1])[:160],
                "gerekce": str(oge.get("reason") or "").strip()[:1500],
                "tur": tur,
                "kod": kod,
            }
    # Testi gerçekten kalmayan işaretler düşer (ör. kilitlenemeyen, dosyadan çıkarılmış test)
    mevcut = {anahtar(y, t) for y, i in dosyalar.items() for t in test_adlari(i, y)}
    for k in [k for k in olasi_hatalar if k not in mevcut]:
        del olasi_hatalar[k]
    return sonuc


def _kaynak_ver(b: Baglam, argumanlar: dict) -> dict:
    idler = [str(x) for x in (argumanlar.get("unit_ids") or [])][:8]
    dosya_yollari = {d["yol"] for d in b.harita["dosyalar"]}
    kaynaklar, bulunamayan = [], []
    for bid in idler:
        yol = bid.strip().replace("\\", "/").removeprefix("./")
        if yol in dosya_yollari:  # bütün dosya istendi
            satirlar = (Path(b.kaynak) / yol).read_text(encoding="utf-8", errors="replace").splitlines()
            genislik = len(str(len(satirlar)))
            metin = "\n".join(f"{no:>{genislik}} | {satir}" for no, satir in enumerate(satirlar, 1))
            kaynaklar.append({"unit": yol, "source": metin[:DOSYA_KAYNAK_SINIRI]})
            continue
        birim = _birim_bul(b, bid)
        if birim is None:
            bulunamayan.append(bid)
            continue
        kaynaklar.append({"unit": birim["id"], "source": birim_kaynagi(b.kaynak, b.harita, birim["id"])})
    sonuc: dict = {"sources": kaynaklar}
    if bulunamayan:
        # Hem tam kimliklere hem kısa adlara bak ("slugfy" → app/utils/slug.py::slugify)
        adlar: dict[str, str] = {}
        for x in b.birimler.values():
            adlar.setdefault(x["tam_ad"], x["id"])
            adlar[x["id"]] = x["id"]
        oneriler = set()
        for aranan in bulunamayan:
            for metin in {aranan, aranan.split("::")[-1]}:
                oneriler.update(adlar[e] for e in difflib.get_close_matches(metin, list(adlar), n=3, cutoff=0.6))
        sonuc["not_found"] = bulunamayan
        sonuc["hint"] = "Benzer kimlikler: " + (", ".join(sorted(oneriler)) if oneriler else "yok; haritadaki kimlikleri kullan.")
    return sonuc


def _yazici_konusmasi(b: Baglam, konusma, yanit: Yanit, dosyalar: dict, olasi_hatalar: dict, tur: int, hizli: int,
                      kalanlar: set[str] = frozenset()) -> tuple[dict, int]:
    """Test Yazıcı'nın araç çağrılarını yürütür: get_source sonuçları, write_tests ve sözdizimi için hızlı düzeltme."""
    kaynak_turu = durtme = 0
    toplam = {"sozdizimi": [], "dosya_retleri": [], "reddedilenler": [], "yazilan": [], "silinen": [], "gecersiz_yol": [],
              "yeni_olasi_hata": [], "notlar": [], "geri_cekilen": [], "kilit_geri_alinan": [], "kalan_geri_alinan": [],
              "duzeltilen": [], "beklenti_geri_alinan": [], "bolunen": [], "kaynak_istegi": 0, "hizli_sozdizimi": 0, "yazildi": False}
    while True:
        b.kontrol()
        yazmalar = [c for c in yanit.arac_cagrilari if c.ad == "write_tests"]
        kaynaklar = [c for c in yanit.arac_cagrilari if c.ad == "get_source"]
        digerleri = [c for c in yanit.arac_cagrilari if c.ad not in ("write_tests", "get_source")]
        if yazmalar:
            sonuc = _yazimi_uygula(b, [c.argumanlar for c in yazmalar], dosyalar, olasi_hatalar, tur, kalanlar)
            for alan in ("sozdizimi", "dosya_retleri", "reddedilenler", "yazilan", "silinen", "gecersiz_yol", "yeni_olasi_hata",
                         "notlar", "geri_cekilen", "kilit_geri_alinan", "kalan_geri_alinan", "duzeltilen", "beklenti_geri_alinan", "bolunen"):
                toplam[alan] += sonuc[alan]
            toplam["yazildi"] = True
            if sonuc["sozdizimi"] and hizli < b.hizli_duzeltme_siniri:
                hizli += 1
                toplam["hizli_sozdizimi"] += 1
                hata = {
                    "status": "fix_required",
                    "syntax_errors": sonuc["sozdizimi"],
                    "message": "Bu dosyalar derlenmiyor ve kaydedilmedi. Düzeltip yalnızca bu dosyaları write_tests ile yeniden gönder.",
                }
                cevaplar = [(c, hata) for c in yazmalar] + [(c, _kaynak_ver(b, c.argumanlar)) for c in kaynaklar]
                cevaplar += [(c, {"error": "Bilinmeyen araç."}) for c in digerleri]
                yanit = konusma.arac_sonuclari(cevaplar, zorunlu=["write_tests"])
                continue
            return toplam, hizli
        if kaynaklar:
            kaynak_turu += 1
            toplam["kaynak_istegi"] += 1
            if kaynak_turu <= KAYNAK_ISTEK_SINIRI:
                cevaplar = [(c, _kaynak_ver(b, c.argumanlar)) for c in kaynaklar]
                zorunlu = [] if kaynak_turu < KAYNAK_ISTEK_SINIRI else ["write_tests"]
            else:
                cevaplar = [(c, {"error": "Kaynak isteme sınırına ulaşıldı. Şimdi testleri write_tests ile kaydet."}) for c in kaynaklar]
                zorunlu = ["write_tests"]
                if kaynak_turu > KAYNAK_ISTEK_SINIRI + 1:
                    return toplam, hizli
            cevaplar += [(c, {"error": "Bilinmeyen araç."}) for c in digerleri]
            yanit = konusma.arac_sonuclari(cevaplar, zorunlu=zorunlu)
            continue
        if digerleri and durtme == 0:
            durtme += 1
            yanit = konusma.arac_sonuclari([(c, {"error": "Bilinmeyen araç. Testleri write_tests ile kaydet."}) for c in digerleri],
                                           zorunlu=["write_tests"])
            continue
        if durtme == 0:
            durtme += 1
            ipucu = ("Yanıtın çıkış sınırına takıldı. Daha az ve daha kısa test yaz; bütün dosyaları tek write_tests çağrısıyla gönder."
                     if yanit.bitis_nedeni == "MAX_TOKENS" else "Testleri write_tests aracıyla kaydet.")
            yanit = konusma.gonder(ipucu, zorunlu=["write_tests"])
            continue
        return toplam, hizli


def _kaynak_birimleri(b: Baglam, durum: Durum) -> list[str]:
    """Test Yazıcı'ya kaynağı verilecek birimler: önce geri bildirimde eksiği olanlar, sonra plan, sonra bağımlılıkları."""
    sira: list[str] = []
    dogrulama = durum.get("dogrulama") or {}
    sira += dogrulama.get("eksik_birimler", [])
    plan_birimleri = [p["unit"] for p in (durum.get("plan") or {}).get("units", [])]
    sira += plan_birimleri
    birimler = b.birimler
    for bid in plan_birimleri:
        sira += birimler.get(bid, {}).get("bagimliliklar", [])
    # Kalan test edilebilir birimler de (kaynak sınırına kadar): Yazıcı'nın get_source için istek harcamaması için
    sira += [x["id"] for x in b.test_edilebilirler()]
    gorulen, sonuc = set(), []
    for bid in sira:
        if bid in birimler and bid not in gorulen:
            gorulen.add(bid)
            sonuc.append(bid)
    return sonuc


_YOL_KURALI = {
    "python": "yalnızca tests/test_<ad>.py ve tests/conftest.py yazılabilir",
    "js": "yalnızca tests/<ad>.test.js yazılabilir; TypeScript projede tests/<ad>.test.ts",
    "csharp": "yalnızca tests/<Ad>Tests.cs yazılabilir (ör. Depo.cs → tests/DepoTests.cs)",
    "php": "yalnızca tests/<Ad>Test.php yazılabilir (ör. src/Desi.php → tests/DesiTest.php; sınıf adı dosya adıyla aynı)",
}


def _php_siniflari_bol(ogeler: list, dil: str, bolunen: list) -> list:
    """PHP'de tek dosyaya yazılmış birden çok test sınıfını ayrı dosyalara böler (denetim_php.siniflara_bol)."""
    if dil != "php":
        return ogeler
    sonuc = []
    for oge in ogeler:
        icerik = oge.get("content") if isinstance(oge, dict) else None
        parcalar = denetim_php.siniflara_bol(icerik) if isinstance(icerik, str) and icerik.strip() else None
        if not parcalar:
            sonuc.append(oge)
            continue
        bolunen.append({"path": str(oge.get("path", "")), "dosyalar": list(parcalar)})
        sonuc += [{"path": y, "content": i} for y, i in parcalar.items()]
    return sonuc


def _reddedilen_metni(reddedilenler: list[dict], dosya_retleri: list[dict], gecersiz_yol: list[str],
                      kilit_geri_alinan: list[str] = (), kalan_geri_alinan: list[str] = (), dil: str = "python",
                      beklenti_geri_alinan: list[str] = ()) -> str:
    satirlar = []
    gerekcesiz = [k for k in kalan_geri_alinan if k not in beklenti_geri_alinan]
    if gerekcesiz:
        satirlar.append("Kalan şu testleri gerekçe yazmadan değiştirdin ya da sildin; eski hâllerine döndürüldü: " + ", ".join(gerekcesiz)
                        + ". Testin kendisi yanlışsa düzeltip fixed_tests'e nedenini yaz; kod belgeden sapıyorsa suspected_bugs ile işaretle.")
    if beklenti_geri_alinan:
        satirlar.append("Şu testler beklenti uyuşmazlığıyla kalmıştı (kod testin beklediğinden farklı davrandı); beklentiyi değiştiremezsin, "
                        "eski hâllerine döndürüldü: " + ", ".join(beklenti_geri_alinan)
                        + ". Kod belgeden sapıyorsa suspected_bugs ile işaretle; belgeye göre de yanlışsa testi değiştirmeden bırak.")
    if kilit_geri_alinan:
        satirlar.append("Olası Hata olarak işaretli şu testleri değiştirdin; eski (kalan) hâllerine döndürüldü: " + ", ".join(kilit_geri_alinan)
                        + ". İşaret yanlışsa (testin kendisi hatalıysa) retracted_bugs ile gerekçesini yazarak geri çek.")
    if reddedilenler:
        satirlar.append("Hile denetiminden geçmeyip çıkarılan testler (K6):")
        satirlar += [f"- {r['test']}: {r['neden']}" for r in reddedilenler]
    if dosya_retleri:
        satirlar.append("Kaydedilmeyen dosyalar:")
        satirlar += [f"- {r['path']}: {r['neden']}" for r in dosya_retleri]
    if gecersiz_yol:
        satirlar.append(f"Geçersiz yol ({_YOL_KURALI.get(dil, _YOL_KURALI['python'])}): " + ", ".join(gecersiz_yol))
    return "\n".join(satirlar)


# ── Düğümler ─────────────────────────────────────────────────────────────

def analiz(b: Baglam, durum: Durum) -> Durum:
    b.kontrol()
    o = b.harita["ozet"]
    b.olay(AJAN_PLANLAYICI, "Analiz", f"Kod Haritası çıkarıldı: {o['dosya']} dosya, {o['fonksiyon_ve_metot']} fonksiyon/metot, "
                                      f"{o['dal']} dal, {o['hata_yolu']} hata yolu.", 1)
    if o["test_edilemeyen"]:
        motorlar = sorted({m for x in b.harita["birimler"] if not x.get("test_edilebilir", True) for m in x.get("dis_moduller", [])})
        motor_sayisi = sum(1 for x in b.harita["birimler"] if not x.get("test_edilebilir", True) and x.get("dis_moduller"))
        parcalar = []
        if motor_sayisi:
            parcalar.append(f"{', '.join(motorlar)} kullanan {motor_sayisi} birim ayrıldı")
        if o["test_edilemeyen"] - motor_sayisi > 0:  # C#: private / protected üyeler (dolaylı test edilir)
            parcalar.append(f"{o['test_edilemeyen'] - motor_sayisi} private/protected üye dolaylı test edilecek")
        b.olay("Bağımlılık Analizi", "Analiz", "; ".join(parcalar) + f"; {len(b.test_edilebilirler())} birim test edilebilir.", 1)
    kurulum = b.dogrulayici.oturum.kur()
    if kurulum["durum"] == "hata":
        raise KurulumHatasi((kurulum.get("gunluk_sonu") or "")[-1500:])
    if kurulum["durum"] == "kuruldu":
        b.olay(AJAN_DOGRULAYICI, "Sandbox", f"Projenin bağımlılıkları kuruldu ({kurulum.get('sure_sn')} sn).", 1)
    baslangic: Durum = {"tur": 1, "hizli_duzeltme": 0, "ilerlemesiz": 0, "dosyalar": {}, "olasi_hatalar": {}, "reddedilenler": [],
                        "yazim_sorunlari": {}, "reddedilen_toplam": 0, "duzeltme_hatalari": [], "turlar": [], "karar": "devam"}
    if not b.test_edilebilirler():
        baslangic.update(karar="bitir", bitis_nedeni="Test edilebilir birim bulunamadı.")
    return baslangic


def planla(b: Baglam, durum: Durum) -> Durum:
    b.kontrol()
    konusma = b.istemci.konusma(AJAN_PLANLAYICI, istemler.planlayici_sistemi(b.harita), [plan_araci(b.dil)], tur=1)
    yanit = konusma.gonder(istemler.planlayici_mesaji(b.secim, b.harita, b.en_fazla_tur), zorunlu=["save_plan"])
    cagri = next((c for c in yanit.arac_cagrilari if c.ad == "save_plan"), None)
    edilebilir = {x["id"]: x for x in b.test_edilebilirler()}
    birimler, gorulen = [], set()
    for oge in ((cagri.argumanlar.get("units") if cagri else None) or []):
        if not isinstance(oge, dict):
            continue
        birim = _birim_bul(b, str(oge.get("unit", "")))
        if birim is None or birim["id"] not in edilebilir or birim["id"] in gorulen:
            continue
        gorulen.add(birim["id"])
        senaryolar = [str(s).strip()[:300] for s in (oge.get("scenarios") or []) if str(s).strip()][:EN_FAZLA_SENARYO]
        oncelik = oge.get("priority") if isinstance(oge.get("priority"), int) else 2
        birimler.append({"unit": birim["id"], "priority": min(max(oncelik, 1), 3), "scenarios": senaryolar})
    yedek = not birimler
    eklenen = []
    if birimler and len(edilebilir) <= PLAN_TAMAMLAMA_SINIRI:
        # Ajan projenin tamamını test eder: Planlayıcı'nın atladığı birimler belgelerine göre plana eklenir
        for x in edilebilir.values():
            if x["id"] not in gorulen:
                belge = " ".join((x.get("belge") or "").split())[:200]
                birimler.append({"unit": x["id"], "priority": 3, "eklendi": True,
                                 "scenarios": [f"Belge metnindeki her davranışı ayrı bir testle doğrula: {belge}" if belge
                                               else "olağan durum, her dal ve her hata yolu"]})
                eklenen.append(x["id"])
    if yedek:
        # Plan gelmediyse riske göre bütün test edilebilir birimler (ajan yine de test yazabilsin)
        for x in sorted(edilebilir.values(), key=lambda x: -x.get("risk_puani", 0)):
            birimler.append({"unit": x["id"], "priority": 1 if x.get("risk") == "yuksek" else 2,
                             "scenarios": ["olağan durum", "her dalın iki yolu", "her hata yolu"]})
    birimler.sort(key=lambda p: p["priority"])
    arg = cagri.argumanlar if cagri else {}
    plan = {"units": birimler, "order_note": str(arg.get("order_note") or "")[:400], "setup_note": str(arg.get("setup_note") or "")[:600],
            "yedek": yedek, "eklenen": eklenen}
    odak = istemler.ALAN_ODAK.get(b.secim.get("alan") or "genel", istemler.ALAN_ODAK["genel"])
    senaryo = sum(len(p["scenarios"]) for p in birimler)
    b.olay(AJAN_PLANLAYICI, "LLM", f"Test planı hazır: {len(birimler)} birim, {senaryo} senaryo. Odak: {', '.join(odak[:2])}."
           + (f" Planlayıcı'nın atladığı {len(eklenen)} birim belgelerine göre eklendi." if eklenen else "")
           + (" (Planlayıcı plan döndürmedi; riske göre varsayılan plan kullanıldı.)" if yedek else ""), 1)
    return {"plan": plan}


def yaz(b: Baglam, durum: Durum) -> Durum:
    b.kontrol()
    tur, hizli = durum["tur"], durum.get("hizli_duzeltme", 0)
    dosyalar = dict(durum.get("dosyalar") or {})
    olasi_hatalar = {k: dict(v) for k, v in (durum.get("olasi_hatalar") or {}).items()}
    duzeltme = durum.get("duzeltme_hatalari") or []
    ice_aktarma = istemler.ice_aktarma_ozeti(b.harita)
    onceki_test = sum(len(test_adlari(i, y)) for y, i in dosyalar.items())
    try:
        if duzeltme:
            konusma = b.istemci.konusma(AJAN_YAZICI, istemler.yazici_sistemi(b.harita, kaynak_araci=False),
                                        [yazma_araci(b.dil)], tur=tur)
            yanit = konusma.gonder(istemler.duzeltme_mesaji(duzeltme, dosyalar, ice_aktarma, b.kosucu),
                                   zorunlu=["write_tests"])
        else:
            kaynaklar, _, eksik = istemler.kaynak_paketi(b.kaynak, b.harita, _kaynak_birimleri(b, durum))
            # Bütün kaynak istemde varsa get_source verilmez: ajan istek harcamadan doğrudan yazar
            araclar = [kaynak_araci(b.dil), yazma_araci(b.dil)] if eksik else [yazma_araci(b.dil)]
            dogrulama = durum.get("dogrulama") or {}
            sorunlar = durum.get("yazim_sorunlari") or {}
            reddedilen_metni = _reddedilen_metni(durum.get("reddedilenler") or [], sorunlar.get("dosya_retleri", []),
                                                 sorunlar.get("gecersiz_yol", []), sorunlar.get("kilit_geri_alinan", []),
                                                 sorunlar.get("kalan_geri_alinan", []), b.dil,
                                                 beklenti_geri_alinan=sorunlar.get("beklenti_geri_alinan", []))
            geri_bildirim = "\n".join(x for x in (dogrulama.get("geri_bildirim"), reddedilen_metni) if x)
            mesaj = istemler.yazici_mesaji(
                tur=tur, en_fazla_tur=b.en_fazla_tur, profil=istemler.profil_metni(b.secim, b.harita),
                plan=istemler.plan_metni(durum.get("plan") or {}), ice_aktarma=ice_aktarma, kaynaklar=kaynaklar,
                dosyalar=dosyalar if tur > 1 else {}, geri_bildirim=geri_bildirim if tur > 1 else None,
            )
            konusma = b.istemci.konusma(AJAN_YAZICI, istemler.yazici_sistemi(b.harita, kaynak_araci=bool(eksik)), araclar, tur=tur)
            yanit = konusma.gonder(mesaj, zorunlu=[] if eksik else ["write_tests"])
        kalanlar = dict((durum.get("dogrulama") or {}).get("cozulmemis", {}))
        sonuc, hizli = _yazici_konusmasi(b, konusma, yanit, dosyalar, olasi_hatalar, tur, hizli, kalanlar)
    except LLMHatasi as hata:
        # Kota, tavan ya da model hatası: o ana kadarki testlerle rapora geç
        log.info("Test Yazıcı durdu: %s", hata)
        b.olay(AJAN_YAZICI, f"LLM · Tur {tur}", f"Test yazımı durdu: {hata}", tur)
        return {"karar": "bitir", "bitis_nedeni": str(hata)}

    test_sayisi = sum(len(test_adlari(i, y)) for y, i in dosyalar.items())
    reddedilen = sonuc["reddedilenler"]
    ek = []
    if sonuc["bolunen"]:
        bolumler = "; ".join(f"{x['path']} → {len(x['dosyalar'])} dosya" for x in sonuc["bolunen"])
        ek.append(f"Tek dosyadaki test sınıfları ayrı dosyalara bölündü: {bolumler}.")
    if sonuc["yeni_olasi_hata"]:
        ek.append(f"{len(sonuc['yeni_olasi_hata'])} test Olası Hata olarak işaretlendi.")
    if reddedilen:
        ek.append(f"{len(reddedilen)} test hile denetiminden geçmedi ve çıkarıldı.")
    if sonuc["hizli_sozdizimi"]:
        ek.append(f"Sözdizimi hatası için {sonuc['hizli_sozdizimi']} hızlı düzeltme yapıldı.")
    if sonuc["kilit_geri_alinan"]:
        ek.append(f"Olası Hata işaretli {len(sonuc['kilit_geri_alinan'])} test değiştirildiği için eski hâline döndürüldü.")
    if sonuc["geri_cekilen"]:
        ek.append(f"{len(sonuc['geri_cekilen'])} Olası Hata işareti gerekçesiyle geri çekildi.")
    if sonuc["kalan_geri_alinan"]:
        ek.append(f"Gerekçesiz değiştirilen {len(sonuc['kalan_geri_alinan'])} kalan test eski hâline döndürüldü.")
    if sonuc["beklenti_geri_alinan"]:
        ek.append(f"Beklentisi koda uydurulan {len(sonuc['beklenti_geri_alinan'])} kalan test eski hâline döndürüldü.")
    if sonuc["duzeltilen"]:
        ek.append(f"{len(sonuc['duzeltilen'])} kalan test gerekçesiyle düzeltildi.")
    if not sonuc["yazildi"]:
        ek.append("Ajan dosya kaydetmedi.")
    if duzeltme:
        mesaj = f"Hızlı düzeltme: {', '.join(sorted(set(sonuc['yazilan']))) or 'dosya değişmedi'}."
    elif tur == 1:
        mesaj = f"{b.kosucu} ile {test_sayisi} test yazıldı ({len(dosyalar)} dosya)."
    else:
        fark = test_sayisi - onceki_test
        mesaj = f"{len(set(sonuc['yazilan']))} dosya güncellendi; toplam {test_sayisi} test ({'+' if fark >= 0 else ''}{fark})."
    b.olay(AJAN_YAZICI, f"LLM · Tur {tur}", " ".join([mesaj, *ek]), tur)
    return {
        "dosyalar": dosyalar,
        "olasi_hatalar": olasi_hatalar,
        # Bir sonraki turun istemine girer; hızlı düzeltmede aynı turun önceki retleri korunur
        "reddedilenler": ((durum.get("reddedilenler") or []) if duzeltme else []) + reddedilen,
        "yazim_sorunlari": {
            alan: (((durum.get("yazim_sorunlari") or {}).get(alan, []) if duzeltme else []) + sonuc[alan])
            for alan in ("dosya_retleri", "gecersiz_yol", "kilit_geri_alinan", "kalan_geri_alinan", "beklenti_geri_alinan")
        },
        "geri_cekilenler": (durum.get("geri_cekilenler") or []) + sonuc["geri_cekilen"],
        "duzeltilenler": (durum.get("duzeltilenler") or []) + sonuc["duzeltilen"],
        "geri_alinan_toplam": durum.get("geri_alinan_toplam", 0) + len(sonuc["kalan_geri_alinan"]) + len(sonuc["kilit_geri_alinan"]),
        "reddedilen_toplam": durum.get("reddedilen_toplam", 0) + len(reddedilen),
        "duzeltme_hatalari": [],
        "hizli_duzeltme": hizli + (1 if duzeltme else 0),
        "karar": "dogrula",
    }


def dogrula(b: Baglam, durum: Durum) -> Durum:
    b.kontrol()
    tur, hizli = durum["tur"], durum.get("hizli_duzeltme", 0)
    dosyalar = durum.get("dosyalar") or {}
    olasi_hatalar = {k: dict(v) for k, v in (durum.get("olasi_hatalar") or {}).items()}
    d = b.dogrulayici.tur(tur, dosyalar, olasi_hatalar)
    if d["durum"] == "kurulum_hatasi":
        raise KurulumHatasi("Bağımlılıklar kurulamadı.")
    if d["durum"] == "derleme_hatasi":
        raise KurulumHatasi(d.get("derleme_hatasi") or "", mesaj="Projenin kodu derlenmedi; testler çalıştırılamadı.")
    for k in d["olasi_hata_gecen"]:
        olasi_hatalar.pop(k, None)

    # Hızlı düzeltme: bazı dosyalar hiç yüklenemediyse ya da test koşucusu başlayamadıysa (tur sayacından düşmez)
    if (d["toplama"] or d["baslatma_hatasi"]) and hizli < b.hizli_duzeltme_siniri:
        hatalar = d["toplama"] or [{"dosya": "tests/conftest.py" if "tests/conftest.py" in dosyalar else "(bütün dosyalar)",
                                     "mesaj": d["baslatma_hatasi"]}]
        b.olay(AJAN_DOGRULAYICI, f"Sandbox · Tur {tur}",
               f"{len(hatalar)} test dosyası yüklenemedi ({', '.join(h['dosya'] for h in hatalar)}); hızlı düzeltme isteniyor.", tur)
        return {"karar": "duzelt", "duzeltme_hatalari": hatalar, "olasi_hatalar": olasi_hatalar}

    kapsama = d["kapsama"] or {}
    yuzde = kapsama.get("testEdilebilir", 0.0)
    gecti = d["testler"]["gecti"]
    cozulmemis = len(d["cozulmemis"])
    turlar = list(durum.get("turlar") or [])
    onceki = turlar[-1] if turlar else None
    dal = kapsama.get("dal") or 0
    ilerleme = (onceki is None or yuzde > onceki["kapsama"] or dal > (onceki["dal"] or 0)
                or gecti > onceki["gecti"] or cozulmemis < onceki["cozulmemis"])
    ilerlemesiz = 0 if ilerleme else durum.get("ilerlemesiz", 0) + 1
    turlar.append({
        "tur": tur,
        "testler": d["testler"],
        "kapsama": yuzde,
        "kapsama_toplam": kapsama.get("toplam", 0.0),
        "dal": kapsama.get("dal"),
        "gecti": gecti,
        "olasi_hata": len(d["olasi_hata_kalan"]),
        "cozulmemis": cozulmemis,
        "reddedilen": len(durum.get("reddedilenler") or []),
        "hizli_duzeltme": hizli,
        "standardizasyon": d["standardizasyon"],
        "token_toplam": b.istemci.harcanan,
    })
    b.metrik.update(coverage=round(yuzde), passed=gecti, bugs=len(d["olasi_hata_kalan"]))

    # Karar (K6)
    karar, neden = "devam", None
    if b.istemci.harcanan >= b.istemci.token_tavani:
        karar, neden = "bitir", "Token tavanı doldu."
    elif yuzde >= 100 and (kapsama.get("dal") in (None, 100, 100.0)) and not cozulmemis:
        karar, neden = "bitir", "Test edilebilir kodun tamamı kapsandı."
    elif b.tek_atis:
        karar, neden = "bitir", "Tek atış: testler bir kez yazılıp çalıştırıldı, düzeltme turu yok."
    elif tur >= b.en_fazla_tur:
        karar, neden = "bitir", f"{b.en_fazla_tur} tur tamamlandı."
    elif ilerlemesiz >= 2:
        karar, neden = "bitir", "2 tur üst üste ilerleme olmadı (erken durma)."

    testler = d["testler"]
    mesaj = f"{testler['gecti']}/{testler['toplam']} test geçti, kapsama %{yuzde:g}."
    if d["olasi_hata_kalan"]:
        mesaj += f" {len(d['olasi_hata_kalan'])} olası hata."
    if cozulmemis:
        mesaj += f" {cozulmemis} test kaldı."
    if d["toplama"]:
        mesaj += f" {len(d['toplama'])} test dosyası yüklenemedi."
    if neden:
        mesaj += f" {neden}"
    b.olay(AJAN_DOGRULAYICI, f"Sandbox · Tur {tur}", mesaj, tur)

    gb = {"geri_bildirim": d["geri_bildirim"], "cozulmemis": d["cozulmemis"], "kapsama": kapsama,
          "eksik_birimler": d.get("eksik_birimler", [])}
    guncelleme: Durum = {"dogrulama": gb, "turlar": turlar, "olasi_hatalar": olasi_hatalar, "ilerlemesiz": ilerlemesiz, "karar": karar}
    if karar == "devam":
        guncelleme.update(tur=tur + 1, hizli_duzeltme=0)
    else:
        guncelleme["bitis_nedeni"] = neden
    return guncelleme


def son(b: Baglam, durum: Durum) -> Durum:
    b.kontrol()
    dosyalar = durum.get("dosyalar") or {}
    if not dosyalar:
        return {"son": None}
    olasi_hatalar = durum.get("olasi_hatalar") or {}
    cozulmemis = dict((durum.get("dogrulama") or {}).get("cozulmemis", {}))
    s = b.dogrulayici.son(dosyalar, olasi_hatalar, cozulmemis)
    kapsama = s["kapsama"] or {}
    vaka = s["vaka"]
    gecen = sum(vaka.get(k, 1) for k in s["gecen"])
    b.metrik.update(coverage=round(kapsama.get("testEdilebilir", 0)), passed=gecen, bugs=len(s["olasi_hata"]))
    parca = [f"Son test seti 3 kez çalıştırıldı: {gecen} test kararlı geçti"]
    if s["kararsiz"]:
        parca.append(f"{len(s['kararsiz'])} kararsız test çıkarıldı")
    if s["cozulmemis_cikarilan"]:
        parca.append(f"{len(s['cozulmemis_cikarilan'])} düzeltilemeyen test çıkarıldı")
    parca.append(f"{len(s['olasi_hata'])} olası hata")
    mesaj = ", ".join(parca) + (f". Son kapsama %{kapsama['testEdilebilir']:g}." if kapsama else ".")
    if not s["dogrulandi"]:
        mesaj = "Son doğrulama çalıştırılamadı (sandbox sonuç üretmedi); son turun sonuçları kullanılıyor."
    b.olay(AJAN_DOGRULAYICI, "Sandbox", mesaj, durum.get("tur", 1))
    return {"son": s}


# ── Graf ─────────────────────────────────────────────────────────────────

def graf_kur(b: Baglam):
    g = StateGraph(Durum)
    g.add_node("analiz", lambda d: analiz(b, d))
    g.add_node("planla", lambda d: planla(b, d))
    g.add_node("yaz", lambda d: yaz(b, d))
    g.add_node("dogrula", lambda d: dogrula(b, d))
    g.add_node("son", lambda d: son(b, d))
    g.add_edge(START, "analiz")
    g.add_conditional_edges("analiz", lambda d: "son" if d.get("karar") == "bitir" else "planla", {"planla": "planla", "son": "son"})
    g.add_edge("planla", "yaz")
    g.add_conditional_edges("yaz", lambda d: "son" if d.get("karar") == "bitir" else "dogrula", {"dogrula": "dogrula", "son": "son"})
    g.add_conditional_edges("dogrula", lambda d: "son" if d.get("karar") == "bitir" else "yaz", {"yaz": "yaz", "son": "son"})
    g.add_edge("son", END)
    return g.compile()
