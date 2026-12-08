"""Standardizasyon Katmanı, kod kolu: ilk parça (Faz 3, belge 18 adım 9'un başlangıcı).

Test araçlarının ham çıktılarını kısa ve dilden bağımsız bir özete çevirir. Ajan ham günlüğü değil
bu özeti görür; böylece token harcanmaz ve ajan önemli bilgiyi kaçırmaz (K1, K9).

Okunan biçimler bilinçli olarak ortak biçimlerdir:
- JUnit XML: pytest, jest, xunit / dotnet test, phpunit üretebilir.
- Cobertura XML: coverage.py, istanbul, coverlet, phpunit üretebilir.
Yani her dil için ayrı okuyucu gerekmez. Tek ek: istanbul'un Cobertura'sı bir dal satırında yalnızca "1/2" yazar,
hangi yolun denenmediğini yazmaz (coverage.py'deki missing-branches). JS sandbox'ı bunun için istanbul'un JSON
çıktısını da yazar (kapsama.json); varsa eksik dallara "yollar" olarak eklenir (istanbul_yollari).

Kapsanmayan satırların Kod Haritası'ndaki birimlerle ve dallarla eşlenmesi: geri_bildirim.py (K4).
Ham çıktı ile geri bildirimin boyutu birim ajanında her tur kaydedilir: app/motor/birim (K12).
"""
from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path

# Kullanıcı kodu bu dosyaların yazıldığı kapsayıcıda çalıştığı için dosyalar güvenilir sayılmaz:
# aşırı büyük dosya okunmaz, metinler kısaltılır.
EN_FAZLA_DOSYA_BAYT = 20 * 1024 * 1024
EN_FAZLA_MESAJ = 400


def _xml_oku(yol: Path):
    if not yol.is_file():
        return None
    if yol.stat().st_size > EN_FAZLA_DOSYA_BAYT:
        raise ValueError(f"{yol.name} çok büyük, okunmadı")
    return ET.parse(yol).getroot()


def _kisalt(metin: str | None) -> str:
    metin = (metin or "").strip()
    return metin if len(metin) <= EN_FAZLA_MESAJ else metin[:EN_FAZLA_MESAJ] + "…"


def _hata_satiri(metin: str | None) -> str:
    """pytest çıktısında asıl hata "E   " ile başlayan son satırdadır; yoksa son dolu satır."""
    satirlar = [s.strip() for s in (metin or "").splitlines() if s.strip()]
    e_satirlari = [s[1:].strip() for s in satirlar if s.startswith("E ")]
    if e_satirlari:
        return e_satirlari[-1]
    return satirlar[-1] if satirlar else ""


def junit_oku(yol: Path) -> dict | None:
    """JUnit XML'den test sonuçları.

    Durumlar: gecti, kaldi (beklenen davranış görülmedi), hata (test kodu ya da hazırlığı bozuk),
    atlandi. Dosya yoksa None (testler hiç çalışamadı).
    """
    kok = _xml_oku(Path(yol))
    if kok is None:
        return None
    testler = []
    for vaka in kok.iter("testcase"):
        durum, mesaj = "gecti", ""
        for etiket, karsilik in (("failure", "kaldi"), ("error", "hata"), ("skipped", "atlandi")):
            alt = vaka.find(etiket)
            if alt is not None:
                durum = karsilik
                mesaj = alt.get("message") or ""
                # "collection failure" gibi genel mesajlarda asıl nedeni ayrıntıdan al
                if durum == "hata" or not mesaj:
                    mesaj = _hata_satiri(alt.text) or mesaj
                break
        sinif = vaka.get("classname", "")
        testler.append({
            "ad": f"{sinif}::{vaka.get('name', '')}" if sinif else vaka.get("name", ""),
            "sinif": sinif,
            "isim": vaka.get("name", ""),
            "durum": durum,
            "mesaj": _kisalt(mesaj),
            "sure_sn": round(float(vaka.get("time") or 0), 3),
            # Test dosyası hiç yüklenemedi (sözdizimi ya da içe aktarma hatası); içindeki testler çalışmadı
            "toplama": durum == "hata" and alt is not None and alt.get("message") == "collection failure",
        })
    sayilar = {d: sum(1 for t in testler if t["durum"] == d) for d in ("gecti", "kaldi", "hata", "atlandi")}
    return {
        "toplam": len(testler),
        **sayilar,
        "basarisizlar": [t for t in testler if t["durum"] in ("kaldi", "hata")],
        "testler": testler,
    }


def cobertura_oku(yol: Path) -> dict | None:
    """Cobertura XML'den satır ve dal kapsaması; dosya başına kapsanmayan satırlar ve eksik dallar."""
    kok = _xml_oku(Path(yol))
    if kok is None:
        return None

    def yuzde(oran):
        return round(float(oran or 0) * 100, 1)

    dosyalar = []
    for sinif in kok.iter("class"):
        kapsanan, kapsanmayan, eksik_dallar = [], [], []
        for satir in sinif.iter("line"):
            no = int(satir.get("number"))
            if int(satir.get("hits") or 0) == 0:
                kapsanmayan.append(no)
                continue
            kapsanan.append(no)
            if satir.get("branch") == "true" and not (satir.get("condition-coverage") or "").startswith("100%"):
                eksik_dallar.append({
                    "satir": no,
                    "kapsama": satir.get("condition-coverage", ""),
                    "gidilmeyen": satir.get("missing-branches", ""),
                })
        dosyalar.append({
            "yol": sinif.get("filename"),
            "satir_yuzde": yuzde(sinif.get("line-rate")),
            "dal_yuzde": yuzde(sinif.get("branch-rate")),
            "kapsanmayan_satirlar": sorted(kapsanmayan),
            "eksik_dallar": eksik_dallar,
            "kapsanan_satirlar": sorted(kapsanan),
        })
    return {
        "satir_yuzde": yuzde(kok.get("line-rate")),
        # Dal ölçülmediyse (PHP: pcov yalnızca satır ölçer) oran yok sayılır; 0 değil
        "dal_yuzde": None if kok.get("branches-valid") == "0" and not any(
            s.get("branch") == "true" for s in kok.iter("line")) else yuzde(kok.get("branch-rate")),
        "satir": {"kapsanan": int(kok.get("lines-covered") or 0), "toplam": int(kok.get("lines-valid") or 0)},
        "dal": {"kapsanan": int(kok.get("branches-covered") or 0), "toplam": int(kok.get("branches-valid") or 0)},
        "dosyalar": sorted(dosyalar, key=lambda d: d["yol"] or ""),
    }


def _parca(satirlar: list[str], konum: dict) -> str:
    """istanbul konumundaki ({start: {line, column}, end: …}) kaynak metni, tek satıra indirilmiş ve kısaltılmış."""
    bas, son = konum.get("start") or {}, konum.get("end") or {}
    if not bas.get("line") or not son.get("line") or bas["line"] > len(satirlar):
        return ""
    if bas["line"] == son["line"]:
        metin = satirlar[bas["line"] - 1][bas.get("column", 0) : son.get("column")]
    else:
        ara = satirlar[bas["line"] : son["line"] - 1]
        metin = " ".join([satirlar[bas["line"] - 1][bas.get("column", 0) :], *ara,
                          satirlar[min(son["line"], len(satirlar)) - 1][: son.get("column")]])
    metin = " ".join(metin.split())
    return metin if len(metin) <= 80 else metin[:79] + "…"


def istanbul_yollari(yol: Path, kaynak: Path | None = None, proje_koku: str = "/proje") -> dict[str, dict[int, list[dict]]]:
    """istanbul JSON'undan (coverage-final) hiç denenmeyen dal yolları: {dosya: {satır: [yol, …]}}.

    Yol: {"tur": if | cond-expr | binary-expr | switch | default-arg | …, "sira": kaçıncı yol (0 tabanlı),
    "toplam": yol sayısı, "satir": yolun başladığı satır (varsa), "metin": yolun kaynağı, "ifade": bütün ifade}.
    if'te sıra 0 koşulun doğru olduğu yol, sıra 1 yanlış olduğu yoldur (else yoksa konumu boştur).
    kaynak verilirse metinler kaynak dosyadan alınır.
    """
    if not yol.is_file() or yol.stat().st_size > EN_FAZLA_DOSYA_BAYT:
        return {}
    try:
        veri = json.loads(yol.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return {}
    sonuc: dict[str, dict[int, list[dict]]] = {}
    onek = proje_koku.rstrip("/") + "/"
    for tam_yol, dosya in (veri.items() if isinstance(veri, dict) else []):
        goreli = tam_yol[len(onek):] if tam_yol.startswith(onek) else tam_yol
        satirlar: list[str] = []
        if kaynak is not None and (Path(kaynak) / goreli).is_file():
            satirlar = (Path(kaynak) / goreli).read_text(encoding="utf-8", errors="replace").splitlines()
        for kimlik, dal in (dosya.get("branchMap") or {}).items():
            sayimlar = (dosya.get("b") or {}).get(kimlik) or []
            konumlar = dal.get("locations") or []
            satir = dal.get("line") or ((dal.get("loc") or {}).get("start") or {}).get("line")
            if not satir:
                continue
            for sira, sayi in enumerate(sayimlar):
                if sayi:
                    continue
                konum = konumlar[sira] if sira < len(konumlar) else {}
                kayit = {"tur": dal.get("type", ""), "sira": sira, "toplam": len(sayimlar)}
                if (konum.get("start") or {}).get("line"):
                    kayit["satir"] = konum["start"]["line"]
                    if satirlar and dal.get("type") != "if":
                        kayit["metin"] = _parca(satirlar, konum)
                if satirlar and dal.get("type") in ("binary-expr", "cond-expr", "logical-assignment"):
                    kayit["ifade"] = _parca(satirlar, dal.get("loc") or {})
                sonuc.setdefault(goreli, {}).setdefault(int(satir), []).append(kayit)
    return sonuc


def _yollari_ekle(kapsama: dict, yollar: dict[str, dict[int, list[dict]]]) -> None:
    """Cobertura'daki eksik dallara istanbul'un denenmeyen yollarını ekler. Cobertura'nın yazmadığı dal satırları
    (ör. fonksiyon imzasındaki varsayılan parametre) da çalışmamış satır değilse eksik dal olarak eklenir."""
    for dosya in kapsama["dosyalar"]:
        dosya_yollari = yollar.get(dosya["yol"]) or {}
        if not dosya_yollari:
            continue
        mevcut = {e["satir"]: e for e in dosya["eksik_dallar"]}
        kapsanmayan = set(dosya["kapsanmayan_satirlar"])
        for satir, liste in sorted(dosya_yollari.items()):
            if satir in mevcut:
                mevcut[satir]["yollar"] = liste
            elif satir not in kapsanmayan:
                dosya["eksik_dallar"].append({"satir": satir, "kapsama": "", "gidilmeyen": "", "yollar": liste})
        dosya["eksik_dallar"].sort(key=lambda e: e["satir"])


def ozetle(cikti_klasoru: Path, kaynak: Path | None = None) -> dict:
    """Bir sandbox çalıştırmasının çıktı klasöründen ortak özet: {"testler": ..., "kapsama": ...}.

    kaynak: projenin klasörü (JS'te denenmeyen dal yollarının metni buradan okunur)."""
    klasor = Path(cikti_klasoru)
    kapsama = cobertura_oku(klasor / "kapsama.xml")
    if kapsama is not None and (klasor / "kapsama.json").is_file():
        _yollari_ekle(kapsama, istanbul_yollari(klasor / "kapsama.json", kaynak))
    return {
        "testler": junit_oku(klasor / "junit.xml"),
        "kapsama": kapsama,
    }
