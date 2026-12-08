"""UI ajanlarını (Keşif → UI Planlayıcı → UI Test Yazıcı → UI Doğrulayıcı) siteden ve veritabanından bağımsız
denemek için (belge 36). Gerçek motorla aynı kod çalışır (app/motor/arayuz.arayuz_testi).

backend klasöründe, .venv açıkken ve Docker Desktop çalışırken; geliştirme sitesi ayrı bir pencerede açık:

    python -m http.server 8080 --directory ornekler/gorev-panosu

    python araclar/arayuz_ajan_dene.py http://localhost:8080 --sahte      (anahtarsız; sahte senaryo)
    python araclar/arayuz_ajan_dene.py --kod ornekler/gorev-panosu --sahte (koddan başlatma: statik site, belge 40)
    python araclar/arayuz_ajan_dene.py http://localhost:8080              (Gemini; backend/.env'deki anahtar)

--karsilastir <json>: bulunan Olası Hataları cevap anahtarıyla eşleştirir (varsayılan: geliştirme sitesininki,
ornekler/gorev-panosu-bilinen-hatalar.json). Eşleştirme önerisi (belge 36): aynı sayfa ve aynı ya da benzer akış;
sayfada tek eşleşmemiş bilinen hata kaldıysa akış adı farklı olsa da eşleşir. Son sayım yine elle denetlenir.

Çıktılar backend/ajan-ciktilari/arayuz-<zaman>/ altında (istemler, turlar, sonuc.json); bu klasör .gitignore'da.
"""
import argparse
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/ klasörü

from app.motor import arayuz  # noqa: E402
from app.motor.llm import GeminiSaglayici, LLMIstemcisi, SahteSaglayici  # noqa: E402

BACKEND = Path(__file__).resolve().parents[1]
VARSAYILAN_ANAHTAR = BACKEND / "ornekler" / "gorev-panosu-bilinen-hatalar.json"
DOLGU = {"ve", "ile", "bir", "the", "sayfa", "sayfası", "akışı", "akış"}


def _sayfa(yol: str | None) -> str:
    yol = (yol or "/").split("?")[0]
    if not yol.startswith("/"):
        yol = "/" + yol
    return yol[: -len("index.html")] if yol.endswith("/index.html") else yol


def _kelimeler(metin: str | None) -> set[str]:
    return {k for k in re.findall(r"\w+", (metin or "").casefold()) if k not in DOLGU and len(k) > 2}


def karsilastir(bulunan: list[dict], bilinen: list[dict]) -> tuple[list[tuple[dict, dict]], list[dict], list[dict]]:
    """(eşleşenler [(bilinen, bulunan)], kaçırılan bilinenler, eşleşmeyen bulunanlar)."""
    kalan = list(bilinen)
    eslesen, fazla = [], []
    for h in bulunan:
        adaylar = [b for b in kalan if _sayfa(b.get("sayfa")) == _sayfa(h.get("sayfa"))]
        secilen = None
        if adaylar:
            puan = sorted(((len(_kelimeler(b.get("akis")) & _kelimeler(h.get("akis"))), i) for i, b in enumerate(adaylar)),
                          reverse=True)
            if puan[0][0] > 0:
                secilen = adaylar[puan[0][1]]
            elif len(adaylar) == 1:
                secilen = adaylar[0]
        if secilen:
            kalan.remove(secilen)
            eslesen.append((secilen, h))
        else:
            fazla.append(h)
    return eslesen, kalan, fazla


def llm_kur(sahte: bool, klasor: Path) -> LLMIstemcisi:
    if sahte:
        from app.motor.birim.sahte_senaryo import arac_yanitlari_yukle, senaryo_yukle
        saglayici = SahteSaglayici(senaryo_yukle(arayuz.SAHTE_SENARYO), arac_yanitlari_yukle(arayuz.SAHTE_SENARYO))
        return LLMIstemcisi(saglayici, dakika_istek=0, ayrintili_klasor=klasor / "istemler")
    from app import ayarlar
    if not ayarlar.GEMINI_API_KEY:
        sys.exit("backend/.env'de GEMINI_API_KEY yok. Anahtarsız denemek için --sahte.")
    saglayici = GeminiSaglayici(ayarlar.GEMINI_MODEL, ayarlar.GEMINI_API_KEY, dusunme=ayarlar.GEMINI_DUSUNME)
    return LLMIstemcisi(saglayici, dakika_istek=ayarlar.GEMINI_DAKIKA_ISTEK, token_tavani=ayarlar.AJAN_TOKEN_TAVANI,
                        ayrintili_klasor=klasor / "istemler")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("adres", nargs="?", help="Test edilecek sitenin adresi, ör. http://localhost:8080")
    ap.add_argument("--kod", help="Adres yerine yüklenen kod gibi bir klasör (statik site; kapsayıcının içinde açılır)")
    ap.add_argument("--sahte", action="store_true", help="Anahtarsız: UI ajanlarının yanıtları sahte senaryodan")
    ap.add_argument("--tur", type=int, default=arayuz.EN_FAZLA_TUR, help="En fazla tur (varsayılan 3)")
    ap.add_argument("--karsilastir", default=str(VARSAYILAN_ANAHTAR), help="Cevap anahtarı (bilinen hatalar JSON)")
    ap.add_argument("--cikti", help="Çıktı klasörü (varsayılan ajan-ciktilari/arayuz-<zaman>)")
    a = ap.parse_args()
    if bool(a.adres) == bool(a.kod):
        ap.error("Ya site adresi ya da --kod <klasör> ver.")

    klasor = Path(a.cikti or BACKEND / "ajan-ciktilari" / f"arayuz-{time.strftime('%Y%m%d-%H%M%S')}").resolve()
    klasor.mkdir(parents=True, exist_ok=True)
    llm = llm_kur(a.sahte, klasor)
    secim = ({"kaynak": "url", "url": a.adres, "tur": ["arayuz"], "alan": "web"} if a.adres else
             {"kaynak": "kod", "tur": ["arayuz"], "alan": "web", "baslatmaKomutu": ""})
    kaynak = Path(a.kod).resolve() if a.kod else None
    baslangic = time.monotonic()

    def bildir(olay: dict) -> None:
        m = olay.get("metrics") or {}
        print(f"[{time.monotonic() - baslangic:6.1f} sn] {olay.get('agent')} · {olay.get('kind')}: {olay.get('message')}"
              f"  (etkileşim {m.get('uiCovered')}/{m.get('uiTotal')}, geçen {m.get('passed')}, olası hata {m.get('bugs')},"
              f" çalıştırılamadı {m.get('calistirilamadi')})", flush=True)

    sonuc = arayuz.arayuz_testi(secim, kaynak=kaynak, llm=llm, calisma=klasor, bildir=bildir, durdu_mu=lambda: False,
                                en_fazla_tur=a.tur)
    sonuc["token"] = llm.ozet()
    (klasor / "sonuc.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    if sonuc["durum"] != "tamamlandi":
        print(f"\nTest tamamlanamadı: {sonuc.get('hata')}")
        return 1
    rapor = arayuz.arayuz_raporu(sonuc, secim, birim=None, run_id="deneme", proje="deneme", tarih=time.strftime("%Y-%m-%d"))
    (klasor / "rapor.json").write_text(json.dumps(rapor, ensure_ascii=False, indent=1), encoding="utf-8")

    t, e = sonuc["testler"], sonuc["etkilesim"]
    print(f"\n== Sonuç ({time.monotonic() - baslangic:.0f} sn, {sonuc['tur_sayisi']} tur; {sonuc.get('bitis_nedeni')})")
    print(f"Testler: {t['toplam']} ({t['gecti']} geçti, {t['olasi_hata']} Olası Hata, {t['calistirilamadi']} çalıştırılamadı)"
          + (f"; incelenecek (çıkarılan) {len(sonuc['incelenecek_testler'])}: {', '.join(sonuc['incelenecek_testler'])}"
             if sonuc["incelenecek_testler"] else "")
          + (f"; değerlendirilemeyen (kaldı, model yanıt vermedi) {len(sonuc['degerlendirilemeyen_testler'])}"
             if sonuc.get("degerlendirilemeyen_testler") else ""))
    print(f"Etkileşim kapsamı: {e['kapsanan']}/{e['toplam']} (ilk tur {sonuc['ilk_etkilesim']})")
    for s in sonuc["sayfalar"]:
        print(f"  {s['yol']:<22} {s['kapsanan']}/{s['toplam']}" + (f"  eksik: {', '.join(s['eksik'])}" if s["eksik"] else ""))
    print("Akışlar:")
    for ak in sonuc["akislar"]:
        print(f"  [{ak['durum']}] {ak['ad']} ({ak['sayfa']})" + (f" — {ak['neden']}" if ak.get("neden") else ""))
    if sonuc["testsiz_akislar"]:
        print(f"  Test yazılmayan akışlar: {', '.join(sonuc['testsiz_akislar'])}")
    print(f"Olası hatalar ({len(sonuc['olasi_hatalar'])}):")
    for h in sonuc["olasi_hatalar"]:
        print(f"  - {h['baslik']} [{h['sayfa']} · {h.get('akis')}] ({h.get('kaynak')}{' · ' + h['test'] if h.get('test') else ''})")
    tok = sonuc["token"]
    print(f"Model: {tok['model']}, {tok['istek']} istek, {tok['toplam']:,} token".replace(",", "."))

    anahtar = Path(a.karsilastir)
    if anahtar.is_file():
        bilinen = json.loads(anahtar.read_text(encoding="utf-8"))["hatalar"]
        eslesen, kacan, fazla = karsilastir(sonuc["olasi_hatalar"], bilinen)
        print(f"\nCevap anahtarı ({anahtar.name}): bilinen {len(bilinen)} hatadan {len(eslesen)}'i yakalandı.")
        for b, h in eslesen:
            print(f"  [+] #{b['no']} {b['akis']} ← {h['baslik']}")
        for b in kacan:
            print(f"  [-] #{b['no']} {b['sayfa']} · {b['akis']}: {b['ozet']}")
        for h in fazla:
            print(f"  [?] eşleşmeyen: {h['baslik']} [{h['sayfa']}] (elle denetle: yanlış alarm mı, başka bir hata mı)")
    print(f"\nÇıktılar: {klasor}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
