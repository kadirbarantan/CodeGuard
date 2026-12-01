"""Arayüz testinin Playwright sandbox'ını siteden ve veritabanından bağımsız denemek için (belge 33).

backend klasöründe, .venv açıkken ve Docker Desktop çalışırken:

    python araclar/arayuz_dene.py http://localhost:8080
    python araclar/arayuz_dene.py http://localhost:8080 ornekler/gorev-panosu-referans-testler

Önce Keşif çalışır ve Sayfa Haritası'nı yazar (sayfalar, etkileşimli öğeler, formlar, kırık bağlantılar, konsol
hataları). Test klasörü verilirse testler de çalışır: kaç test geçti / kaldı, kalan testlerin süzülmüş hatası
(satır, hata, adres) ve etkileşim kapsamı (sayfa bazında, kapsanmayan öğelerle).

Geliştirme sitesini açmak için ayrı bir pencerede (backend klasöründe):

    python -m http.server 8080 --directory ornekler/gorev-panosu

--json: sonucun tamamını JSON olarak yazar. Çıktı klasörü verilmezse geçici bir klasör kullanılır.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/ klasörü

from app.motor.arayuz import kapsama, tarayici  # noqa: E402
from app.motor.sandbox import SandboxHatasi  # noqa: E402

DURUM_METNI = {
    "tamam": "tamam",
    "zaman_asimi": "ZAMAN AŞIMI (süre doldu, kapsayıcı durduruldu)",
    "bellek_asimi": "BELLEK AŞIMI",
    "calisma_hatasi": "ÇALIŞMA HATASI (sonuç dosyası yok)",
    "durduruldu": "durduruldu",
}


def harita_yazdir(sonuc: dict) -> None:
    print(f"Keşif: {DURUM_METNI.get(sonuc['durum'], sonuc['durum'])} ({sonuc['kapsayici']['sure_sn']} sn)")
    harita = sonuc["harita"]
    if not harita:
        print(sonuc["kapsayici"]["gunluk_sonu"][-1500:])
        return
    for sayfa in harita["sayfalar"]:
        ek = ""
        if sayfa.get("hata"):
            ek = f"  açılamadı: {sayfa['hata']}"
        elif (sayfa.get("durum") or 200) >= 400:
            ek = f"  HTTP {sayfa['durum']}"
        elif sayfa.get("yonlendirme"):
            ek = f"  → {sayfa['yonlendirme']} (yönlendiriyor)"
        else:
            ek = f"  {len(sayfa.get('ogeler') or [])} etkileşimli öğe, {len(sayfa.get('formlar') or [])} form"
        print(f"  {sayfa['yol']:<24}{ek}")
    for kirik in harita["kirik_baglantilar"]:
        print(f"  Kırık bağlantı: {kirik['yol']} (HTTP {kirik['durum']}), bağlantı veren: {', '.join(kirik['kaynaklar'])}")
    for hata in harita["konsol_hatalari"][:5]:
        print(f"  Konsol hatası ({hata['yol']}): {hata['mesaj'][:120]}")
    if harita.get("engellenen_istekler"):
        print(f"  Dış adreslere giden {len(harita['engellenen_istekler'])} istek durduruldu (K5).")


def test_yazdir(sonuc: dict, harita: dict | None) -> dict:
    print(f"\nTestler: {DURUM_METNI.get(sonuc['durum'], sonuc['durum'])} ({sonuc['kapsayici']['sure_sn']} sn)")
    junit = sonuc["testler"]
    if junit:
        print(f"  {junit['toplam']} test: {junit['gecti']} geçti, {junit['kaldi']} kaldı, {junit['hata']} hata, "
              f"{junit['atlandi']} atlandı")
    else:
        print(sonuc["kapsayici"]["gunluk_sonu"][-1500:])
    for hata in sonuc["hatalar"]:
        print(f"  ✗ {hata['test']}")
        print(f"      satır: {hata.get('satir')}")
        print(f"      hata:  {hata['hata'].splitlines()[0][:150]}")
        print(f"      adres: {hata.get('adres')}")
    k = kapsama.etkilesim_kapsami(harita, sonuc["gorunen"], sonuc["etkilesimler"])
    oran = round(100 * k["kapsanan"] / k["toplam"], 1) if k["toplam"] else 0
    print(f"\nEtkileşim kapsamı: {k['kapsanan']} / {k['toplam']} öğe (%{oran})")
    for s in k["sayfalar"]:
        print(f"  {s['yol']:<24}{s['kapsanan']} / {s['toplam']}" + (f"   kapsanmayan: {', '.join(s['eksik'])}" if s["eksik"] else ""))
    return k


def main() -> int:
    ayristirici = argparse.ArgumentParser(description="Arayüz testi sandbox'ını dener (Keşif + isteğe bağlı testler).")
    ayristirici.add_argument("url", help="test edilecek sitenin adresi (ör. http://localhost:8080)")
    ayristirici.add_argument("testler", nargs="?", help="Playwright testlerinin klasörü (pytest)")
    ayristirici.add_argument("--cikti", help="çıktı klasörü (varsayılan: geçici klasör)")
    ayristirici.add_argument("--json", action="store_true", help="sonucun tamamını JSON olarak yaz")
    secenek = ayristirici.parse_args()

    try:
        tarayici.hazirlik_denetle()
        cikti = Path(secenek.cikti) if secenek.cikti else None
        kesif = tarayici.kesif(secenek.url, cikti / "kesif" if cikti else None)
        sonuc = {"kesif": kesif}
        if not secenek.json:
            harita_yazdir(kesif)
        if secenek.testler:
            test = tarayici.test(secenek.url, secenek.testler, cikti / "test" if cikti else None)
            sonuc["test"] = test
            if secenek.json:
                sonuc["etkilesim"] = kapsama.etkilesim_kapsami(kesif["harita"], test["gorunen"], test["etkilesimler"])
            else:
                test_yazdir(test, kesif["harita"])
    except SandboxHatasi as hata:
        print(f"Sandbox hatası: {hata}", file=sys.stderr)
        return 2
    if secenek.json:
        print(json.dumps(sonuc, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
