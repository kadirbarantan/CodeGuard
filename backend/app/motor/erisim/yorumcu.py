"""Erişilebilirlik Yorumcu (2. aşama, belge 61): kurallarla ölçülemeyen iki şeyi Gemini'ye sorar; tek istek.

1. Görme simülasyonu: ilk sayfaların normal ve filtreli (renk körlükleri, renk görmeme, bulanık) ilk ekran görüntüleri
   karşılaştırılır; yalnızca renkle verilen bilgi kayboluyor mu, okunmaz hâle gelen metin var mı.
2. Anlam: alt metin görseli anlatıyor mu (görselin kırpılmış hâli de gider), bağlantı / düğme / etiket / başlık metni
   tek başına anlaşılıyor mu.

Kurallar: her anlam bulgusu taramanın topladığı bir öğeye (sayfa + seçici) bağlı olmak zorunda, bağsızlar atılır;
bulgular "Yapay zekâ" yöntemiyle, en fazla "orta" önemle ve "elle doğrulanmalı" notuyla rapora girer. Model yanıt
vermezse (anahtar yok, kota, sunucu hatası) 1. aşama raporu olduğu gibi kalır, rapora not düşülür.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from app.motor.llm import Arac, LLMHatasi, LLMIstemcisi

AJAN = "Erişilebilirlik Yorumcu"
SIM_ADLARI = {  # frontend mock/erisimReport.js simulasyon satırlarıyla aynı adlar
    "doteranopi": ("Döteranopi", "Yeşil körlüğü (en yaygın)"),
    "protanopi": ("Protanopi", "Kırmızı körlüğü"),
    "tritanopi": ("Tritanopi", "Mavi-sarı körlüğü"),
    "akromatopsi": ("Akromatopsi", "Renk görmeme"),
    "bulanik": ("Bulanık görme", "Az görme"),
}
TURLER = {  # anlam bulgusu türü → (WCAG, grup, başlık)
    "alt": ("1.1.1", "gorme", "Alt metin görseli anlatmıyor"),
    "link": ("2.4.4", "gorme", "Bağlantı metni amacını anlatmıyor"),
    "button": ("4.1.2", "gorme", "Düğme metni ne yaptığını anlatmıyor"),
    "label": ("2.4.6", "bilissel", "Form etiketi belirsiz"),
    "heading": ("2.4.6", "bilissel", "Başlık içeriği anlatmıyor"),
    "color": ("1.4.1", "azgorme", "Bilgi yalnızca renkle veriliyor"),
}
YONTEM_ANLAM, YONTEM_SIM = "Yapay zekâ (anlam)", "Görme simülasyonu"
NOT = " (Yapay zekâ bulgusu; elle doğrulanmalı.)"

SISTEM = """Sen bir web erişilebilirliği (WCAG 2.2) uzmanısın. Kural tabanlı bir tarayıcı siteyi zaten denetledi;
senden yalnızca kuralların ölçemediği iki şey isteniyor.

1) Görme simülasyonu: bazı sayfaların ilk ekranı önce normal, sonra döteranopi, protanopi, tritanopi, akromatopsi
   (renk görmeme) ve bulanık görme filtreleriyle verildi. Her filtre için normal görüntüyle karşılaştır: yalnızca renkle
   verilen bir bilgi (durum noktası, renkli rozet, kırmızı/yeşil ayrımı, renkle seçili sekme…) kayboluyor mu, okunmaz
   hâle gelen metin ya da düğme var mı? Her filtre için TEK bir sonuç yaz (sorun / temiz) ve somut bulguyu söyle
   (hangi sayfa, hangi öğe). Emin değilsen "temiz" de.
2) Anlam: sayfalardan toplanan görseller (alt metinleri ve kırpılmış görüntüleri), bağlantılar, düğmeler, başlıklar ve
   form etiketleri JSON olarak verildi. Yalnızca GERÇEKTEN sorunlu olanları yaz:
   - alt: alt metin görseli anlatmıyor ("görsel", "resim", dosya adı, görselle ilgisiz metin). Süs görsel alt="" ise sorun değil.
     Alt metni hiç olmayan görseller zaten raporlandı, onları YAZMA.
   - link: bağlantı metni tek başına amacını söylemiyor ("buraya tıklayın", "daha fazla", "tıkla"), bağlamıyla da anlaşılmıyor.
   - button: düğme metni ne yaptığını söylemiyor ("Tamam", "İleri" gibi bağlamsız ya da yanıltıcı).
   - label: form alanının etiketi ne girileceğini söylemiyor ("Alan 1", "Metin").
   - heading: başlık bölümün içeriğini anlatmıyor.
   - color: yalnızca renkle verilen bilgi (simülasyonda gördüysen); element alanına sayfadaki öğenin kısa tarifini yaz.
   Her bulguda page ve element alanlarına verideki sayfa yolunu ve seçiciyi AYNEN yaz (color hariç).
   Verilerde olmayan bir öğe uydurma; sorun yoksa boş liste dön.
Türkçe, kısa ve somut yaz. Sonucu save_a11y_review aracıyla kaydet."""

ARAC = Arac(
    ad="save_a11y_review",
    aciklama="Görme simülasyonu sonuçlarını ve anlam bulgularını kaydeder.",
    parametreler={
        "type": "object",
        "properties": {
            "simulations": {"type": "array", "items": {"type": "object", "properties": {
                "type": {"type": "string", "enum": list(SIM_ADLARI)},
                "result": {"type": "string", "enum": ["sorun", "temiz"]},
                "finding": {"type": "string"}}, "required": ["type", "result", "finding"]}},
            "issues": {"type": "array", "items": {"type": "object", "properties": {
                "kind": {"type": "string", "enum": list(TURLER)},
                "page": {"type": "string"}, "element": {"type": "string"},
                "text": {"type": "string", "description": "Sorunlu metin (alt metin, bağlantı metni…), aynen."},
                "problem": {"type": "string"}, "suggestion": {"type": "string"},
                "severity": {"type": "string", "enum": ["orta", "dusuk"]}},
                "required": ["kind", "page", "element", "problem", "suggestion", "severity"]}},
        },
        "required": ["simulations", "issues"],
    },
)


def _metin(deger, en_fazla: int) -> str:
    return " ".join(str(deger or "").split())[:en_fazla]


def girdiler(ham: dict, klasor: Path) -> tuple[str, list[bytes], dict]:
    """Model mesajı, görseller (sırayla) ve doğrulama için sayfa → seçiciler."""
    gorseller, etiketler, veri, seciciler, sim_sayfalar = [], [], [], {}, []
    for s in ham.get("sayfalar") or []:
        sim = s.get("simulasyon") or {}
        for ad, dosya in (sim.get("dosyalar") or {}).items():
            yol = Path(klasor) / dosya
            if yol.is_file():
                gorseller.append(yol.read_bytes())
                etiketler.append(f"{s['yol']} — {ad}")
                if s["yol"] not in sim_sayfalar:
                    sim_sayfalar.append(s["yol"])
    for s in ham.get("sayfalar") or []:
        a = s.get("anlam") or {}
        if not a or "hata" in a:
            continue
        sec = seciciler.setdefault(s["yol"], set())
        for anahtar in ("gorseller", "baglantilar", "dugmeler", "alanlar"):
            for o in a.get(anahtar) or []:
                sec.add(o.get("secici"))
        for g in a.get("gorseller") or []:
            if g.get("kirpim") and (Path(klasor) / g["kirpim"]).is_file():
                gorseller.append((Path(klasor) / g["kirpim"]).read_bytes())
                etiketler.append(f"{s['yol']} — görsel {g['secici']} (alt: {g.get('alt')!r})")
        veri.append({"sayfa": s["yol"], "baslik": a.get("baslik"),
                     **{k: a.get(k) for k in ("gorseller", "baglantilar", "dugmeler", "basliklar", "alanlar")}})
    mesaj = (f"Simülasyon görüntüsü alınan sayfalar: {', '.join(sim_sayfalar) or 'yok'}.\n\n"
             f"Toplanan öğeler (sayfa başına): {json.dumps(veri, ensure_ascii=False)}\n\n"
             f"Ekran görüntüleri sırayla: {'; '.join(etiketler) or 'yok'}.")
    return mesaj, gorseller, {"seciciler": seciciler, "sim_sayfalar": sim_sayfalar}


def yorumla(llm: LLMIstemcisi | None, ham: dict, klasor: Path) -> dict:
    """{simulasyon: [...]|None, ihlaller: [...], test_edilen: set, model: bool, eksik: bool, uyari, atilan: int}."""
    sonuc = {"simulasyon": None, "ihlaller": [], "test_edilen": set(), "model": False, "eksik": False,
             "uyari": None, "atilan": 0}
    if llm is None:
        sonuc["uyari"] = ("Görme simülasyonu ve anlam denetimi (alt metin, bağlantı metni) yapılmadı: sunucuda Gemini "
                          "anahtarı yok. Kurala dayalı denetimler tam.")
        return sonuc
    mesaj, gorseller, dogrulama = girdiler(ham, klasor)
    try:
        konusma = llm.konusma(AJAN, SISTEM, [ARAC], tur=1)
        yanit = konusma.gonder(mesaj, zorunlu=["save_a11y_review"], gorseller=gorseller or None)
    except LLMHatasi as hata:
        sonuc.update(eksik=True, uyari=f"Erişilebilirlik Yorumcu yanıt vermediği için görme simülasyonu ve anlam "
                                       f"denetimi yapılamadı ({hata}). Kurala dayalı denetimler tam.")
        return sonuc
    cagri = next((c for c in yanit.arac_cagrilari if c.ad == "save_a11y_review"), None)
    if cagri is None:
        sonuc.update(eksik=True, uyari="Erişilebilirlik Yorumcu sonuç döndürmedi; görme simülasyonu ve anlam denetimi eksik.")
        return sonuc
    a = cagri.argumanlar
    sonuc["model"] = True
    sonuc["test_edilen"] = {"1.1.1", "2.4.4", "2.4.6"} | ({"1.4.1"} if dogrulama["sim_sayfalar"] else set())

    # 1) Simülasyon: filtre başına bir satır
    if dogrulama["sim_sayfalar"]:
        gelen = {o.get("type"): o for o in a.get("simulations") or [] if isinstance(o, dict)}
        satirlar = []
        for kod, (ad, aciklama) in SIM_ADLARI.items():
            o = gelen.get(kod) or {}
            sorun = o.get("result") == "sorun"
            satirlar.append({"ad": ad, "aciklama": aciklama, "sonuc": "sorun" if sorun else "temiz",
                             "bulgu": _metin(o.get("finding"), 300) or ("Anlam kaybı bulunmadı." if not sorun else "")})
        sonuc["simulasyon"] = satirlar

    # 2) Anlam bulguları: taramanın topladığı öğelere bağlı olmalı (renk hariç)
    gorulen = set()
    for o in a.get("issues") or []:
        if not isinstance(o, dict) or o.get("kind") not in TURLER:
            continue
        tur, yol, oge = o["kind"], str(o.get("page", "")).strip(), str(o.get("element", "")).strip()
        if tur == "color":
            if yol not in dogrulama["sim_sayfalar"]:
                sonuc["atilan"] += 1
                continue
        elif oge not in dogrulama["seciciler"].get(yol, set()):
            sonuc["atilan"] += 1  # uydurma ya da yanlış öğe
            continue
        if (tur, yol, oge) in gorulen:
            continue
        gorulen.add((tur, yol, oge))
        wcag, grup, baslik = TURLER[tur]
        metin = _metin(o.get("text"), 80)
        sonuc["ihlaller"].append({
            "onem": "orta" if o.get("severity") == "orta" else "dusuk", "wcag": wcag, "baslik": baslik, "grup": grup,
            "yontem": YONTEM_SIM if tur == "color" else YONTEM_ANLAM, "sayfa": yol, "adet": 1,
            "oge": oge + (f" (\"{metin}\")" if metin else ""),
            "aciklama": (_metin(o.get("problem"), 400) or baslik) + NOT,
            "oneri": _metin(o.get("suggestion"), 300) or "Metni öğenin amacını anlatacak biçimde değiştir.",
            "kaynak_html": metin,
        })
    return sonuc


def sahte_yanit(sistem, gecmis, araclar):
    """AJAN_LLM=sahte: verideki bariz anlamsız metinleri (görsel/resim alt metni, "tıklayın", "Alan N") bulan yanıt."""
    from app.motor.llm import AracCagrisi, Yanit
    metin = next((g.get("metin", "") for g in reversed(gecmis) if isinstance(g, dict) and g.get("rol") == "kullanici"), "")
    try:
        veri = json.loads(metin.split("Toplanan öğeler (sayfa başına): ", 1)[1].split("\n\nEkran görüntüleri", 1)[0])
    except (IndexError, json.JSONDecodeError):
        veri = []
    sorunlar = []
    for s in veri:
        for g in s.get("gorseller") or []:
            if (g.get("alt") or "").strip().lower() in ("görsel", "resim", "image", "foto"):
                sorunlar.append({"kind": "alt", "page": s["sayfa"], "element": g["secici"], "text": g["alt"],
                                 "problem": "Alt metin görseli anlatmıyor.", "suggestion": "Görselde ne olduğunu yaz.",
                                 "severity": "orta"})
        for b in s.get("baglantilar") or []:
            if re.search(r"tıkla|daha fazla|buraya", b.get("ad") or "", re.I):
                sorunlar.append({"kind": "link", "page": s["sayfa"], "element": b["secici"], "text": b["ad"],
                                 "problem": "Bağlantı metni amacını söylemiyor.", "suggestion": "Hedefi anlatan metin yaz.",
                                 "severity": "orta"})
        for f in s.get("alanlar") or []:
            if re.fullmatch(r"alan\s*\d+", (f.get("etiket") or "").strip(), re.I):
                sorunlar.append({"kind": "label", "page": s["sayfa"], "element": f["secici"], "text": f["etiket"],
                                 "problem": "Etiket ne girileceğini söylemiyor.", "suggestion": "Alanın amacını yaz.",
                                 "severity": "dusuk"})
    sorunlar.append({"kind": "link", "page": "/", "element": "a.uydurma", "text": "x", "problem": "uydurma",
                     "suggestion": "", "severity": "dusuk"})  # bağsız bulgunun atıldığını göstermek için
    return Yanit(arac_cagrilari=[AracCagrisi("save_a11y_review", {
        "simulations": [{"type": k, "result": "temiz", "finding": "Sahte model: görüntü incelenmedi."} for k in SIM_ADLARI],
        "issues": sorunlar})])
