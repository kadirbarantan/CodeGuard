"""JS/TS test dosyalarının statik denetimi (K6 "hile önleme") ve test ayıklama: denetim.py'nin Jest karşılığı.

Aynı arayüz (denetim.py dosya uzantısına göre buraya yönlendirir):
- **Yol:** yalnızca `tests/<ad>.test.js` (TypeScript projede `.test.ts`; `.cjs`, `.jsx`, `.tsx` de). Ajan proje
  dosyalarına yazamaz (K6-1). Ortak hazırlık her dosyanın kendi `beforeEach`'inde yapılır.
- **Sözdizimi:** tree-sitter hata düğümü varsa dosya "hızlı düzeltme" için ajana döner.
- **Dosya düzeyindeki yasaklar:** kapsama ile oynama (`istanbul ignore` / `c8 ignore` yorumları, `__coverage__`,
  istanbul / nyc / c8 modülleri), `process.exit`, `jest.retryTimes`.
- **Test düzeyinde ret (K6-2):**
  - atlama: `test.skip`, `it.skip`, `xit`, `xtest`, `test.todo`, `describe.skip`, `xdescribe` içindeki testler;
  - `.only` (diğer testleri atlatır) ve `test.failing` (kalan testi geçmiş gösterir);
  - doğrulama yok: `expect` ya da `assert` kullanılmamış (aynı dosyadaki yardımcı fonksiyonlar da sayılır);
  - yalnızca boş doğrulama: `expect(true).toBe(true)`, `expect(x).toBe(x)`;
  - hatayı yutan try/catch: `catch` bloğunda `expect`, `assert` ya da `throw` yok.

Test adı Jest'in gösterimiyle: describe başlıkları ve test başlığı " › " ile (sandbox/js/junit-raporcu.js ile aynı).
`test.each` ya da `${…}` içeren başlıklar şablondur; JUnit'teki somut adlarla `test_eslestirici` eşleştirir. Dizgi
olmayan başlık parçaları (değişken, `'a' + x`) da `${…}` yer tutucusu olur.

Testler describe gövdelerinde ve hemen çalışan geri çağırmalarda (`[...].forEach(x => test(...))`) aranır; yardımcı
fonksiyonların ve kancaların (beforeEach) içi atlanır. Döngüyle üretilen testler tek test sayılır (pytest'teki
parametrize gibi: bir durum kalırsa test kalmış sayılır).
"""
from __future__ import annotations

import posixpath
import re
from dataclasses import dataclass, field

import tree_sitter_javascript
import tree_sitter_typescript
from tree_sitter import Language, Node, Parser

from app.motor.birim.denetim import DosyaDenetimi

JS = Language(tree_sitter_javascript.language())
TS = Language(tree_sitter_typescript.language_typescript())
TSX = Language(tree_sitter_typescript.language_tsx())

TEST_UZANTILARI = ("js", "cjs", "jsx", "ts", "tsx")
TEST_YOLU = re.compile(r"^tests/[A-Za-z0-9_][A-Za-z0-9_.-]*\.test\.(?:js|cjs|jsx|ts|tsx)$")
AYRAC = " › "

_TEST_ADLARI = {"test", "it", "xit", "xtest", "fit"}
_DESCRIBE_ADLARI = {"describe", "xdescribe", "fdescribe"}
_FONKSIYONLAR = {"arrow_function", "function_expression", "function", "function_declaration",
                 "generator_function", "generator_function_declaration", "method_definition"}
_BOOL_ESLESTIRICILER = {"toBeTruthy", "toBeFalsy", "toBeDefined", "toBeUndefined", "toBeNull", "toBeNaN"}
_ESITLIK_ESLESTIRICILERI = {"toBe", "toEqual", "toStrictEqual"}
_SABITLER = {"true", "false", "null", "undefined", "number", "string", "template_string"}
_YASAK_MODUL = re.compile(r"^(istanbul|babel-plugin-istanbul|v8-to-istanbul|nyc|c8)(/|$)")
_KANCALAR = {"beforeEach", "afterEach", "beforeAll", "afterAll"}
_GERI_CAGRILAR = {"arrow_function", "function_expression", "function"}


def _dil(yol: str | None) -> Language:
    uzanti = posixpath.splitext(yol or "")[1]
    return TSX if uzanti == ".tsx" else (TS if uzanti == ".ts" else JS)


def _ayristir(icerik: str, yol: str | None):
    return Parser(_dil(yol)).parse(icerik.encode("utf-8")).root_node


def _metin(dugum: Node | None) -> str:
    return dugum.text.decode("utf-8", "replace") if dugum is not None else ""


def _dizgi(dugum: Node | None) -> tuple[str, bool] | None:
    """Başlık: ('metin', şablon_mu). Yer tutuculu `…${x}…` şablondur. Başka bir ifadeyse None."""
    if dugum is None:
        return None
    if dugum.type == "string":
        return _metin(dugum)[1:-1], False
    if dugum.type == "template_string":
        return _metin(dugum)[1:-1], any(c.type == "template_substitution" for c in dugum.named_children)
    return None


def _baslik(dugum: Node | None) -> tuple[str, bool] | None:
    """Test başlığı: dizgi ya da şablon. Dizgi olmayan parçalar ${…} yer tutucusu olur: 'ekler ' + x → "ekler ${x}"."""
    if dugum is None:
        return None
    dizgi = _dizgi(dugum)
    if dizgi is not None:
        return dizgi
    if dugum.type == "parenthesized_expression" and dugum.named_children:
        return _baslik(dugum.named_children[0])
    if dugum.type == "binary_expression" and _metin(dugum.child_by_field_name("operator")) == "+":
        sol, sag = _baslik(dugum.child_by_field_name("left")), _baslik(dugum.child_by_field_name("right"))
        if sol is not None and sag is not None:
            return sol[0] + sag[0], sol[1] or sag[1]
    if dugum.type in ("function_expression", "arrow_function", "function"):
        return None
    ifade = re.sub(r"[{}\s]+", " ", _metin(dugum)).strip()[:40]
    return "${" + ifade + "}", True


def yol_duzelt(yol: str) -> str | None:
    """Ajanın verdiği yolu tests/ altına oturtur; kurala uymuyorsa None."""
    yol = (yol or "").strip().replace("\\", "/")
    while yol.startswith("./"):
        yol = yol[2:]
    if "/" not in yol:
        yol = "tests/" + yol
    return yol if TEST_YOLU.match(yol) else None


# ── Testleri bulma ───────────────────────────────────────────────────────

@dataclass
class _Cagri:
    tur: str  # "test" | "describe"
    baslik: str | None
    sablon: bool
    degistiriciler: set[str]
    govde: Node | None  # geri çağırma fonksiyonu
    cagri: Node


@dataclass
class JsTest:
    ad: str  # "describe › test" (şablonsa yer tutucularıyla)
    sablon: bool
    dugum: Node  # testin deyimi (ya da çağrısı)
    govde: Node | None
    degistiriciler: set[str]  # testin ve üstündeki describe'ların: skip, only, todo, failing, each …
    ustler: list[str] = field(default_factory=list)  # describe başlıkları


def _cagri_bilgisi(cagri: Node) -> _Cagri | None:
    """test(...), it.skip(...), describe.each(tablo)(...), test.each`…`(...) → tür, başlık, değiştiriciler."""
    fonksiyon = cagri.child_by_field_name("function")
    degistiriciler: set[str] = set()
    if fonksiyon is not None and fonksiyon.type == "call_expression":  # X.each(tablo)(başlık, fn)
        ic = fonksiyon.child_by_field_name("function")
        if ic is None or not _metin(ic).endswith(".each"):
            return None
        fonksiyon = ic
    if fonksiyon is None or fonksiyon.type not in ("identifier", "member_expression"):
        return None
    parcalar = _metin(fonksiyon).split(".")
    kok = parcalar[0]
    degistiriciler |= set(parcalar[1:])
    if kok in ("xit", "xtest", "xdescribe"):
        degistiriciler.add("skip")
    elif kok in ("fit", "fdescribe"):
        degistiriciler.add("only")
    if kok in _TEST_ADLARI:
        tur = "test"
    elif kok in _DESCRIBE_ADLARI:
        tur = "describe"
    else:
        return None
    argumanlar = cagri.child_by_field_name("arguments")
    args = [a for a in (argumanlar.named_children if argumanlar is not None else []) if a.type != "comment"]
    baslik = _baslik(args[0]) if args else None
    govde = next((a for a in args[1:] if a.type in _FONKSIYONLAR), None)
    return _Cagri(tur, baslik[0] if baslik else None, bool(baslik and baslik[1]) or "each" in degistiriciler,
                  degistiriciler, govde, cagri)


def _deyim(cagri: Node) -> Node:
    """Çağrının bulunduğu deyim (test(...); → expression_statement). Gövdesi ifade olan bir geri çağırmadaysa
    (xs.forEach(x => test(...))) onu çağıran deyim; hiçbiri değilse çağrının kendisi."""
    ust = cagri.parent
    while ust is not None and ust.type not in ("expression_statement", "statement_block", "program"):
        ust = ust.parent
    return ust if ust is not None and ust.type == "expression_statement" else cagri


def _ziyaret(dugum: Node, ustler: list[str], ust_degistiriciler: set[str], testler: list[JsTest], describelar: list):
    if dugum.type == "call_expression":
        bilgi = _cagri_bilgisi(dugum)
        if bilgi is not None:
            baslik = bilgi.baslik if bilgi.baslik is not None else "${…}"
            sablon = bilgi.sablon or bilgi.baslik is None
            degistiriciler = ust_degistiriciler | bilgi.degistiriciler
            if bilgi.tur == "describe":
                describelar.append((ustler + [baslik], _deyim(dugum), bilgi.govde))
                govde = bilgi.govde.child_by_field_name("body") if bilgi.govde is not None else None
                if govde is not None:
                    _ziyaret(govde, ustler + [baslik], degistiriciler - {"each"}, testler, describelar)
                return
            testler.append(JsTest(AYRAC.join(ustler + [baslik]), sablon, _deyim(dugum), bilgi.govde,
                                  degistiriciler, list(ustler)))
            return
        if _cagri_adi(dugum) in _KANCALAR:
            return  # kancaların içi test toplanan yer değildir
        for cocuk in dugum.named_children:
            if cocuk.type != "arguments":
                _ziyaret(cocuk, ustler, ust_degistiriciler, testler, describelar)
                continue
            for arguman in cocuk.named_children:
                # forEach, map gibi çağrıların geri çağırmaları hemen çalışır: içlerindeki test() aynı describe'a kaydolur
                govde = arguman.child_by_field_name("body") if arguman.type in _GERI_CAGRILAR else None
                if govde is not None:
                    _ziyaret(govde, ustler, ust_degistiriciler, testler, describelar)
                elif arguman.type not in _FONKSIYONLAR:
                    _ziyaret(arguman, ustler, ust_degistiriciler, testler, describelar)
        return
    if dugum.type in _FONKSIYONLAR or dugum.type in ("class_declaration", "class"):
        return  # yardımcı fonksiyonların içi test toplanan yer değildir
    for cocuk in dugum.named_children:
        _ziyaret(cocuk, ustler, ust_degistiriciler, testler, describelar)


def testleri_bul(kok: Node) -> tuple[list[JsTest], list]:
    testler: list[JsTest] = []
    describelar: list = []
    _ziyaret(kok, [], set(), testler, describelar)
    return testler, describelar


def test_adlari(icerik: str, yol: str | None = None) -> list[str]:
    """Dosyadaki testlerin adları (aynı ad bir kez). Sözdizimi hatalı dosyada da okunabilenler."""
    adlar = []
    for t in testleri_bul(_ayristir(icerik, yol))[0]:
        if t.ad not in adlar:
            adlar.append(t.ad)
    return adlar


def _desen(sablon: str) -> str:
    """Başlık şablonunu düzenli ifadeye çevirir: %s, %d, %#, $deger, ${ifade} → herhangi bir metin."""
    parcalar = re.split(r"(\$\{[^}]*\}|%[sdifjo#%p]|\$[A-Za-z_][\w.]*)", sablon)
    return "".join(".*?" if i % 2 else re.escape(p) for i, p in enumerate(parcalar))


def test_eslestirici(icerik: str, yol: str | None = None):
    """JUnit'teki somut test adını (ör. "toplam › 3 + 4 = 7") dosyadaki test adına (şablona) çeviren fonksiyon."""
    testler = testleri_bul(_ayristir(icerik, yol))[0]
    tam = {t.ad for t in testler}
    desenler = []
    for t in testler:
        parcalar = t.ad.split(AYRAC)
        if t.sablon or any(re.search(r"\$\{|%[sdifjo#p]|\$[A-Za-z_]", p) for p in parcalar):
            desenler.append((t.ad, re.compile("^" + re.escape(AYRAC).join(_desen(p) for p in parcalar) + "$")))

    def esle(ad: str) -> str | None:
        if ad in tam:
            return ad
        adaylar = [a for a, d in desenler if d.match(ad)]
        return adaylar[0] if len(adaylar) == 1 else (sorted(adaylar, key=len, reverse=True)[0] if adaylar else None)

    return esle


# ── Denetim ──────────────────────────────────────────────────────────────

def _tum(dugum: Node):
    for cocuk in dugum.named_children:
        yield cocuk
        yield from _tum(cocuk)


def _cagri_adi(cagri: Node) -> str:
    fonksiyon = cagri.child_by_field_name("function")
    return _metin(fonksiyon) if fonksiyon is not None else ""


def _expect_zincirleri(govde: Node) -> list[tuple[Node, Node | None, str, Node | None]]:
    """expect(X).[not.][resolves.]eslestirici(Y) → (X, Y, eslestirici, expect çağrısı)."""
    zincirler = []
    for d in _tum(govde):
        if d.type != "call_expression" or _cagri_adi(d) != "expect":
            continue
        argumanlar = d.child_by_field_name("arguments")
        x = argumanlar.named_children[0] if argumanlar is not None and argumanlar.named_children else None
        ust, eslestirici, y = d.parent, "", None
        while ust is not None and ust.type == "member_expression":
            eslestirici = _metin(ust.child_by_field_name("property"))
            if ust.parent is not None and ust.parent.type == "call_expression":
                arg = ust.parent.child_by_field_name("arguments")
                y = arg.named_children[0] if arg is not None and arg.named_children else None
                break
            ust = ust.parent
        zincirler.append((x, y, eslestirici, d))
    return zincirler


def _sabit_mi(dugum: Node | None) -> bool:
    if dugum is None:
        return False
    if dugum.type == "template_string":
        return not any(c.type == "template_substitution" for c in dugum.named_children)
    if dugum.type == "unary_expression" and dugum.named_children:  # -1, !true
        return _sabit_mi(dugum.named_children[0])
    return dugum.type in _SABITLER or (dugum.type == "identifier" and _metin(dugum) == "undefined")


def _cagri_icerir(dugum: Node) -> bool:
    return any(d.type in ("call_expression", "new_expression", "await_expression") for d in [dugum, *_tum(dugum)])


def _bos_mu(x: Node | None, y: Node | None, eslestirici: str) -> bool:
    """Her zaman doğru olan doğrulama: expect(true).toBe(true), expect(1).toBeDefined(), expect(a).toBe(a)."""
    if x is None:
        return False
    if _sabit_mi(x) and (eslestirici in _BOOL_ESLESTIRICILER or (eslestirici in _ESITLIK_ESLESTIRICILERI and _sabit_mi(y))):
        return True
    return (eslestirici in _ESITLIK_ESLESTIRICILERI and y is not None and _metin(x) == _metin(y)
            and not _cagri_icerir(x))


def _dogrulama_var(govde: Node, yardimcilar: dict[str, Node]) -> tuple[bool, bool]:
    """(doğrulama var mı, hepsi boş mu)."""
    zincirler = _expect_zincirleri(govde)
    assert_var = any(d.type == "call_expression" and re.match(r"^assert(\.|$)", _cagri_adi(d)) for d in _tum(govde))
    yardimci_var = False
    for d in _tum(govde):
        if d.type == "call_expression" and _cagri_adi(d) in yardimcilar:
            yardimci = yardimcilar[_cagri_adi(d)]
            if _expect_zincirleri(yardimci) or any(
                    x.type == "call_expression" and re.match(r"^assert(\.|$)", _cagri_adi(x)) for x in _tum(yardimci)):
                yardimci_var = True
    if not zincirler and not assert_var and not yardimci_var:
        return False, False
    hepsi_bos = bool(zincirler) and not assert_var and not yardimci_var and all(
        _bos_mu(x, y, e) for x, y, e, _ in zincirler)
    return True, hepsi_bos


def _hata_yutuluyor(govde: Node) -> bool:
    for d in _tum(govde):
        if d.type != "catch_clause":
            continue
        blok = d.child_by_field_name("body")
        if blok is None:
            return True
        icerik = [blok, *_tum(blok)]
        kontrollu = any(x.type == "throw_statement" for x in icerik) or any(
            x.type == "call_expression" and re.match(r"^(expect|assert|fail)(\.|$)", _cagri_adi(x)) for x in icerik)
        if not kontrollu:
            return True
    return False


def _yardimcilar(kok: Node) -> dict[str, Node]:
    """Dosyanın en üstündeki yardımcı fonksiyonlar: function ad() {} ve const ad = () => {}."""
    yardimcilar = {}
    for d in kok.named_children:
        if d.type in ("function_declaration", "generator_function_declaration"):
            yardimcilar[_metin(d.child_by_field_name("name"))] = d
        elif d.type in ("lexical_declaration", "variable_declaration"):
            for b in d.named_children:
                deger = b.child_by_field_name("value") if b.type == "variable_declarator" else None
                if deger is not None and deger.type in _FONKSIYONLAR:
                    yardimcilar[_metin(b.child_by_field_name("name"))] = deger
    return yardimcilar


def _test_reddi(t: JsTest, yardimcilar: dict[str, Node]) -> str | None:
    d = t.degistiriciler
    if d & {"skip", "todo"} or t.govde is None:
        return "atlama işareti var (test.skip, xit, describe.skip ya da test.todo); atlanan test kabul edilmez."
    if "only" in d:
        return "only işareti var (test.only, fit, describe.only); diğer testleri atlatır."
    if "failing" in d:
        return "test.failing kullanılamaz; kalan testi geçmiş gösterir."
    if _hata_yutuluyor(t.govde):
        return ("hatayı yutan try/catch var; böyle bir test hiçbir durumda kalmaz. Beklenen hata için "
                "expect(() => …).toThrow() ya da await expect(…).rejects kullan.")
    var, bos = _dogrulama_var(t.govde, yardimcilar)
    if not var:
        return "doğrulama yok (expect ya da assert kullanılmamış)."
    if bos:
        return "yalnızca her zaman doğru olan doğrulama var (ör. expect(true).toBe(true), expect(x).toBe(x))."
    return None


def _dosya_yasaklari(kok: Node) -> str | None:
    for d in [kok, *_tum(kok)]:
        if d.type == "comment" and re.search(r"\b(istanbul|c8|v8)\s+ignore\b", _metin(d)):
            return "Kapsama dışı bırakma yorumu (istanbul ignore, c8 ignore) kullanılamaz; kapsama ölçümüyle oynamak yasak."
        if d.type in ("identifier", "property_identifier") and _metin(d) == "__coverage__":
            return "__coverage__ kullanılamaz; kapsama ölçümüyle oynamak yasak."
        if d.type == "call_expression":
            ad = _cagri_adi(d)
            if ad == "process.exit":
                return "process.exit çağrılamaz; test koşucusunu durdurur."
            if ad == "jest.retryTimes":
                return "jest.retryTimes kullanılamaz; kalan testi tekrar deneyip geçmiş gösterebilir."
            if ad in ("require", "jest.mock", "jest.requireActual"):
                arg = d.child_by_field_name("arguments")
                modul = _dizgi(arg.named_children[0]) if arg is not None and arg.named_children else None
                if modul and _YASAK_MODUL.match(modul[0]):
                    return f"`{modul[0]}` kullanılamaz; kapsama ölçümüyle oynamak yasak."
        if d.type == "import_statement":
            modul = _dizgi(d.child_by_field_name("source"))
            if modul and _YASAK_MODUL.match(modul[0]):
                return f"`{modul[0]}` içe aktarılamaz; kapsama ölçümüyle oynamak yasak."
    return None


def _sozdizimi_hatasi(kok: Node, icerik: str) -> str | None:
    if not kok.has_error:
        return None
    hatali = next((d for d in [kok, *_tum_hepsi(kok)] if d.type == "ERROR" or d.is_missing), None)
    if hatali is None:
        return "sözdizimi hatası"
    satir = hatali.start_point[0] + 1
    metin = icerik.splitlines()[satir - 1].strip() if satir <= len(icerik.splitlines()) else ""
    neden = f"eksik `{hatali.type}`" if hatali.is_missing else "beklenmeyen ifade"
    return f"satır {satir}: {neden}" + (f" → {metin[:160]}" if metin else "")


def _tum_hepsi(dugum: Node):
    """Adsız düğümler dahil bütün alt düğümler (eksik `)` gibi düğümler adsızdır)."""
    for cocuk in dugum.children:
        yield cocuk
        yield from _tum_hepsi(cocuk)


def dosyayi_denetle(yol: str, icerik: str) -> DosyaDenetimi:
    kok = _ayristir(icerik, yol)
    hata = _sozdizimi_hatasi(kok, icerik)
    if hata:
        return DosyaDenetimi(yol, icerik, sozdizimi_hatasi=hata)
    yasak = _dosya_yasaklari(kok)
    if yasak:
        return DosyaDenetimi(yol, icerik, dosya_reddi=yasak)
    yardimcilar = _yardimcilar(kok)
    reddedilenler, kalanlar = [], []
    for t in testleri_bul(kok)[0]:
        neden = _test_reddi(t, yardimcilar)
        if neden:
            if all(r["test"] != t.ad for r in reddedilenler):
                reddedilenler.append({"test": t.ad, "neden": neden})
        elif t.ad not in kalanlar:
            kalanlar.append(t.ad)
    yeni = testleri_cikar(icerik, {r["test"] for r in reddedilenler}, yol) if reddedilenler else icerik
    if yeni is None:
        return DosyaDenetimi(yol, icerik, dosya_reddi="Reddedilen testler dosyadan ayrılamadı.", reddedilenler=reddedilenler)
    return DosyaDenetimi(yol, yeni, reddedilenler=reddedilenler, testler=kalanlar)


# ── Kaynak, kilit ve ayıklama ────────────────────────────────────────────

def _satir_araligi(dugum: Node) -> tuple[int, int]:
    return dugum.start_point[0] + 1, dugum.end_point[0] + 1


def fonksiyon_kaynagi(icerik: str, ad: str, yol: str | None = None) -> str | None:
    """Bir testin kaynağı (bütün satırlarıyla, girintisiyle); yoksa None. Aynı adlı birden fazla test varsa ilki."""
    kok = _ayristir(icerik, yol)
    test = next((t for t in testleri_bul(kok)[0] if t.ad == ad), None)
    if test is None:
        return None
    bas, son = _satir_araligi(test.dugum)
    return "".join(icerik.splitlines(keepends=True)[bas - 1 : son])


def _belirtecler(kod: str, yol: str | None) -> list[str]:
    kok = _ayristir(kod, yol)
    return [_metin(d) for d in _tum_hepsi(kok) if d.child_count == 0 and d.type != "comment" and _metin(d)]


def ayni_test_mi(kod1: str | None, kod2: str | None, yol: str | None = None) -> bool:
    """İki test kaynağı anlamca aynı mı (boşluk ve yorum farkları sayılmaz)."""
    if kod1 is None or kod2 is None:
        return kod1 is kod2
    return _belirtecler(kod1, yol) == _belirtecler(kod2, yol)


def _derlenir_mi(icerik: str, yol: str | None) -> bool:
    return not _ayristir(icerik, yol).has_error


def fonksiyonu_koy(icerik: str, ad: str, kod: str, yol: str | None = None) -> str | None:
    """Testi verilen kaynakla değiştirir; dosyada yoksa kendi describe bloğunun sonuna (o da yoksa dosyanın sonuna)
    ekler. Sonuç ayrıştırılamazsa None."""
    kok = _ayristir(icerik, yol)
    if kok.has_error:
        return None
    satirlar = icerik.splitlines(keepends=True)
    if satirlar and not satirlar[-1].endswith("\n"):
        satirlar[-1] += "\n"
    kod_satirlari = kod.splitlines(keepends=True)
    if kod_satirlari and not kod_satirlari[-1].endswith("\n"):
        kod_satirlari[-1] += "\n"
    testler, describelar = testleri_bul(kok)
    test = next((t for t in testler if t.ad == ad), None)
    if test is not None:
        bas, son = _satir_araligi(test.dugum)
        satirlar[bas - 1 : son] = kod_satirlari
    else:
        ustler = ad.split(AYRAC)[:-1]
        blok = next((g for adlar, _, g in describelar if adlar == ustler and g is not None), None)
        govde = blok.child_by_field_name("body") if blok is not None else None
        if govde is not None and govde.type == "statement_block":
            kapanis = govde.end_point[0]  # "})" satırı (0 tabanlı)
            satirlar[kapanis:kapanis] = ["\n"] + kod_satirlari
        else:
            satirlar += ["\n"] + kod_satirlari
    yeni = "".join(satirlar)
    return yeni if _derlenir_mi(yeni, yol) else None


def testleri_cikar(icerik: str, adlar: set[str], yol: str | None = None) -> str | None:
    """Adı verilen testleri dosyadan çıkarır. Bir describe bloğunun bütün testleri çıkarsa blok da çıkar.
    Sonuç ayrıştırılamazsa None."""
    if not adlar:
        return icerik
    kok = _ayristir(icerik, yol)
    testler, describelar = testleri_bul(kok)
    silinecek = [_satir_araligi(t.dugum) for t in testler if t.ad in adlar]
    # Bütün testleri çıkan describe blokları (en dıştakinden): blok da çıkar
    for ustler, deyim, _ in sorted(describelar, key=lambda x: len(x[0])):
        icindekiler = [t for t in testler if t.ustler[: len(ustler)] == ustler]
        if icindekiler and all(t.ad in adlar for t in icindekiler):
            silinecek.append(_satir_araligi(deyim))
    satirlar = icerik.splitlines(keepends=True)
    silinen: set[int] = set()
    for bas, son in sorted(silinecek):
        silinen.update(range(bas, son + 1))
    yeni = re.sub(r"\n{4,}", "\n\n\n", "".join(s for i, s in enumerate(satirlar, 1) if i not in silinen))
    return yeni if _derlenir_mi(yeni, yol) else None


_HTTP = {"get", "post", "put", "patch", "delete"}


def cagri_ozeti(icerik: str, yol: str | None = None) -> list[tuple[str, set[str], set[tuple[str, str]]]]:
    """Her test için (adı, gövdesinde çağrılan adlar, HTTP istekleri): raporda birim başına test sayısı için.
    request(app).get('/yazilar/5') → ("get", "/yazilar/5"); şablondaki ${…} "x" olur, sorgu atılır."""
    sonuc = []
    for t in testleri_bul(_ayristir(icerik, yol))[0]:
        if t.govde is None:
            continue
        cagrilar, istekler = set(), set()
        for d in _tum(t.govde):
            if d.type not in ("call_expression", "new_expression"):
                continue
            fonksiyon = d.child_by_field_name("function") or d.child_by_field_name("constructor")
            if fonksiyon is None:
                continue
            if fonksiyon.type == "member_expression":
                ad = _metin(fonksiyon.child_by_field_name("property"))
            elif fonksiyon.type == "identifier":
                ad = _metin(fonksiyon)
            else:
                continue
            cagrilar.add(ad)
            argumanlar = d.child_by_field_name("arguments")
            ilk = argumanlar.named_children[0] if argumanlar is not None and argumanlar.named_children else None
            if ad in _HTTP and ilk is not None and ilk.type in ("string", "template_string"):
                adres = re.sub(r"\$\{[^}]*\}", "x", _metin(ilk)[1:-1]).split("?")[0]
                if adres:
                    istekler.add((ad, adres))
        sonuc.append((t.ad.lower(), cagrilar, istekler))
    return sonuc


def yardimcilarla(icerik: str, test_kaynagi: str | None, yol: str | None = None) -> str | None:
    """Testin çağırdığı, aynı dosyadaki yardımcı fonksiyonların kaynağını teste ekler (bir düzey)."""
    if not test_kaynagi:
        return test_kaynagi
    kok = _ayristir(icerik, yol)
    ekler = []
    for ad, dugum in _yardimcilar(kok).items():
        if ad and re.search(rf"(?<![\w.$]){re.escape(ad)}\s*\(", test_kaynagi):
            ust = dugum if dugum.type.endswith("declaration") else (dugum.parent.parent if dugum.parent else dugum)
            ekler.append(_metin(ust))
    return "\n".join([test_kaynagi, *ekler])
