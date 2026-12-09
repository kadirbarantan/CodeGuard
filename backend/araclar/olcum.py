"""K7 ölçümü: değerlendirme projelerinde birim ajanını döngü ve tek atış kiplerinde tekrar tekrar çalıştırıp
sonuçları tabloya toplar (belge 50, 51).

Her çalıştırma araclar/ajan_dene.py ile yapılır; ajan ve bilinen hata eşleştirmesi (ajan_dene.karsilastir) aynen
kullanılır, bu betik yalnızca çalıştırır ve toplar. Kaldığı yerden devam eder: aynı komut yeniden çalıştırılınca
bitmiş çalıştırmalar atlanır.

Kullanım (backend klasöründe):
  python araclar/olcum.py                                   # ornekler/degerlendirme, iki kip, 3 tekrar
  python araclar/olcum.py --tekrar 1                        # önce her proje × kip bir kez
  python araclar/olcum.py --proje kutuphane --kip dongu      # tek proje, tek kip
  python araclar/olcum.py --yeniden-eksik                   # model hatasıyla yarıda kalanları yeniden çalıştır
  python araclar/olcum.py --yalnizca-ozet                   # çalıştırmadan tabloları yeniden üret
  python araclar/olcum.py --klasor ornekler --sahte --cikti olcum-sonuclari/deneme   # kota harcamadan betiği dene

Çıktılar (varsayılan olcum-sonuclari/k7/):
  olcum.csv          her çalıştırma bir satır
  ozet.md            proje × kip ortalamaları (en düşük–en yüksek), dil ve genel özet
  elle-inceleme.md   bilinen listede olmayan ve belirsiz Olası Hatalar (elle sınıflandırılır: gerçek hata,
                     aynı hatanın belirtisi ya da yanlış alarm; belge 25)
  <proje>/<kip>-<n>/ ajan_dene.py'nin çıktısı (sonuc.json, istemler, testler) ve konsol.txt
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import statistics
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

from app import ayarlar  # noqa: E402

KIPLER = {"dongu": "döngü", "tek-atis": "tek atış"}
DIL_ADLARI = {"python": "Python", "js": "JS/TS", "csharp": "C#", "php": "PHP"}
# Ajanın olağan bitiş nedenleri (graf.py). Başka bir neden model hatasıdır (kota, 503 …): sonuç eksik.
OLAGAN_BITIS = ("Test edilebilir kodun tamamı kapsandı.", "Tek atış:", "tur tamamlandı.", "ilerleme olmadı", "token tavanı")
ALANLAR = ["proje", "dil", "kip", "tekrar", "durum", "bitis_nedeni", "model", "en_fazla_tur", "tur", "bilinen",
           "yakalanan", "yakalanan_no", "kalanlarla_yakalanan", "listede_olmayan", "kalanlarla_listede_olmayan",
           "belirsiz", "olasi_hata", "test", "gecen_test", "kapsama", "dal", "ilk_kapsama", "token", "istek", "sure_sn",
           "klasor"]


def dil_bul(kaynak: Path) -> str:
    """ajan_dene.py'deki kuralın aynısı (.csproj alt klasörlerde de aranır)."""
    if (kaynak / "package.json").is_file():
        return "js"
    if any(kaynak.glob("*.sln")) or any(kaynak.rglob("*.csproj")):  # csproj alt klasörde de olabilir (src/Ad/Ad.csproj)
        return "csharp"
    if (kaynak / "composer.json").is_file():
        return "php"
    return "python"


def projeleri_bul(klasor: Path, secilen: list[str] | None) -> list[dict]:
    """Yanında <ad>-bilinen-hatalar.json olan birim projeleri (Arayüz cevap anahtarları atlanır)."""
    projeler = []
    for anahtar in sorted(klasor.glob("*-bilinen-hatalar.json")):
        ad = anahtar.name[: -len("-bilinen-hatalar.json")]
        kaynak = klasor / ad
        if not kaynak.is_dir() or (secilen and ad not in secilen):
            continue
        veri = json.loads(anahtar.read_text(encoding="utf-8"))
        if veri.get("tur") == "arayuz":
            continue
        projeler.append({"ad": ad, "kaynak": kaynak, "anahtar": anahtar, "dil": dil_bul(kaynak),
                         "bilinen": len(veri.get("hatalar", []))})
    eksik = set(secilen or []) - {p["ad"] for p in projeler}
    if eksik:
        print(f"Bulunamayan proje(ler): {', '.join(sorted(eksik))} ({klasor})", file=sys.stderr)
    return projeler


def eksik_mi(sonuc: dict) -> bool:
    """Model hatasıyla yarıda kaldıysa (sonuç ölçüme girmez, --yeniden-eksik ile yeniden çalıştırılır)."""
    if sonuc.get("durum") != "tamamlandi":
        return True
    neden = sonuc.get("bitis_nedeni") or ""
    return not any(o in neden for o in OLAGAN_BITIS)


def sonuc_oku(klasor: Path) -> dict | None:
    dosya = klasor / "sonuc.json"
    if not dosya.is_file():
        return None
    try:
        return json.loads(dosya.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None


def calistir(p: dict, kip: str, klasor: Path, sahte: bool, betik: Path) -> dict | None:
    komut = [sys.executable, str(betik), str(p["kaynak"]), "--cikti", str(klasor),
             "--karsilastir", str(p["anahtar"]), "--dil", p["dil"]]
    if kip == "tek-atis":
        komut.append("--tek-atis")
    if sahte:
        komut.append("--sahte")
    klasor.mkdir(parents=True, exist_ok=True)
    with (klasor / "konsol.txt").open("w", encoding="utf-8") as konsol:
        islem = subprocess.Popen(komut, cwd=BACKEND, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 text=True, encoding="utf-8", errors="replace",
                                 env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"})
        for satir in islem.stdout:
            konsol.write(satir)
            if satir.startswith("[Tur") or "yeniden denenecek" in satir or "Başlatılamadı" in satir:
                print("    " + satir.rstrip(), flush=True)
        islem.wait()
    return sonuc_oku(klasor)


def satir_cikar(p: dict, kip: str, n: int, klasor: Path, sonuc: dict) -> dict:
    k = sonuc.get("karsilastirma") or {}
    k3 = sonuc.get("karsilastirma_kalanlarla") or k
    kapsama = sonuc.get("kapsama") or {}
    testler = sonuc.get("testler") or {}
    token = sonuc.get("token") or {}
    return {
        "proje": p["ad"], "dil": p["dil"], "kip": kip, "tekrar": n,
        "durum": "eksik" if eksik_mi(sonuc) else "tamam",
        "bitis_nedeni": sonuc.get("bitis_nedeni") or sonuc.get("hata") or "",
        "model": sonuc.get("model") or "", "en_fazla_tur": 1 if kip == "tek-atis" else ayarlar.AJAN_EN_FAZLA_TUR,
        "tur": sonuc.get("tur_sayisi"), "bilinen": p["bilinen"],
        "yakalanan": len(k.get("yakalanan", [])),
        "yakalanan_no": " ".join(f"#{h['no']}" for h in k.get("yakalanan", [])),
        "kalanlarla_yakalanan": len(k3.get("yakalanan", [])),
        "listede_olmayan": len(k.get("listede_olmayan", [])),
        "kalanlarla_listede_olmayan": len(k3.get("listede_olmayan", [])),
        "belirsiz": len(k.get("belirsiz", [])),
        "olasi_hata": testler.get("olasi_hata"), "test": testler.get("toplam"), "gecen_test": testler.get("gecti"),
        "kapsama": kapsama.get("testEdilebilir"), "dal": kapsama.get("dal"), "ilk_kapsama": sonuc.get("ilk_kapsama"),
        "token": token.get("toplam"), "istek": token.get("istek"), "sure_sn": sonuc.get("sure_sn"),
        "klasor": str(klasor.relative_to(klasor.parents[1])),
    }


# ── Özet ────────────────────────────────────────────────────────────────

def _sayilar(satirlar: list[dict], alan: str) -> list[float]:
    return [float(s[alan]) for s in satirlar if s.get(alan) not in (None, "")]


def _ort(satirlar: list[dict], alan: str, ondalik: int = 1, aralik: bool = True) -> str:
    x = _sayilar(satirlar, alan)
    if not x:
        return "–"
    metin = f"{statistics.mean(x):.{ondalik}f}".replace(".", ",")
    if aralik and len(x) > 1 and min(x) != max(x):
        metin += f" ({min(x):g}–{max(x):g})".replace(".", ",")
    return metin


def _oran(satirlar: list[dict], alan: str) -> str:
    bulunan, toplam = sum(_sayilar(satirlar, alan)), sum(_sayilar(satirlar, "bilinen"))
    return f"%{100 * bulunan / toplam:.0f}" if toplam else "–"


def ozet_yaz(cikti: Path, satirlar: list[dict], projeler: list[dict], tekrar: int, kipler: list[str]) -> None:
    tamam = [s for s in satirlar if s["durum"] == "tamam"]
    modeller = sorted({s["model"] for s in tamam if s["model"]})
    proje_listesi = ", ".join(f"{p['ad']} ({DIL_ADLARI[p['dil']]})" for p in projeler)
    m = [f"# K7 ölçümü — özet ({datetime.now():%d.%m.%Y %H:%M})", "",
         f"- Model: {', '.join(modeller) or '–'} · en fazla tur: döngü {ayarlar.AJAN_EN_FAZLA_TUR}, tek atış 1 · "
         f"token tavanı {ayarlar.AJAN_TOKEN_TAVANI:_}".replace("_", "."),
         f"- Projeler: {len(projeler)} ({proje_listesi}); "
         f"hedef: proje × kip × {tekrar} tekrar",
         f"- Tamamlanan çalıştırma: {len(tamam)}; model hatasıyla eksik kalan: "
         f"{sum(1 for s in satirlar if s['durum'] == 'eksik')} (ortalamalara girmez; `--yeniden-eksik`)",
         "- Yakalanan: Olası Hata olarak bildirilen ve bilinen hatayla eşleşen (ajan_dene.karsilastir; ön sayım, "
         "son sayım elle-inceleme.md ile). \"Kalanlarla\": son turda kalıp çıkarılan testler de bildirim sayılırsa "
         "(tek atışta karar adımı olmadığı için karşılaştırmada bu sütun kullanılır).",
         "- Listede olmayan: bilinen hatayla eşleşmeyen Olası Hata (yanlış alarm adayı; elle incelenir).", ""]

    m += ["## Genel (kip başına)", "",
          "| Kip | Çalıştırma | Yakalanan (ort.) | Yakalama oranı | Kalanlarla (ort.) | Kalanlarla oran | Listede olmayan | "
          "Kapsama % | Token | İstek | Süre (sn) |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for kip in kipler:
        s = [x for x in tamam if x["kip"] == kip]
        m.append(f"| {KIPLER[kip]} | {len(s)} | {_ort(s, 'yakalanan', 2, False)} | {_oran(s, 'yakalanan')} | "
                 f"{_ort(s, 'kalanlarla_yakalanan', 2, False)} | {_oran(s, 'kalanlarla_yakalanan')} | "
                 f"{_ort(s, 'listede_olmayan', 2, False)} | {_ort(s, 'kapsama', 1, False)} | {_ort(s, 'token', 0, False)} | "
                 f"{_ort(s, 'istek', 1, False)} | {_ort(s, 'sure_sn', 0, False)} |")

    m += ["", "## Proje × kip (ortalama, parantezde en düşük–en yüksek)", "",
          "| Proje | Dil | Kip | n | Yakalanan | Kalanlarla | Listede olmayan | Belirsiz | Kapsama % | Dal % | Tur | "
          "Token | Süre (sn) |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for p in projeler:
        for kip in kipler:
            s = [x for x in tamam if x["proje"] == p["ad"] and x["kip"] == kip]
            m.append(f"| {p['ad']} | {DIL_ADLARI[p['dil']]} | {KIPLER[kip]} | {len(s)}/{tekrar} | "
                     f"{_ort(s, 'yakalanan')} / {p['bilinen']} | {_ort(s, 'kalanlarla_yakalanan')} | "
                     f"{_ort(s, 'listede_olmayan')} | {_ort(s, 'belirsiz')} | {_ort(s, 'kapsama')} | {_ort(s, 'dal')} | "
                     f"{_ort(s, 'tur')} | {_ort(s, 'token', 0)} | {_ort(s, 'sure_sn', 0)} |")

    m += ["", "## Dil × kip", "", "| Dil | Kip | Çalıştırma | Yakalama oranı | Kalanlarla oran | Kapsama % |",
          "|---|---|---|---|---|---|"]
    for dil in [d for d in DIL_ADLARI if any(p["dil"] == d for p in projeler)]:
        for kip in kipler:
            s = [x for x in tamam if x["dil"] == dil and x["kip"] == kip]
            m.append(f"| {DIL_ADLARI[dil]} | {KIPLER[kip]} | {len(s)} | {_oran(s, 'yakalanan')} | "
                     f"{_oran(s, 'kalanlarla_yakalanan')} | {_ort(s, 'kapsama', 1, False)} |")

    m += ["", "## Bilinen hata başına yakalanma (tamamlanan çalıştırmalarda kaç kez)", ""]
    for p in projeler:
        for kip in kipler:
            s = [x for x in tamam if x["proje"] == p["ad"] and x["kip"] == kip]
            if not s:
                continue
            sayim = {no: sum(1 for x in s if f"#{no}" in x["yakalanan_no"].split()) for no in range(1, p["bilinen"] + 1)}
            m.append(f"- {p['ad']} · {KIPLER[kip]}: " + ", ".join(f"#{no} {v}/{len(s)}" for no, v in sayim.items()))
    eksikler = [s for s in satirlar if s["durum"] == "eksik"]
    if eksikler:
        m += ["", "## Eksik kalan çalıştırmalar", ""]
        m += [f"- {s['proje']} · {KIPLER[s['kip']]} · {s['tekrar']}: {s['bitis_nedeni']}" for s in eksikler]
    (cikti / "ozet.md").write_text("\n".join(m) + "\n", encoding="utf-8")


def inceleme_yaz(cikti: Path, kayitlar: list[tuple[dict, dict]]) -> None:
    m = ["# K7 ölçümü — elle inceleme", "",
         "Her madde için karar yazılır: **gerçek hata** (bilinen listede olmayan yeni hata), **aynı hatanın belirtisi** "
         "(#no) ya da **yanlış alarm**. Belirsizler hangi bilinen hataya ait olduğuna bakılarak karara bağlanır.", ""]
    bos = True
    for satir, sonuc in kayitlar:
        if satir["durum"] != "tamam":
            continue
        k = sonuc.get("karsilastirma") or {}
        k3 = sonuc.get("karsilastirma_kalanlarla") or {}
        olasi = [("Olası Hata, listede yok", oh) for oh in k.get("listede_olmayan", [])]
        olasi += [(f"Belirsiz (adaylar #{', #'.join(str(n) for n in oh.get('adaylar', []))})", oh) for oh in k.get("belirsiz", [])]
        if satir["kip"] == "tek-atis":
            onceki = {oh.get("test") for oh in k.get("listede_olmayan", [])}
            olasi += [("Kalan test, listede yok", oh) for oh in k3.get("listede_olmayan", []) if oh.get("test") not in onceki]
        if not olasi:
            continue
        bos = False
        m += [f"## {satir['proje']} · {KIPLER[satir['kip']]} · {satir['tekrar']} (`{satir['klasor']}`)", ""]
        for tur, oh in olasi:
            konum = f"{oh.get('dosya')}:{oh.get('satir')}" if oh.get("dosya") else oh.get("birim", "?")
            m.append(f"- [ ] **{tur}** · {konum} · {oh.get('baslik', '')}")
            m.append(f"  - test: `{oh.get('test', '')}`")
            if oh.get("gerekce") or oh.get("mesaj"):
                m.append(f"  - {(oh.get('gerekce') or oh.get('mesaj') or '').splitlines()[0][:300]}")
            m.append("  - karar: ")
        m.append("")
    if bos:
        m.append("İncelenecek madde yok.")
    (cikti / "elle-inceleme.md").write_text("\n".join(m) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description="K7 ölçümü: birim ajanı, değerlendirme projeleri, döngü ve tek atış.")
    ap.add_argument("--klasor", default="ornekler/degerlendirme", help="projelerin ve cevap anahtarlarının klasörü")
    ap.add_argument("--proje", nargs="+", help="yalnızca bu projeler (klasör adı)")
    ap.add_argument("--kip", choices=["dongu", "tek-atis", "ikisi"], default="ikisi")
    ap.add_argument("--tekrar", type=int, default=3, help="proje × kip başına çalıştırma sayısı (varsayılan 3)")
    ap.add_argument("--cikti", default="olcum-sonuclari/k7", help="sonuç klasörü (aynı klasörle yeniden çalıştırınca kaldığı yerden sürer)")
    ap.add_argument("--yeniden-eksik", action="store_true", help="model hatasıyla eksik kalan çalıştırmaları yeniden yap")
    ap.add_argument("--yalnizca-ozet", action="store_true", help="çalıştırma yapmadan tabloları yeniden üret")
    ap.add_argument("--sahte", action="store_true", help="sahte model (ornekler/sahte-ajan/<proje>; betiği denemek için)")
    ap.add_argument("--ajan-betigi", default=str(BACKEND / "araclar" / "ajan_dene.py"), help=argparse.SUPPRESS)  # yalnızca deneme
    secenek = ap.parse_args()

    klasor = (BACKEND / secenek.klasor).resolve() if not Path(secenek.klasor).is_absolute() else Path(secenek.klasor)
    cikti = (BACKEND / secenek.cikti).resolve() if not Path(secenek.cikti).is_absolute() else Path(secenek.cikti)
    if not klasor.is_dir():
        print(f"Klasör bulunamadı: {klasor}", file=sys.stderr)
        return 2
    projeler = projeleri_bul(klasor, secenek.proje)
    if not projeler:
        print(f"Ölçülecek proje yok: {klasor} içinde <ad>/ ve <ad>-bilinen-hatalar.json bekleniyor.", file=sys.stderr)
        return 2
    kipler = ["dongu", "tek-atis"] if secenek.kip == "ikisi" else [secenek.kip]
    cikti.mkdir(parents=True, exist_ok=True)
    plan = [(p, kip, n) for n in range(1, secenek.tekrar + 1) for p in projeler for kip in kipler]  # tekrar tekrar ilerler
    print(f"Ölçüm: {len(projeler)} proje × {len(kipler)} kip × {secenek.tekrar} tekrar = {len(plan)} çalıştırma · "
          f"çıktı: {cikti}" + (" · SAHTE model" if secenek.sahte else f" · model {ayarlar.GEMINI_MODEL}"))

    kayitlar: list[tuple[dict, dict]] = []
    baslangic = time.monotonic()
    for i, (p, kip, n) in enumerate(plan, 1):
        yer = cikti / p["ad"] / f"{kip}-{n}"
        etiket = f"[{i}/{len(plan)}] {p['ad']} ({DIL_ADLARI[p['dil']]}) · {KIPLER[kip]} · {n}"
        sonuc = sonuc_oku(yer)
        if sonuc is not None and not (secenek.yeniden_eksik and eksik_mi(sonuc)):
            print(f"{etiket}: önceden yapılmış, atlandı")
        elif secenek.yalnizca_ozet:
            continue
        else:
            if yer.exists():  # yarıda kalmış ya da eksik: eskisi silinmez, kenara alınır
                yer.rename(yer.with_name(f"{yer.name}.eski-{datetime.now():%H%M%S}"))
            print(f"{etiket}: başladı ({datetime.now():%H:%M})", flush=True)
            sonuc = calistir(p, kip, yer, secenek.sahte, Path(secenek.ajan_betigi))
            if sonuc is None:
                print(f"{etiket}: sonuç yok (ayrıntı: {yer / 'konsol.txt'}); sonraki çalıştırmada yeniden denenir")
                continue
        satir = satir_cikar(p, kip, n, yer, sonuc)
        kayitlar.append((satir, sonuc))
        print(f"{etiket}: {satir['durum']} · yakalanan {satir['yakalanan']}/{satir['bilinen']}"
              + (f" (kalanlarla {satir['kalanlarla_yakalanan']})" if kip == "tek-atis" else "")
              + f" · listede olmayan {satir['listede_olmayan']} · kapsama %{satir['kapsama']} · "
              f"{satir['token']} token · {satir['sure_sn']} sn", flush=True)
        # Her çalıştırmadan sonra yazılır: betik yarıda kesilse de tablo güncel kalır
        satirlar = [s for s, _ in kayitlar]
        with (cikti / "olcum.csv").open("w", encoding="utf-8-sig", newline="") as f:
            yazici = csv.DictWriter(f, fieldnames=ALANLAR, delimiter=";")
            yazici.writeheader()
            # Türkçe Excel için ondalık virgül
            yazici.writerows({a: (str(v).replace(".", ",") if isinstance(v, float) else v) for a, v in s.items()}
                             for s in satirlar)
        ozet_yaz(cikti, satirlar, projeler, secenek.tekrar, kipler)
        inceleme_yaz(cikti, kayitlar)

    if not kayitlar:
        print("Tabloya girecek çalıştırma yok.")
        return 1
    eksik = sum(1 for s, _ in kayitlar if s["durum"] == "eksik")
    print(f"\nBitti ({round(time.monotonic() - baslangic)} sn). {len(kayitlar)}/{len(plan)} çalıştırma tabloda"
          + (f", {eksik} eksik (yeniden: --yeniden-eksik)" if eksik else "") + ".")
    print(f"Özet: {cikti / 'ozet.md'}\nTablo: {cikti / 'olcum.csv'}\nElle inceleme: {cikti / 'elle-inceleme.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
