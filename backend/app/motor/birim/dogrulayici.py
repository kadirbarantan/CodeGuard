"""Doğrulayıcı (K9): düz Python, yapay zekâ yok. Testleri sandbox'ta çalıştırır ve sonucu ajan için süzer.

Her turda:
1. Test dosyaları çalışma klasörüne yazılır ve sandbox'ta çalıştırılır (ağ kapalı, K5).
2. Kalan ya da hata veren test varsa yalnızca geçen testlerle bir kez daha çalıştırılır. Kapsama bu ikinci
   çalıştırmadan alınır (K6-3: kapsamaya yalnızca geçen testler sayılır).
3. Sonuç Kod Haritası'yla eşlenip ajana Türkçe geri bildirime çevrilir (geri_bildirim.py). Ham çıktı ile geri
   bildirimin boyutu kaydedilir (K12).
Döngü bitince son test seti 3 kez çalıştırılır, kararsız (flaky) testler çıkarılır (K6-4).

Test anahtarı: "tests/test_posts.py::test_x" ya da "tests/test_posts.py::TestSinif::test_x". Parametreli testlerin
durumları fonksiyon başına birleştirilir (bir durum kalırsa fonksiyon kalmış sayılır).
JS/TS'te: "tests/sepet.test.js::Sepet › ekle › boş sepete ekler" (describe başlıkları ve test başlığı, Jest'in
gösterimi). test.each ve döngüyle üretilen testlerin durumları dosyadaki şablon adında birleştirilir
("toplam › %d + %d"); eşleme için test dosyalarının içeriği gerekir (denetim_js.test_eslestirici).
C#'ta: "tests/DepoTests.cs::DepoTests.Dus_FazlasiHataVerir" (sınıf zinciri ve metot, ad alanı olmadan). JUnit'teki
sınıf adı ad alanıyla gelir; hangi dosyada olduğu test dosyalarından okunur (denetim_cs.sinif_adlari). [Theory]
durumları metot adında birleştirilir. Derlenmeyen test dosyası "toplama" hatasıdır (sınıf adı dosyanın adı).
PHP'de: "tests/DesiTest.php::DesiTest::testYukariYuvarlanir" (PHPUnit'in yazdığı gibi sınıf::metot, ad alanı olmadan);
data provider durumları ("testX with data set #1") metot adında birleştirilir; yüklenemeyen dosya "toplama" hatasıdır.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

from app.analiz.geri_bildirim import geri_bildirim_metni, kapsama_geri_bildirimi
from app.motor.birim import denetim_cs, denetim_js, denetim_php
from app.motor.birim.denetim import fonksiyon_kaynagi, testleri_cikar
from app.motor.sandbox import Oturum

ONCELIK = {"atlandi": 0, "gecti": 1, "kaldi": 2, "hata": 3}


def anahtar(dosya: str, ad: str) -> str:
    return f"{dosya}::{ad}"


def anahtar_coz(test_anahtari: str) -> tuple[str, str]:
    dosya, _, ad = test_anahtari.partition("::")
    return dosya, ad


class _JsAdlari:
    """JUnit'teki somut JS test adını dosyadaki test adına (şablona) çevirir; dosya başına bir eşleştirici.
    C# test dosyaları varsa JUnit'teki tam sınıf adı → (dosya, sınıf zinciri) tablosunu da tutar (cs)."""

    def __init__(self, dosyalar: dict[str, str] | None):
        self.dosyalar = dosyalar or {}
        self._eslestiriciler: dict = {}
        self.cs: dict[str, tuple[str, str]] = {}
        self.csharp = any(y.endswith(".cs") for y in self.dosyalar)
        self.php = any(y.endswith(".php") for y in self.dosyalar)
        for yol, icerik in self.dosyalar.items():
            if yol.endswith(".cs"):
                for tam, zincir in denetim_cs.sinif_adlari(icerik).items():
                    self.cs.setdefault(tam, (yol, zincir))
            elif yol.endswith(".php"):
                for tam, sinif in denetim_php.sinif_adlari(icerik).items():
                    self.cs.setdefault(tam, (yol, sinif))

    def __call__(self, dosya: str, isim: str) -> str:
        if dosya not in self.dosyalar:
            return isim
        if dosya not in self._eslestiriciler:
            self._eslestiriciler[dosya] = denetim_js.test_eslestirici(self.dosyalar[dosya], dosya)
        return self._eslestiriciler[dosya](isim) or isim


def _toplama_dosyasi(isim: str | None, sinif: str | None = None) -> str:
    """Yüklenemeyen dosyanın JUnit'teki adından yolu: Python "test_posts" → tests/test_posts.py; JS'te ad zaten yoldur.
    C#'ta derlenmeyen dosyanın adı sınıf alanındadır: "DepoTests.cs" → tests/DepoTests.cs."""
    if sinif and sinif.endswith((".cs", ".php")):
        return sinif if sinif.startswith("tests/") else f"tests/{sinif}"
    if not isim:
        return "?"
    return isim if "/" in isim else f"tests/{isim}.py"


def _vaka_anahtari(t: dict, js_adi: _JsAdlari, parametresiz: bool = True) -> str:
    """JUnit vakasının test anahtarı. Python: sinif "test_posts.TestA" → tests/test_posts.py::TestA::test_x
    (parametresiz=True ise [1-2] gibi durum kimliği atılır). JS: sinif test dosyasının yoludur."""
    if "/" in t["sinif"]:
        return anahtar(t["sinif"], js_adi(t["sinif"], t["isim"]) if parametresiz else t["isim"])
    if js_adi.php:
        # PHP: "KargoTakip.Testler.DesiTest" + "testX with data set #1" → tests/DesiTest.php::DesiTest::testX
        kisa = t["sinif"].rsplit(".", 1)[-1]
        dosya, sinif = js_adi.cs.get(t["sinif"]) or js_adi.cs.get(kisa) or (f"tests/{kisa}.php", kisa)
        return anahtar(dosya, f"{sinif}::{denetim_php.vaka_adi(t['isim'], parametresiz)}")
    if js_adi.csharp:
        # C#: "StokTakip.Tests.DepoTests" + "Dus(adet: 1)" → tests/DepoTests.cs::DepoTests.Dus
        dosya, zincir = js_adi.cs.get(t["sinif"]) or (f"tests/{t['sinif'].rsplit('.', 1)[-1]}.cs",
                                                     t["sinif"].rsplit(".", 1)[-1].replace("+", "."))
        return anahtar(dosya, f"{zincir}.{denetim_cs.vaka_adi(t['isim'], parametresiz)}")
    parcalar = t["sinif"].split(".")
    isim = re.sub(r"\[.*\]$", "", t["isim"]) if parametresiz else t["isim"]
    return anahtar(f"tests/{parcalar[0]}.py", "::".join(parcalar[1:] + [isim]))


def junit_sonuclari(testler: dict, dosyalar: dict[str, str] | None = None) -> tuple[dict[str, dict], list[dict]]:
    """JUnit özetinden (standart.junit_oku) test başına sonuçlar ve toplama hataları.

    dosyalar: test dosyalarının içeriği; JS'te test.each durumlarını şablon adında birleştirmek için gerekir."""
    sonuclar: dict[str, dict] = {}
    toplama: list[dict] = []
    js_adi = _JsAdlari(dosyalar)
    for t in testler["testler"]:
        if t.get("toplama") or not t.get("sinif"):
            toplama.append({"dosya": _toplama_dosyasi(t.get("isim"), t.get("sinif")), "mesaj": t["mesaj"]})
            continue
        k = _vaka_anahtari(t, js_adi)
        onceki = sonuclar.get(k)
        if onceki is None:
            sonuclar[k] = {"durum": t["durum"], "mesaj": t["mesaj"], "vaka": 1}
            continue
        onceki["vaka"] += 1
        if ONCELIK[t["durum"]] > ONCELIK[onceki["durum"]]:
            onceki["durum"], onceki["mesaj"] = t["durum"], t["mesaj"]
    return sonuclar, toplama


def kapsama_oranlari(harita: dict, kapsama: dict | None) -> dict | None:
    """Hedef dosyalardaki satır kapsaması: test edilebilir kodda ve toplamda (K1'deki iki oran)."""
    if not kapsama:
        return None
    hedefler = {d["yol"] for d in harita["dosyalar"] if d["hedef"]}
    edilemez: dict[str, set[int]] = {}
    for b in harita["birimler"]:
        if b["tur"] != "sinif" and not b.get("test_edilebilir", True):
            edilemez.setdefault(b["dosya"], set()).update(range(b["satirlar"][0], b["satirlar"][1] + 1))
    k_top = t_top = k_te = t_te = 0
    dosyalar = []
    for d in kapsama["dosyalar"]:
        if d["yol"] not in hedefler:
            continue
        kapsanan, kapsanmayan = set(d.get("kapsanan_satirlar", [])), set(d["kapsanmayan_satirlar"])
        motor = edilemez.get(d["yol"], set())
        k_top += len(kapsanan)
        t_top += len(kapsanan | kapsanmayan)
        k_te += len(kapsanan - motor)
        t_te += len((kapsanan | kapsanmayan) - motor)
        dosyalar.append({
            "yol": d["yol"],
            "kapsanan": sorted(kapsanan),
            "kapsanmayan": sorted(kapsanmayan),
            "motorBagimli": sorted((kapsanan | kapsanmayan) & motor),
        })

    def yuzde(a: int, b: int) -> float:
        return round(100 * a / b, 1) if b else 0.0

    return {
        "testEdilebilir": yuzde(k_te, t_te),
        "toplam": yuzde(k_top, t_top),
        "dal": kapsama.get("dal_yuzde"),
        "satir": {"kapsanan": k_top, "toplam": t_top},
        "dosyalar": dosyalar,
    }


_ROTA = re.compile(r"^[\w.]+\.(get|post|put|patch|delete|route|api_route)\(\s*f?[\"']([^\"']*)[\"']")


def _rota_deseni(dekoratorler: list[str]) -> re.Pattern | None:
    """Uç fonksiyonunun dekoratöründen (@router.post("/posts/{id}"); Express'te router.get('/yazilar/:id')) testteki
    istemci çağrısını bulan desen: client.post("/posts/5"). Yol çok genelse ("/", "/{id}") None: yanlış birime
    bağlamamak için."""
    for d in dekoratorler:
        m = _ROTA.match(d)
        if not m:
            continue
        metod, yol = m.groups()
        if not yol.strip("/") or re.fullmatch(r"/?(\{[^}]*\}|:\w+)/?", yol):
            return None
        parca = re.sub(r"\\\{[^}]*\\\}|:[A-Za-z_]\w*", r"[^/\"'`?]+", re.escape(yol))
        metodlar = "(?:get|post|put|patch|delete)" if metod in ("route", "api_route") else metod
        return re.compile(rf"\.{metodlar}\(\s*f?[\"'`][^\"'`]*?{parca}/?(?:\?[^\"'`]*)?[\"'`]")
    return None


def _ad_gecer_mi(ad: str, metin: str) -> bool:
    """ad, metinde ayrı bir sözcük olarak geçiyor mu (test_create_post_x içinde create_post: evet; repost: hayır)."""
    return re.search(rf"(?:^|[^a-z0-9]){re.escape(ad.lower())}(?:$|[^a-z0-9])", metin.lower()) is not None


def _cagri_araliklari(kaynak: str, ad: str) -> list[tuple[int, int]]:
    """ad(...) çağrılarının (başlangıç, kapanış parantezi) konumları. Parantez sayımı kabadır (dizgi içini de sayar)."""
    araliklar = []
    for m in re.finditer(rf"(?<![\w$]){re.escape(ad)}\s*\(", kaynak):
        derinlik, son = 0, len(kaynak) - 1
        for i in range(m.end() - 1, len(kaynak)):
            derinlik += {"(": 1, ")": -1}.get(kaynak[i], 0)
            if derinlik == 0:
                son = i
                break
        araliklar.append((m.start(), son))
    return araliklar


def yardimcilarla(icerik: str, test_kaynagi: str | None, yol: str | None = None) -> str | None:
    """Testin çağırdığı, aynı dosyadaki yardımcı fonksiyonların kaynağını teste ekler (bir düzey).
    Ör. yazi_olustur() içindeki client.post("/posts") böylece testin çağrısı sayılır. yol .py değilse JS ya da C#."""
    if yol is not None and yol.endswith(".cs"):
        return denetim_cs.yardimcilarla(icerik, test_kaynagi, yol)
    if yol is not None and yol.endswith(".php"):
        return denetim_php.yardimcilarla(icerik, test_kaynagi, yol)
    if yol is not None and not yol.endswith(".py"):
        return denetim_js.yardimcilarla(icerik, test_kaynagi, yol)
    if not test_kaynagi:
        return test_kaynagi
    try:
        agac = ast.parse(icerik)
    except SyntaxError:
        return test_kaynagi
    satirlar = icerik.splitlines(keepends=True)
    ekler = [
        "".join(satirlar[d.lineno - 1 : d.end_lineno])
        for d in agac.body
        if isinstance(d, (ast.FunctionDef, ast.AsyncFunctionDef)) and not d.name.startswith("test")
        and re.search(rf"(?<![\w.$]){re.escape(d.name)}\s*\(", test_kaynagi)
    ]
    return "\n".join([test_kaynagi, *ekler])


def test_hedefi(harita: dict, test_anahtari: str, test_kaynagi: str | None) -> dict | None:
    """Kalan bir testin hangi birimi denediğinin tahmini (K7 sayımı için; tek atışta testlere karar veren adım yok).

    Puan sırası: testin hem adında geçen hem çağırdığı birim > yalnızca adında geçen > yalnızca çağırdığı (çoğu
    zaman hazırlık). Uç fonksiyonlarında istemcinin aynı yola isteği de çağrı sayılır (client.post("/posts")).
    Eşitlikte başka bir adayın parantezleri içinde kalmayan çağrı (f(g(x))'te f), test dosyasının adı
    (tests/test_posts.py ↔ app/posts.py), sınıf adı ve (adda geçenlerde) daha uzun ad öne geçer.
    Hâlâ eşitse tahmin yapılmaz (None).
    """
    dosya, ad = anahtar_coz(test_anahtari)
    test_kok = re.sub(r"^test_|(\.test|\.spec)?\.[a-z]+$", "", dosya.rsplit("/", 1)[-1])
    kaynak = test_kaynagi or ""
    bulunan = []
    for b in harita["birimler"]:
        if b["tur"] == "sinif" or not b.get("hedef", True) or not b.get("test_edilebilir", True):
            continue
        rota = _rota_deseni(b.get("dekoratorler") or [])
        araliklar = _cagri_araliklari(kaynak, b["ad"])
        rota_cagrisi = rota is not None and rota.search(kaynak) is not None
        adinda = _ad_gecer_mi(b["ad"], ad)
        if araliklar or rota_cagrisi or adinda:
            bulunan.append((b, araliklar, rota_cagrisi, adinda))
    adaylar = []
    for b, araliklar, rota_cagrisi, adinda in bulunan:
        cagri = bool(araliklar) or rota_cagrisi
        katman = 3 if cagri and adinda else (2 if adinda else 1)
        diger = [a for x, ar, _, _ in bulunan if x is not b for a in ar]
        dis = rota_cagrisi or any(not any(bas < k < son for bas, son in diger) for k, _ in araliklar)
        modul_kok = b["dosya"].rsplit("/", 1)[-1].rsplit(".", 1)[0]
        sinif = b["tam_ad"].rsplit(".", 1)[0] if "." in b["tam_ad"] else None
        sinif_var = bool(sinif) and (_ad_gecer_mi(sinif, ad) or sinif in kaynak)
        # Uzun ad yalnızca adda geçenler arasında öne geçer (create_post ile post); iki farklı çağrı eşit kalır
        adaylar.append(((katman, dis, modul_kok.lower() == test_kok.lower(), sinif_var, len(b["ad"]) if adinda else 0), b))
    if not adaylar:
        return None
    adaylar.sort(key=lambda x: x[0], reverse=True)
    if len(adaylar) > 1 and adaylar[0][0] == adaylar[1][0]:
        return None
    b = adaylar[0][1]
    return {"birim": b["id"], "dosya": b["dosya"], "satir": (b.get("govde_satirlari") or b["satirlar"])[0]}


def _gunluk_hatasi(sonuc: dict, kosucu: str = "pytest") -> str:
    """Test koşucusu hiç başlayamadıysa (ör. bozuk conftest.py) kapsayıcı günlüğündeki asıl hata satırları."""
    gunluk = (sonuc.get("test") or {}).get("gunluk_sonu") or ""
    satirlar = [s.rstrip() for s in gunluk.splitlines() if s.strip()]
    e_satirlari = [s.strip() for s in satirlar if s.lstrip().startswith("E ")]
    secilen = e_satirlari[-3:] or [s.strip() for s in satirlar[-5:]]
    return " | ".join(secilen)[:800] or f"{kosucu} başlayamadı (ayrıntı yok)."


def _ham_boyut(junit_kosusu: dict, kapsama_kosusu: dict) -> int:
    """Katman olmasaydı ajanın göreceği ham çıktıların boyutu: test sonuçları (JUnit) + kapsama (Cobertura), K12."""
    toplam = 0
    for sonuc, ad in ((junit_kosusu, "junit.xml"), (kapsama_kosusu, "kapsama.xml")):
        dosya = Path(sonuc.get("cikti_klasoru") or "") / ad
        if sonuc.get("cikti_klasoru") and dosya.is_file():
            toplam += len(dosya.read_text(encoding="utf-8", errors="replace"))
    return toplam


class Dogrulayici:
    def __init__(self, oturum: Oturum, harita: dict, calisma: Path | str):
        self.oturum, self.harita = oturum, harita
        self.kosucu = {"js": "Jest", "csharp": "xUnit", "php": "PHPUnit"}.get(harita.get("dil"), "pytest")
        self.calisma = Path(calisma)
        self.calisma.mkdir(parents=True, exist_ok=True)
        self._sayac = 0
        self.calistirma_sayisi = 0

    def calistir(self, dosyalar: dict[str, str], etiket: str) -> dict:
        """Test dosyalarını yeni bir klasöre yazar ve sandbox'ta bir kez çalıştırır."""
        self._sayac += 1
        kok = self.calisma / f"{self._sayac:02d}-{etiket}"
        testler = kok / "tests"
        testler.mkdir(parents=True, exist_ok=True)
        for yol, icerik in dosyalar.items():
            (testler / Path(yol).name).write_text(icerik, encoding="utf-8", newline="\n")
        self.calistirma_sayisi += 1
        return self.oturum.test(testler, kok / "cikti")

    @staticmethod
    def ayikla(dosyalar: dict[str, str], cikarilacak: set[str], bozuk_dosyalar: set[str] = frozenset()) -> dict[str, str]:
        """Verilen testleri dosyalardan çıkarır (anahtar listesi); bozuk dosyaları bütünüyle bırakır."""
        sonuc = {}
        for yol, icerik in dosyalar.items():
            if yol in bozuk_dosyalar:
                continue
            adlar = {anahtar_coz(k)[1] for k in cikarilacak if anahtar_coz(k)[0] == yol}
            yeni = testleri_cikar(icerik, adlar, yol) if adlar else icerik
            if yeni is not None:
                sonuc[yol] = yeni
        return sonuc

    def tur(self, tur_no: int, dosyalar: dict[str, str], olasi_hatalar: dict[str, dict]) -> dict:
        """Bir turun doğrulaması. Dönen sözlük graf durumunda saklanır ve rapora girer."""
        ilk = self.calistir(dosyalar, f"tur{tur_no}")
        sonuc: dict = {"tur": tur_no, "durum": ilk["durum"], "toplama": [], "baslatma_hatasi": None, "sonuclar": {},
                       "testler": {"toplam": 0, "gecti": 0, "kaldi": 0, "hata": 0}, "olasi_hata_kalan": [],
                       "olasi_hata_gecen": [], "cozulmemis": {}, "kapsama": None, "geri_bildirim": "",
                       "standardizasyon": None, "eksik_birimler": []}
        if ilk["durum"] == "kurulum_hatasi":
            return sonuc
        if ilk["durum"] == "derleme_hatasi":
            # C#: kullanıcının kendi kodu derlenmiyor; testlerle düzeltilemez, çalıştırma durur
            derleme = ilk.get("derleme") or {}
            hatalar = [f"{h.get('dosya')}({h.get('satir')}): {h.get('kod')}: {h.get('mesaj')}" for h in derleme.get("hatalar") or []]
            sonuc["derleme_hatasi"] = "\n".join(hatalar[:10]) or (derleme.get("gunluk_sonu") or "")[-1500:]
            return sonuc
        testler = (ilk.get("ozet") or {}).get("testler")
        if testler is None:
            if ilk["durum"] == "zaman_asimi":
                sonuc["geri_bildirim"] = (f"Testler {self.oturum.sinirlar.test_sure_sn} sn içinde bitmedi (zaman aşımı); sonuç alınamadı. "
                                          "Sonsuz döngüye giren ya da bekleyen bir test olabilir. Her test en fazla 10 sn sürebilir.")
            elif ilk["durum"] == "bellek_asimi":
                sonuc["geri_bildirim"] = "Testler bellek sınırını (512 MB) aştı; sonuç alınamadı. Çok büyük veri üreten testleri küçült."
            else:
                sonuc["baslatma_hatasi"] = _gunluk_hatasi(ilk, self.kosucu)
                sonuc["geri_bildirim"] = f"{self.kosucu} başlayamadı: {sonuc['baslatma_hatasi']}"
            return sonuc

        sonuclar, toplama = junit_sonuclari(testler, dosyalar)
        kalanlar = {k for k, v in sonuclar.items() if v["durum"] in ("kaldi", "hata")}
        sonuc.update(
            sonuclar=sonuclar,
            toplama=toplama,
            testler={"toplam": testler["toplam"], "gecti": testler["gecti"], "kaldi": testler["kaldi"], "hata": testler["hata"]},
            olasi_hata_kalan=sorted(k for k in kalanlar if k in olasi_hatalar),
            olasi_hata_gecen=sorted(k for k in olasi_hatalar if sonuclar.get(k, {}).get("durum") == "gecti"),
            cozulmemis={k: sonuclar[k]["mesaj"] for k in sorted(kalanlar) if k not in olasi_hatalar},
        )

        # Kapsamaya yalnızca geçen testler sayılır (K6-3)
        ikinci = None
        if kalanlar or toplama:
            gecenler = self.ayikla(dosyalar, kalanlar, {t["dosya"] for t in toplama})
            ikinci = self.calistir(gecenler, f"tur{tur_no}-gecenler")
            kapsama = (ikinci.get("ozet") or {}).get("kapsama")
        else:
            kapsama = ilk["ozet"].get("kapsama")
        sonuc["kapsama"] = kapsama_oranlari(self.harita, kapsama)

        # Ajanın göreceği geri bildirim: Olası Hata işaretli testler kalan listesinden ayrılır
        basarisizlar = []
        js_adi = _JsAdlari(dosyalar)
        for t in testler["basarisizlar"]:
            if t.get("toplama") or not t.get("sinif"):
                continue
            # Ajan kalan durumu (parametre ya da test.each satırı) görsün diye ad somut kalır
            k = _vaka_anahtari(t, js_adi, parametresiz=False)
            if _vaka_anahtari(t, js_adi) in olasi_hatalar:
                continue
            basarisizlar.append({**t, "ad": k})
        gb = kapsama_geri_bildirimi(self.harita, {"testler": {**testler, "basarisizlar": basarisizlar}, "kapsama": kapsama})
        sonuc["eksik_birimler"] = [e["birim"] for e in gb["eksikler"]]
        satirlar = [geri_bildirim_metni(gb)]
        # Yalnızca Olası Hata testlerinin çalıştırdığı birimler: bu testler kapsamaya sayılmaz (K6-3)
        oh_birimleri = {v.get("birim") for v in olasi_hatalar.values()}
        yalniz_oh = [e["birim"] for e in gb["eksikler"] if e.get("hic_calismadi") and e["birim"] in oh_birimleri]
        if yalniz_oh:
            satirlar.append("Not: " + ", ".join(yalniz_oh) + " yalnızca Olası Hata işaretli testlerde çalışıyor; bu testler "
                            "kapsamaya sayılmaz. Belgedeki diğer davranışlarını ayrı, geçen testlerle doğrula.")
        if toplama:
            satirlar.append("Yüklenemeyen test dosyaları (içlerindeki testler çalışmadı):")
            satirlar += [f"- {t['dosya']}: {t['mesaj']}" for t in toplama]
        if sonuc["olasi_hata_kalan"]:
            satirlar.append("Olası Hata olarak işaretlediğin testler yine kaldı (beklenen; bunları değiştirme): "
                            + ", ".join(sonuc["olasi_hata_kalan"]))
        if sonuc["olasi_hata_gecen"]:
            satirlar.append("Şu testler artık geçtiği için Olası Hata işareti kaldırıldı: " + ", ".join(sonuc["olasi_hata_gecen"]))
        sonuc["geri_bildirim"] = "\n".join(s for s in satirlar if s)
        sonuc["standardizasyon"] = {"ham_karakter": _ham_boyut(ilk, ikinci or ilk), "geri_bildirim_karakter": len(sonuc["geri_bildirim"])}
        return sonuc

    def son(self, dosyalar: dict[str, str], olasi_hatalar: dict[str, dict], cozulmemis: dict[str, str], tekrar: int = 3) -> dict:
        """Son test seti: çözülmemiş testler çıkarılır, kalan set 3 kez çalıştırılır, kararsızlar ayıklanır (K6-4).

        cozulmemis: son turda kalan ama ne düzeltilen ne de Olası Hata olarak işaretlenen testler → {anahtar: mesaj}.
        """
        temiz = self.ayikla(dosyalar, set(cozulmemis))
        kosular = [self.calistir(temiz, f"son-{i + 1}") for i in range(tekrar)]
        gecerli = [k for k in kosular if (k.get("ozet") or {}).get("testler")]
        listeler = [junit_sonuclari(k["ozet"]["testler"], temiz)[0] for k in gecerli]
        anahtarlar = set().union(*(s.keys() for s in listeler)) if listeler else set()
        gecen, oh_teyit, kararsiz = set(), set(), set()
        for k in anahtarlar:
            durumlar = {s.get(k, {}).get("durum", "yok") for s in listeler}
            if durumlar == {"gecti"}:
                gecen.add(k)
            elif k in olasi_hatalar and durumlar <= {"kaldi", "hata"}:
                oh_teyit.add(k)
            else:
                kararsiz.add(k)
        son_dosyalar = self.ayikla(temiz, kararsiz)  # geçenler + teyitli Olası Hatalar (rapordaki test dosyaları)
        kapsama_dosyalari = self.ayikla(son_dosyalar, oh_teyit)  # yalnızca geçenler
        if not gecerli:
            kapsama = None
        elif not kararsiz and not oh_teyit:
            kapsama = gecerli[-1]["ozet"].get("kapsama")
        else:
            k = self.calistir(kapsama_dosyalari, "son-kapsama")
            kapsama = (k.get("ozet") or {}).get("kapsama")
        vaka = {k: v["vaka"] for k, v in listeler[-1].items()} if listeler else {}
        cikarilan = []
        for k, m in sorted(cozulmemis.items()):
            dosya, ad = anahtar_coz(k)
            # Hangi birimi denediği tahmini: K7'de karar verilmeden kalan testler de sayılabilsin (tek atış)
            kaynak = (yardimcilarla(dosyalar[dosya], fonksiyon_kaynagi(dosyalar[dosya], ad, dosya), dosya)
                      if dosya in dosyalar else None)
            hedef = test_hedefi(self.harita, k, kaynak)
            cikarilan.append({"test": k, "mesaj": m, **({"birim_tahmini": True, **hedef} if hedef else {})})
        return {
            "dogrulandi": bool(gecerli),
            "dosyalar": son_dosyalar,
            "gecen": sorted(gecen),
            "olasi_hata": sorted(oh_teyit),
            "kararsiz": sorted(kararsiz),
            "cozulmemis_cikarilan": cikarilan,
            "vaka": vaka,
            "kapsama": kapsama_oranlari(self.harita, kapsama),
            "kapsama_ozeti": kapsama,
        }
