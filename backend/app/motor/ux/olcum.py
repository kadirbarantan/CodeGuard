"""Kullanılabilirlik ölçüm kuralları (belge 58): ham ölçümden (sandbox/playwright/ux.py → ux.json) puan ve bulgu adayı.

LLM kullanılmaz; sayılar buradan gelir. UX Yorumcu (Gemini) yalnızca buradaki bulgu adaylarının metnini yazar ve
her bulgu bir adayın kimliğine (`kanit`) bağlı olmak zorundadır.

Okuma deseni (sayfa başına, masaüstü 1440 px ve mobil 390 px ölçümleriyle):
  - Sayfa türü: ilk iki ekranda görsel alanı metin alanından büyükse Z (görsel ağırlıklı), değilse F (metin ağırlıklı).
  - Ortak: logo sol üstte, başlıklar sağa yaslı değil.
  - Z: sayfa başlığı ilk ekranda, ana eylem butonu masaüstünde ve mobilde ilk ekranda.
  - F: başlık ilk ekranda, paragraflar en çok 5 satır, uzun metinde ara başlık, (varsa) ana buton mobilde ilk ekranda.
  Her denetim 0–1 arası bir oran verir; sayfa uyumu ağırlıklı ortalamadır.
Renk (site geneli): palet (en çok 6 renk), doygun renk sayısı, aynı doygun rengin farklı anlamlarda kullanılması
(buton, uyarı, rozet), ana butonun renginin sayfalar arasında tutarlılığı.
UX skoru = desen × 0,6 + renk × 0,4.
"""
from __future__ import annotations

from collections import defaultdict

DESEN_AGIRLIGI, RENK_AGIRLIGI = 0.6, 0.4
EN_COK_SATIR = 5          # F deseninde paragraf en çok kaç satır
ARA_BASLIK_SIKLIGI = 4    # en çok kaç paragrafta bir ara başlık
LOGO_SOL_ORANI = 0.35     # logo merkezi genişliğin bu oranından solda olmalı
UST_SINIR = 150           # logo / menü "üstte" sayılır (px)
YAKIN_RENK = 32           # RGB uzaklığı bundan azsa aynı renk sayılır
DOYGUN = 0.25             # kroma eşiği (gri tonları renk sayılmaz)
PALET_SAYISI = 6

ONEM = {"cta_ilk_ekran": "yuksek", "cta_mobil": "yuksek", "logo_konum": "orta", "baslik_hizasi": "orta",
        "uzun_paragraf": "orta", "renk_anlam": "orta", "baslik_ilk_ekran": "orta", "ara_baslik": "dusuk",
        "renk_sayisi": "dusuk", "cta_renk_tutarliligi": "dusuk"}

# Model yoksa (ya da yanıt vermezse) bulgu metni bu şablonlardan
SABLON = {
    "cta_ilk_ekran": ("Ana eylem butonu ilk ekranda görünmüyor",
                      "Masaüstünde \"{cta}\" butonu ilk ekranın {fark} px altında; kullanıcı kaydırmadan ana eylemi göremiyor.",
                      "Butonu başlığın hemen altına, ilk ekrana al; üstteki büyük görseli küçült."),
    "cta_mobil": ("Ana eylem butonu mobilde ilk ekranın altında",
                  "390 px genişlikte \"{cta}\" butonu ilk ekranın {fark} px altında kalıyor.",
                  "Mobilde butonu üste taşı ya da görseli kısalt."),
    "logo_konum": ("Logo sol üstte değil",
                   "Logo sayfanın {yer} kısmında; göz okumaya sol üstten başlar (Z ve F deseninin başlangıcı).",
                   "Logoyu sol üste, menüyü sağa al."),
    "baslik_hizasi": ("Başlıklar sağa yaslı",
                      "{sayi} başlık sağa yaslı ({ornek}); göz satır başlarını sol kenarda arar, sağa yaslı başlık taramayı zorlaştırır.",
                      "Başlıkları ve fiyat gibi önemli bilgileri sola yasla."),
    "uzun_paragraf": ("Uzun paragraflar taramayı zorlaştırıyor",
                      "{sayi} paragraf {esik} satırı geçiyor (en uzunu {en_uzun} satır); F deseninde göz sol kenardan aşağı kayıp gidiyor.",
                      "Paragrafları 3–4 satırla sınırla, ara başlık ekle."),
    "ara_baslik": ("Uzun metinde ara başlık yok",
                   "{paragraf} paragraflık metinde {baslik} ara başlık var; kullanıcı aradığını hızla bulamıyor.",
                   "Her 3–4 paragrafta bir ara başlık koy."),
    "baslik_ilk_ekran": ("Sayfa başlığı ilk ekranda değil",
                         "Sayfa başlığı (h1) ilk ekranın {fark} px altında.",
                         "Başlığı sayfanın üstüne al."),
    "renk_anlam": ("Aynı renk farklı anlamlarda kullanılıyor",
                   "{renk} hem {roller} için kullanılıyor; kullanıcı rengin ne anlattığını öğrenemiyor.",
                   "Bu rengi yalnızca tek bir anlam (ör. ana eylem) için kullan; uyarı ve rozetlere başka renk ver."),
    "renk_sayisi": ("Çok sayıda vurgu rengi",
                    "Sitede {sayi} ayrı doygun renk var ({renkler}); palet dağınık görünüyor.",
                    "Bir ana renk ve en çok bir vurgu rengiyle sınırla."),
    "cta_renk_tutarliligi": ("Ana buton rengi sayfadan sayfaya değişiyor",
                             "Ana butonlar {sayi} farklı renkte ({renkler}).",
                             "Ana eylem butonları için tek renk kullan."),
}


# ── Renk yardımcıları ───────────────────────────────────────────────────

def _rgb(hex_: str) -> tuple[int, int, int]:
    h = hex_.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _uzaklik(a: str, b: str) -> float:
    return sum((x - y) ** 2 for x, y in zip(_rgb(a), _rgb(b))) ** 0.5


def doygun_mu(hex_: str) -> bool:
    """Renkli mi (gri / siyah / beyaz değil): kroma = (en büyük − en küçük kanal) / 255."""
    r, g, b = _rgb(hex_)
    return (max(r, g, b) - min(r, g, b)) / 255 >= DOYGUN


def _kumele(sayim: dict[str, float]) -> list[dict]:
    """Yakın renkleri birleştirir: [{hex (en çok görülen), pay, uyeler}] (paya göre azalan)."""
    kumeler: list[dict] = []
    for renk, pay in sorted(sayim.items(), key=lambda x: -x[1]):
        for k in kumeler:
            if _uzaklik(k["hex"], renk) < YAKIN_RENK:
                k["pay"] += pay
                k["uyeler"].add(renk)
                break
        else:
            kumeler.append({"hex": renk, "pay": pay, "uyeler": {renk}})
    return sorted(kumeler, key=lambda k: -k["pay"])


def _kume_bul(kumeler: list[dict], renk: str | None) -> dict | None:
    if not renk:
        return None
    return next((k for k in kumeler if renk in k["uyeler"] or _uzaklik(k["hex"], renk) < YAKIN_RENK), None)


# ── Okuma deseni ────────────────────────────────────────────────────────

def _denetim(kimlik: str, oran: float, agirlik: float, **olcum) -> dict:
    return {"kimlik": kimlik, "oran": round(max(0.0, min(1.0, oran)), 3), "agirlik": agirlik, "olcum": olcum}


def _ilk_ekran(oge: dict | None, yukseklik: int) -> tuple[bool, int]:
    if not oge:
        return True, 0
    alt = oge["y"] + oge["h"]
    return alt <= yukseklik, max(0, alt - yukseklik)


def sayfa_denetimleri(sayfa: dict) -> dict:
    """Bir sayfanın okuma deseni denetimleri: {desen: Z|F, uyum (0–100), denetimler: [...]} ya da hata."""
    m, mob = sayfa.get("masaustu") or {}, sayfa.get("mobil") or {}
    if m.get("hata") or not m:
        return {"desen": None, "uyum": None, "denetimler": [], "hata": m.get("hata") or "ölçüm yok"}
    W, H = m["genislik"], m["yukseklik"]
    desen = "Z" if m.get("gorselAlani", 0) > m.get("metinAlani", 0) else "F"
    d: list[dict] = []

    logo = m.get("logo")
    if logo:
        merkez = logo["x"] + logo["w"] / 2
        sol = merkez < W * LOGO_SOL_ORANI and logo["y"] < UST_SINIR
        yer = "sağ üst" if merkez > W * 0.65 else "orta üst" if logo["y"] < UST_SINIR else "alt"
        d.append(_denetim("logo_konum", 1.0 if sol else 0.0, 1, yer=yer, x=logo["x"], y=logo["y"]))

    basliklar = m.get("basliklar") or []
    saga = [b for b in basliklar if b["hiza"] in ("right", "end")
            or (b["hiza"] == "center" and desen == "F" and b["etiket"] != "h1")]
    if basliklar:
        d.append(_denetim("baslik_hizasi", 1 - len(saga) / len(basliklar), 1.5, sayi=len(saga),
                          ornek=", ".join(f"\"{b['metin'][:30]}\"" for b in saga[:3])))

    ilk, fark = _ilk_ekran(m.get("h1"), H)
    if m.get("h1"):
        d.append(_denetim("baslik_ilk_ekran", 1.0 if ilk else 0.0, 1, fark=fark))

    cta, cta_mob = m.get("cta"), mob.get("cta") if not mob.get("hata") else None
    if desen == "Z" and cta:
        ilk, fark = _ilk_ekran(cta, H)
        d.append(_denetim("cta_ilk_ekran", 1.0 if ilk else 0.0, 2, cta=cta["metin"], fark=fark))
    if cta_mob:
        ilk, fark = _ilk_ekran(cta_mob, mob["yukseklik"])
        d.append(_denetim("cta_mobil", 1.0 if ilk else 0.0, 2 if desen == "Z" else 1, cta=cta_mob["metin"], fark=fark))

    if desen == "F":
        paragraflar = m.get("paragraflar") or []
        if paragraflar:
            uzun = [p for p in paragraflar if p["satir"] > EN_COK_SATIR]
            d.append(_denetim("uzun_paragraf", 1 - len(uzun) / len(paragraflar), 2, sayi=len(uzun), esik=EN_COK_SATIR,
                              en_uzun=max(p["satir"] for p in paragraflar)))
        ara = sum(1 for b in basliklar if b["etiket"] in ("h2", "h3"))
        if len(paragraflar) >= 3:
            gereken = len(paragraflar) // ARA_BASLIK_SIKLIGI
            d.append(_denetim("ara_baslik", 1.0 if ara >= max(1, gereken) else ara / max(1, gereken), 1,
                              paragraf=len(paragraflar), baslik=ara))

    toplam = sum(x["agirlik"] for x in d)
    uyum = round(100 * sum(x["oran"] * x["agirlik"] for x in d) / toplam) if toplam else None
    return {"desen": desen, "uyum": uyum, "denetimler": d}


# ── Renk ────────────────────────────────────────────────────────────────

ROL_ADI = {"buton": "buton", "uyarı": "uyarı kutusu", "rozet": "rozet"}


def renk_denetimleri(sayfalar: list[dict]) -> dict:
    arka, metin = defaultdict(float), defaultdict(float)
    roller = defaultdict(set)          # renk → {rol}
    cta_renkleri = []
    for s in sayfalar:
        m = s.get("masaustu") or {}
        if m.get("hata") or not m:
            continue
        toplam_a = sum(m.get("arkaplanlar", {}).values()) or 1
        for r, n in m.get("arkaplanlar", {}).items():
            arka[r] += n / toplam_a
        toplam_m = sum(m.get("metinRenkleri", {}).values()) or 1
        for r, n in m.get("metinRenkleri", {}).items():
            metin[r] += n / toplam_m
        for r in m.get("roller", []):
            if r["rol"] in ROL_ADI and r.get("arka") and doygun_mu(r["arka"]):
                roller[r["arka"]].add(r["rol"])
        if m.get("cta") and m["cta"].get("arka"):
            cta_renkleri.append(m["cta"]["arka"])

    # Palet: arka planlar %75, metin renkleri %25 ağırlıkla
    sayim = defaultdict(float)
    for r, p in arka.items():
        sayim[r] += 0.75 * p
    for r, p in metin.items():
        sayim[r] += 0.25 * p
    kumeler = _kumele(sayim)
    toplam = sum(k["pay"] for k in kumeler) or 1
    palet = []
    arka_kume = _kume_bul(kumeler, max(arka, key=arka.get)) if arka else None
    metin_kume = _kume_bul(kumeler, max(metin, key=metin.get)) if metin else None
    doygunlar = [k for k in kumeler if doygun_mu(k["hex"]) and k["pay"] / toplam >= 0.01]
    for k in kumeler[:PALET_SAYISI]:
        if k is arka_kume:
            ad = "Arka plan"
        elif k is metin_kume:
            ad = "Metin"
        elif doygun_mu(k["hex"]):
            ad = "Ana renk" if doygunlar and k is doygunlar[0] else "Vurgu"
        else:
            ad = "İkincil"
        palet.append({"hex": k["hex"].upper(), "ad": ad, "oran": max(1, round(100 * k["pay"] / toplam))})

    d: list[dict] = []
    n = len(doygunlar)
    d.append(_denetim("renk_sayisi", 1.0 if n <= 3 else 0.6 if n == 4 else 0.3, 1, sayi=n,
                      renkler=", ".join(k["hex"].upper() for k in doygunlar[:6])))
    # Aynı (yakın) doygun renk birden çok anlamda
    rol_kume = defaultdict(set)
    for r, rs in roller.items():
        k = _kume_bul(kumeler, r)
        rol_kume[k["hex"] if k else r] |= rs
    karisik = {r: rs for r, rs in rol_kume.items() if len(rs) >= 2}
    if rol_kume:
        ornek = next(iter(karisik.items()), None)
        d.append(_denetim("renk_anlam", 0.0 if karisik else 1.0, 2,
                          renk=ornek[0].upper() if ornek else None,
                          roller=" hem ".join(ROL_ADI[x] for x in sorted(ornek[1])) if ornek else None))
    if len(cta_renkleri) >= 2:
        farkli = _kumele({r: 1 for r in cta_renkleri})
        d.append(_denetim("cta_renk_tutarliligi", 1.0 if len(farkli) == 1 else 1 / len(farkli), 1,
                          sayi=len(farkli), renkler=", ".join(k["hex"].upper() for k in farkli)))
    t = sum(x["agirlik"] for x in d)
    uyum = round(100 * sum(x["oran"] * x["agirlik"] for x in d) / t) if t else None
    return {"palet": palet, "uyum": uyum, "denetimler": d}


# ── Toplam ve bulgu adayları ────────────────────────────────────────────

def _metin(kimlik: str, olcum: dict) -> tuple[str, str, str]:
    baslik, aciklama, oneri = SABLON[kimlik]
    try:
        aciklama = aciklama.format(**{k: v for k, v in olcum.items() if v is not None})
    except (KeyError, IndexError):
        pass
    return baslik, aciklama, oneri


def degerlendir(ham: dict) -> dict:
    """ux.json → {ux {skor, desen, renk}, sayfalar, palet, adaylar}. adaylar: kanıtlı bulgu adayları (şablon metinli)."""
    sayfalar = [s for s in ham.get("sayfalar", []) if not (s.get("masaustu") or {}).get("hata")]
    sayfa_sonuclari = [(s, sayfa_denetimleri(s)) for s in sayfalar]
    renk = renk_denetimleri(sayfalar)
    uyumlar = [r["uyum"] for _, r in sayfa_sonuclari if r["uyum"] is not None]
    desen = round(sum(uyumlar) / len(uyumlar)) if uyumlar else None
    skor = None
    if desen is not None and renk["uyum"] is not None:
        skor = round(desen * DESEN_AGIRLIGI + renk["uyum"] * RENK_AGIRLIGI)

    # Bulgu adayları: başarısız (oran < 1) her denetim; aynı denetim sayfaların yarısından çoğunda başarısızsa "Genel"
    basarisiz = defaultdict(list)
    for s, r in sayfa_sonuclari:
        for x in r["denetimler"]:
            if x["oran"] < 1:
                basarisiz[x["kimlik"]].append((s["yol"], x))
    adaylar = []
    for kimlik, liste in basarisiz.items():
        if len(liste) > 1 and len(liste) >= len(sayfa_sonuclari) / 2:
            yol, x = "Genel", min(liste, key=lambda i: i[1]["oran"])[1]
            gruplar = [("Genel", x)]
        else:
            gruplar = liste
        for yol, x in gruplar:
            baslik, aciklama, oneri = _metin(kimlik, x["olcum"])
            adaylar.append({"kanit": f"{kimlik}@{yol}", "denetim": kimlik, "sayfa": yol, "onem": ONEM[kimlik],
                            "olcum": x["olcum"], "oran": x["oran"],
                            "baslik": baslik, "aciklama": aciklama, "oneri": oneri})
    for x in renk["denetimler"]:
        if x["oran"] < 1:
            baslik, aciklama, oneri = _metin(x["kimlik"], x["olcum"])
            adaylar.append({"kanit": f"{x['kimlik']}@Genel", "denetim": x["kimlik"], "sayfa": "Genel",
                            "onem": ONEM[x["kimlik"]], "olcum": x["olcum"], "oran": x["oran"],
                            "baslik": baslik, "aciklama": aciklama, "oneri": oneri})
    sira = {"yuksek": 0, "orta": 1, "dusuk": 2}
    adaylar.sort(key=lambda a: (sira[a["onem"]], a["oran"]))

    sayfa_listesi = []
    for s, r in sayfa_sonuclari:
        kotu = [x for x in r["denetimler"] if x["oran"] < 1]
        not_ = ("; ".join(_metin(x["kimlik"], x["olcum"])[0] for x in kotu[:2]) + "."
                if kotu else "Önemli öğeler okuma deseni üzerinde.")
        sayfa_listesi.append({"yol": s["yol"], "desen": r["desen"], "uyum": r["uyum"], "not": not_,
                              "goruntu": (s.get("masaustu") or {}).get("goruntu"),
                              "goruntu_mobil": (s.get("mobil") or {}).get("goruntu"),
                              "denetimler": r["denetimler"]})
    return {"ux": {"skor": skor, "desen": desen, "renk": renk["uyum"]}, "sayfalar": sayfa_listesi,
            "palet": renk["palet"], "renk_denetimleri": renk["denetimler"], "adaylar": adaylar}
