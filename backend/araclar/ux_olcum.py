"""Kullanılabilirlik (UX) değerlendirme ölçümü: değerlendirme sitesinde UX ajanını tekrar tekrar çalıştırıp
bilinen sorunlarla karşılaştırır (belge 58, 59; başarım raporu bölüm 6).

Ajan sitedeki akışın aynısıyla çalışır (app.motor.ux.ux_testi: ölçüm + kurallar + UX Yorumcu). Bu betik yalnızca
çalıştırır, bilinen sorunlarla eşleştirir ve toplar. Kaldığı yerden devam eder: bitmiş tekrarlar atlanır.

Eşleştirme: bir bilinen sorun, denetimlerinden birinden (cta_ilk_ekran, logo_konum ...) gelen ve aynı sayfadaki bir
bulguyla yakalanmış sayılır. Bilinen sorunun ya da bulgunun sayfası "Genel" ise yalnızca denetime bakılır.
Cevap anahtarında denetim yoksa (değerlendirme sitesi kurallara bakılmadan hazırlandı) sorun numarası → denetimler
<site>-eslesme.json'dan okunur; ölçüm sonuçları görülmeden yazılır. Denetimi boş olan sorun "kural kapsamı dışı"dır:
yakalanma oranında ayrıca gösterilir.
Raporda görünen bulgular (Yorumcu'nun elemedikleri) sayılır; ölçümün kendi adayları ayrıca verilir.

Kullanım (backend klasöründe):
  python araclar/ux_olcum.py                         # ornekler/degerlendirme/atlas-spor, 3 tekrar, Gemini
  python araclar/ux_olcum.py --tekrar 1              # önce bir kez
  python araclar/ux_olcum.py --sahte --cikti olcum-sonuclari/ux-deneme   # kota harcamadan betiği dene
  python araclar/ux_olcum.py --yalnizca-ozet         # çalıştırmadan tabloları yeniden üret

Çıktılar (varsayılan olcum-sonuclari/ux/):
  olcum.csv         her tekrar bir satır
  ozet.md           ortalamalar ve her bilinen sorunun kaç tekrarda yakalandığı
  elle-inceleme.md  bilinen listede olmayan bulgular (elle: gerçek sorun mu, yanlış alarm mı)
  tekrar-<n>/       ölçüm çıktısı (ux.json, ekran görüntüleri), istemler, sonuc.json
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
from app.motor.llm import GeminiSaglayici, LLMHatasi, LLMIstemcisi, SahteSaglayici  # noqa: E402
from app.motor.ux import ux_testi  # noqa: E402
from app.motor.ux.yorumcu import sahte_yanit  # noqa: E402

ALANLAR = ["tekrar", "durum", "model", "skor", "desen", "renk", "aday", "bulgu", "elenen", "atilan", "bilinen",
           "yakalanan", "yakalanan_no", "olcum_yakalanan", "listede_olmayan", "sure_sn", "token", "klasor", "hata"]


def sayfa_norm(yol: str | None) -> str:
    yol = (yol or "").strip()
    if not yol or yol.lower() in ("genel", "tüm sayfalar", "tum sayfalar"):
        return "Genel"
    yol = "/" + yol.lstrip("/")
    return "/" if yol in ("/index.html", "/index.htm") else yol


def ayir(kanit: str) -> tuple[str, str]:
    """'cta_ilk_ekran@/programlar.html' → ('cta_ilk_ekran', '/programlar.html')."""
    denetim, _, sayfa = (kanit or "").partition("@")
    return denetim, sayfa_norm(sayfa)


def denetimler(sorun: dict) -> list[str]:
    d = sorun.get("denetim") or []
    return [d] if isinstance(d, str) else list(d)


def eslesir(sorun: dict, denetim: str, sayfa: str) -> bool:
    if denetim not in denetimler(sorun):
        return False
    s = sayfa_norm(sorun.get("sayfa"))
    return s == "Genel" or sayfa == "Genel" or s == sayfa


def karsilastir(sorunlar: list[dict], bulgular: list[dict], adaylar: list[dict]) -> dict:
    gorunen = [ayir(b.get("kanit", "")) + (b,) for b in bulgular if not b.get("elendi")]
    yakalanan = [s["no"] for s in sorunlar if any(eslesir(s, d, p) for d, p, _ in gorunen)]
    olcum = [s["no"] for s in sorunlar if any(eslesir(s, a["denetim"], sayfa_norm(a["sayfa"])) for a in adaylar)]
    fazla = [b for d, p, b in gorunen if not any(eslesir(s, d, p) for s in sorunlar)]
    return {"yakalanan": yakalanan, "olcum_yakalanan": olcum, "fazla": fazla}


def tek_tekrar(n: int, site: Path, sorunlar: list[dict], cikti: Path, sahte: bool) -> dict:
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
        sonuc = ux_testi({"kaynak": "kod", "alan": "web"}, kaynak=site, calisma=klasor, bildir=bildir,
                         durdu_mu=lambda: False, llm=llm)
    except Exception as hata:  # noqa: BLE001
        sonuc = {"durum": "hata", "hata": f"{type(hata).__name__}: {str(hata)[:200]}"}
    sure = round(time.monotonic() - bas)
    try:
        token = llm.ozet()
    except Exception:  # noqa: BLE001
        token = None
    (klasor / "sonuc.json").write_text(json.dumps({**sonuc, "token": token, "model": model}, ensure_ascii=False,
                                                  indent=2, default=str), encoding="utf-8")
    return satir_yap(n, sonuc, sorunlar, model, sure, token, klasor)


def satir_yap(n, sonuc, sorunlar, model, sure, token, klasor) -> dict:
    satir = {k: "" for k in ALANLAR}
    satir.update(tekrar=n, durum=sonuc.get("durum"), model=model, bilinen=len(sorunlar), sure_sn=sure,
                 klasor=str(klasor.relative_to(BACKEND)) if klasor.is_relative_to(BACKEND) else str(klasor),
                 hata=sonuc.get("hata", ""))
    if isinstance(token, dict):
        satir["token"] = token.get("toplam") or (token.get("giris", 0) + token.get("cikis", 0)) or ""
    if sonuc.get("durum") != "tamamlandi":
        return satir
    d, y = sonuc["degerlendirme"], sonuc["yorum"]
    k = karsilastir(sorunlar, y["bulgular"], d["adaylar"])
    satir.update(skor=d["ux"]["skor"], desen=d["ux"]["desen"], renk=d["ux"]["renk"], aday=len(d["adaylar"]),
                 bulgu=sum(1 for b in y["bulgular"] if not b.get("elendi")), elenen=len(y.get("elenen") or []),
                 atilan=y.get("atilan", 0), yakalanan=len(k["yakalanan"]),
                 yakalanan_no=" ".join(map(str, k["yakalanan"])), olcum_yakalanan=len(k["olcum_yakalanan"]),
                 listede_olmayan=len(k["fazla"]))
    satir["_fazla"] = k["fazla"]
    return satir


def eski_satir(n: int, sorunlar: list[dict], cikti: Path) -> dict | None:
    dosya = cikti / f"tekrar-{n}" / "sonuc.json"
    if not dosya.is_file():
        return None
    sonuc = json.loads(dosya.read_text(encoding="utf-8"))
    return satir_yap(n, sonuc, sorunlar, sonuc.get("model", ""), "", sonuc.get("token"), dosya.parent)


def ort(degerler: list) -> str:
    sayilar = [float(v) for v in degerler if v not in ("", None)]
    if not sayilar:
        return "–"
    o = statistics.mean(sayilar)
    return f"{o:.1f} ({min(sayilar):g}–{max(sayilar):g})" if len(sayilar) > 1 else f"{o:g}"


def ozet_yaz(satirlar: list[dict], sorunlar: list[dict], site: Path, cikti: Path) -> None:
    with open(cikti / "olcum.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=ALANLAR, extrasaction="ignore")
        w.writeheader()
        w.writerows(satirlar)
    tamam = [s for s in satirlar if s["durum"] == "tamamlandi"]
    N = len(sorunlar)
    kapsam = [x for x in sorunlar if denetimler(x)]
    s = [f"# UX ölçümü — {site.name}", "", f"Oluşturma: {datetime.now():%d.%m.%Y %H:%M} · "
         f"{len(tamam)}/{len(satirlar)} tekrar tamamlandı · {N} bilinen sorun", "",
         "| Ölçüt | Ortalama (en düşük–en yüksek) |", "|---|---|",
         f"| UX skoru | {ort([x['skor'] for x in tamam])} |",
         f"| Okuma deseni | {ort([x['desen'] for x in tamam])} |",
         f"| Renk uyumu | {ort([x['renk'] for x in tamam])} |",
         f"| Bulgu (raporda) | {ort([x['bulgu'] for x in tamam])} |",
         f"| Yakalanan bilinen sorun (raporda) | {ort([x['yakalanan'] for x in tamam])} / {N} |",
         f"| Yakalanan bilinen sorun (ölçüm adayları) | {ort([x['olcum_yakalanan'] for x in tamam])} / {N} |",
         f"| Kural kapsamındaki bilinen sorun | {len(kapsam)} / {N} (kapsam dışı: "
         f"{', '.join(str(x['no']) for x in sorunlar if not denetimler(x)) or 'yok'}) |",
         f"| Listede olmayan bulgu | {ort([x['listede_olmayan'] for x in tamam])} |",
         f"| Yorumcu'nun elediği aday | {ort([x['elenen'] for x in tamam])} |",
         f"| Süre (sn) | {ort([x['sure_sn'] for x in tamam])} |", "",
         "## Bilinen sorunlar", "", "| No | Sayfa | Denetim | Yakalandığı tekrar |", "|---|---|---|---|"]
    for sorun in sorunlar:
        kac = sum(1 for x in tamam if str(sorun["no"]) in str(x["yakalanan_no"]).split())
        s.append(f"| {sorun['no']} | {sorun.get('sayfa', '')} | {', '.join(denetimler(sorun)) or 'kapsam dışı'} | "
                 f"{kac}/{len(tamam)} |")
    hatali = [x for x in satirlar if x["durum"] != "tamamlandi"]
    if hatali:
        s += ["", "## Tamamlanmayan tekrarlar", ""] + [f"- tekrar {x['tekrar']}: {x['durum']} — {x['hata']}" for x in hatali]
    (cikti / "ozet.md").write_text("\n".join(s) + "\n", encoding="utf-8")

    e = [f"# Elle inceleme — {site.name}", "",
         "Bilinen listede olmayan bulgular. Her biri için karar: **gerçek sorun** / **yanlış alarm**.", ""]
    for x in tamam:
        for b in x.get("_fazla", []):
            e += [f"## Tekrar {x['tekrar']} · {b.get('onem')} · {b.get('sayfa')} · `{b.get('kanit')}`",
                  f"**{b.get('baslik')}**", "", b.get("aciklama", ""), "", "Karar: ", ""]
    (cikti / "elle-inceleme.md").write_text("\n".join(e) + "\n", encoding="utf-8")


def main() -> int:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--site", default="ornekler/degerlendirme/atlas-spor")
    a.add_argument("--anahtar", help="varsayılan: <site>-bilinen-sorunlar.json")
    a.add_argument("--tekrar", type=int, default=3)
    a.add_argument("--cikti", default="olcum-sonuclari/ux")
    a.add_argument("--sahte", action="store_true", help="Gemini yerine hazır yanıt (kota harcanmaz)")
    a.add_argument("--yalnizca-ozet", action="store_true")
    s = a.parse_args()

    site = (BACKEND / s.site).resolve()
    anahtar = Path(s.anahtar) if s.anahtar else site.parent / f"{site.name}-bilinen-sorunlar.json"
    if not anahtar.is_absolute():
        anahtar = (BACKEND / anahtar).resolve()
    if not site.is_dir() or not anahtar.is_file():
        print(f"Site ya da cevap anahtarı bulunamadı:\n  {site}\n  {anahtar}", file=sys.stderr)
        return 2
    sorunlar = json.loads(anahtar.read_text(encoding="utf-8")).get("sorunlar", [])
    eslesme_dosyasi = site.parent / f"{site.name}-eslesme.json"
    if eslesme_dosyasi.is_file():
        eslesme = json.loads(eslesme_dosyasi.read_text(encoding="utf-8")).get("eslesme", {})
        for sorun in sorunlar:
            if "denetim" not in sorun and str(sorun["no"]) in eslesme:
                sorun["denetim"] = eslesme[str(sorun["no"])]
    cikti = (BACKEND / s.cikti).resolve()
    cikti.mkdir(parents=True, exist_ok=True)
    if not s.sahte and not s.yalnizca_ozet and not ayarlar.GEMINI_API_KEY:
        print("GEMINI_API_KEY yok (.env). Denemek için --sahte kullan.", file=sys.stderr)
        return 2

    satirlar = []
    for n in range(1, s.tekrar + 1):
        eski = eski_satir(n, sorunlar, cikti)
        if eski and (eski["durum"] == "tamamlandi" or s.yalnizca_ozet):
            print(f"Tekrar {n}: önceden bitmiş, atlandı.")
            satirlar.append(eski)
            continue
        if s.yalnizca_ozet:
            continue
        print(f"Tekrar {n}/{s.tekrar} başlıyor ({site.name})", flush=True)
        try:
            satir = tek_tekrar(n, site, sorunlar, cikti, s.sahte)
        except LLMHatasi as hata:
            print(f"Başlatılamadı: {hata}", file=sys.stderr)
            return 2
        print(f"Tekrar {n}: {satir['durum']} · skor {satir['skor']} · bulgu {satir['bulgu']} · "
              f"yakalanan {satir['yakalanan']}/{len(sorunlar)} · {satir['sure_sn']} sn", flush=True)
        satirlar.append(satir)
    ozet_yaz(satirlar, sorunlar, site, cikti)
    print(f"Bitti. Özet: {cikti / 'ozet.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
