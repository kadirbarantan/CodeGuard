"""Standardizasyon Katmanı, kod kolu (devamı): kapsama + Kod Haritası → ajana anlamlı geri bildirim (K4 "Doğrula").

Sandbox yalnızca "satır 42 ve 43 çalışmadı" der. Bu modül onu Kod Haritası'yla birleştirir:
"list_posts: satır 42'deki `except ValueError as hata` hiç tetiklenmedi; bu yol 400 döndürüyor".
Ajan bir sonraki turda neyi test etmesi gerektiğini buradan anlar (K6, CoverUp tarzı geri besleme).

Girdiler:
- harita: app.analiz.kod_haritasi.harita_cikar(...)
- ozet:   app.analiz.standart.ozetle(cikti_klasoru) → {"testler": ..., "kapsama": ...}

Dil farkı: Python'da coverage.py gidilmeyen yolun hedef satırını verir (missing-branches). JS'te istanbul hangi
yolun denenmediğini verir ("yollar": if'in doğru/yanlış yolu, `?:`'in iki tarafı, `&&`/`||`/`??`'nın kısa devresi,
switch'in case'i, varsayılan parametre). Koşullar dilin yazılışıyla gösterilir: Python `if x > 0`, JS `if (x > 0)`.
"""
from __future__ import annotations

# ── Türkçe sayı ekleri ("satır 42'deki", "satır 60'taki") ───────────────

_BIRLER = ["", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]
_ONLAR = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"]
_INCE = set("eiöü")
_KALIN = set("aıou")
_SERT = set("fstkçşhp")


def _okunus_son_kelime(n: int) -> str:
    if n % 10:
        return _BIRLER[n % 10]
    if n % 100:
        return _ONLAR[(n % 100) // 10]
    if n % 1000:
        return "yüz"
    return "bin"


def deki(n: int) -> str:
    """42 → "42'deki", 60 → "60'taki", 13 → "13'teki" (sayının okunuşuna göre ünlü ve ünsüz uyumu)."""
    kelime = _okunus_son_kelime(abs(n)) or "sıfır"
    son_unlu = next((h for h in reversed(kelime) if h in _INCE | _KALIN), "e")
    unsuz = "t" if kelime[-1] in _SERT else "d"
    unlu = "e" if son_unlu in _INCE else "a"
    return f"{n}'{unsuz}{unlu}ki"


def _satirlar_metni(satirlar: list[int]) -> str:
    """[42, 43, 44, 50] → "42-44, 50"."""
    parcalar, sirali = [], sorted(set(satirlar))
    i = 0
    while i < len(sirali):
        j = i
        while j + 1 < len(sirali) and sirali[j + 1] == sirali[j] + 1:
            j += 1
        parcalar.append(str(sirali[i]) if i == j else f"{sirali[i]}-{sirali[j]}")
        i = j + 1
    return ", ".join(parcalar)


def _icinde(satir: int, aralik: list[int] | None) -> bool:
    return bool(aralik) and aralik[0] <= satir <= aralik[1]


# ── Eşleştirme ───────────────────────────────────────────────────────────

def _hedefler(gidilmeyen: str) -> list[int]:
    hedefler = []
    for parca in (gidilmeyen or "").split(","):
        try:
            hedefler.append(int(parca.strip()))
        except ValueError:
            continue
    return hedefler


def _kosul(dal: dict, js: bool = False) -> str:
    """Koşulun koddaki yazılışı: Python `if x > 0`, JS `if (x > 0)`, `x ? … : …`, `catch (e)`."""
    tur, kosul = dal["tur"], dal["kosul"]
    if not js:
        return f"`{tur} {kosul}`"
    if tur == "catch":
        return "`catch`" if kosul == "tüm hatalar" else f"`catch ({kosul})`"
    if tur in ("if", "else if", "while", "for"):
        return f"`{tur} ({kosul})`"
    if tur == "do-while":
        return f"`do … while ({kosul})`"
    if tur == "?:":
        return f"`{kosul} ? … : …`"
    if tur == "case":
        return "`default`" if kosul == "default" else f"`case {kosul}`"
    return f"`{tur} {kosul}`"


_KOSULLAR = ("if", "elif", "else if", "?:")
_DONGULER = ("for", "while", "do-while")
_HATA_YAKALAMA = ("except", "catch")


def _hata_notu(birim: dict, satirlar: set[int]) -> str:
    ozetler = [y["ozet"] for y in birim.get("hata_yollari", []) if y["satir"] in satirlar]
    return f" Bu yol şunu döndürüyor/fırlatıyor: {'; '.join(ozetler)}." if ozetler else ""


def _eksik_dal_cumlesi(birim: dict, dal: dict | None, satir: int, hedef: int, tuketilen: set[int], js: bool = False) -> str:
    """coverage'ın "gidilmeyen dal" bilgisini cümleye çevirir. hedef < 0: fonksiyondan çıkış."""
    if hedef < 0:
        hedef_metni = "fonksiyondan çıkış"
    elif tuketilen:
        hedef_metni = f"satır {_satirlar_metni(sorted(tuketilen))}"
    elif any(d["satir"] == hedef and d["tur"] in _DONGULER for d in birim.get("dallar", [])):
        hedef_metni = f"döngünün sonraki adıma geçmesi, satır {hedef}"
    else:
        hedef_metni = f"satır {hedef}"
    if dal is None:
        return f"Satır {deki(satir)} karar noktasından {hedef_metni} yoluna hiç gidilmedi."
    kosul = _kosul(dal, js)
    dogru_yol = hedef > 0 and _icinde(hedef, dal["govde"])
    if dal["tur"] in _KOSULLAR:
        if dogru_yol:
            return f"Satır {deki(satir)} {kosul} koşulu hiç doğru olmadı; o yol ({hedef_metni}) denenmedi.{_hata_notu(birim, tuketilen)}"
        return f"Satır {deki(satir)} {kosul} koşulu hiç yanlış olmadı; koşulun yanlış olduğu yol ({hedef_metni}) denenmedi.{_hata_notu(birim, tuketilen)}"
    if dal["tur"] in _DONGULER:
        if dogru_yol:
            return f"Satır {deki(satir)} {kosul} döngüsüne hiç girilmedi; gövdenin çalıştığı durum denenmedi."
        return (f"Satır {deki(satir)} {kosul} döngüsü hiç olağan şekilde bitmedi; her seferinde döngünün içinden çıkıldı. "
                f"Döngünün sonuna gelinen durum (ör. boş koleksiyon ya da aranan bulunamadığında, {hedef_metni}) denenmedi.")
    return f"Satır {deki(satir)} {kosul} noktasından {hedef_metni} yoluna hiç gidilmedi."


def _tuket(kalan: set[int], aralik: list[int] | None) -> set[int]:
    """Aralıktaki çalışmamış satırları kalan kümesinden alır (bu yola ait satırlar)."""
    if not aralik:
        return set()
    alinan = {s for s in kalan if aralik[0] <= s <= aralik[1]}
    kalan -= alinan
    return alinan


def _js_yol_maddesi(birim: dict, satir: int, yol: dict, kalan: set[int]) -> dict:
    """istanbul'un denenmeyen bir yolunu (standart.istanbul_yollari) cümleye çevirir; yola ait çalışmamış satırları alır."""
    tur, sira = yol.get("tur"), yol.get("sira", 0)
    dallar = birim.get("dallar", [])
    madde = {"tur": "dal", "satir": satir, "dal_turu": tur, "satirlar": []}
    tuketilen: set[int] = set()
    if tur == "if":
        dal = next((d for d in dallar if d["satir"] == satir and d["tur"] in ("if", "else if")), None)
        kosul = _kosul(dal, True) if dal else "`if`"
        madde["dal_turu"] = dal["tur"] if dal else "if"
        if sira == 0:
            tuketilen = _tuket(kalan, dal["govde"]) if dal else set()
            yer = f" ({'satır ' + _satirlar_metni(sorted(tuketilen))})" if tuketilen else ""
            aciklama = f"Satır {deki(satir)} {kosul} koşulu hiç doğru olmadı; o yol{yer} denenmedi."
        else:
            tuketilen = _tuket(kalan, dal.get("degilse")) if dal else set()
            if tuketilen:
                yer = f"else bloğu, satır {_satirlar_metni(sorted(tuketilen))}"
            elif yol.get("satir"):
                yer = f"satır {yol['satir']}"
            else:
                yer = "if bloğunun atlandığı durum"
            aciklama = f"Satır {deki(satir)} {kosul} koşulu hiç yanlış olmadı; koşulun yanlış olduğu yol ({yer}) denenmedi."
        aciklama += _hata_notu(birim, tuketilen)
    elif tur == "cond-expr":
        dal = next((d for d in dallar if d["satir"] == satir and d["tur"] == "?:"), None)
        ifade = f"`{yol['ifade']}`" if yol.get("ifade") else (_kosul(dal, True) if dal else "`?:`")
        taraf = f" (`{yol['metin']}`)" if yol.get("metin") else ""
        if sira == 0:
            aciklama = f"Satır {deki(satir)} {ifade} ifadesinde koşul hiç doğru olmadı; `?` sonrası{taraf} hiç seçilmedi."
        else:
            aciklama = f"Satır {deki(satir)} {ifade} ifadesinde koşul hiç yanlış olmadı; `:` sonrası{taraf} hiç seçilmedi."
    elif tur in ("binary-expr", "logical-assignment"):
        ifade = f" `{yol['ifade']}`" if yol.get("ifade") else " mantıksal"
        parca = f"`{yol['metin']}` kısmı" if yol.get("metin") else f"{sira + 1}. kısmı"
        aciklama = (f"Satır {deki(satir)}{ifade} ifadesinde {parca} hiç değerlendirilmedi (kısa devre): önündeki kısım "
                    "her seferinde sonucu belirledi.")
    elif tur == "switch":
        case_satiri = yol.get("satir") or satir
        dal = next((d for d in dallar if d["satir"] == case_satiri and d["tur"] == "case"), None)
        tuketilen = _tuket(kalan, dal["govde"]) if dal else set()
        etiket = _kosul(dal, True) if dal else (f"`{yol['metin'].split(':')[0]}`" if yol.get("metin") else "bir case")
        yer = f" (satır {_satirlar_metni(sorted(tuketilen))} çalışmadı)" if tuketilen else ""
        aciklama = f"Satır {deki(case_satiri)} {etiket} hiç eşleşmedi{yer}.{_hata_notu(birim, tuketilen)}"
        madde["satir"] = case_satiri
    elif tur == "default-arg":
        deger = f" (`{yol['metin']}`)" if yol.get("metin") else ""
        aciklama = (f"Satır {deki(satir)} varsayılan parametre değeri{deger} hiç kullanılmadı; o parametre verilmeden "
                    "yapılan çağrı denenmedi.")
    else:
        aciklama = f"Satır {deki(satir)} karar noktasının {sira + 1}. yolu ({yol.get('toplam', '?')} yoldan) hiç denenmedi."
    madde["satirlar"] = sorted(tuketilen)
    madde["aciklama"] = aciklama
    return madde


def _birim_eksikleri(birim: dict, kapsanmayan: set[int], kapsanan: set[int], eksik_dallar: list[dict],
                     js: bool = False) -> dict | None:
    bas, son = birim["satirlar"]
    govde = birim.get("govde_satirlari") or birim["satirlar"]
    kendi_kapsanmayan = {s for s in kapsanmayan if bas <= s <= son}
    kendi_eksik = [d for d in eksik_dallar if bas <= d["satir"] <= son]
    if not kendi_kapsanmayan and not kendi_eksik:
        return None

    maddeler = []
    calisan_govde = [s for s in kapsanan if govde[0] <= s <= govde[1]]
    if not calisan_govde and kendi_kapsanmayan:
        maddeler.append({
            "tur": "hic_calismadi",
            "satirlar": sorted(kendi_kapsanmayan),
            "aciklama": f"Hiç çağrılmadı; gövdesi (satır {_satirlar_metni(sorted(kendi_kapsanmayan))}) hiç çalışmadı.",
        })
        return {"maddeler": maddeler, "hic_calismadi": True}

    dallar = sorted(birim.get("dallar", []), key=lambda d: (d["govde"][1] - d["govde"][0], -d["satir"]))
    kalan = set(kendi_kapsanmayan)

    # 1) coverage'ın bildirdiği gidilmeyen dallar (JS: istanbul'un denenmeyen yolları)
    for eksik in sorted(kendi_eksik, key=lambda d: d["satir"]):
        dal = next((d for d in birim.get("dallar", []) if d["satir"] == eksik["satir"]), None)
        if eksik.get("yollar"):
            maddeler += [_js_yol_maddesi(birim, eksik["satir"], y, kalan) for y in eksik["yollar"]]
            continue
        if js and not _hedefler(eksik["gidilmeyen"]) and eksik.get("kapsama"):
            # Hangi yolun gidilmediği bilinmiyor (ör. kapsama.json'suz eski JS imajı): yalnızca oranı söyle
            yer = f"{_kosul(dal, js)} kararında" if dal else "karar noktasında"
            maddeler.append({"tur": "dal", "satir": eksik["satir"], "dal_turu": dal["tur"] if dal else None, "satirlar": [],
                             "aciklama": f"Satır {deki(eksik['satir'])} {yer} yolların yalnızca bir kısmı denendi "
                                         f"({eksik['kapsama']})."})
            continue
        for hedef in _hedefler(eksik["gidilmeyen"]):
            tuketilen = set()
            if hedef > 0 and hedef in kalan:  # hedeften başlayan çalışmamış satır dizisi bu yola aittir
                s = hedef
                while s in kalan:
                    tuketilen.add(s)
                    s += 1
                kalan -= tuketilen
            maddeler.append({
                "tur": "dal",
                "satir": eksik["satir"],
                "dal_turu": dal["tur"] if dal else None,
                "hedef": hedef,
                "satirlar": sorted(tuketilen),
                "aciklama": _eksik_dal_cumlesi(birim, dal, eksik["satir"], hedef, tuketilen, js),
            })

    # 2) kalan çalışmamış satırlar: en içteki dalın gövdesine (ya da else bloğuna) bağla
    gruplar: dict[tuple, set[int]] = {}
    for s in sorted(kalan):
        dal = next((d for d in dallar
                    if _icinde(s, d["govde"]) or s == d["satir"] and d["tur"] in ("except", "catch", "case")), None)
        if dal is not None:
            gruplar.setdefault(("govde", dal["satir"]), set()).add(s)
            continue
        dal = next((d for d in dallar if _icinde(s, d.get("degilse"))), None)
        if dal is not None:
            gruplar.setdefault(("degilse", dal["satir"]), set()).add(s)
            continue
        gruplar.setdefault(("diger", 0), set()).add(s)

    for (yer, dal_satiri), satirlar in sorted(gruplar.items(), key=lambda g: min(g[1])):
        metin = _satirlar_metni(sorted(satirlar))
        dal = next((d for d in birim.get("dallar", []) if d["satir"] == dal_satiri), None)
        notu = _hata_notu(birim, satirlar)
        if yer == "diger" or dal is None:
            aciklama = f"Satır {metin} çalışmadı.{notu}"
        elif yer == "degilse":
            blok = "`:` sonrası" if dal["tur"] == "?:" else "else bloğu"
            aciklama = (f"Satır {deki(dal_satiri)} {_kosul(dal, js)} koşulunun yanlış olduğu {blok} (satır {metin}) "
                        f"hiç çalışmadı.{notu}")
        elif dal["tur"] in _HATA_YAKALAMA:
            aciklama = f"Satır {deki(dal_satiri)} {_kosul(dal, js)} hiç tetiklenmedi (satır {metin} çalışmadı).{notu}"
        elif dal["tur"] == "case":
            desen = "" if js else " deseni"
            aciklama = f"Satır {deki(dal_satiri)} {_kosul(dal, js)}{desen} hiç eşleşmedi (satır {metin} çalışmadı).{notu}"
        elif dal["tur"] in _DONGULER:
            aciklama = f"Satır {deki(dal_satiri)} {_kosul(dal, js)} döngüsünün gövdesi (satır {metin}) hiç çalışmadı.{notu}"
        else:
            aciklama = f"Satır {deki(dal_satiri)} {_kosul(dal, js)} koşulu hiç doğru olmadı (satır {metin} çalışmadı).{notu}"
        maddeler.append({"tur": "satirlar" if yer == "diger" else "dal", "satir": dal_satiri or min(satirlar),
                         "dal_turu": dal["tur"] if dal else None, "satirlar": sorted(satirlar), "aciklama": aciklama})

    maddeler.sort(key=lambda m: m.get("satir") or 0)
    return {"maddeler": maddeler, "hic_calismadi": False}


def kapsama_geri_bildirimi(harita: dict, ozet: dict) -> dict:
    """Sandbox sonucunu ve Kod Haritası'nı birleştirip ajan için birim bazında geri bildirim üretir."""
    testler, kapsama = ozet.get("testler"), ozet.get("kapsama")
    sonuc = {
        "testler": None,
        "kalan_testler": [],
        "kapsama": None,
        "eksikler": [],
        "harita_disi": [],
    }
    if testler:
        sonuc["testler"] = {k: testler[k] for k in ("toplam", "gecti", "kaldi", "hata", "atlandi")}
        sonuc["kalan_testler"] = [{"ad": t["ad"], "durum": t["durum"], "mesaj": t["mesaj"]} for t in testler["basarisizlar"]]
    if not kapsama:
        return sonuc
    sonuc["kapsama"] = {"satir_yuzde": kapsama["satir_yuzde"], "dal_yuzde": kapsama["dal_yuzde"]}
    js = harita.get("dil") in ("js", "csharp", "php")  # koşul yazılışı süslü parantezli dillerde aynı: if (x > 0)

    birimler_dosyada: dict[str, list[dict]] = {}
    for birim in harita["birimler"]:
        if birim["tur"] != "sinif" and birim.get("hedef", True):
            birimler_dosyada.setdefault(birim["dosya"], []).append(birim)

    for dosya in kapsama["dosyalar"]:
        kapsanmayan = set(dosya["kapsanmayan_satirlar"])
        kapsanan = set(dosya.get("kapsanan_satirlar", []))
        if not kapsanmayan and not dosya["eksik_dallar"]:
            continue
        birimler = birimler_dosyada.get(dosya["yol"], [])
        # İç içe birimlerde satır en içteki birime aittir: önce küçük birimler
        birimler = sorted(birimler, key=lambda b: b["satirlar"][1] - b["satirlar"][0])
        atanan: set[int] = set()
        atanan_dal: set[int] = set()
        for birim in birimler:
            bas, son = birim["satirlar"]
            kendi = {s for s in kapsanmayan - atanan if bas <= s <= son}
            dallar = [d for d in dosya["eksik_dallar"] if bas <= d["satir"] <= son and d["satir"] not in atanan_dal]
            sonuc_birim = _birim_eksikleri(birim, kendi, kapsanan, dallar, js)
            atanan |= kendi
            atanan_dal |= {d["satir"] for d in dallar}
            if sonuc_birim:
                sonuc["eksikler"].append({
                    "birim": birim["id"],
                    "imza": birim["imza"],
                    "risk": birim.get("risk"),
                    "belge": birim.get("belge"),
                    **sonuc_birim,
                })
        disarida = sorted(kapsanmayan - atanan)
        if disarida:
            sonuc["harita_disi"].append({
                "dosya": dosya["yol"],
                "satirlar": disarida,
                "aciklama": f"Modül düzeyinde satır {_satirlar_metni(disarida)} çalışmadı (fonksiyon dışındaki kod).",
            })
    sonuc["eksikler"].sort(key=lambda e: e["birim"])
    return sonuc


def geri_bildirim_metni(gb: dict, belgeler: bool = False) -> str:
    """Ajanın istemine girecek kısa metin."""
    satirlar = []
    t = gb.get("testler")
    if t:
        parca = [f"{t['toplam']} test", f"{t['gecti']} geçti", f"{t['kaldi']} kaldı"]
        if t["hata"]:
            parca.append(f"{t['hata']} hata")
        satirlar.append("Testler: " + ", ".join(parca) + ".")
        for kalan in gb["kalan_testler"]:
            satirlar.append(f"- {kalan['durum'].upper()} {kalan['ad']}: {kalan['mesaj'].splitlines()[0] if kalan['mesaj'] else ''}")
    k = gb.get("kapsama")
    if k:
        dal = f", dal %{k['dal_yuzde']}" if k.get("dal_yuzde") is not None else ""
        satirlar.append(f"Kapsama: satır %{k['satir_yuzde']}{dal}.")
    if gb.get("eksikler") or gb.get("harita_disi"):
        satirlar.append("Test edilmeyen yerler:")
        for e in gb["eksikler"]:
            satirlar.append(f"- {e['birim']} | {e['imza']}")
            if belgeler and e.get("belge"):
                satirlar.append(f"  Belge: {' '.join(e['belge'].split())}")
            for m in e["maddeler"]:
                satirlar.append(f"  * {m['aciklama']}")
        for h in gb.get("harita_disi", []):
            satirlar.append(f"- {h['dosya']}: {h['aciklama']}")
    return "\n".join(satirlar)
