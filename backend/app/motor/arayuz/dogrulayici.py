"""UI Doğrulayıcı · Standardizasyon Katmanı (K9, belge 33 ve 36). Ajan değil: testleri Playwright kapsayıcısında
çalıştırır, sonuçları sınıflandırır ve Test Yazıcı'ya kısa bir geri bildirim hazırlar.

Sınıflar:
    gecti            test geçti
    kaldi            test kaldı (testin hatası ya da Olası Hata; hangisi olduğuna Test Yazıcı gerekçesiyle karar verir)
    calistirilamadi  ortam sorunu: sayfa yüklenmedi (Page.goto zaman aşımı) ya da ağ hatası (net::ERR_*), tur süresi
                     doldu, kapsayıcı çalışmadı. Test Yazıcı'ya "testi değiştir" diye bildirilmez, Olası Hata olmaz.

Yeniden deneme (belge 33, 01.12'deki ders): sayfa yükleme zaman aşımı, ağ hatası ve wait_for_url zaman aşımıyla kalan
testler bir kez daha (yalnızca onlar) çalıştırılır. Geçerse geçti. Yine kalırsa Page.goto / net::ERR_* çalıştırılamadı
sayılır; wait_for_url ise olağan kalan testtir (site beklenen sayfaya hiç geçmiyor olabilir: bu bir site hatası olabilir).
"""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from urllib.parse import urlsplit

from app.motor.arayuz import denetim, tarayici
from app.motor.arayuz.kapsama import etkilesim_kapsami
from app.motor.llm import Durduruldu

GERI_BILDIRIM_HATA = 500
GERI_BILDIRIM_DOM = 900
EN_FAZLA_EKSIK = 20
_YUKLEME = re.compile(r"(Page\.goto|page\.goto).*Timeout|Timeout.*(Page\.goto|navigating to)", re.IGNORECASE | re.DOTALL)
_AG = re.compile(r"net::ERR_[A-Z_]+")
_BEKLEME = re.compile(r"wait_for_url.*Timeout|Timeout.*waiting for navigation", re.IGNORECASE | re.DOTALL)


def ortam_turu(metin: str) -> str | None:
    """"yukleme" | "ag" | "bekleme" | None (olağan kalan test)."""
    metin = metin or ""
    if _AG.search(metin):
        return "ag"
    if _YUKLEME.search(metin):
        return "yukleme"
    if _BEKLEME.search(metin):
        return "bekleme"
    return None


ORTAM_NEDENI = {
    "yukleme": "Sayfa zamanında yüklenmedi (Page.goto zaman aşımı); iki denemede de. Test ortamı ya da sunucu yavaş olabilir.",
    "ag": "Siteye ağ üzerinden ulaşılamadı ({ad}); iki denemede de.",
}


class Dogrulayici:
    def __init__(self, url: str, calisma: Path, harita: dict, *, durdu_mu=None, sinirlar: tarayici.Sinirlar | None = None,
                 site: Path | None = None):
        self.url, self.calisma, self.harita, self.site = url, Path(calisma), harita, site
        self.durdu_mu = durdu_mu
        self.sinirlar = sinirlar or tarayici.Sinirlar()
        self.gorunen: list[dict] = []  # turlar boyunca birikir: kapsamanın paydası testler değiştikçe küçülmesin
        kapsayici = urlsplit(tarayici.kapsayici_adresi(url, site=site is not None))
        kullanici = urlsplit(url)
        self._koken = (f"{kapsayici.scheme}://{kapsayici.netloc}", f"{kullanici.scheme}://{kullanici.netloc}")

    def kullanici_adresi(self, adres: str | None) -> str | None:
        """Kapsayıcının gördüğü adres (host.docker.internal) yerine kullanıcının yazdığı adres."""
        return adres.replace(*self._koken) if adres else adres

    def _calistir(self, klasor: Path, testler: Path, secili: list[str] | None = None) -> dict:
        sonuc = tarayici.test(self.url, testler, klasor, sinirlar=self.sinirlar, durdu_mu=self.durdu_mu, secili=secili,
                               site=self.site)
        if sonuc["durum"] == "durduruldu":
            raise Durduruldu()
        return sonuc

    def tur(self, tur: int, dosyalar: dict[str, str]) -> dict:
        klasor = self.calisma / f"tur{tur}"
        testler = klasor / "testler"
        if klasor.exists():
            shutil.rmtree(klasor, ignore_errors=True)
        testler.mkdir(parents=True)
        for yol, icerik in dosyalar.items():
            (testler / yol).write_text(icerik, encoding="utf-8")
        beklenen = denetim.tum_testler(dosyalar)

        ilk = self._calistir(klasor / "cikti", testler)
        hatalar = {denetim.dugum_anahtari(h["test"]): h for h in ilk["hatalar"]}
        sonuclar, toplama = self._siniflandir(ilk, hatalar)

        # Ortam şüphesiyle kalanlar bir kez daha (yalnızca onlar)
        yeniden = [k for k, s in sonuclar.items() if s["durum"] == "kaldi" and s.get("ortam")]
        ikinci = None
        if yeniden:
            ikinci = self._calistir(klasor / "yeniden", testler, secili=[k.split("::")[1] for k in yeniden])
            hatalar2 = {denetim.dugum_anahtari(h["test"]): h for h in ikinci["hatalar"]}
            sonuclar2, _ = self._siniflandir(ikinci, hatalar2)
            for k in yeniden:
                s2 = sonuclar2.get(k)
                if s2 is None:
                    continue
                if s2["durum"] == "gecti":
                    sonuclar[k] = {**s2, "yeniden_denendi": True}
                elif s2.get("ortam") in ("yukleme", "ag"):
                    ad = (_AG.search(s2.get("hata") or "") or [""])[0] if s2["ortam"] == "ag" else ""
                    sonuclar[k] = {**s2, "durum": "calistirilamadi", "yeniden_denendi": True,
                                   "neden": ORTAM_NEDENI[s2["ortam"]].format(ad=ad)}
                else:
                    sonuclar[k] = {**s2, "yeniden_denendi": True}

        # Hiç sonuç gelmeyen testler (tur süresi doldu, kapsayıcı çalışmadı)
        neden_yok = {"zaman_asimi": f"Turun süresi ({self.sinirlar.test_sure_sn} sn) doldu; test çalışmadan kaldı.",
                     "bellek_asimi": "Tarayıcı kapsayıcının bellek sınırını aştı; test çalışmadan kaldı."}.get(
            ilk["durum"], "Test kapsayıcıda çalıştırılamadı.")
        yuklenemeyen = {t["dosya"]: t["hata"] for t in toplama}
        for k in beklenen:
            dosya = k.split("::")[0]
            if dosya in yuklenemeyen:  # testin kendi hatası (içe aktarma, sözdizimi): kalan sayılır
                sonuclar[k] = {"durum": "kaldi", "hata": f"dosya yüklenemedi: {yuklenemeyen[dosya]}", "toplama": True}
            sonuclar.setdefault(k, {"durum": "calistirilamadi", "neden": neden_yok})
        for k in list(sonuclar):
            if k not in beklenen:
                sonuclar.pop(k)  # junit'te olup dosyada olmayan (ör. toplama hatasının sahte kaydı)

        etkilesimler = ilk["etkilesimler"] + (ikinci["etkilesimler"] if ikinci else [])
        self.gorunen += ilk["gorunen"] + (ikinci["gorunen"] if ikinci else [])
        kapsama = etkilesim_kapsami(self.harita, self.gorunen, etkilesimler)
        return {
            "sonuclar": sonuclar,
            "toplama": toplama,
            "kapsama": kapsama,
            "olaylar": ilk["olaylar"],
            "kapsayici_durumu": ilk["durum"],
            "gunluk_sonu": ilk["kapsayici"].get("gunluk_sonu", "")[-1500:] if ilk["durum"] != "tamam" else "",
            "yeniden_denenen": len(yeniden),
            "sure_sn": round(ilk["kapsayici"]["sure_sn"] + (ikinci["kapsayici"]["sure_sn"] if ikinci else 0), 1),
            "ham_karakter": len(json.dumps(ilk["testler"] or {}, ensure_ascii=False)) + sum(
                len(json.dumps(h, ensure_ascii=False)) for h in ilk["hatalar"]),
        }

    def _siniflandir(self, calisma: dict, hatalar: dict[str, dict]) -> tuple[dict, list]:
        sonuclar, toplama = {}, []
        for vaka in (calisma["testler"] or {}).get("testler", []):
            if vaka.get("toplama"):
                toplama.append({"dosya": (vaka.get("sinif") or vaka.get("isim") or "").split(".")[-1] + ".py",
                                "hata": vaka.get("mesaj") or ""})
                continue
            k = denetim.junit_anahtari(vaka)
            if vaka["durum"] == "gecti":
                sonuclar[k] = {"durum": "gecti"}
            elif vaka["durum"] in ("kaldi", "hata"):
                h = hatalar.get(k, {})
                metin = h.get("hata") or vaka.get("mesaj") or ""
                sonuclar[k] = {"durum": "kaldi", "hata": metin, "satir": h.get("satir"),
                               "adres": self.kullanici_adresi(h.get("adres")), "baslik": h.get("baslik"),
                               "dom": h.get("dom"), "ortam": ortam_turu(metin)}
            elif vaka["durum"] == "atlandi":
                sonuclar[k] = {"durum": "calistirilamadi", "neden": "Test atlandı."}
        return sonuclar, toplama


def geri_bildirim(d: dict, olasi_hatalar: dict, akislar: dict[str, str], reddedilenler: list[dict],
                  geri_alinanlar: list[dict]) -> str:
    """Test Yazıcı'ya giden kısa metin (Standardizasyon): kalan testler süzülmüş hatasıyla, çalıştırılamayanlar,
    toplama hataları, kapsanmayan öğeler ve yazım retleri."""
    p = []
    kalan = [(k, s) for k, s in d["sonuclar"].items()
             if s["durum"] == "kaldi" and k not in olasi_hatalar and not s.get("toplama")]
    if d["toplama"]:
        p.append("### Yüklenemeyen dosyalar (testlerin hiçbiri çalışmadı)")
        p += [f"- tests/{t['dosya']}: {t['hata'][:GERI_BILDIRIM_HATA]}" for t in d["toplama"]]
    if kalan:
        p.append("### Kalan testler: önce testi sorgula; test doğruysa Olası Hata olarak bildir")
        for k, s in kalan:
            satirlar = [f"- {k} (Akış: {akislar.get(k, denetim.DIGER_AKIS)})"]
            if s.get("satir"):
                satirlar.append(f"  kaldığı satır: {s['satir']}")
            satirlar.append(f"  hata: {(s.get('hata') or '').strip()[:GERI_BILDIRIM_HATA]}")
            if s.get("adres"):
                satirlar.append(f"  o andaki adres: {s['adres']} ({s.get('baslik') or ''})")
            if s.get("dom"):
                dom = s["dom"][:GERI_BILDIRIM_DOM] + ("\n…" if len(s["dom"]) > GERI_BILDIRIM_DOM else "")
                satirlar.append("  sayfanın o andaki hâli (erişilebilirlik ağacı):\n" + "\n".join(
                    "    " + x for x in dom.splitlines()))
            p.append("\n".join(satirlar))
    bekleyen = [k for k, s in d["sonuclar"].items() if k in olasi_hatalar and s["durum"] == "kaldi"]
    if bekleyen:
        p.append("### Olası Hata olarak işaretli ve yine kalan testler (dokunma; yanlışsa retracted_bugs ile geri çek)\n"
                 + "\n".join(f"- {k}" for k in bekleyen))
    calismayan = [(k, s) for k, s in d["sonuclar"].items() if s["durum"] == "calistirilamadi"]
    if calismayan:
        p.append("### Çalıştırılamayan testler (ortam sorunu; bu testlere dokunma)\n"
                 + "\n".join(f"- {k}: {s.get('neden')}" for k, s in calismayan))
    if reddedilenler:
        p.append("### Kaydedilmeyen testler (hile denetimi)\n" + "\n".join(f"- {r['test']}: {r['neden']}" for r in reddedilenler))
    if geri_alinanlar:
        p.append("### Eski hâline döndürülen testler\n" + "\n".join(f"- {g['test']}: {g['neden']}" for g in geri_alinanlar))
    k = d["kapsama"]
    eksik = [(s["yol"], e) for s in k["sayfalar"] for e in s["eksik"]]
    if eksik:
        p.append(f"### Etkileşim kapsamı {k['kapsanan']}/{k['toplam']}; hiçbir testin dokunmadığı öğeler\n"
                 + "\n".join(f"- {yol}: {e}" for yol, e in eksik[:EN_FAZLA_EKSIK])
                 + (f"\n- … ve {len(eksik) - EN_FAZLA_EKSIK} öğe daha" if len(eksik) > EN_FAZLA_EKSIK else ""))
    gecen = sum(1 for s in d["sonuclar"].values() if s["durum"] == "gecti")
    p.insert(0, f"{len(d['sonuclar'])} testten {gecen} geçti.")
    return "\n\n".join(p)
