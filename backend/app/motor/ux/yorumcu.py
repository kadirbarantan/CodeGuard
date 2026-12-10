"""UX Yorumcu (belge 58): ölçülmüş bulgu adaylarının metnini ekran görüntülerine bakarak yazan LLM ajanı.

Yorumcu puan vermez, bulgu uyduramaz: her bulgu `olcum.degerlendir`'in bir adayına (`kanit`) bağlı olmak zorunda;
bağsız bulgular atılır, modelin atladığı adaylar şablon metinle rapora girer. Model yanıt vermezse (kota, sunucu
hatası) bütün bulgular şablon metinle verilir ve rapor `eksik` / `uyari` ile işaretlenir.
"""
from __future__ import annotations

import json
from pathlib import Path

from app.motor.llm import Arac, LLMHatasi, LLMIstemcisi

AJAN = "UX Yorumcu"
EN_FAZLA_GORSEL = 6
ONEMLER = ("yuksek", "orta", "dusuk")

SISTEM = """Sen bir kullanılabilirlik (UX) uzmanısın. Bir web sitesinin sayfaları kural tabanlı bir araçla ölçüldü;
ölçümün bulduğu sorunlar (bulgu adayları) ve sayfaların ilk ekran görüntüleri sana veriliyor.

Görevin yalnızca metin yazmak:
- Her aday için kullanıcıya gösterilecek kısa bir başlık, somut bir açıklama (ölçülen değerleri ve ekran görüntüsünde
  gördüğünü kullan; neyin nerede olduğunu söyle) ve uygulanabilir bir öneri yaz. Önem derecesini (yuksek / orta / dusuk)
  ekran görüntüsünde gördüğüne göre bir basamak değiştirebilirsin; değiştirirsen nedenini açıklamada söyle.
- Her bulgunun `evidence` alanına adayın kimliğini (kanit) AYNEN yaz. Adayı olmayan yeni bir bulgu YAZMA; ölçülmemiş bir
  sorunu ekran görüntüsünde görsen bile ekleme (bu tür bulgular atılır).
- Ölçüm aday yanlış görünüyorsa (ör. ölçülen öğe aslında ana buton değil) o adayın `dismiss` alanını true yap ve
  nedenini `description`'a yaz.
- Her sayfa için bir cümlelik okuma deseni notu (page_notes) ve palet için bir-iki cümlelik renk notu (color_note) yaz.
- Türkçe, sade ve kısa yaz; puan ya da yüzde uydurma.
Sonucu save_ux_findings aracıyla kaydet."""

ARAC = Arac(
    ad="save_ux_findings",
    aciklama="Kullanılabilirlik bulgularının metnini, sayfa notlarını ve renk notunu kaydeder.",
    parametreler={
        "type": "object",
        "properties": {
            "findings": {"type": "array", "items": {"type": "object", "properties": {
                "evidence": {"type": "string", "description": "Bulgu adayının kimliği (kanit), aynen."},
                "title": {"type": "string"}, "description": {"type": "string"}, "suggestion": {"type": "string"},
                "severity": {"type": "string", "enum": list(ONEMLER)},
                "dismiss": {"type": "boolean", "description": "Ölçüm yanlışsa true."},
            }, "required": ["evidence", "title", "description", "suggestion", "severity"]}},
            "page_notes": {"type": "array", "items": {"type": "object", "properties": {
                "path": {"type": "string"}, "note": {"type": "string"}}, "required": ["path", "note"]}},
            "color_note": {"type": "string"},
        },
        "required": ["findings", "page_notes", "color_note"],
    },
)


def _metin(deger, en_fazla: int) -> str:
    return " ".join(str(deger or "").split())[:en_fazla]


def _gorseller(degerlendirme: dict, klasor: Path) -> tuple[list[bytes], list[str]]:
    """Adayı olan sayfaların önce masaüstü, mobil adayı varsa mobil görüntüsü; sonra diğer sayfalar."""
    adayli = {a["sayfa"] for a in degerlendirme["adaylar"]}
    mobil = {a["sayfa"] for a in degerlendirme["adaylar"] if a["denetim"] == "cta_mobil"}
    sira = sorted(degerlendirme["sayfalar"], key=lambda s: (s["yol"] not in adayli, s["yol"]))
    dosyalar, etiketler = [], []
    for s in sira:
        if s.get("goruntu"):
            dosyalar.append((klasor / s["goruntu"], f"{s['yol']} (masaüstü, 1440 px)"))
        if s["yol"] in mobil and s.get("goruntu_mobil"):
            dosyalar.append((klasor / s["goruntu_mobil"], f"{s['yol']} (mobil, 390 px)"))
    veriler = []
    for yol, etiket in dosyalar[:EN_FAZLA_GORSEL]:
        if yol.is_file():
            veriler.append(yol.read_bytes())
            etiketler.append(etiket)
    return veriler, etiketler


def mesaj(degerlendirme: dict, etiketler: list[str]) -> str:
    adaylar = [{"kanit": a["kanit"], "sayfa": a["sayfa"], "onem": a["onem"], "olcum": a["olcum"],
                "taslak_baslik": a["baslik"], "taslak_aciklama": a["aciklama"]} for a in degerlendirme["adaylar"]]
    sayfalar = [{"yol": s["yol"], "desen": s["desen"], "uyum": s["uyum"]} for s in degerlendirme["sayfalar"]]
    return (f"Ölçüm sonucu: UX skoru {degerlendirme['ux']['skor']}, okuma deseni %{degerlendirme['ux']['desen']}, "
            f"renk uyumu %{degerlendirme['ux']['renk']}.\n\n"
            f"Sayfalar: {json.dumps(sayfalar, ensure_ascii=False)}\n\n"
            f"Palet: {json.dumps(degerlendirme['palet'], ensure_ascii=False)}\n\n"
            f"Bulgu adayları ({len(adaylar)}): {json.dumps(adaylar, ensure_ascii=False, indent=1)}\n\n"
            f"Ekran görüntüleri sırayla: {'; '.join(etiketler) or 'yok'}.")


def yorumla(llm: LLMIstemcisi | None, degerlendirme: dict, klasor: Path) -> dict:
    """Bulguları, sayfa notlarını ve renk notunu döndürür:
    {bulgular, sayfa_notlari, renk_notu, model: bool, eksik: bool, uyari, atilan: int, elenen: [kanit]}."""
    adaylar = {a["kanit"]: a for a in degerlendirme["adaylar"]}
    sablon = [{"onem": a["onem"], "baslik": a["baslik"], "sayfa": a["sayfa"], "aciklama": a["aciklama"],
               "oneri": a["oneri"], "kanit": a["kanit"]} for a in degerlendirme["adaylar"]]
    sonuc = {"bulgular": sablon, "sayfa_notlari": {}, "renk_notu": None, "model": False, "eksik": False,
             "uyari": None, "atilan": 0, "elenen": []}
    if llm is None:
        return sonuc
    gorseller, etiketler = _gorseller(degerlendirme, klasor)
    try:
        konusma = llm.konusma(AJAN, SISTEM, [ARAC], tur=1)
        yanit = konusma.gonder(mesaj(degerlendirme, etiketler), zorunlu=["save_ux_findings"], gorseller=gorseller or None)
    except LLMHatasi as hata:
        sonuc.update(eksik=True, uyari=f"UX Yorumcu yanıt vermediği için bulgular ölçüm şablonlarıyla yazıldı ({hata}).")
        return sonuc
    cagri = next((c for c in yanit.arac_cagrilari if c.ad == "save_ux_findings"), None)
    if cagri is None:
        return sonuc
    a = cagri.argumanlar
    yazilan, bulgular = {}, []
    for oge in a.get("findings") or []:
        if not isinstance(oge, dict):
            continue
        kanit = str(oge.get("evidence", "")).strip()
        if kanit not in adaylar:
            sonuc["atilan"] += 1  # ölçümle desteklenmeyen bulgu
            continue
        if oge.get("dismiss") is True:
            sonuc["elenen"].append(kanit)
        yazilan[kanit] = oge
    for kanit, aday in adaylar.items():
        oge = yazilan.get(kanit)
        if oge is None:  # model atladı: şablon
            bulgular.append(next(b for b in sablon if b["kanit"] == kanit))
            continue
        onem = oge.get("severity") if oge.get("severity") in ONEMLER else aday["onem"]
        bulgular.append({"onem": onem, "baslik": _metin(oge.get("title"), 90) or aday["baslik"], "sayfa": aday["sayfa"],
                         "aciklama": _metin(oge.get("description"), 450) or aday["aciklama"],
                         "oneri": _metin(oge.get("suggestion"), 300) or aday["oneri"], "kanit": kanit,
                         "elendi": oge.get("dismiss") is True})
    sira = {"yuksek": 0, "orta": 1, "dusuk": 2}
    bulgular.sort(key=lambda b: (b.get("elendi", False), sira[b["onem"]]))
    yollar = {s["yol"] for s in degerlendirme["sayfalar"]}
    notlar = {}
    for oge in a.get("page_notes") or []:
        if isinstance(oge, dict) and (yol := str(oge.get("path", "")).strip()) in yollar and (n := _metin(oge.get("note"), 250)):
            notlar[yol] = n
    sonuc.update(bulgular=bulgular, sayfa_notlari=notlar, renk_notu=_metin(a.get("color_note"), 400) or None, model=True)
    return sonuc


def sahte_yanit(sistem, gecmis, araclar):
    """AJAN_LLM=sahte: adayları şablon metinle kaydeden yanıt (her sitede çalışır; Gemini'siz uçtan uca deneme)."""
    from app.motor.llm import AracCagrisi, Yanit
    metin = next((g.get("metin", "") for g in reversed(gecmis) if isinstance(g, dict) and g.get("rol") == "kullanici"), "")
    try:
        adaylar = json.loads(metin.split("Bulgu adayları (", 1)[1].split("): ", 1)[1].split("\n\nEkran görüntüleri", 1)[0])
    except (IndexError, json.JSONDecodeError):
        adaylar = []
    bulgular = [{"evidence": x["kanit"], "title": x["taslak_baslik"], "description": x["taslak_aciklama"],
                 "suggestion": "", "severity": x["onem"]} for x in adaylar]
    bulgular.append({"evidence": "uydurma@/", "title": "Ölçülmemiş bulgu", "description": "Atılmalı.",
                     "suggestion": "", "severity": "dusuk"})  # bağsız bulgunun atıldığını göstermek için
    return Yanit(arac_cagrilari=[AracCagrisi("save_ux_findings", {
        "findings": bulgular, "page_notes": [], "color_note": "Sahte model: renk notu ölçümden."})])
