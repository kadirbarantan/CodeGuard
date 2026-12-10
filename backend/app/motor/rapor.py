"""Birim ajanının sonucunu sitenin rapor biçimine çevirir (belge 27; docs/api-sozlesmesi.md bölüm 2.3).

Biçim frontend/src/mock/report.js ile aynıdır; sahte motorun ürettiği raporun yerini alır.
Birim testi (Python ya da JS/TS) tek başına seçildiğinde arayüz alanları (akislar, sayfalar, etkilesim) boş gelir.

- Kod Yorumu: dal, hata yolu, bağımlılık ve risk Kod Haritası'ndan (tree-sitter). Proje, dosya ve birim açıklamaları ile
  risk gerekçeleri İçgörü Ajanı'ndan (app/motor/icgoru.py, tek istek); o yoksa kodun belge metinlerinden (docstring).
- İçgörüler: kapsanmayan satırların açıklaması İçgörü Ajanı'ndan; yoksa Kod Haritası'ndaki dal ve hata yolu bilgisinden
  (ajana her tur verilen geri bildirimin aynısı).
- Kalite skoru (mutasyon testi) henüz hesaplanmıyor: `kaliteDurumu: "yok"`.
"""
from __future__ import annotations

import ast
import math
import re

# Raporda seçimden kopyalanan alanlar (sahte motordaki SECIM_ALANLARI ile aynı, boş olanlar atlanır)
SECIM_ALANLARI = ("alan", "dil", "tur", "digerMetin", "kaynak")
ACIKLAMA_EN_FAZLA = 400


def _yuzde(deger) -> int | None:
    """Kapsama yüzdesi tam sayıya aşağı yuvarlanır: %99,6 "%100" görünmesin, sitedeki Türkçe ekler doğru çıksın."""
    return None if deger is None else int(math.floor(float(deger)))


def _belge_metni(belge: str | None) -> str | None:
    """Docstring'in tek paragraf hâli: satırlar birleşir, madde işaretleri atılır, en fazla 400 karakter."""
    if not belge:
        return None
    satirlar = []
    for satir in belge.splitlines():
        satir = satir.strip()
        if satir[:2] in ("- ", "* ", "• "):
            satir = satir[2:].strip()
        if satir:
            satirlar.append(satir if satir.endswith((".", ":", "!", "?")) else satir + ".")
    metin = " ".join(satirlar)
    return metin if len(metin) <= ACIKLAMA_EN_FAZLA else metin[: ACIKLAMA_EN_FAZLA - 1].rstrip() + "…"


def _risk_nedeni(birim: dict) -> str | None:
    if birim.get("risk") in (None, "dusuk"):
        return None
    parcalar = []
    if birim.get("dallar"):
        parcalar.append(f"{len(birim['dallar'])} dal")
    if birim.get("hata_yollari"):
        parcalar.append(f"{len(birim['hata_yollari'])} hata yolu")
    if birim.get("dis_moduller"):
        parcalar.append(f"dış modül: {', '.join(birim['dis_moduller'])}")
    return f"Risk puanı {birim.get('risk_puani', 0)}: {', '.join(parcalar)} (dal + hata yolu + dış modül sayısı, K4)."


HTTP_YONTEMLERI = {"get", "post", "put", "patch", "delete"}
# @router.post("/posts") gibi uç nokta dekoratörü (Express'te router.get('/yazilar/:id'))
UC_DEKORATORU = re.compile(r"^\w+\.(get|post|put|patch|delete)\(\s*[\"']([^\"']+)[\"']")


def _adres(dugum: ast.AST) -> str | None:
    """client.get("/posts?page=2") ya da f"/posts/{pid}" çağrısındaki adres (değişkenler "x" olur, sorgu atılır)."""
    if isinstance(dugum, ast.Constant) and isinstance(dugum.value, str):
        metin = dugum.value
    elif isinstance(dugum, ast.JoinedStr):
        metin = "".join(p.value if isinstance(p, ast.Constant) else "x" for p in dugum.values)
    else:
        return None
    return metin.split("?")[0] or None


def _test_cagrilari(test_dosyalari: list[dict]) -> list[tuple[str, set[str], set[tuple[str, str]]]]:
    """Her test fonksiyonu için (adı, gövdesinde çağrılan adlar, TestClient istekleri). Birim başına test sayısı için.
    JS/TS test dosyalarında aynı bilgi denetim_js.cagri_ozeti'nden (supertest istekleri dahil), C#'ta denetim_cs'ten."""
    testler = []
    for f in test_dosyalari:
        if f["yol"].endswith(".cs"):
            from app.motor.birim import denetim_cs

            testler += denetim_cs.cagri_ozeti(f["kod"], f["yol"])
            continue
        if f["yol"].endswith(".php"):
            from app.motor.birim import denetim_php

            testler += denetim_php.cagri_ozeti(f["kod"], f["yol"])
            continue
        if not f["yol"].endswith(".py"):
            from app.motor.birim import denetim_js  # tree-sitter yalnızca JS raporunda gerekir

            testler += denetim_js.cagri_ozeti(f["kod"], f["yol"])
            continue
        try:
            agac = ast.parse(f["kod"])
        except SyntaxError:
            continue
        for dugum in ast.walk(agac):
            if isinstance(dugum, (ast.FunctionDef, ast.AsyncFunctionDef)) and dugum.name.startswith("test"):
                cagrilar, istekler = set(), set()
                for c in ast.walk(dugum):
                    if not isinstance(c, ast.Call):
                        continue
                    ad = c.func.id if isinstance(c.func, ast.Name) else getattr(c.func, "attr", "")
                    cagrilar.add(ad)
                    if ad in HTTP_YONTEMLERI and c.args and (adres := _adres(c.args[0])):
                        istekler.add((ad, adres))
                testler.append((dugum.name.lower(), cagrilar, istekler))
    return testler


def _uc_kaliplari(birim: dict) -> list[tuple[str, re.Pattern]]:
    kaliplar = []
    for dekorator in birim.get("dekoratorler", []):
        if m := UC_DEKORATORU.match(dekorator):
            yol = re.sub(r"\\\{[^}]*\\\}|:[A-Za-z_]\w*", "[^/]+", re.escape(m.group(2).rstrip("/") or "/"))
            kaliplar.append((m.group(1), re.compile(f"^{yol}/?$")))
    return kaliplar


def _test_sayisi(birim: dict, testler) -> int | None:
    """Birimi doğrudan çağıran, uç noktasına TestClient ile istek atan ya da adında birimin adı geçen test sayısı
    (yaklaşık; sitede yalnızca bilgi). Hiç eşleşme yoksa sayı gösterilmez."""
    ad, uclar = birim["ad"], _uc_kaliplari(birim)
    sayi = sum(
        1 for test_adi, cagrilar, istekler in testler
        if ad in cagrilar or ad.lower() in test_adi or any(y == yy and k.match(a) for y, k in uclar for yy, a in istekler)
    )
    return sayi or None


def kod_yorumu(harita: dict, sonuc: dict, proje: str, yorum: dict | None = None) -> dict:
    """Kod Yorumu sekmesi (mock/kodYorumu.js biçimi).

    Deterministik kısım Kod Haritası'ndan. `yorum` (İçgörü Ajanı, app/motor/icgoru.py) varsa proje, dosya ve birim
    açıklamaları ile risk gerekçeleri ondan gelir; yorumu olmayan birimde belge metni (docstring) kullanılır.
    """
    birimler = {b["id"]: b for b in harita["birimler"]}
    testler = _test_cagrilari(sonuc.get("test_dosyalari", []))
    y = yorum or {"ozet": "", "dosyalar": {}, "birimler": {}}
    dil_adi, belge_adi = {"js": ("JavaScript / TypeScript", "JSDoc"), "csharp": ("C#", "XML belge yorumu"),
                            "php": ("PHP", "PHPDoc")}.get(
        harita.get("dil"), ("Python", "docstring"))
    dosyalar = []
    for d in harita["dosyalar"]:
        islevler = [birimler[i] for i in d["birimler"] if i in birimler and birimler[i]["tur"] != "sinif"]
        if not d["hedef"] or not islevler:
            continue
        kartlar = []
        for b in islevler:
            yb = y["birimler"].get(b["id"]) or {}
            risk = "yuksek" if yb.get("riskYukselt") else b.get("risk", "dusuk")
            kartlar.append({
                "ad": b["tam_ad"],
                "tur": b["tur"],
                "imza": b["imza"],
                "satir": b["satirlar"],
                "aciklama": yb.get("aciklama") or _belge_metni(b.get("belge"))
                or f"Belge metni ({belge_adi}) yok; ne yaptığı yalnızca koddan anlaşılıyor.",
                "dallar": len(b.get("dallar", [])),
                "hataYollari": [h["ozet"] for h in b.get("hata_yollari", [])],
                "bagimliliklar": [x.split("::")[-1] for x in b.get("bagimliliklar", [])],
                "risk": risk,
                "riskNedeni": (yb.get("riskNedeni") if risk != "dusuk" else None)
                or (_risk_nedeni({**b, "risk": risk}) if b.get("test_edilebilir", True) else b.get("neden")),
                "testSayisi": _test_sayisi(b, testler),
            })
        dosyalar.append({
            "yol": d["yol"],
            "ozet": (y["dosyalar"].get(d["yol"]) or _belge_metni(d.get("belge"))
                     or f"Dosyanın belge metni ({belge_adi}) yok."),
            "birimler": kartlar,
        })
    toplam = sum(len(d["birimler"]) for d in dosyalar)
    sira = ((sonuc.get("plan") or {}).get("order_note") or "").strip()
    return {
        # Açıklamaların kaynağı: "llm" = İçgörü Ajanı · "harita" = kodun belge metinleri (yapay zekâ yok).
        # Site alttaki notu buna göre yazar.
        "kaynak": "llm" if yorum else "harita",
        "ozet": y["ozet"] or f"{proje}: {len(dosyalar)} {dil_adi} dosyasında {toplam} fonksiyon ve metot. Açıklamalar kodun "
                f"kendi belge metinlerinden ({belge_adi}) alındı; dal, hata yolu, bağımlılık ve risk Kod Haritası'ndan.",
        "testSirasi": f"Planlayıcı ajan: {sira}" if sira else "Planlayıcı ajan testlere yüksek riskli birimlerden başladı.",
        "digerDil": harita.get("diger_dil", []),
        "dosyalar": dosyalar,
    }


def icgoruler(sonuc: dict, yorum: dict | None = None) -> dict[str, str]:
    """Kapsanmayan satırların açıklaması: { "app/posts.py:28": "…" } (Kod sekmesinde satıra tıklanınca görünür).
    İçgörü Ajanı'nın açıklaması varsa o, yoksa Kod Haritası'ndaki dal ve hata yolu bilgisinden üretilen cümle."""
    tur = sonuc.get("tur_sayisi") or 1
    llm = (yorum or {}).get("icgoruler") or {}
    sonuc_ = {}
    for eksik in sonuc.get("kapsanmayanlar", []):
        dosya = eksik["birim"].split("::")[0]
        for madde in eksik.get("maddeler", []):
            satirlar = madde.get("satirlar") or ([madde["satir"]] if madde.get("satir") else [])
            metin = f"Ajan {tur} turda bu satırı çalıştıran bir test yazamadı. {madde['aciklama']}"
            for s in satirlar:
                sonuc_.setdefault(f"{dosya}:{s}", llm.get(f"{dosya}:{s}") or metin)
    return sonuc_


def _dosyalar(harita: dict, sonuc: dict) -> list[dict]:
    kapsamalar = {d["yol"]: d for d in sonuc.get("dosya_kapsamalari", [])}
    liste = []
    for d in harita["dosyalar"]:
        if not d["hedef"] or not d.get("satir_sayisi"):
            continue
        k = kapsamalar.get(d["yol"], {})
        liste.append({
            "yol": d["yol"],
            "satirlar": {
                "kapsanan": k.get("kapsanan", []),
                "kapsanmayan": k.get("kapsanmayan", []),
                "motorBagimli": k.get("motorBagimli", []),
            },
        })
    return liste


# Birim ajanının olağan bitiş nedenleri (birim/graf.py). Başkası model hatasıdır (kota, sunucu hatası, token tavanı
# dışında yanıt alınamaması): Test Yazıcı durmuş, sonuç eksik (Arayüz raporundaki `eksik` / `uyari` ile aynı anlam).
OLAGAN_BITIS = ("Test edilebilir kodun tamamı kapsandı.", "Tek atış:", "tur tamamlandı.", "ilerleme olmadı", "token tavanı")


def birim_eksik_mi(sonuc: dict) -> bool:
    neden = sonuc.get("bitis_nedeni") or ""
    return bool(neden) and not any(o in neden for o in OLAGAN_BITIS)


def birim_raporu(sonuc: dict, harita: dict, secim: dict, *, run_id: str, proje: str, tarih: str, yorum: dict | None = None) -> dict:
    """`birim_testi`'nin "tamamlandi" sonucundan sitenin raporu. `yorum`: İçgörü Ajanı'nın çıktısı (yoksa deterministik)."""
    kapsama = sonuc.get("kapsama") or {}
    testler = sonuc.get("testler") or {}
    s = {k: secim[k] for k in SECIM_ALANLARI if secim.get(k) not in (None, "")}
    eksik = birim_eksik_mi(sonuc)
    return {
        **s,
        "proje": proje,
        "runId": run_id,
        "tarih": tarih,
        "turSayisi": sonuc.get("tur_sayisi"),
        "ilkCoverage": _yuzde(sonuc.get("ilk_kapsama")),
        "ilkEtkilesim": None,
        "coverage": {
            "testEdilebilir": _yuzde(kapsama.get("testEdilebilir")) or 0,
            "toplam": _yuzde(kapsama.get("toplam")) or 0,
            "dal": _yuzde(kapsama.get("dal")),
        },
        "etkilesim": {"kapsanan": 0, "toplam": 0},
        "testSayisi": {"birim": testler.get("toplam", 0), "arayuz": 0},
        "kaliteSkoru": None,
        "kaliteDurumu": "yok",
        "dosyalar": _dosyalar(harita, sonuc),
        "icgoruler": icgoruler(sonuc, yorum),
        "akislar": [],
        "sayfalar": [],
        "olasiHatalar": [
            {
                "tur": "birim",
                "baslik": oh.get("baslik") or "Olası hata",
                "konum": f"{oh['dosya']}:{oh['satir']}" if oh.get("dosya") and oh.get("satir") else oh.get("birim", ""),
                "dosya": oh.get("dosya"),
                "satir": oh.get("satir"),
                "gerekce": oh.get("gerekce", ""),
                "test": oh.get("test"),
            }
            for oh in sonuc.get("olasi_hatalar", [])
        ],
        "testDosyalari": sonuc.get("test_dosyalari", []),
        "kodYorumu": kod_yorumu(harita, sonuc, proje, yorum),
        # Sitede henüz gösterilmeyen ama raporda duran bilgiler (belge 27: sonraki arayüz işi)
        "motor": "gercek",
        "model": sonuc.get("model"),
        "bitisNedeni": sonuc.get("bitis_nedeni"),
        # Model (kota, sunucu hatası) yüzünden Test Yazıcı durduysa sitede sarı "Sonuç eksik" kutusu çıkar
        "eksik": eksik,
        "uyari": (f"Yapay zekâ modeli yanıt vermediği için test yazımı {sonuc.get('tur_sayisi') or 1}. turda durdu "
                  f"({sonuc.get('bitis_nedeni')}). Bazı birimler test edilmemiş olabilir; sonra yeniden çalıştırabilirsin.")
                 if eksik else None,
        # Son turda hâlâ kalan, Olası Hata olarak işaretlenmediği için çıkarılan testler: gizli bir hatayı gösterebilir
        "incelenecekTestler": sonuc.get("cikarilan_kalan_testler", []),
        "duzeltilenTestler": sonuc.get("duzeltilen_testler", []),
    }


def gecmis_ozeti(rapor: dict) -> dict:
    """Geçmiş Testlerim listesindeki skorlar (sahte motordaki gecmis_ozeti ile aynı biçim)."""
    parcalar = {p["id"]: p["rapor"] for p in rapor.get("parcalar") or []}  # Kod testleri + Erişilebilirlik (belge 56)
    kod = parcalar.get("kod", rapor)
    er = parcalar.get("erisim", rapor if rapor.get("tur") == "erisilebilirlik" else {})
    ux = parcalar.get("ux", rapor if rapor.get("tur") == "kullanilabilirlik" else {})  # belge 58
    return {"coverage": (kod.get("coverage") or {}).get("testEdilebilir"), "uxSkor": (ux.get("ux") or {}).get("skor"),
            "erisimSkor": (er.get("ozet") or {}).get("uyum")}
