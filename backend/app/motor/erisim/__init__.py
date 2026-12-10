"""Erişilebilirlik testi (belge 53): kurala dayalı WCAG 2.2 AA taraması; LLM kullanılmaz.

Akış: (koddan ise statik siteyi bul) → Playwright kapsayıcısında `erisim` kipi (Keşif + axe-core + klavye + 320 px +
form duyurusu + medya / hareket; sandbox/playwright/erisim.py) → ham sonuç (erisim.json) → rapor (frontend
mock/erisimReport.js biçimi). gercek_motor bu modüldeki dört fonksiyonu çağırır: desteklenmiyor, hazirlik_eksigi,
erisim_testi, erisim_raporu.

Kapsayıcı Arayüz'ün çalıştırıcısıyla (arayuz.tarayici._calistir) açılır; donmuş Arayüz koduna dokunulmaz, imaj :4
(giriş noktası baslat.py, `erisim` kipini erisim.py'ye yönlendirir).
1. aşama kapsamı dışında (belge 53): Lighthouse, görme simülasyonu, Gemini anlam kontrolü, statik tarama.
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Callable

from app.motor.arayuz import statik_site_bul, tarayici
from app.motor.sandbox import SandboxHatasi

from . import yorumcu
from .kurallar import AXE_KURALLARI, GRUP, OLCUT_ADI, OLCUTLER, ONEM, ONEM_SIRASI, olcut

IMAJ = "codeguard-sandbox-playwright:6"  # :4 (09.12): erisim.py, axe-core; :6 (10.12, belge 61): simülasyon ve anlam verisi
DESTEKLENMIYOR = "Bu seçim henüz desteklenmiyor"
AJAN = "Erişilebilirlik Tarayıcı"
WCAG = "WCAG 2.2 AA"


def desteklenmiyor(secim) -> str | None:
    """Erişilebilirlik tek başına ya da Birim / Arayüz ile birlikte (belge 56); başlatma komutlu uygulama henüz yok."""
    if "kullanilabilirlik" in secim.tur:  # Birim ve Arayüz ile birlikte seçilebilir (belge 56)
        return None  # mesajı gercek_motor verir (Kullanılabilirlik henüz yok)
    if secim.kaynak != "url" and (secim.baslatmaKomutu or "").strip():
        return (f"{DESTEKLENMIYOR}: başlatma komutuyla çalışan uygulamalar sonraki adımda eklenecek. Statik siteler "
                "(index.html) için komut alanını boş bırak; sunucu gerektiren uygulamayı çalıştırıp adresiyle (URL) dene.")
    return None


def hazirlik_eksigi(secim) -> str | None:
    try:
        tarayici.hazirlik_denetle(imaj=IMAJ)
    except SandboxHatasi as hata:
        return str(hata)
    return None


def _metrik(uyum, ihlal: int, kritik: int) -> dict:
    return {"uyum": uyum, "lighthouse": None, "ihlal": ihlal, "kritik": kritik}


def erisim_testi(secim: dict, *, kaynak: Path | None, calisma: Path, bildir: Callable[[dict], None],
                 durdu_mu: Callable[[], bool], llm=None) -> dict:
    """Taramayı yapar ve rapora girecek bölümleri hazırlar (senkron; gercek_motor iş parçacığında çağırır).
    llm: Erişilebilirlik Yorumcu için (belge 61); None ise görme simülasyonu ve anlam denetimi atlanır."""
    calisma = Path(calisma)
    calisma.mkdir(parents=True, exist_ok=True)
    site = None
    if secim.get("kaynak") == "url":
        url = secim.get("url") or ""
        if not url:
            return {"durum": "hata", "hata": "Site adresi boş."}
        nereye = url
    else:
        if kaynak is None or not Path(kaynak).is_dir():
            return {"durum": "hata", "hata": "Yüklenen kodun klasörü bulunamadı."}
        site, mesaj = statik_site_bul(Path(kaynak))
        if site is None:
            return {"durum": "kurulumHatasi", "hata": mesaj}
        url, nereye = tarayici.SITE_ADRESI, "yüklenen site"

    adim = lambda kind, mesaj, metrik=None, ilerleme=0.1: bildir({  # noqa: E731
        "type": "agent_step", "agent": AJAN, "kind": kind, "message": mesaj, "round": 1, "maxRounds": 1,
        "ilerleme": ilerleme, "metrics": metrik or _metrik(None, 0, 0)})
    adim("Tarayıcı", f"Sayfalar geziliyor ({nereye}); her sayfada axe-core ({WCAG}), klavye ve odak, 320 px yeniden akış, "
                     "form hatası duyurusu, video altyazısı ve hareket denetleniyor.")
    cikti = calisma / "tarama"
    cikti.mkdir(parents=True, exist_ok=True)
    sinir = tarayici.Sinirlar(test_sure_sn=420)
    sonuc = tarayici._calistir("erisim", url, cikti, testler=None, sinirlar=sinir, imaj=IMAJ, durdu_mu=durdu_mu, site=site)
    if sonuc.get("durduruldu"):
        return {"durum": "durduruldu"}
    dosya = cikti / "erisim.json"
    if not dosya.is_file():
        neden = "süre doldu" if sonuc.get("zaman_asimi") else (sonuc.get("gunluk_sonu") or "").strip().splitlines()[-1:]
        return {"durum": "hata", "hata": f"Erişilebilirlik taraması tamamlanamadı ({neden or 'bilinmeyen hata'}). "
                                          "Adres doğru mu, site açık mı?"}
    ham = json.loads(dosya.read_text(encoding="utf-8"))
    if not ham.get("sayfalar"):
        return {"durum": "hata", "hata": f"Siteye ulaşılamadı ya da taranacak sayfa bulunamadı ({nereye})."}
    adim("LLM", "Görme simülasyonu (renk körlükleri, bulanık görme) ve anlam denetimi (alt metin, bağlantı ve düğme "
                "metinleri) Erişilebilirlik Yorumcu'ya veriliyor." if llm else
                "Görme simülasyonu ve anlam denetimi atlandı (Gemini anahtarı yok); kurala dayalı sonuçlar derleniyor.",
         None, 0.5)
    y = yorumcu.yorumla(llm, ham, cikti)
    bolumler = rapor_bolumleri(ham, site=site, kok=Path(kaynak).resolve() if kaynak else None, yorum=y)
    o = bolumler["ozet"]
    kritik = sum(1 for i in bolumler["ihlaller"] if i["onem"] == "kritik")
    m = _metrik(o["uyum"], len(bolumler["ihlaller"]), kritik)
    sayilar = defaultdict(int)
    for i in bolumler["ihlaller"]:
        sayilar[i["yontem"]] += 1
    adim("Analiz", f"Otomatik WCAG taraması bitti: {o['sayfa']} sayfa, {sayilar['axe-core']} kural ihlali.", m, 0.6)
    adim("Tarayıcı", f"Klavye ve odak testi: {sayilar['Klavye testi']} sorun; 320 px yeniden akış: "
                     f"{sayilar['320 px yeniden akış']}; form, medya ve hareket: "
                     f"{sayilar['Form senaryosu'] + sayilar['Medya ve hareket']}.", m, 0.8)
    adim("Analiz", f"Rapor hazır: uyum %{o['uyum']} ({o['gecen']} / {o['denetlenen']} ölçüt), "
                   f"{len(bolumler['ihlaller'])} ihlal türü, {kritik} kritik.", m, 1.0)
    return {"durum": "tamamlandi", "bolumler": bolumler, "sure_sn": ham.get("sure_sn"), "giris": ham.get("giris"),
            "eksik": y["eksik"], "uyari": y["uyari"], "yorumcu": {k: y[k] for k in ("model", "atilan")}}


def erisim_raporu(sonuc: dict, secim: dict, *, run_id: str, proje: str, tarih: str) -> dict:
    b = sonuc["bolumler"]
    return {
        "proje": proje, "runId": run_id, "tarih": tarih, "alan": secim.get("alan", "web"),
        "tur": "erisilebilirlik", "turSayisi": None, "kaynak": secim.get("kaynak"), "url": secim.get("url"),
        "dil": secim.get("dil"), "wcag": WCAG, "motor": "gercek",
        "ozet": {"uyum": b["ozet"]["uyum"], "lighthouse": None, "sayfa": b["ozet"]["sayfa"]},
        "olcutler": b["olcutler"], "ihlaller": b["ihlaller"], "klavye": b["klavye"],
        "sekmeSirasi": b["sekmeSirasi"], "simulasyon": b.get("simulasyon"), "kontrast": b["kontrast"],
        "eksik": bool(sonuc.get("eksik")), "uyari": sonuc.get("uyari"),
    }


# ── Ham sonuç → rapor ─────────────────────────────────────────────────────────

def _sayfa_metni(yollar: list[str], toplam: int) -> str:
    yollar = sorted(set(yollar))
    if toplam > 1 and len(yollar) == toplam:
        return "Tüm sayfalar"
    return yollar[0] if len(yollar) == 1 else f"{len(yollar)} sayfa"


def _acilis_etiketi(html: str) -> str:
    return (html or "").split(">", 1)[0] + ">" if html else ""


def _dosya_sirasi(site: Path, yol: str) -> list[Path]:
    """Önce taranan sayfanın dosyası ("/" → index.html), sonra diğerleri."""
    ad = (yol or "/").strip("/") or "index.html"
    if ad.endswith("/"):
        ad += "index.html"
    tum = sorted(site.rglob("*.htm*"))
    return sorted(tum, key=lambda d: d.relative_to(site).as_posix() != ad)


def kaynak_bul(kok: Path | None, site: Path | None, html: str, yol: str = "/") -> dict | None:
    """Koddan testte ihlalli öğeyi kaynak dosyadaki satıra bağlar (önce açılış etiketi, sonra id / src / class)."""
    if not kok or not site or not html:
        return None
    etiket = _acilis_etiketi(html)
    adaylar = [etiket]
    for ad in ("id", "src", "href", "class", "for", "name"):
        if m := re.search(rf'\b{ad}="([^"]+)"', etiket):
            adaylar.append(f'{ad}="{m.group(1)}"')
    for aday in adaylar:
        if len(aday) < 4:
            continue
        for dosya in _dosya_sirasi(site, yol):
            try:
                satirlar = dosya.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            for n, satir in enumerate(satirlar, 1):
                if aday in satir or aday.replace('=""', "") in satir:
                    return {"dosya": dosya.relative_to(kok).as_posix(), "satir": n, "kod": satir.strip()[:300]}
    return None


def metin_kaynagi(kok: Path | None, site: Path | None, metin: str, yol: str) -> dict | None:
    """Yapay zekâ bulgusunu (sorunlu metin) kaynak dosyadaki satıra bağlar."""
    if not kok or not site or len(metin) < 3:
        return None
    for dosya in _dosya_sirasi(site, yol):
        try:
            satirlar = dosya.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for n, satir in enumerate(satirlar, 1):
            if metin in satir:
                return {"dosya": dosya.relative_to(kok).as_posix(), "satir": n, "kod": satir.strip()[:300]}
    return None


def rapor_bolumleri(ham: dict, *, site: Path | None = None, kok: Path | None = None, yorum: dict | None = None) -> dict:
    sayfalar = [s for s in ham.get("sayfalar") or []]
    toplam = len(sayfalar)
    ihlaller: list[dict] = []
    gecen_olcut, test_edilen = set(), set()

    # 1. axe-core: aynı kural bütün sayfalarda tek ihlal
    axe = {}
    for s in sayfalar:
        a = s.get("axe") or {}
        for r in a.get("gecen") or []:
            if no := olcut(r["etiketler"]):
                gecen_olcut.add(no)
        for r in a.get("ihlaller") or []:
            k = axe.setdefault(r["id"], {"r": r, "yollar": [], "adet": 0, "dugumler": []})
            k["yollar"].append(s["yol"])
            k["adet"] += r.get("adet") or len(r.get("dugumler") or [])
            k["dugumler"] += [(s["yol"], d) for d in r.get("dugumler") or []]
    kontrast = []
    for kid, k in axe.items():
        r, no = k["r"], olcut(k["r"]["etiketler"]) or "4.1.2"
        baslik, aciklama, oneri = AXE_KURALLARI.get(kid, (r["yardim"], r["aciklama"], f"Ayrıntı: {r['adres']}"))
        ilk_yol, ilk = k["dugumler"][0] if k["dugumler"] else (k["yollar"][0], {})
        ihlaller.append({
            "onem": ONEM.get(r.get("etki"), "orta"), "wcag": no, "baslik": baslik, "grup": GRUP.get(no, "gorme"),
            "yontem": "axe-core", "kural": kid, "sayfa": _sayfa_metni(k["yollar"], toplam), "adet": k["adet"],
            "oge": ilk.get("hedef") or "", "aciklama": aciklama, "oneri": oneri,
            "kaynak": kaynak_bul(kok, site, ilk.get("html") or "", ilk_yol),
        })
        if kid == "color-contrast":
            for yol, d in k["dugumler"]:
                v = d.get("veri") or {}
                if v.get("contrastRatio"):
                    gereken = float(str(v.get("expectedContrastRatio") or "4.5").split(":")[0])
                    kontrast.append({"oge": d.get("hedef") or "", "sayfa": yol, "on": v.get("fgColor"),
                                     "arka": v.get("bgColor"), "oran": round(float(v["contrastRatio"]), 2), "gereken": gereken})

    # 2. Kendi denetimlerimiz
    def ekle(onem, no, baslik, yontem, yollar, adet, oge, aciklama, oneri, html=""):
        ilk_yol = yollar[0] if yollar else "/"
        ihlaller.append({"onem": onem, "wcag": no, "baslik": baslik, "grup": GRUP.get(no, "gorme"), "yontem": yontem,
                         "sayfa": _sayfa_metni(yollar, toplam), "adet": adet, "oge": oge, "aciklama": aciklama,
                         "oneri": oneri, "kaynak": kaynak_bul(kok, site, html, ilk_yol)})

    klavye_satir, tuzak, ulasilamayan, odaksiz = [], [], [], []
    akis, form_sorun, video, hareket = [], [], [], []
    for s in sayfalar:
        k = s.get("klavye") or {}
        if "hata" not in k and k:
            test_edilen.update({"2.1.1", "2.1.2", "2.4.7"})
            klavye_satir.append({"sayfa": s["yol"], "odaklanabilir": k.get("odaklanabilir", 0),
                                 "ulasilamayan": len(k.get("ulasilamayan") or []),
                                 "odakGorunmuyor": k.get("odakGorunmuyorSayi", 0), "tuzak": bool(k.get("tuzak"))})
            if k.get("tuzak"):
                son = (k.get("adimlar") or [{}])[-1]
                tuzak.append((s["yol"], son))
            ulasilamayan += [(s["yol"], u) for u in k.get("ulasilamayan") or []]
            odaksiz += [(s["yol"], o) for o in k.get("odakGorunmuyor") or []]
        ya = s.get("yenidenAkis") or {}
        if "hata" not in ya and ya:
            test_edilen.add("1.4.10")
            if (ya.get("kayma") or 0) > 1:
                akis.append((s["yol"], ya))
        for f in s.get("formlar") if isinstance(s.get("formlar"), list) else []:
            if f.get("durum") in ("duyuruluyor", "duyurulmuyor", "yerel_dogrulama"):
                test_edilen.add("4.1.3")
            if f.get("durum") == "duyurulmuyor":
                form_sorun.append((s["yol"], f))
        md = s.get("medya") or {}
        if "hata" not in md and md:
            test_edilen.add("2.2.2")
            if md.get("videolar"):
                test_edilen.add("1.2.2")
            video += [(s["yol"], v) for v in md.get("videolar") or [] if not v.get("altyazi")]
            if md.get("hareket") and not md.get("durdurDugmesi") and (md.get("hareketAzaltilinca") or 0) > 0:
                hareket.append((s["yol"], md))

    if tuzak:
        yol, son = tuzak[0]
        ekle("kritik", "2.1.2", "Klavye tuzağı", "Klavye testi", [y for y, _ in tuzak], len(tuzak),
             son.get("secici", ""), f"Tab ile \"{son.get('ad') or son.get('secici', '')}\" öğesinden çıkılamıyor; "
             "klavye kullanıcısı sayfanın geri kalanına ulaşamıyor.",
             "Tab ve Shift+Tab tuşlarını engelleyen kodu kaldır; özel bileşenlerde Esc ile çıkış ve odağı geri verme sağla.",
             son.get("html", ""))
    if ulasilamayan:
        ilk = ulasilamayan[0][1]
        ekle("kritik", "2.1.1", "Etkileşimli öğeye klavyeyle ulaşılamıyor", "Klavye testi", [y for y, _ in ulasilamayan],
             len(ulasilamayan), ilk.get("secici", ""),
             f"\"{ilk.get('ad') or ilk.get('secici')}\" tıklanabilir görünüyor ama Tab ile odaklanılamıyor; fare kullanamayan "
             "kullanıcı bu işlevi kullanamaz.",
             "Gerçek bir <button> ya da <a href> kullan; özel öğede tabindex=\"0\", role ve Enter / Space desteği ekle.",
             ilk.get("html", ""))
    if odaksiz:
        ilk = odaksiz[0][1]
        ekle("ciddi", "2.4.7", "Klavye odağı görünmüyor", "Klavye testi", [y for y, _ in odaksiz], len(odaksiz),
             ilk.get("secici", ""), f"\"{ilk.get('ad') or ilk.get('secici')}\" odaklandığında görünümü değişmiyor; klavye "
             "kullanıcısı nerede olduğunu göremiyor.",
             "outline: none kaldır ya da :focus-visible için belirgin bir çerçeve tanımla.", ilk.get("html", ""))
    if akis:
        yol, ya = max(akis, key=lambda x: x[1].get("kayma") or 0)
        ekle("orta", "1.4.10", "320 px genişlikte yatay kaydırma gerekiyor", "320 px yeniden akış", [y for y, _ in akis],
             len(akis), ", ".join(ya.get("tasan") or []),
             f"Dar ekranda (ya da %400 yakınlaştırmada) içerik {ya.get('kayma')} px taşıyor; kullanıcı her satırı okumak için "
             "yana kaydırmak zorunda kalıyor.",
             "Sabit genişlikleri (width: 900px gibi) kaldır; esnek genişlik, max-width: 100% ya da kaydırılan bir kap kullan.")
    if form_sorun:
        yol, f = form_sorun[0]
        ekle("ciddi", "4.1.3", "Form hatası ekran okuyucuya duyurulmuyor", "Form senaryosu", [y for y, _ in form_sorun],
             len(form_sorun), "form", f"Form boş gönderilince \"{(f.get('yeniMetin') or [''])[0]}\" görünüyor ama canlı bölgede "
             "değil ve alanlar aria-invalid değil; ekran okuyucu kullanıcısı hatayı duymuyor.",
             "Hata kutusuna role=\"alert\" (ya da aria-live=\"polite\") ekle; hatalı alanı aria-invalid=\"true\" ve "
             "aria-describedby ile hata metnine bağla.", f.get("html", ""))
    if video:
        ilk = video[0][1]
        ekle("ciddi", "1.2.2", "Videoda altyazı yok", "Medya ve hareket", [y for y, _ in video], len(video),
             ilk.get("secici", "video"), "Videoda altyazı izi (track kind=\"captions\") yok; işitme engelli kullanıcı "
             "konuşmaları takip edemez. (Videoda konuşma olup olmadığı araçla bilinemez; elle kontrol edilmeli.)",
             "<video> içine <track kind=\"captions\" src=\"altyazi.vtt\" srclang=\"tr\" label=\"Türkçe\"> ekle.", ilk.get("html", ""))
    if hareket:
        yol, md = hareket[0]
        ekle("orta", "2.2.2", "Sürekli hareket eden içerik durdurulamıyor", "Medya ve hareket", [y for y, _ in hareket],
             len(hareket), ", ".join(md.get("hareketOgeler") or []),
             "Sayfada sonsuz süren bir animasyon var, durdurma düğmesi yok ve \"hareketi azalt\" ayarı açıkken de sürüyor; "
             "dikkat ve vestibüler bozukluğu olan kullanıcıları rahatsız eder.",
             "Animasyonu birkaç saniyede bitir ya da durdur düğmesi ekle; @media (prefers-reduced-motion: reduce) içinde kapat.")

    # 3. Erişilebilirlik Yorumcu (Gemini, belge 61): anlam ve görme simülasyonu bulguları
    yorum = yorum or {}
    for i in yorum.get("ihlaller") or []:
        i = dict(i)
        metin = i.pop("kaynak_html", "")
        i["kaynak"] = metin_kaynagi(kok, site, metin, i["sayfa"]) if metin else None
        ihlaller.append(i)
    test_edilen |= set(yorum.get("test_edilen") or ())
    simulasyon = yorum.get("simulasyon")
    if simulasyon is not None:  # 320 px satırı yapay zekâsız, yeniden akış ölçümünden
        simulasyon = simulasyon + [{"ad": "320 px / %400", "aciklama": "Yakınlaştırma ve dar ekran",
                                    "sonuc": "sorun" if akis else "temiz",
                                    "bulgu": (f"{', '.join(sorted({y for y, _ in akis}))} yatay kaydırma istiyor."
                                              if akis else "Yatay kaydırma gereken sayfa yok.")}]

    ihlaller.sort(key=lambda i: (ONEM_SIRASI.get(i["onem"], 9), i["wcag"]))
    kalan = {i["wcag"] for i in ihlaller}
    olcutler = []
    for no, ad, duzey in OLCUTLER:
        durum = "kaldi" if no in kalan else ("gecti" if no in gecen_olcut or no in test_edilen else "uygulanmaz")
        olcutler.append({"no": no, "ad": ad, "duzey": duzey, "durum": durum})
    # Listede olmayan ama ihlal edilen ölçütler de görünsün
    for no in sorted(kalan - set(OLCUT_ADI)):
        olcutler.append({"no": no, "ad": no, "duzey": "A", "durum": "kaldi"})
    gecen = sum(1 for o in olcutler if o["durum"] == "gecti")
    denetlenen = sum(1 for o in olcutler if o["durum"] != "uygulanmaz")

    # Sekme sırası: ilk sayfanın Tab sırası (+ ulaşılamayanlar)
    ilk = next((s for s in sayfalar if (s.get("klavye") or {}).get("adimlar")), None)
    sekme = []
    if ilk:
        for a in ilk["klavye"]["adimlar"][:15]:
            sekme.append({"ad": a.get("ad") or a.get("secici") or "?", "sorun": None if a.get("ad") else "adsiz"})
        for u in (ilk["klavye"].get("ulasilamayan") or [])[:5]:
            sekme.append({"ad": u.get("ad") or u.get("secici"), "sorun": "ulasilamiyor"})

    return {
        "ozet": {"uyum": round(100 * gecen / denetlenen) if denetlenen else None, "sayfa": toplam,
                 "gecen": gecen, "denetlenen": denetlenen},
        "olcutler": olcutler, "ihlaller": ihlaller, "klavye": klavye_satir, "sekmeSirasi": sekme,
        "kontrast": kontrast[:20], "simulasyon": simulasyon,
    }
