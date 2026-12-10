"""Kullanılabilirlik (UX) testi (belge 58): okuma deseni (Z / F) ve renk uyumu; bulguların metni UX Yorumcu'dan.

Akış: (koddan ise statik siteyi bul) → Playwright kapsayıcısında `ux` kipi (Keşif + iki genişlikte ölçüm ve ekran
görüntüsü; sandbox/playwright/ux.py) → ham ölçüm (ux.json) → kurallar (olcum.py: puanlar ve kanıtlı bulgu adayları)
→ UX Yorumcu (yorumcu.py, Gemini görsel girdi; yalnızca metin) → rapor (frontend mock/uxReport.js biçimi).
gercek_motor bu modüldeki dört fonksiyonu çağırır: desteklenmiyor, hazirlik_eksigi, ux_testi, ux_raporu.
Kapsayıcı Arayüz'ün çalıştırıcısıyla (arayuz.tarayici._calistir) açılır; donmuş Arayüz koduna dokunulmaz, imaj :5.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

from app.motor.arayuz import statik_site_bul, tarayici
from app.motor.llm import LLMIstemcisi
from app.motor.sandbox import SandboxHatasi

from . import olcum, yorumcu

IMAJ = "codeguard-sandbox-playwright:5"  # :5 (belge 58): ux.py
DESTEKLENMIYOR = "Bu seçim henüz desteklenmiyor"
AJAN = "UX Tarayıcı"


def desteklenmiyor(secim) -> str | None:
    if secim.kaynak != "url" and (secim.baslatmaKomutu or "").strip():
        return (f"{DESTEKLENMIYOR}: Kullanılabilirlik testi başlatma komutuyla çalışan uygulamaları henüz açamıyor. "
                "Statik siteler (index.html) için komut alanını boş bırak; sunucu gerektiren uygulamayı çalıştırıp "
                "adresiyle (URL) dene.")
    return None


def hazirlik_eksigi(secim) -> str | None:
    try:
        tarayici.hazirlik_denetle(imaj=IMAJ)
    except SandboxHatasi as hata:
        return str(hata)
    return None


def _metrik(ux: dict | None, bulgu: int) -> dict:
    ux = ux or {}
    return {"ux": ux.get("skor"), "desen": ux.get("desen"), "renk": ux.get("renk"), "bulgu": bulgu}


def _renk_notu(degerlendirme: dict) -> str:
    renkli = [p for p in degerlendirme["palet"] if p["ad"] in ("Ana renk", "Vurgu")]
    kotu = [d for d in degerlendirme.get("renk_denetimleri", []) if d["oran"] < 1]
    metin = f"Palette {len(degerlendirme['palet'])} baskın renk var; {len(renkli)} tanesi renkli (ana / vurgu)."
    if not kotu:
        return metin + " Renkler tutarlı kullanılıyor."
    return metin + " " + " ".join(olcum.SABLON[d["kimlik"]][0] + "." for d in kotu)


def ux_testi(secim: dict, *, kaynak: Path | None, calisma: Path, bildir: Callable[[dict], None],
             durdu_mu: Callable[[], bool], llm: LLMIstemcisi | None) -> dict:
    """Ölçüm + kurallar + UX Yorumcu (senkron; gercek_motor iş parçacığında çağırır)."""
    calisma = Path(calisma)
    calisma.mkdir(parents=True, exist_ok=True)
    site = None
    if secim.get("kaynak") == "url":
        url = secim.get("url") or ""
        if not url:
            return {"durum": "hata", "hata": "Site adresi boş."}
        nereye = url
    else:
        if kaynak is None or not Path(kaynak).is_dir():
            return {"durum": "hata", "hata": "Yüklenen kodun klasörü bulunamadı."}
        site, mesaj = statik_site_bul(Path(kaynak))
        if site is None:
            return {"durum": "kurulumHatasi", "hata": mesaj}
        url, nereye = tarayici.SITE_ADRESI, "yüklenen site"

    def adim(ajan, kind, mesaj, metrik=None, ilerleme=0.1):
        bildir({"type": "agent_step", "agent": ajan, "kind": kind, "message": mesaj, "round": 1, "maxRounds": 1,
                "ilerleme": ilerleme, "metrics": metrik or _metrik(None, 0)})

    adim(AJAN, "Tarayıcı", f"Sayfalar geziliyor ({nereye}); her sayfa masaüstü (1440 px) ve mobil (390 px) genişlikte "
                           "açılıp logo, menü, başlık, ana buton, paragraflar ve renkler ölçülüyor.")
    cikti = calisma / "olcum"
    cikti.mkdir(parents=True, exist_ok=True)
    sonuc = tarayici._calistir("ux", url, cikti, testler=None, sinirlar=tarayici.Sinirlar(test_sure_sn=300), imaj=IMAJ,
                               durdu_mu=durdu_mu, site=site)
    if sonuc.get("durduruldu"):
        return {"durum": "durduruldu"}
    dosya = cikti / "ux.json"
    if not dosya.is_file():
        neden = "süre doldu" if sonuc.get("zaman_asimi") else (sonuc.get("gunluk_sonu") or "").strip().splitlines()[-1:]
        return {"durum": "hata", "hata": f"Kullanılabilirlik ölçümü tamamlanamadı ({neden or 'bilinmeyen hata'}). "
                                          "Adres doğru mu, site açık mı?"}
    ham = json.loads(dosya.read_text(encoding="utf-8"))
    if not ham.get("sayfalar"):
        return {"durum": "hata", "hata": f"Siteye ulaşılamadı ya da ölçülecek sayfa bulunamadı ({nereye})."}
    d = olcum.degerlendir(ham)
    m = _metrik(d["ux"], len(d["adaylar"]))
    adim(AJAN, "Analiz", f"Ölçüm bitti: {len(d['sayfalar'])} sayfa; okuma deseni %{d['ux']['desen']}, renk uyumu "
                         f"%{d['ux']['renk']}, UX skoru {d['ux']['skor']}; {len(d['adaylar'])} olası sorun.", m, 0.5)
    adim(yorumcu.AJAN, "LLM", "Ekran görüntüleri ve ölçümler UX Yorumcu'ya veriliyor; bulguların açıklama ve önerileri "
                              "yazılıyor (puanlar ölçümden gelir, değişmez).", m, 0.6)
    y = yorumcu.yorumla(llm, d, cikti)
    gecerli = [b for b in y["bulgular"] if not b.get("elendi")]
    m = _metrik(d["ux"], len(gecerli))
    yuksek = sum(1 for b in gecerli if b["onem"] == "yuksek")
    ek = (f"; {y['atilan']} ölçümsüz bulgu atıldı" if y["atilan"] else "") + \
         (f"; {len(y['elenen'])} aday Yorumcu tarafından elendi" if y["elenen"] else "")
    adim(yorumcu.AJAN, "Analiz", (f"Rapor hazır: UX skoru {d['ux']['skor']}, {len(gecerli)} bulgu "
                                  f"({yuksek} yüksek önemli){ek}." if y["model"] or llm is None else
                                  f"Rapor hazır (bulgular ölçüm şablonlarıyla): UX skoru {d['ux']['skor']}, "
                                  f"{len(gecerli)} bulgu."), m, 1.0)
    return {"durum": "tamamlandi", "degerlendirme": d, "yorum": y, "sure_sn": ham.get("sure_sn"),
            "eksik": y["eksik"], "uyari": y["uyari"]}


def ux_raporu(sonuc: dict, secim: dict, *, run_id: str, proje: str, tarih: str) -> dict:
    d, y = sonuc["degerlendirme"], sonuc["yorum"]
    sayfalar = [{"yol": s["yol"], "desen": s["desen"], "uyum": s["uyum"],
                 "not": y["sayfa_notlari"].get(s["yol"]) or s["not"]} for s in d["sayfalar"]]
    bulgular = [{k: b[k] for k in ("onem", "baslik", "sayfa", "aciklama", "oneri")} for b in y["bulgular"]
                if not b.get("elendi")]
    return {
        "proje": proje, "runId": run_id, "tarih": tarih, "alan": secim.get("alan", "web"),
        "tur": "kullanilabilirlik", "turSayisi": None, "kaynak": secim.get("kaynak"), "url": secim.get("url"),
        "dil": secim.get("dil"), "motor": "gercek",
        "ux": d["ux"], "sayfalar": sayfalar, "palet": d["palet"],
        "renkNotu": y["renk_notu"] or _renk_notu(d), "bulgular": bulgular,
        "eksik": bool(sonuc.get("eksik")), "uyari": sonuc.get("uyari"),
    }
