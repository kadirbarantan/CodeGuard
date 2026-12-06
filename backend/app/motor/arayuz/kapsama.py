"""Etkileşim kapsamı (K11; belge 33): testlerin dokunduğu etkileşimli öğeler / sitedeki etkileşimli öğeler.

Öğeler "rol:ad" anahtarıyla tanınır (sandbox/playwright/anahtar.js). Payda: Keşif'in Sayfa Haritası'ndaki öğeler
ile testler sırasında görünen öğeler (giriş yapınca açılan sayfalar, eklenen satırlardaki düğmeler). Pay: testlerde
tıklanan, yazılan ya da seçilen öğeler.

Birçok sayfada tekrarlanan öğeler (üst menü, logo) her sayfada ayrı sayılmaz; "(ortak)" adlı tek bir satırda
toplanır ve herhangi bir sayfada dokunulursa kapsanmış sayılır. Böylece kapsama sayfaya özgü öğelere göre ölçülür.
"""
from __future__ import annotations

ORTAK = "(ortak)"
ROL_ADLARI = {
    "button": "butonu", "link": "bağlantısı", "textbox": "alanı", "searchbox": "arama alanı",
    "combobox": "seçim kutusu", "checkbox": "onay kutusu", "radio": "seçeneği", "slider": "kaydırıcısı",
    "spinbutton": "sayı alanı", "switch": "anahtarı", "tab": "sekmesi", "menuitem": "menü öğesi",
}
DOKUNMA_OLAYLARI = {"click", "input", "change"}


def oge_adi(oge: dict) -> str:
    """'"Hesap oluştur" butonu' gibi, rapordaki "Kapsanmayan" listesi için. Liste satırındaki öğeye
    "(liste satırı)" eklenir: ad ilk görülen satırdan gelir, aynı öğe her satırda vardır."""
    ad = f'"{oge.get("ad") or "adsız"}" {ROL_ADLARI.get(oge.get("rol"), oge.get("rol") or "öğe")}'
    return ad + (" (liste satırı)" if str(oge.get("anahtar", "")).split(":", 1)[-1].startswith("[satır]") else "")


def _ogeler(harita: dict | None, gorunen: list[dict]) -> dict[str, dict[str, dict]]:
    """yol → {anahtar → öğe}: Keşif'in sayfaları (hata ve yönlendirme olmayanlar) + testlerde görünenler."""
    sayfalar: dict[str, dict[str, dict]] = {}
    for sayfa in (harita or {}).get("sayfalar", []):
        if sayfa.get("ogeler") is None:
            continue
        hedef = sayfalar.setdefault(sayfa["yol"], {})
        for oge in sayfa["ogeler"]:
            hedef.setdefault(oge["anahtar"], oge)
    for kayit in gorunen:
        hedef = sayfalar.setdefault(kayit["yol"], {})
        for oge in kayit.get("ogeler") or []:
            if oge.get("anahtar"):
                hedef.setdefault(oge["anahtar"], oge)
    return sayfalar


def etkilesim_kapsami(harita: dict | None, gorunen: list[dict], etkilesimler: list[dict]) -> dict:
    """{"kapsanan", "toplam", "sayfalar": [{yol, kapsanan, toplam, eksik}], "haritada_olmayan"}.
    "sayfalar" sitenin raporundaki "Sayfa bazında etkileşim kapsamı" biçimindedir (frontend UiTestsTab)."""
    sayfalar = _ogeler(harita, gorunen)
    # Sayfaların en az %60'ında (ve en az 3 sayfada) geçen anahtar ortak öğedir
    sayac: dict[str, int] = {}
    for ogeler in sayfalar.values():
        for anahtar in ogeler:
            sayac[anahtar] = sayac.get(anahtar, 0) + 1
    esik = max(3, 0.6 * len(sayfalar))
    ortak = {a for a, n in sayac.items() if n >= esik}

    dokunulan = {(e["yol"], e["anahtar"]) for e in etkilesimler if e.get("olay") in DOKUNMA_OLAYLARI and e.get("anahtar")}
    dokunulan_anahtar = {a for _, a in dokunulan}

    satirlar = []
    ortak_ogeler: dict[str, dict] = {}
    for yol in sorted(sayfalar, key=lambda y: (y != "/", y)):
        ogeler = {a: o for a, o in sayfalar[yol].items() if a not in ortak}
        for a, o in sayfalar[yol].items():
            if a in ortak:
                ortak_ogeler.setdefault(a, o)
        if not ogeler:
            continue
        kapsanan = [a for a in ogeler if (yol, a) in dokunulan]
        satirlar.append({"yol": yol, "kapsanan": len(kapsanan), "toplam": len(ogeler),
                         "eksik": [oge_adi(o) for a, o in ogeler.items() if a not in kapsanan]})
    if ortak_ogeler:
        kapsanan = [a for a in ortak_ogeler if a in dokunulan_anahtar]
        satirlar.append({"yol": ORTAK, "kapsanan": len(kapsanan), "toplam": len(ortak_ogeler),
                         "eksik": [oge_adi(o) for a, o in ortak_ogeler.items() if a not in kapsanan]})
    bilinen = {(y, a) for y, ogeler in sayfalar.items() for a in ogeler}
    return {
        "kapsanan": sum(s["kapsanan"] for s in satirlar),
        "toplam": sum(s["toplam"] for s in satirlar),
        "sayfalar": satirlar,
        "haritada_olmayan": len({(y, a) for y, a in dokunulan if (y, a) not in bilinen and a not in ortak}),
    }
