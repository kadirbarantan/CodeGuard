"""Erişilebilirlik değerlendirme ölçümü: değerlendirme sitesinde Erişilebilirlik taramasını tekrar tekrar çalıştırıp
bilinen hatalarla karşılaştırır (başarım raporu bölüm 5; belge 66).

Tarama sitedeki akışın aynısıdır (app.motor.erisim.erisim_testi: kurala dayalı tarama + Erişilebilirlik Yorumcu).
Bu betik yalnızca çalıştırır, bilinen hatalarla eşleştirir ve toplar. Kaldığı yerden devam eder: bitmiş tekrarlar atlanır.

Tespitler öğe düzeyinde sayılır (raporda aynı kural bir satırda birleşse de): axe-core düğümleri, klavye (tuzak,
ulaşılamayan, odak), 320 px yeniden akış, form, video, hareket ve Yorumcu bulguları. Bir bilinen hata, eşleşme
dosyasındaki denetimlerinden birinden gelen, aynı sayfadaki ve (iz verilmişse) öğesinde iz geçen bir tespitle
yakalanmış sayılır. Eşleşme dosyası ölçümden önce yazıldı; denetimi boş hata motorun kapsamı dışındadır.
Hiçbir hatayla eşleşmeyen tespitler elle incelenir; hatasız sayfalardaki tespitler doğrudan yanlış alarmdır.

Kullanım (backend klasöründe):
  python araclar/erisim_olcum.py                     # ornekler/degerlendirme/cinaralti-kutuphane, 3 tekrar, Gemini
  python araclar/erisim_olcum.py --tekrar 1          # önce bir kez
  python araclar/erisim_olcum.py --sahte --cikti olcum-sonuclari/erisim-deneme   # kota harcamadan betiği dene
  python araclar/erisim_olcum.py --yalnizca-ozet     # çalıştırmadan tabloları yeniden üret

Çıktılar (varsayılan olcum-sonuclari/erisim/):
  olcum.csv         her tekrar bir satır
  ozet.md           ortalamalar ve her bilinen hatanın kaç tekrarda yakalandığı
  elle-inceleme.md  hiçbir bilinen hatayla eşleşmeyen tespitler (elle: gerçek sorun mu, yanlış alarm mı)
  tekrar-<n>/       tarama çıktısı (erisim.json, görüntüler), istemler, sonuc.json
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

from app import ayarlar  # noqa: E402
from app.motor.erisim import erisim_testi  # noqa: E402
from app.motor.erisim.yorumcu import TURLER, YONTEM_ANLAM, YONTEM_SIM, sahte_yanit  # noqa: E402
from app.motor.llm import GeminiSaglayici, LLMHatasi, LLMIstemcisi, SahteSaglayici  # noqa: E402

ALANLAR = ["tekrar", "durum", "model", "uyum", "ihlal_turu", "tespit", "bilinen", "kapsamda", "yakalanan",
           "yakalanan_kural", "yakalanan_yz", "yakalanan_no", "eslesmeyen", "hatasiz_sayfada", "yz_atilan",
           "eksik", "sure_sn", "token", "klasor", "hata"]
BASLIK_TUR = {baslik: tur for tur, (_, _, baslik) in TURLER.items()}


def sayfa_norm(yol: str | None) -> str:
    yol = "/" + (yol or "").strip().lstrip("/")
    return "/" if yol in ("/", "/index.html", "/index.htm") else yol


def tespitler(ham: dict, ihlaller: list[dict]) -> list[dict]:
    """Ham tarama + rapordaki Yorumcu bulguları → öğe düzeyinde tespitler: {denetim, sayfa, oge, metin}."""
    t = []

    def ekle(denetim, yol, oge="", html=""):
        t.append({"denetim": denetim, "sayfa": sayfa_norm(yol), "oge": oge or "", "metin": f"{oge} {html}"})

    for s in ham.get("sayfalar") or []:
        yol = s.get("yol")
        for r in (s.get("axe") or {}).get("ihlaller") or []:
            for d in r.get("dugumler") or [{}]:
                ekle(f"axe:{r['id']}", yol, d.get("hedef", ""), d.get("html", ""))
        k = s.get("klavye") or {}
        if k.get("tuzak"):
            son = (k.get("adimlar") or [{}])[-1]
            ekle("klavye:tuzak", yol, son.get("secici", ""), son.get("html", ""))
        for u in k.get("ulasilamayan") or []:
            ekle("klavye:ulasilamayan", yol, u.get("secici", ""), u.get("html", ""))
        for o in k.get("odakGorunmuyor") or []:
            ekle("klavye:odak", yol, o.get("secici", ""), o.get("html", ""))
        ya = s.get("yenidenAkis") or {}
        if (ya.get("kayma") or 0) > 1:
            ekle("akis", yol, " ".join(ya.get("tasan") or []))
        for f in s.get("formlar") if isinstance(s.get("formlar"), list) else []:
            if f.get("durum") == "duyurulmuyor":
                ekle("form", yol, "form", f.get("html", ""))
        md = s.get("medya") or {}
        for v in md.get("videolar") or []:
            if not v.get("altyazi"):
                ekle("altyazi", yol, v.get("secici", ""), v.get("html", ""))
        if md.get("hareket") and not md.get("durdurDugmesi") and (md.get("hareketAzaltilinca") or 0) > 0:
            ekle("hareket", yol, " ".join(md.get("hareketOgeler") or []))
    for i in ihlaller:
        if i.get("yontem") in (YONTEM_ANLAM, YONTEM_SIM):
            ekle(f"yz:{BASLIK_TUR.get(i.get('baslik'), '?')}", i.get("sayfa"), i.get("oge", ""))
    return t


def eslesir(hata: dict, t: dict) -> bool:
    return (t["denetim"] in hata["denetim"] and sayfa_norm(hata["sayfa"]) == t["sayfa"]
            and (not hata.get("iz") or hata["iz"] in t["metin"]))


def karsilastir(hatalar: list[dict], ts: list[dict], hatasiz: set[str]) -> dict:
    yakalanan, kural, yz = [], [], []
    for h in hatalar:
        bulan = [t for t in ts if eslesir(h, t)]
        if bulan:
            yakalanan.append(h["no"])
            (yz if all(d.startswith("yz:") for d in h["denetim"]) else kural).append(h["no"])
    fazla = [t for t in ts if not any(eslesir(h, t) for h in hatalar)]
    return {"yakalanan": yakalanan, "kural": kural, "yz": yz, "fazla": fazla,
            "hatasiz": [t for t in fazla if t["sayfa"] in hatasiz]}


def tek_tekrar(n: int, site: Path, cikti: Path, sahte: bool) -> tuple[dict, str, int, dict | None, Path]:
    klasor = cikti / f"tekrar-{n}"
    klasor.mkdir(parents=True, exist_ok=True)
    if sahte:
        llm = LLMIstemcisi(SahteSaglayici([sahte_yanit]), dakika_istek=0, token_tavani=ayarlar.AJAN_TOKEN_TAVANI,
                           ayrintili_klasor=klasor / "istemler")
        model = "sahte"
    else:
        saglayici = GeminiSaglayici(ayarlar.GEMINI_MODEL, ayarlar.GEMINI_API_KEY, dusunme=ayarlar.GEMINI_DUSUNME)
        llm = LLMIstemcisi(saglayici, dakika_istek=ayarlar.GEMINI_DAKIKA_ISTEK, token_tavani=ayarlar.AJAN_TOKEN_TAVANI,
                           ayrintili_klasor=klasor / "istemler")
        model = ayarlar.GEMINI_MODEL

    def bildir(o: dict) -> None:
        print(f"  {o['agent']} · {o['kind']}: {o['message']}", flush=True)

    bas = time.monotonic()
    try:
        sonuc = erisim_testi({"kaynak": "kod", "tur": ["erisilebilirlik"], "alan": "web"}, kaynak=site,
                             calisma=klasor, bildir=bildir, durdu_mu=lambda: False, llm=llm)
    except Exception as hata:  # noqa: BLE001
        sonuc = {"durum": "hata", "hata": f"{type(hata).__name__}: {str(hata)[:200]}"}
    sure = round(time.monotonic() - bas)
    try:
        token = llm.ozet()
    except Exception:  # noqa: BLE001
        token = None
    (klasor / "sonuc.json").write_text(json.dumps({**sonuc, "token": token, "model": model, "sure_olcum": sure},
                                                  ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return sonuc, model, sure, token, klasor


def satir_yap(n, sonuc, hatalar, hatasiz, model, sure, token, klasor) -> dict:
    satir = {k: "" for k in ALANLAR}
    satir.update(tekrar=n, durum=sonuc.get("durum"), model=model, bilinen=len(hatalar), sure_sn=sure,
                 kapsamda=sum(1 for h in hatalar if h["denetim"]), hata=sonuc.get("hata", ""),
                 klasor=str(klasor.relative_to(BACKEND)) if klasor.is_relative_to(BACKEND) else str(klasor))
    if isinstance(token, dict):
        satir["token"] = token.get("toplam") or ""
    if sonuc.get("durum") != "tamamlandi":
        return satir
    ham_dosya = klasor / "tarama" / "erisim.json"
    ham = json.loads(ham_dosya.read_text(encoding="utf-8")) if ham_dosya.is_file() else {}
    b = sonuc["bolumler"]
    ts = tespitler(ham, b["ihlaller"])
    k = karsilastir(hatalar, ts, hatasiz)
    satir.update(uyum=b["ozet"]["uyum"], ihlal_turu=len(b["ihlaller"]), tespit=len(ts), yakalanan=len(k["yakalanan"]),
                 yakalanan_kural=len(k["kural"]), yakalanan_yz=len(k["yz"]),
                 yakalanan_no=" ".join(map(str, k["yakalanan"])), eslesmeyen=len(k["fazla"]),
                 hatasiz_sayfada=len(k["hatasiz"]), yz_atilan=(sonuc.get("yorumcu") or {}).get("atilan", ""),
                 eksik="evet" if sonuc.get("eksik") else "")
    satir["_fazla"] = k["fazla"]
    return satir


def eski_sonuc(n: int, cikti: Path):
    dosya = cikti / f"tekrar-{n}" / "sonuc.json"
    if not dosya.is_file():
        return None
    s = json.loads(dosya.read_text(encoding="utf-8"))
    return s, s.get("model", ""), s.get("sure_olcum", ""), s.get("token"), dosya.parent


def ort(degerler: list) -> str:
    sayilar = [float(v) for v in degerler if v not in ("", None)]
    if not sayilar:
        return "–"
    o = statistics.mean(sayilar)
    return f"{o:.1f} ({min(sayilar):g}–{max(sayilar):g})" if len(sayilar) > 1 else f"{o:g}"


def ozet_yaz(satirlar: list[dict], hatalar: list[dict], site: Path, cikti: Path) -> None:
    with open(cikti / "olcum.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=ALANLAR, extrasaction="ignore")
        w.writeheader()
        w.writerows(satirlar)
    tamam = [s for s in satirlar if s["durum"] == "tamamlandi"]
    N = len(hatalar)
    kapsam = [h for h in hatalar if h["denetim"]]
    kural_k = [h for h in kapsam if any(not d.startswith("yz:") for d in h["denetim"])]
    yz_k = [h for h in kapsam if all(d.startswith("yz:") for d in h["denetim"])]
    s = [f"# Erişilebilirlik ölçümü — {site.name}", "",
         f"Oluşturma: {datetime.now():%d.%m.%Y %H:%M} · {len(tamam)}/{len(satirlar)} tekrar tamamlandı · "
         f"{N} bilinen hata ({len(kapsam)} kapsamda: {len(kural_k)} kural, {len(yz_k)} yalnızca yapay zekâ; "
         f"kapsam dışı: {', '.join(str(h['no']) for h in hatalar if not h['denetim']) or 'yok'})", "",
         "| Ölçüt | Ortalama (en düşük–en yüksek) |", "|---|---|",
         f"| Yakalanan bilinen hata | {ort([x['yakalanan'] for x in tamam])} / {N} |",
         f"| — kapsamdaki hatalar içinde | {ort([x['yakalanan'] for x in tamam])} / {len(kapsam)} |",
         f"| — kural kapsamındakiler | {ort([x['yakalanan_kural'] for x in tamam])} / {len(kural_k)} |",
         f"| — yalnızca yapay zekânın kapsamındakiler | {ort([x['yakalanan_yz'] for x in tamam])} / {len(yz_k)} |",
         f"| Eşleşmeyen tespit (elle incelenecek) | {ort([x['eslesmeyen'] for x in tamam])} |",
         f"| Hatasız sayfalarda tespit (yanlış alarm) | {ort([x['hatasiz_sayfada'] for x in tamam])} |",
         f"| Yorumcu'nun uydurduğu için atılan bulgu | {ort([x['yz_atilan'] for x in tamam])} |",
         f"| Rapordaki ihlal türü | {ort([x['ihlal_turu'] for x in tamam])} |",
         f"| WCAG uyumu (%) | {ort([x['uyum'] for x in tamam])} |",
         f"| Süre (sn) | {ort([x['sure_sn'] for x in tamam])} |",
         f"| Token | {ort([x['token'] for x in tamam])} |", "",
         "## Bilinen hatalar", "", "| No | Sayfa | WCAG | Denetim | Yakalandığı tekrar |", "|---|---|---|---|---|"]
    for h in hatalar:
        kac = sum(1 for x in tamam if str(h["no"]) in str(x["yakalanan_no"]).split())
        s.append(f"| {h['no']} | {h['sayfa']} | {h['wcag']} | {', '.join(h['denetim']) or 'kapsam dışı'} | "
                 f"{kac}/{len(tamam)} |")
    eksik = [x for x in tamam if x["eksik"]]
    if eksik:
        s += ["", f"Not: {len(eksik)} tekrarda Yorumcu tamamlanamadı (rapor eksik); yapay zekâ satırları bu tekrarlarda boş."]
    hatali = [x for x in satirlar if x["durum"] != "tamamlandi"]
    if hatali:
        s += ["", "## Tamamlanmayan tekrarlar", ""] + [f"- tekrar {x['tekrar']}: {x['durum']} — {x['hata']}" for x in hatali]
    (cikti / "ozet.md").write_text("\n".join(s) + "\n", encoding="utf-8")

    e = [f"# Elle inceleme — {site.name}", "",
         "Hiçbir bilinen hatayla eşleşmeyen tespitler. Her biri için karar: **gerçek sorun** / **yanlış alarm**.", ""]
    for x in tamam:
        for t in x.get("_fazla", []):
            e += [f"- Tekrar {x['tekrar']} · `{t['denetim']}` · {t['sayfa']} · `{t['oge'][:120]}` — Karar: "]
    (cikti / "elle-inceleme.md").write_text("\n".join(e) + "\n", encoding="utf-8")


def main() -> int:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--site", default="ornekler/degerlendirme/cinaralti-kutuphane")
    a.add_argument("--tekrar", type=int, default=3)
    a.add_argument("--cikti", default="olcum-sonuclari/erisim")
    a.add_argument("--sahte", action="store_true", help="Gemini yerine hazır yanıt (kota harcanmaz)")
    a.add_argument("--yalnizca-ozet", action="store_true")
    s = a.parse_args()

    site = (BACKEND / s.site).resolve()
    anahtar = site.parent / f"{site.name}-bilinen-hatalar.json"
    eslesme_dosyasi = site.parent / f"{site.name}-eslesme.json"
    if not site.is_dir() or not anahtar.is_file() or not eslesme_dosyasi.is_file():
        print(f"Site, cevap anahtarı ya da eşleşme dosyası bulunamadı:\n  {site}\n  {anahtar}\n  {eslesme_dosyasi}",
              file=sys.stderr)
        return 2
    veri = json.loads(anahtar.read_text(encoding="utf-8"))
    eslesme = json.loads(eslesme_dosyasi.read_text(encoding="utf-8"))["eslesme"]
    hatalar = [{**h, **eslesme.get(str(h["no"]), {"denetim": [], "iz": None})} for h in veri["hatalar"]]
    hatasiz = {sayfa_norm(p) for p in veri.get("hatasiz_sayfalar") or []}
    cikti = (BACKEND / s.cikti).resolve()
    cikti.mkdir(parents=True, exist_ok=True)
    if not s.sahte and not s.yalnizca_ozet and not ayarlar.GEMINI_API_KEY:
        print("GEMINI_API_KEY yok (.env). Denemek için --sahte kullan.", file=sys.stderr)
        return 2

    satirlar = []
    for n in range(1, s.tekrar + 1):
        eski = eski_sonuc(n, cikti)
        if eski and (eski[0].get("durum") == "tamamlandi" or s.yalnizca_ozet):
            print(f"Tekrar {n}: önceden bitmiş, atlandı.")
            satirlar.append(satir_yap(n, eski[0], hatalar, hatasiz, *eski[1:]))
            continue
        if s.yalnizca_ozet:
            continue
        print(f"Tekrar {n}/{s.tekrar} başlıyor ({site.name})", flush=True)
        try:
            sonuc, model, sure, token, klasor = tek_tekrar(n, site, cikti, s.sahte)
        except LLMHatasi as hata:
            print(f"Başlatılamadı: {hata}", file=sys.stderr)
            return 2
        satir = satir_yap(n, sonuc, hatalar, hatasiz, model, sure, token, klasor)
        print(f"Tekrar {n}: {satir['durum']} · yakalanan {satir['yakalanan']}/{len(hatalar)} "
              f"(kural {satir['yakalanan_kural']}, yapay zekâ {satir['yakalanan_yz']}) · eşleşmeyen "
              f"{satir['eslesmeyen']} · {satir['sure_sn']} sn", flush=True)
        satirlar.append(satir)
    ozet_yaz(satirlar, hatalar, site, cikti)
    print(f"Bitti. Özet: {cikti / 'ozet.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
