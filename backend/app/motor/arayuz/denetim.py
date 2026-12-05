"""UI testlerinin denetimi (belge 36): dosya adı, sözdizimi, hile denetimi, akış etiketi ve test anahtarları.

Birimdeki hile denetiminin (app/motor/birim/denetim.py) Playwright karşılığı. Playwright testleri `assert` yerine
çoğunlukla `expect(...)` kullandığı için doğrulama sayımı burada ayrı yapılır. Test kaynağını bulma / değiştirme /
çıkarma yardımcıları birimdekilerin sadeleştirilmiş kopyası (arayüz testleri yalnızca üst düzey fonksiyon; birim
paketine bağımlı olmamak için).

Test anahtarı: "test_kayit.py::test_kisa_sifre_reddedilir" (dosya adı tests/ olmadan; parametre eki "[chromium]" atılır).
Akış: her testin belge metninin ilk satırı "Akış: <ad>" (istemde istenir); yoksa dosya adından tahmin edilmez,
"Diğer" sayılır.
"""
from __future__ import annotations

import ast
import re
import textwrap


DIGER_AKIS = "Diğer"
ATLAMA = {"skip", "skipif", "xfail"}
DOGRULAMA_CAGRILARI = {"expect", "wait_for_url"}
_DOSYA = re.compile(r"^(test_[\w]+|conftest)\.py$")


def yol_duzelt(yol: str) -> str | None:
    """"tests/test_kayit.py" → "test_kayit.py". Yalnızca tests/ altındaki tek düzey test dosyaları ve conftest.py."""
    yol = (yol or "").strip().replace("\\", "/").lstrip("./")
    if yol.startswith("tests/"):
        yol = yol[len("tests/"):]
    return yol if "/" not in yol and _DOSYA.match(yol) else None


def anahtar(dosya: str, ad: str) -> str:
    ad = re.sub(r"\[.*\]$", "", ad)
    return f"{dosya}::{ad}"


def junit_anahtari(vaka: dict) -> str:
    """junit_oku'nun test kaydından anahtar: sinif "test_kayit" + isim "test_x[chromium]"."""
    sinif = (vaka.get("sinif") or "").split(".")[-1]
    return anahtar(f"{sinif}.py" if sinif else "?", vaka.get("isim") or "")


def dugum_anahtari(nodeid: str) -> str:
    """pytest nodeid'den anahtar: "test_kayit.py::test_x[chromium]"."""
    dosya, _, ad = (nodeid or "").rpartition("::")
    return anahtar(dosya.split("/")[-1], ad)


def _ad(dugum) -> str:
    if isinstance(dugum, ast.Name):
        return dugum.id
    if isinstance(dugum, ast.Attribute):
        return f"{_ad(dugum.value)}.{dugum.attr}"
    if isinstance(dugum, ast.Call):
        return _ad(dugum.func)
    return ""


def test_fonksiyonlari(icerik: str) -> dict[str, ast.FunctionDef]:
    """Üst düzeydeki test fonksiyonları (sınıf içindekiler istemde istenmez)."""
    agac = ast.parse(icerik)
    return {d.name: d for d in agac.body if isinstance(d, ast.FunctionDef) and d.name.startswith("test_")}


def akis_adi(fonk: ast.FunctionDef) -> str:
    belge = (ast.get_docstring(fonk) or "").strip().splitlines()
    ilk = belge[0].strip() if belge else ""
    m = re.match(r"^ak[ıi][sş]\s*:\s*(.+)$", ilk, re.IGNORECASE)
    if not m:
        return DIGER_AKIS
    ad = re.sub(r"\s*\([^)]*\)\s*$", "", m.group(1).strip().rstrip("."))  # "Kayıt olma (/kayit.html)" → "Kayıt olma"
    return ad or DIGER_AKIS


GORUNURLUK = {"to_be_visible", "to_be_attached", "to_be_enabled", "to_be_editable", "to_have_count"}


def yalniz_gorunurluk(kod: str | None) -> bool:
    """Test yalnızca öğelerin görünür olduğunu mu denetliyor (davranış denetimi yok)?"""
    try:
        agac = ast.parse(textwrap.dedent(kod or ""))
    except SyntaxError:
        return False
    dogrulamalar = [_ad(d.func).split(".")[-1] for d in ast.walk(agac) if isinstance(d, ast.Call)
                    and (_ad(d.func).split(".")[-1].startswith("to_") or _ad(d.func).split(".")[-1].startswith("not_to_"))]
    asserts = any(isinstance(d, ast.Assert) for d in ast.walk(agac))
    return bool(dogrulamalar) and not asserts and all(x in GORUNURLUK for x in dogrulamalar)


def beklentiler(kod: str | None) -> tuple[int, list[str]]:
    """Bir testteki doğrulama sayısı ve doğrulamalarda geçen sabit değerler (metin, sayı)."""
    try:
        agac = ast.parse(textwrap.dedent(kod or ""))
    except SyntaxError:
        return 0, []
    sayi, degerler = 0, []
    for d in ast.walk(agac):
        hedef = None
        if isinstance(d, ast.Call):
            son = _ad(d.func).split(".")[-1]
            if son.startswith("to_") or son.startswith("not_to_"):
                hedef = d.args + [k.value for k in d.keywords]
        elif isinstance(d, ast.Assert):
            hedef = [d.test]
        if hedef is None:
            continue
        sayi += 1
        for h in hedef:
            for x in ast.walk(h):
                if isinstance(x, ast.Constant) and isinstance(x.value, (str, int, float)) and not isinstance(x.value, bool):
                    degerler.append(str(x.value))
    return sayi, degerler


def beklenti_degisti(eski: str | None, yeni: str | None) -> str | None:
    """Kalan bir testin düzeltmesinde beklenti sitenin davranışına uyduruldu mu? Neden ya da None."""
    if yeni is None:
        return "test silindi"
    es, ed = beklentiler(eski)
    ys, yd = beklentiler(yeni)
    if ys < es:
        return f"doğrulama sayısı azaldı ({es} → {ys})"
    def norm(x: str) -> str:  # regex / glob yazımını sadeleştir: r".*/giris\.html$" ≈ "/giris.html" ≈ "**/giris.html"
        return re.sub(r"\\(.)", r"\1", re.sub(r"\.\*|\*\*|\*|[\^$]", "", x)).strip().casefold()

    yn = [norm(x) for x in yd]
    kayip = [x for x in ed if norm(x) and not any(norm(x) in y or (y and y in norm(x)) for y in yn)]
    if kayip:
        return "beklenen değer değişti: " + ", ".join(repr(x) for x in kayip[:3])
    return None


SITE_HATASI = re.compile(r"site(nin)?\s+hata|hata\s+raporlan|sitede\s+hata|bug|404", re.IGNORECASE)


def _reddi(fonk: ast.FunctionDef) -> str | None:
    for dekorator in fonk.decorator_list:
        if _ad(dekorator).split(".")[-1] in ATLAMA:
            return "atlanan test (skip / xfail)"
    dogrulama = False
    for d in ast.walk(fonk):
        if isinstance(d, ast.Call):
            ad = _ad(d.func)
            son = ad.split(".")[-1]
            if ad in ("pytest.skip", "pytest.xfail"):
                return "atlanan test (pytest.skip / xfail)"
            if son in DOGRULAMA_CAGRILARI or son.startswith("to_") or son.startswith("not_to_"):
                dogrulama = True
        elif isinstance(d, ast.Assert):
            if not (isinstance(d.test, ast.Constant) and d.test.value):
                dogrulama = True
        elif isinstance(d, ast.Try):
            for h in d.handlers:
                if all(isinstance(x, (ast.Pass, ast.Expr)) for x in h.body):
                    return "hata yutuluyor (try / except içinde boş except)"
    return None if dogrulama else "doğrulama yok (expect(...) ya da assert yok)"


def dosyayi_denetle(dosya: str, icerik: str) -> dict:
    """{"icerik" (reddedilen testler çıkarılmış; derlenemezse None), "hata", "reddedilenler" [{test, neden}],
    "testler" {ad: akış}}."""
    try:
        fonklar = test_fonksiyonlari(icerik)
    except SyntaxError as hata:
        return {"icerik": None, "hata": f"sözdizimi hatası, satır {hata.lineno}: {hata.msg}", "reddedilenler": [], "testler": {}}
    if dosya == "conftest.py":
        return {"icerik": icerik, "hata": None, "reddedilenler": [], "testler": {}}
    reddedilen = [{"test": anahtar(dosya, ad), "neden": n} for ad, f in fonklar.items() if (n := _reddi(f))]
    if reddedilen:
        icerik = testleri_cikar(icerik, {r["test"].split("::")[1] for r in reddedilen}) or icerik
        fonklar = test_fonksiyonlari(icerik)
    return {"icerik": icerik, "hata": None, "reddedilenler": reddedilen,
            "testler": {ad: akis_adi(f) for ad, f in fonklar.items()}}


def tum_testler(dosyalar: dict[str, str]) -> dict[str, str]:
    """anahtar → akış adı, bütün dosyalarda."""
    sonuc = {}
    for dosya, icerik in dosyalar.items():
        if dosya == "conftest.py":
            continue
        try:
            for ad, f in test_fonksiyonlari(icerik).items():
                sonuc[anahtar(dosya, ad)] = akis_adi(f)
        except SyntaxError:
            continue
    return sonuc


def test_kaynagi(dosyalar: dict[str, str], test: str) -> str | None:
    dosya, _, ad = test.partition("::")
    return fonksiyon_kaynagi(dosyalar.get(dosya, ""), ad) if dosya in dosyalar else None


def test_koy(dosyalar: dict[str, str], test: str, kod: str) -> bool:
    dosya, _, ad = test.partition("::")
    if dosya not in dosyalar:
        return False
    yeni = fonksiyonu_koy(dosyalar[dosya], ad, kod)
    if yeni is None:
        return False
    dosyalar[dosya] = yeni
    return True


def test_bul(metin: str, testler) -> str | None:
    """Ajanın yazdığı test adını anahtara çevirir: "test_x", "test_kayit.py::test_x" ya da "tests/test_kayit.py::test_x"."""
    metin = (metin or "").strip().replace("tests/", "")
    if metin in testler:
        return metin
    adaylar = [t for t in testler if t.split("::")[-1] == metin.split("::")[-1]]
    return adaylar[0] if len(adaylar) == 1 else None


# ── Test kaynağı (birim/denetim.py'deki yardımcıların üst düzey fonksiyonlar için sadeleştirilmiş kopyası) ──

def _dugum(icerik: str, ad: str):
    return next((d for d in ast.parse(icerik).body if isinstance(d, ast.FunctionDef) and d.name == ad), None)


def _aralik(dugum) -> tuple[int, int]:
    return min([dugum.lineno] + [d.lineno for d in dugum.decorator_list]), dugum.end_lineno


def fonksiyon_kaynagi(icerik: str, ad: str) -> str | None:
    try:
        dugum = _dugum(icerik, ad)
    except SyntaxError:
        return None
    if dugum is None:
        return None
    bas, son = _aralik(dugum)
    return "".join(icerik.splitlines(keepends=True)[bas - 1 : son])


def ayni_test_mi(kod1: str | None, kod2: str | None) -> bool:
    """İki test kaynağı anlamca aynı mı (boşluk ve yorum farkları sayılmaz)."""
    if kod1 is None or kod2 is None:
        return kod1 is kod2
    try:
        return ast.dump(ast.parse(textwrap.dedent(kod1))) == ast.dump(ast.parse(textwrap.dedent(kod2)))
    except SyntaxError:
        return kod1.strip() == kod2.strip()


def fonksiyonu_koy(icerik: str, ad: str, kod: str) -> str | None:
    """Testi verilen kaynakla değiştirir; dosyada yoksa sona ekler. Sonuç derlenemezse None."""
    try:
        dugum = _dugum(icerik, ad)
    except SyntaxError:
        return None
    satirlar = icerik.splitlines(keepends=True)
    if satirlar and not satirlar[-1].endswith("\n"):
        satirlar[-1] += "\n"
    kod_satirlari = kod.splitlines(keepends=True)
    if kod_satirlari and not kod_satirlari[-1].endswith("\n"):
        kod_satirlari[-1] += "\n"
    if dugum is not None:
        bas, son = _aralik(dugum)
        satirlar[bas - 1 : son] = kod_satirlari
    else:
        satirlar += ["\n", "\n"] + kod_satirlari
    yeni = "".join(satirlar)
    try:
        compile(yeni, "<kilitli>", "exec")
    except SyntaxError:
        return None
    return yeni


def testleri_cikar(icerik: str, adlar: set[str]) -> str | None:
    """Adı verilen üst düzey testleri (dekoratörleriyle) çıkarır. Sonuç derlenemezse None."""
    if not adlar:
        return icerik
    try:
        agac = ast.parse(icerik)
    except SyntaxError:
        return None
    satirlar = icerik.splitlines(keepends=True)
    silinecek = [_aralik(d) for d in agac.body if isinstance(d, ast.FunctionDef) and d.name in adlar]
    for bas, son in sorted(silinecek, reverse=True):
        del satirlar[bas - 1 : son]
    yeni = re.sub(r"\n{4,}", "\n\n\n", "".join(satirlar))
    try:
        compile(yeni, "<ayiklanmis>", "exec")
    except SyntaxError:
        return None
    return yeni
