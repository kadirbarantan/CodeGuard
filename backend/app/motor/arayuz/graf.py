"""Arayüz alt grafı (K9, belge 36): UI Keşif → UI Planlayıcı → UI Test Yazıcı → UI Doğrulayıcı döngüsü, LangGraph ile.

    keşif → planla → yaz → doğrula ─┬─ devam → yaz (sonraki tur)
                                    └─ bitir → son → bitiş

Birimdeki düzenin (app/motor/birim/graf.py) arayüz karşılığı:
- Keşif ve doğrulama deterministik (Playwright kapsayıcısı); LLM yalnızca Planlayıcı ve Test Yazıcı'da.
- Tur sayısı en_fazla_tur ile sınırlı (Arayüz için varsayılan 3; bir tur ~1 dk). Sözdizimi hatası için tur başına
  bir hızlı düzeltme (tur sayılmaz). İlerleme yoksa (kapsama, geçen test ve çözülmemiş kalan test değişmediyse) erken durur.
- Kilitler (birimdeki gibi): Olası Hata işaretli test değiştirilemez (önce retracted_bugs); kalan bir test gerekçesiz
  (fixed_tests olmadan) değiştirilir ya da silinirse eski hâline döner.
- Olası Hata: Test Yazıcı'nın işaretlediği ve son turda gerçekten kalan testler + Keşif'in deterministik bulguları
  (kırık bağlantı, JavaScript hatası, 5xx yanıt).
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, TypedDict
from urllib.parse import urlsplit

from langgraph.graph import END, START, StateGraph

from app.motor.arayuz import denetim, istemler, tarayici
from app.motor.arayuz.araclar import PLAN_ARACI, YAZMA_ARACI
from app.motor.arayuz.dogrulayici import Dogrulayici, geri_bildirim
from app.motor.llm import Durduruldu, LLMHatasi, LLMIstemcisi

log = logging.getLogger("codeguard.motor.arayuz")

AJAN_KESIF = "UI Keşif"
AJAN_PLANLAYICI = "UI Planlayıcı Ajan"
AJAN_YAZICI = "UI Test Yazıcı Ajan"
AJAN_DOGRULAYICI = "UI Doğrulayıcı · Standardizasyon Katmanı"
HEDEF_KAPSAMA = 0.9  # çözülmemiş test yoksa ve etkileşim kapsamı buna ulaştıysa döngü biter
TEST_KLASORU = "tests/arayuz"  # rapordaki test dosyası yolu (birimin tests/ dosyalarıyla karışmasın)


class KesifHatasi(Exception):
    """Site açılamadı ya da Keşif hiçbir sayfa çıkaramadı."""


class Durum(TypedDict, total=False):
    tur: int
    plan: dict
    dosyalar: dict
    olasi_hatalar: dict
    dogrulama: dict
    reddedilenler: list
    geri_alinanlar: list
    geri_cekilenler: list
    duzeltilenler: list
    turlar: list
    ilerlemesiz: int
    karar: str
    bitis_nedeni: str
    notlar: str
    llm_hatasi: str


@dataclass
class Baglam:
    url: str
    secim: dict
    istemci: LLMIstemcisi
    calisma: Path
    bildir: Callable[[dict], None]
    durdu_mu: Callable[[], bool]
    en_fazla_tur: int = 3
    site: Path | None = None  # koddan başlatma: yüklenen statik sitenin klasörü (url = tarayici.SITE_ADRESI)
    harita: dict | None = None
    dogrulayici: Dogrulayici | None = None
    kesif_bulgulari: list = field(default_factory=list)
    llm_hatasi: str | None = None  # model yanıt vermediyse (kota, bağlantı): sonuç eksik
    metrik: dict = field(default_factory=lambda: {"uiCovered": 0, "uiTotal": 0, "passed": 0, "bugs": 0, "calistirilamadi": 0})

    def olay(self, agent: str, kind: str, message: str, tur: int) -> None:
        self.bildir({"type": "agent_step", "agent": agent, "kind": kind, "message": message,
                     "round": tur, "maxRounds": self.en_fazla_tur, "metrics": dict(self.metrik)})

    def kontrol(self) -> None:
        if self.durdu_mu():
            raise Durduruldu()


# ── Keşif ────────────────────────────────────────────────────────────────

def kesif_bulgulari(harita: dict) -> list[dict]:
    """Keşif'in LLM'siz Olası Hataları: kırık bağlantı, JavaScript hatası, 5xx yanıt."""
    bulgular = []
    for k in harita.get("kirik_baglantilar") or []:
        kaynaklar = k.get("kaynaklar") or []
        sayfa = kaynaklar[0] if kaynaklar else k["yol"]
        bulgular.append({
            "baslik": f"Kırık bağlantı: {k['yol']} ({k['durum']})",
            "sayfa": sayfa, "akis": "Sayfalar arası gezinme", "kaynak": "kesif", "hedef": k["yol"],
            "gerekce": (f"{', '.join(kaynaklar) or 'Bir sayfa'} sayfasındaki bir bağlantı {k['yol']} adresine gidiyor; "
                        f"sunucu {k['durum']} döndürdü. Kullanıcı bağlantıya tıklayınca sayfa açılmaz."),
        })
    gorulen = set()
    for k in harita.get("konsol_hatalari") or []:
        if k["yol"] in gorulen:
            continue
        gorulen.add(k["yol"])
        bulgular.append({"baslik": "Sayfada JavaScript hatası", "sayfa": k["yol"], "akis": "Sayfa açılışı", "kaynak": "kesif",
                         "gerekce": f"Sayfa açılırken tarayıcı konsoluna hata yazıldı: {k['mesaj'][:200]}"})
    for a in harita.get("ag_hatalari") or []:
        if (a.get("durum") or 0) >= 500 and ("5xx", a["yol"]) not in gorulen:
            gorulen.add(("5xx", a["yol"]))
            bulgular.append({"baslik": f"Sunucu hatası ({a['durum']})", "sayfa": a["yol"], "akis": "Sayfa açılışı",
                             "kaynak": "kesif", "gerekce": f"Sayfa açılırken {a['adres']} isteği {a['durum']} döndürdü."})
    return bulgular


def kesif(b: Baglam, durum: Durum) -> Durum:
    b.kontrol()
    sonuc = tarayici.kesif(b.url, b.calisma / "kesif", durdu_mu=b.durdu_mu, site=b.site)
    if sonuc["durum"] == "durduruldu":
        raise Durduruldu()
    harita = sonuc["harita"]
    acilan = [s for s in (harita or {}).get("sayfalar", []) if s.get("ogeler") is not None]
    if not acilan:
        ilk = ((harita or {}).get("sayfalar") or [{}])[0]
        neden = ilk.get("hata") or (f"HTTP {ilk['durum']}" if ilk.get("durum") else None) \
            or (sonuc["kapsayici"].get("gunluk_sonu") or "").strip().splitlines()[-1:] or sonuc["durum"]
        neden = neden if isinstance(neden, str) else neden[0]
        if b.site is not None:
            raise KesifHatasi(f"Yüklenen site açılamadı: {neden}. Klasörde index.html var mı?")
        kapsayici, kullanici = urlsplit(tarayici.kapsayici_adresi(b.url)), urlsplit(b.url)
        neden = neden.replace(f"{kapsayici.scheme}://{kapsayici.netloc}", f"{kullanici.scheme}://{kullanici.netloc}")
        raise KesifHatasi(f"Siteye ulaşılamadı ({b.url}): {neden}. Adres doğru mu, site açık mı?")
    b.harita = harita
    b.kesif_bulgulari = kesif_bulgulari(harita)
    b.dogrulayici = Dogrulayici(b.url, b.calisma, harita, durdu_mu=b.durdu_mu, site=b.site)
    ogeler = sum(len(s["ogeler"]) for s in acilan)
    b.metrik["bugs"] = len(b.kesif_bulgulari)
    ek = []
    if harita.get("kirik_baglantilar"):
        ek.append(f"{len(harita['kirik_baglantilar'])} kırık bağlantı")
    yonlenen = [s["yol"] for s in harita["sayfalar"] if s.get("yonlendirme")]
    giris = harita.get("giris") or {}
    if yonlenen and giris.get("durum") == "basarili":
        ek.append(f"{len(yonlenen)} sayfa giriş istiyor; Keşif kayıt olup bu sayfaları da gezdi")
    elif yonlenen:
        ek.append(f"{len(yonlenen)} sayfa giriş istiyor olabilir (Keşif giremedi)")
    b.olay(AJAN_KESIF, "Sandbox", f"Sayfa Haritası çıkarıldı: {len(acilan)} sayfa, {ogeler} etkileşimli öğe"
           + (f"; {', '.join(ek)}" if ek else "") + f" ({harita.get('sure_sn', '?')} sn).", 1)
    return {"tur": 1, "dosyalar": {}, "olasi_hatalar": {}, "turlar": [], "ilerlemesiz": 0}


def _eksik_uyarisi(neden: str, test_sayisi: int, kalan: int) -> str:
    """Model hatasında raporun üstündeki uyarı (frontend başına "Sonuç eksik." koyar; belge 39, 40)."""
    if test_sayisi == 0:
        return (f"Model yanıt vermediği için test yazılamadı ({neden}). "
                "Rapordaki bulgular yalnızca Keşif'ten; biraz sonra yeniden dene.")
    if kalan:
        return (f"Model yanıt vermediği için test yazımı erken durdu ({neden}). {kalan} kalan test ajan tarafından "
                "değerlendirilemedi; bunlar gerçek bir hatayı gösteriyor olabilir.")
    return (f"Model yanıt vermediği için test yazımı erken durdu ({neden}). "
            "Bazı akışlar test edilmemiş olabilir.")


def kesif_tekil(b: Baglam, test_adresleri: set[str]) -> list[dict]:
    """Keşif bulguları; aynı adrese giden ve Olası Hata olarak kalan bir testle zaten raporlananlar hariç."""
    return [h for h in b.kesif_bulgulari if not (h.get("hedef") and h["hedef"] in test_adresleri)]


# ── Planlayıcı ───────────────────────────────────────────────────────────

def _yol(metin: str) -> str:
    metin = (metin or "/").strip()
    if "://" in metin:
        metin = "/" + metin.split("://", 1)[1].partition("/")[2]
    return metin if metin.startswith("/") else "/" + metin


def planla(b: Baglam, durum: Durum) -> Durum:
    b.kontrol()
    akislar = []
    try:
        konusma = b.istemci.konusma(AJAN_PLANLAYICI, istemler.PLANLAYICI_SISTEM, [PLAN_ARACI], tur=1)
        yanit = konusma.gonder(istemler.planlayici_mesaji(b.harita, b.secim), zorunlu=["save_plan"])
        cagri = next((c for c in yanit.arac_cagrilari if c.ad == "save_plan"), None)
        arg = cagri.argumanlar if cagri else {}
    except LLMHatasi as hata:
        log.info("UI Planlayıcı durdu: %s", hata)
        b.llm_hatasi = str(hata)
        arg = {}
    gorulen = set()
    for a in arg.get("flows") or []:
        if not isinstance(a, dict) or not str(a.get("name", "")).strip():
            continue
        ad = str(a["name"]).strip()[:80]
        if ad.lower() in gorulen:
            continue
        gorulen.add(ad.lower())
        oncelik = a.get("priority") if isinstance(a.get("priority"), int) else 2
        akislar.append({"name": ad, "page": _yol(str(a.get("page") or "/")), "priority": min(max(oncelik, 1), 3),
                        "steps": [str(s)[:200] for s in a.get("steps") or []][:10],
                        "checks": [str(s)[:200] for s in a.get("checks") or []][:8]})
    yedek = not akislar
    if yedek:
        # Plan gelmediyse: formu olan her sayfa bir akış, ayrıca gezinme
        for s in b.harita["sayfalar"]:
            if s.get("formlar"):
                akislar.append({"name": f"{s.get('h1') or s['yol']} formu", "page": s["yol"], "priority": 1,
                                "steps": ["formu doldur ve gönder"], "checks": ["sayfada yazan kurallar"]})
        akislar.append({"name": "Sayfalar arası gezinme", "page": "/", "priority": 3,
                        "steps": ["menüdeki her bağlantıya tıkla"], "checks": ["doğru sayfa açılır"]})
    akislar.sort(key=lambda a: a["priority"])
    plan = {"flows": akislar[:istemler.EN_FAZLA_AKIS], "setup_note": str(arg.get("setup_note") or "")[:500], "yedek": yedek}
    b.olay(AJAN_PLANLAYICI, "LLM", f"Test planı hazır: {len(plan['flows'])} akış, "
           f"{sum(len(a['checks']) for a in plan['flows'])} beklenti."
           + ((f" (Model yanıt vermedi: {b.llm_hatasi} Formlara göre varsayılan plan kullanıldı.)" if b.llm_hatasi else
               " (Planlayıcı plan döndürmedi; formlara göre varsayılan plan kullanıldı.)") if yedek else ""), 1)
    return {"plan": plan}


# ── Test Yazıcı ──────────────────────────────────────────────────────────

def _sayfada_yaziyor(metin: str, sayfa_metni: str) -> bool:
    duz = lambda x: " ".join(x.casefold().replace("\"", " ").replace("'", " ").split()).strip(" .")  # noqa: E731
    m = duz(metin)
    return len(m) >= 2 and m in sayfa_metni


def sayfa_metni_derle(harita: dict, dogrulama: dict | None = None) -> str:
    """Haritadaki bütün sayfa metinleri, öğe adları ve testler sırasında görülen sayfa hâlleri (kalan testlerin
    erişilebilirlik ağacı) — Olası Hata'nın page_text denetimi için (ör. "2 görev kaldı" yalnızca görev eklenince çıkar)."""
    parcalar = [x.get("dom") or "" for x in ((dogrulama or {}).get("sonuclar") or {}).values()]
    for s in harita.get("sayfalar", []):
        parcalar.append(s.get("metin") or "")
        parcalar += [o.get("ad") or "" for o in s.get("ogeler") or []]
        parcalar += [s.get("baslik") or "", s.get("h1") or ""]
    return " ".join(" ".join(p.casefold().replace('"', " ").replace("'", " ").split()) for p in parcalar)


def _yazimi_uygula(arg: dict, dosyalar: dict, olasi: dict, onceki: dict, kalanlar: set, sonuc: dict,
                   onceki_sonuclar: dict | None = None, sayfa_metni: str | None = None) -> list[str]:
    """write_tests argümanlarını dosyalara uygular; sözdizimi hatalı dosyaları döndürür (kaydedilmez)."""
    tum = denetim.tum_testler(dosyalar)
    for r in arg.get("retracted_bugs") or []:
        k = denetim.test_bul(str(r.get("test", "")), olasi)
        if k:
            olasi.pop(k)
            sonuc["geri_cekilen"].append({"test": k, "neden": str(r.get("reason", ""))[:300]})
    duzeltilen = {}
    for f in arg.get("fixed_tests") or []:
        k = denetim.test_bul(str(f.get("test", "")), tum)
        if k:
            duzeltilen[k] = str(f.get("reason", ""))[:300]
    sozdizimi = []
    for f in arg.get("files") or []:
        if not isinstance(f, dict):
            continue
        dosya = denetim.yol_duzelt(str(f.get("path", "")))
        if dosya is None:
            sonuc["gecersiz_yol"].append(str(f.get("path", ""))[:120])
            continue
        icerik = str(f.get("content") or "")
        if not icerik.strip():
            dosyalar.pop(dosya, None)
            continue
        d = denetim.dosyayi_denetle(dosya, icerik)
        if d["icerik"] is None:
            sozdizimi.append(f"tests/{dosya}: {d['hata']}")
            continue
        dosyalar[dosya] = d["icerik"]
        sonuc["reddedilen"] += d["reddedilenler"]
        sonuc["yazilan"].append(dosya)

    # Kilitler: Olası Hata işaretli testler ve gerekçesiz değiştirilen / silinen kalan testler eski hâline döner
    for k in list(olasi) + sorted(kalanlar):
        eski = denetim.test_kaynagi(onceki, k)
        if eski is None or denetim.ayni_test_mi(eski, denetim.test_kaynagi(dosyalar, k)):
            continue
        if k in olasi:
            neden = "Olası Hata olarak işaretli; değiştirmek için önce retracted_bugs ile geri çek."
        elif k in duzeltilen:
            # Gerekçe yetmez: beklenen değer değiştiyse ya da doğrulama silindiyse düzeltme kabul edilmez
            sapma = denetim.beklenti_degisti(eski, denetim.test_kaynagi(dosyalar, k))
            if not sapma:
                sonuc["duzeltilen"].append({"test": k, "neden": duzeltilen[k]})
                continue
            neden = (f"Düzeltme kabul edilmedi ({sapma}): beklenti sitenin davranışına uydurulamaz. Test sayfada "
                     "yazanı denetliyorsa Olası Hata olarak bildir.")
            if denetim.SITE_HATASI.search(duzeltilen[k]) and k not in olasi:
                onceki_s = (onceki_sonuclar or {}).get(k, {})
                yol = urlsplit(onceki_s.get("adres") or "").path or "/"
                olasi[k] = {"test": k, "akis": denetim.tum_testler(onceki).get(k, denetim.DIGER_AKIS), "sayfa": yol,
                            "baslik": "Olası hata (Test Yazıcı gerekçesinde site hatası dedi)",
                            "gerekce": duzeltilen[k][:600]}
                sonuc["yeni_olasi"].append(k)
                neden += " Gerekçede site hatası dendiği için Olası Hata olarak işaretlendi."
        else:
            neden = "Kalan test gerekçesiz değiştirildi ya da silindi; fixed_tests ile gerekçe yaz."
        if k.split("::")[0] not in dosyalar:
            dosyalar[k.split("::")[0]] = onceki[k.split("::")[0]]
        elif not denetim.test_koy(dosyalar, k, eski):
            continue
        sonuc["geri_alinan"].append({"test": k, "neden": neden})

    tum = denetim.tum_testler(dosyalar)
    for s in arg.get("suspected_bugs") or []:
        k = denetim.test_bul(str(s.get("test", "")), tum)
        if not k or k in olasi:
            continue
        if sayfa_metni is not None and not _sayfada_yaziyor(str(s.get("page_text") or ""), sayfa_metni):
            sonuc["geri_alinan"].append({"test": k, "neden": "Olası Hata kabul edilmedi: page_text sayfada aynen geçmiyor "
                                         f"({str(s.get('page_text') or '')[:80]!r}). Sayfada yazmayan bir kural hata sayılamaz; "
                                         "testin beklentisini sayfadaki metne dayandır ya da testi düzelt."})
            continue
        olasi[k] = {"test": k, "akis": str(s.get("flow") or tum[k])[:80], "sayfa": _yol(str(s.get("page") or "/")),
                    "baslik": str(s.get("title") or "Olası hata")[:120], "gerekce": str(s.get("reason") or "")[:600]}
        sonuc["yeni_olasi"].append(k)
    return sozdizimi


def yaz(b: Baglam, durum: Durum) -> Durum:
    b.kontrol()
    tur = durum["tur"]
    onceki = dict(durum.get("dosyalar") or {})
    dosyalar = dict(onceki)
    olasi = {k: dict(v) for k, v in (durum.get("olasi_hatalar") or {}).items()}
    dogrulama = durum.get("dogrulama") or {}
    kalanlar = {k for k, s in (dogrulama.get("sonuclar") or {}).items() if s["durum"] == "kaldi" and k not in olasi}
    sonuc = {"geri_cekilen": [], "duzeltilen": [], "reddedilen": [], "yazilan": [], "gecersiz_yol": [],
             "geri_alinan": [], "yeni_olasi": []}
    try:
        konusma = b.istemci.konusma(AJAN_YAZICI, istemler.YAZICI_SISTEM, [YAZMA_ARACI], tur=tur)
        mesaj = istemler.yazici_mesaji(tur=tur, en_fazla_tur=b.en_fazla_tur, harita=b.harita, plan=durum["plan"],
                                       dosyalar=onceki, geri_bildirim=dogrulama.get("geri_bildirim"),
                                       gorunen=b.dogrulayici.gorunen if b.dogrulayici else None)
        yanit = konusma.gonder(mesaj, zorunlu=["write_tests"])
        cagri = next((c for c in yanit.arac_cagrilari if c.ad == "write_tests"), None)
        notlar = ""
        sozdizimi = []
        if cagri:
            notlar = str(cagri.argumanlar.get("notes") or "")
            sozdizimi = _yazimi_uygula(cagri.argumanlar, dosyalar, olasi, onceki, kalanlar, sonuc,
                                              dogrulama.get("sonuclar"), sayfa_metni_derle(b.harita, dogrulama))
        if sozdizimi:  # tur başına bir hızlı düzeltme
            yanit = konusma.gonder(istemler.duzeltme_mesaji(sozdizimi, dosyalar), zorunlu=["write_tests"])
            cagri = next((c for c in yanit.arac_cagrilari if c.ad == "write_tests"), None)
            sozdizimi = _yazimi_uygula(cagri.argumanlar, dosyalar, olasi, onceki, kalanlar, sonuc,
                                              dogrulama.get("sonuclar"), sayfa_metni_derle(b.harita, dogrulama)) if cagri else sozdizimi
    except LLMHatasi as hata:
        log.info("UI Test Yazıcı durdu: %s", hata)
        b.llm_hatasi = str(hata)
        b.olay(AJAN_YAZICI, f"LLM · Tur {tur}", f"Test yazımı durdu: {hata} Sonuç EKSİK: o ana kadarki testlerle "
               "rapor hazırlanıyor; kalan testler ajan tarafından değerlendirilemedi.", tur)
        # O ana kadarki (doğrulanmış) testlerle rapora geç
        return {"karar": "bitir", "bitis_nedeni": str(hata)}

    sayi = len(denetim.tum_testler(dosyalar))
    onceki_sayi = len(denetim.tum_testler(onceki))
    if tur == 1:
        mesaj = f"Playwright ile {sayi} test yazıldı ({len([d for d in dosyalar if d != 'conftest.py'])} dosya)."
    else:
        fark = sayi - onceki_sayi
        mesaj = f"{len(set(sonuc['yazilan']))} dosya güncellendi; toplam {sayi} test ({'+' if fark >= 0 else ''}{fark})."
    ek = []
    if sonuc["yeni_olasi"]:
        ek.append(f"{len(sonuc['yeni_olasi'])} test Olası Hata olarak işaretlendi.")
    if sonuc["geri_cekilen"]:
        ek.append(f"{len(sonuc['geri_cekilen'])} Olası Hata işareti gerekçesiyle geri çekildi.")
    if sonuc["duzeltilen"]:
        ek.append(f"{len(sonuc['duzeltilen'])} kalan test gerekçesiyle düzeltildi.")
    if sonuc["geri_alinan"]:
        ek.append(f"{len(sonuc['geri_alinan'])} test eski hâline döndürüldü (kilit).")
    if sonuc["reddedilen"]:
        ek.append(f"{len(sonuc['reddedilen'])} test hile denetiminden geçmedi ve çıkarıldı.")
    if sozdizimi:
        ek.append(f"{len(sozdizimi)} dosya sözdizimi hatası yüzünden kaydedilmedi.")
    if not sonuc["yazilan"]:
        ek.append("Ajan dosya kaydetmedi.")
    b.olay(AJAN_YAZICI, f"LLM · Tur {tur}", " ".join([mesaj, *ek]), tur)
    if not dosyalar:
        return {"karar": "bitir", "bitis_nedeni": "Test Yazıcı test yazmadı.", "dosyalar": {}}
    return {
        "dosyalar": dosyalar, "olasi_hatalar": olasi, "karar": "dogrula",
        "reddedilenler": sonuc["reddedilen"],
        "geri_alinanlar": sonuc["geri_alinan"] + [{"test": f"tests/{x}", "neden": "geçersiz dosya yolu"} for x in sonuc["gecersiz_yol"]],
        "geri_cekilenler": (durum.get("geri_cekilenler") or []) + sonuc["geri_cekilen"],
        "duzeltilenler": (durum.get("duzeltilenler") or []) + sonuc["duzeltilen"],
        "notlar": notlar,
    }


# ── Doğrulayıcı ──────────────────────────────────────────────────────────

def _cozulmemis(d: dict, olasi: dict) -> int:
    return sum(1 for k, s in d["sonuclar"].items() if s["durum"] == "kaldi" and k not in olasi)


def _plan_eksikleri(b: Baglam, plan: dict, akislar: dict[str, str]) -> str:
    """Plana göre eksikler: testi olmayan akışlar, beklenti sayısına göre az test, hiç açılmayan giriş isteyen sayfalar."""
    p = []
    akislar_plan = plan.get("flows") or []
    sayac = {}
    for a in akislar.values():
        sayac[a.casefold()] = sayac.get(a.casefold(), 0) + 1
    eksik = [f"- {a['name']}: {len(a.get('checks') or [])} beklenti, {sayac.get(a['name'].casefold(), 0)} test"
             for a in akislar_plan if sayac.get(a["name"].casefold(), 0) < max(1, min(len(a.get("checks") or []), 4))]
    if eksik:
        p.append("### Plana göre eksik testler: her beklentiye ayrı bir test yaz (bir testte tek konu), "
                 "belge metninin ilk satırı plandaki akış adıyla aynı olsun\n" + "\n".join(eksik))
    gorulen = {g["yol"] for g in (b.dogrulayici.gorunen if b.dogrulayici else [])}
    kapali = [s["yol"] for s in b.harita.get("sayfalar", []) if s.get("yonlendirme") and s["yol"] not in gorulen]
    if kapali:
        p.append("### Hiçbir testin açamadığı sayfalar (giriş istiyor)\n" + "\n".join(f"- {y}" for y in kapali)
                 + "\nÖnce kayıt olup (gerekirse giriş yapıp) bu sayfaya giden, oradaki öğeleri kullanan testler yaz; "
                   "hazırlığı conftest.py'de bir fikstüre koyabilirsin.")
    return ("\n\n" + "\n\n".join(p)) if p else ""


def dogrula(b: Baglam, durum: Durum) -> Durum:
    b.kontrol()
    tur = durum["tur"]
    dosyalar = durum["dosyalar"]
    olasi = {k: dict(v) for k, v in (durum.get("olasi_hatalar") or {}).items()}
    d = b.dogrulayici.tur(tur, dosyalar)
    # Olası Hata işaretli ama geçen ya da artık olmayan test: işaret kalkar (hata gözlenmedi).
    # Bulucu birden çok öğeyle eşleştiyse (strict mode) hata testindir: işaret kalkar.
    kalkan = [k for k in olasi if d["sonuclar"].get(k, {}).get("durum") in (None, "gecti")
              or "strict mode violation" in (d["sonuclar"].get(k, {}).get("hata") or "")]
    for k in kalkan:
        olasi.pop(k)
    akislar = denetim.tum_testler(dosyalar)
    d["geri_bildirim"] = geri_bildirim(d, olasi, akislar, durum.get("reddedilenler") or [], durum.get("geri_alinanlar") or [])
    if kalkan:
        d["geri_bildirim"] += "\n\n### Geçtiği için Olası Hata işareti kaldırılan testler\n" + "\n".join(f"- {k}" for k in kalkan)
    d["geri_bildirim"] += _plan_eksikleri(b, durum.get("plan") or {}, akislar)
    gorunurluk = [k for k in akislar if denetim.yalniz_gorunurluk(denetim.test_kaynagi(dosyalar, k))]
    if gorunurluk:
        d["geri_bildirim"] += ("\n\n### Yalnızca \"görünür\" diyen testler (davranış denetlemiyor, hata yakalamaz)\n"
                               + "\n".join(f"- {k}" for k in gorunurluk[:15])
                               + "\nBunları bir şey yapıp sonucu denetleyen testlere çevir (ör. formu kuralı bozarak gönder, "
                                 "uyarı metnini ve adresin değişmediğini denetle).")

    sayac = {x: sum(1 for s in d["sonuclar"].values() if s["durum"] == x) for x in ("gecti", "kaldi", "calistirilamadi")}
    teyitli = sum(1 for k in olasi if d["sonuclar"].get(k, {}).get("durum") == "kaldi")
    adresler = {urlsplit(d["sonuclar"][k].get("adres") or "").path for k in olasi if d["sonuclar"].get(k, {}).get("durum") == "kaldi"}
    k = d["kapsama"]
    b.metrik.update({"uiCovered": k["kapsanan"], "uiTotal": k["toplam"], "passed": sayac["gecti"],
                     "bugs": teyitli + len(kesif_tekil(b, adresler)), "calistirilamadi": sayac["calistirilamadi"]})
    cozulmemis = _cozulmemis(d, olasi)
    ek = []
    if d["yeniden_denenen"]:
        ek.append(f"{d['yeniden_denenen']} test ortam şüphesiyle yeniden çalıştırıldı.")
    if sayac["calistirilamadi"]:
        ek.append(f"{sayac['calistirilamadi']} test çalıştırılamadı (ortam).")
    if d["toplama"]:
        ek.append(f"{len(d['toplama'])} dosya yüklenemedi.")
    b.olay(AJAN_DOGRULAYICI, f"Sandbox · Tur {tur}",
           f"{len(d['sonuclar'])} testten {sayac['gecti']} geçti, {sayac['kaldi']} kaldı ({teyitli} Olası Hata, "
           f"{cozulmemis} çözülmemiş). Etkileşim kapsamı {k['kapsanan']}/{k['toplam']} ({d['sure_sn']} sn). " + " ".join(ek), tur)

    # Karar
    turlar = (durum.get("turlar") or []) + [{
        "tur": tur, "test": len(d["sonuclar"]), **sayac, "olasi_hata": teyitli, "cozulmemis": cozulmemis,
        "etkilesim": {"kapsanan": k["kapsanan"], "toplam": k["toplam"]}, "yeniden_denenen": d["yeniden_denenen"],
        "sure_sn": d["sure_sn"], "standardizasyon": {"ham_karakter": d["ham_karakter"], "geri_bildirim_karakter": len(d["geri_bildirim"])},
    }]
    onceki = (durum.get("turlar") or [{}])[-1]
    ilerleme = not onceki or k["kapsanan"] > onceki.get("etkilesim", {}).get("kapsanan", -1) \
        or sayac["gecti"] > onceki.get("gecti", -1) or cozulmemis < onceki.get("cozulmemis", 10**6) \
        or teyitli > onceki.get("olasi_hata", 10**6)
    ilerlemesiz = 0 if ilerleme else durum.get("ilerlemesiz", 0) + 1
    oran = k["kapsanan"] / k["toplam"] if k["toplam"] else 1.0
    karar, neden = "devam", None
    if tur >= b.en_fazla_tur:
        karar, neden = "bitir", f"En fazla tur sayısına ({b.en_fazla_tur}) ulaşıldı."
    elif cozulmemis == 0 and not d["toplama"] and oran >= HEDEF_KAPSAMA and "### Plana göre eksik" not in d["geri_bildirim"] \
            and "### Yalnızca \"görünür\"" not in d["geri_bildirim"] \
            and "### Hiçbir testin açamadığı" not in d["geri_bildirim"]:
        karar, neden = "bitir", "Çözülmemiş test kalmadı ve etkileşim kapsamı hedefe ulaştı."
    elif ilerlemesiz >= 1:
        karar, neden = "bitir", "Son turda ilerleme olmadı."
    return {"dogrulama": d, "olasi_hatalar": olasi, "turlar": turlar, "ilerlemesiz": ilerlemesiz,
            "tur": tur + (1 if karar == "devam" else 0), "karar": karar, "bitis_nedeni": neden}


def son(b: Baglam, durum: Durum) -> Durum:
    return {}


def graf_kur(b: Baglam):
    g = StateGraph(Durum)
    g.add_node("kesif", lambda d: kesif(b, d))
    g.add_node("planla", lambda d: planla(b, d))
    g.add_node("yaz", lambda d: yaz(b, d))
    g.add_node("dogrula", lambda d: dogrula(b, d))
    g.add_node("son", lambda d: son(b, d))
    g.add_edge(START, "kesif")
    g.add_edge("kesif", "planla")
    g.add_edge("planla", "yaz")
    g.add_conditional_edges("yaz", lambda d: "son" if d.get("karar") == "bitir" else "dogrula", {"dogrula": "dogrula", "son": "son"})
    g.add_conditional_edges("dogrula", lambda d: "son" if d.get("karar") == "bitir" else "yaz", {"yaz": "yaz", "son": "son"})
    g.add_edge("son", END)
    return g.compile()


# ── Sonuç ────────────────────────────────────────────────────────────────

def sonucu_derle(b: Baglam, durum: Durum) -> dict:
    """arayuz_testi'nin dönüşü (arayuz_raporu bunu okur; calisma/sonuc.json'a da yazılır)."""
    dosyalar = dict(durum.get("dosyalar") or {})
    d = durum.get("dogrulama") or {"sonuclar": {}, "kapsama": {"kapsanan": 0, "toplam": 0, "sayfalar": []}}
    sonuclar = d["sonuclar"]
    olasi = durum.get("olasi_hatalar") or {}
    teyitli = {k for k in olasi if sonuclar.get(k, {}).get("durum") == "kaldi"}
    # Son turda hâlâ kalan ama Olası Hata denmeyen testler: rapordan çıkarılır, "incelenecek" olarak listelenir.
    # Model yanıt vermediği için (kota, bağlantı) erken bittiyse çıkarılmaz: ajan bu testleri değerlendiremedi.
    kalanlar = sorted(k for k, s in sonuclar.items() if s["durum"] == "kaldi" and k not in teyitli)
    # Model hatasında kalanlar raporda "kaldı" olarak durur (değerlendirilemeyen); incelenecek listesi boş kalır
    incelenecek = [] if b.llm_hatasi else kalanlar
    degerlendirilemeyen = kalanlar if b.llm_hatasi else []
    for dosya in {k.split("::")[0] for k in incelenecek}:
        adlar = {k.split("::")[1] for k in incelenecek if k.startswith(dosya + "::")}
        yeni = denetim.testleri_cikar(dosyalar[dosya], adlar)
        if yeni is not None:
            dosyalar[dosya] = yeni
    akis_eslesme = denetim.tum_testler(dosyalar)

    test_dosyalari = []
    for dosya, icerik in sorted(dosyalar.items()):
        if dosya == "conftest.py":
            continue
        anahtarlar = [k for k in akis_eslesme if k.startswith(dosya + "::")]
        s = {x: sum(1 for k in anahtarlar if sonuclar.get(k, {}).get("durum") == x) for x in ("gecti", "kaldi", "calistirilamadi")}
        kayit = {"yol": f"{TEST_KLASORU}/{dosya}", "tur": "arayuz", "sayi": len(anahtarlar),
                 "sonuclar": s, "kod": icerik}
        cal = [{"test": k.split("::")[1], "neden": sonuclar[k].get("neden")} for k in anahtarlar
               if sonuclar.get(k, {}).get("durum") == "calistirilamadi"]
        if cal:
            kayit["calistirilamayanlar"] = cal
        test_dosyalari.append(kayit)
    if "conftest.py" in dosyalar:
        test_dosyalari.append({"yol": f"{TEST_KLASORU}/conftest.py", "tur": "arayuz", "sayi": 0,
                               "sonuclar": {"gecti": 0, "kaldi": 0, "calistirilamadi": 0}, "kod": dosyalar["conftest.py"]})

    # Akışlar: plan sırasıyla, sonra testlerde geçen diğer akış adları
    plan = (durum.get("plan") or {}).get("flows") or []
    sayfa_of = {a["name"]: a["page"] for a in plan}
    adlar = [a["name"] for a in plan] + [a for a in dict.fromkeys(akis_eslesme.values()) if a not in sayfa_of]
    akislar, testsiz = [], []
    for ad in adlar:
        anahtarlar = [k for k, a in akis_eslesme.items() if a == ad]
        if not anahtarlar:
            testsiz.append(ad)
            continue
        durumlar = [sonuclar.get(k, {}).get("durum") for k in anahtarlar]
        if any(k in teyitli for k in anahtarlar):
            akis = {"durum": "kaldi"}
        elif b.llm_hatasi and "kaldi" in durumlar:
            akis = {"durum": "kaldi", "neden": "Test kaldı; model yanıt vermediği için ajan değerlendiremedi."}
        elif "gecti" in durumlar:
            akis = {"durum": "gecti"}
        else:
            neden = next((sonuclar[k].get("neden") for k in anahtarlar if sonuclar.get(k, {}).get("neden")), None)
            akis = {"durum": "calistirilamadi", "neden": neden or "Akışın testleri çalıştırılamadı."}
        sayfa = sayfa_of.get(ad) or next((olasi[k]["sayfa"] for k in anahtarlar if k in olasi), "/")
        akislar.append({"ad": ad, "sayfa": sayfa, **akis})

    olasi_hatalar = [{"baslik": olasi[k]["baslik"], "konum": olasi[k]["sayfa"], "sayfa": olasi[k]["sayfa"],
                      "akis": olasi[k]["akis"], "gerekce": olasi[k]["gerekce"], "test": k, "kaynak": "test",
                      "adres": sonuclar[k].get("adres")} for k in sorted(teyitli)]
    # Keşif bulgusu, aynı adrese giden ve Olası Hata olarak kalan bir testle zaten raporlandıysa tekrarlanmaz
    test_adresleri = {urlsplit(h["adres"] or "").path for h in olasi_hatalar}
    olasi_hatalar += [{**{a: v for a, v in h.items() if a != "hedef"}, "konum": h["sayfa"]} for h in kesif_tekil(b, test_adresleri)]
    kapsama = d["kapsama"]
    turlar = durum.get("turlar") or []
    test_sayisi = sum(f["sayi"] for f in test_dosyalari)
    return {
        "durum": "tamamlandi", "hata": None,
        "bitis_nedeni": durum.get("bitis_nedeni"),
        "eksik": bool(b.llm_hatasi),
        "uyari": _eksik_uyarisi(b.llm_hatasi, test_sayisi, len(degerlendirilemeyen)) if b.llm_hatasi else None,
        "model": b.istemci.model,
        "hedef": b.url,
        "tur_sayisi": len(turlar),
        "ilk_etkilesim": turlar[0]["etkilesim"]["kapsanan"] if turlar else None,
        "etkilesim": {"kapsanan": kapsama["kapsanan"], "toplam": kapsama["toplam"]},
        "sayfalar": [{k2: v for k2, v in s.items()} for s in kapsama.get("sayfalar", [])],
        "akislar": akislar,
        "testsiz_akislar": testsiz,
        "test_sayisi": test_sayisi,
        "testler": {"toplam": test_sayisi,
                    "gecti": sum(f["sonuclar"]["gecti"] for f in test_dosyalari),
                    "kaldi": sum(f["sonuclar"]["kaldi"] for f in test_dosyalari),
                    "olasi_hata": len(teyitli),
                    "calistirilamadi": sum(f["sonuclar"]["calistirilamadi"] for f in test_dosyalari)},
        "olasi_hatalar": olasi_hatalar,
        "test_dosyalari": test_dosyalari,
        "incelenecek_testler": incelenecek,
        "degerlendirilemeyen_testler": degerlendirilemeyen,
        "geri_cekilenler": durum.get("geri_cekilenler") or [],
        "duzeltilenler": durum.get("duzeltilenler") or [],
        "plan": durum.get("plan"),
        "turlar": turlar,
        "kesif": {"sayfa": len(b.harita.get("sayfalar", [])), "kirik_baglanti": len(b.harita.get("kirik_baglantilar") or []),
                  "sure_sn": b.harita.get("sure_sn")},
        "llm": b.istemci.ozet(),
    }


def calistir(b: Baglam) -> dict:
    graf = graf_kur(b)
    durum = graf.invoke({}, {"recursion_limit": 50})
    return sonucu_derle(b, durum)
