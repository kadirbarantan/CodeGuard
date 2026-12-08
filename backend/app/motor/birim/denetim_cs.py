"""C# test dosyalarının statik denetimi (K6 "hile önleme") ve test ayıklama: denetim.py'nin xUnit karşılığı.

Aynı arayüz (denetim.py dosya uzantısına göre buraya yönlendirir):
- **Yol:** yalnızca `tests/<Ad>Tests.cs` (ya da `<Ad>Test.cs`). Ajan proje dosyalarına yazamaz (K6-1). Ortak hazırlık
  test sınıfının yapıcısında ya da alanlarında yapılır (xUnit her test için sınıftan yeni bir nesne oluşturur).
- **Sözdizimi:** tree-sitter hata düğümü varsa dosya "hızlı düzeltme" için ajana döner. Derleyicinin yakaladığı
  hatalar (tür, ad) sandbox'ta görünür: derlenmeyen test dosyası dışarıda bırakılır ve "toplama" hatası olur.
- **Dosya düzeyindeki yasaklar:** kapsama ile oynama (`ExcludeFromCodeCoverage`, coverlet), süreci durdurma
  (`Environment.Exit`, `Environment.FailFast`), modül başlatıcısı (`ModuleInitializer`: testlerden önce kod çalıştırır),
  derleme düzeyi öznitelikler (`[assembly: …]`).
- **Test düzeyinde ret (K6-2):**
  - atlama: `[Fact(Skip = "…")]`, `[Theory(Skip = "…")]`;
  - doğrulama yok: `Assert.*` kullanılmamış (aynı dosyadaki yardımcı metotlar da sayılır);
  - yalnızca boş doğrulama: `Assert.True(true)`, `Assert.False(false)`, `Assert.Equal(x, x)`, `Assert.Null(null)`;
  - hatayı yutan try/catch: `catch` bloğunda `Assert` ya da `throw` yok.

Test adı: sınıf zinciri ve metot adı noktayla, ad alanı olmadan: `DepoTests.StogunTamamiDusulebilir`
(iç içe sınıfta `DepoTests.Dus.FazlasiHataVerir`). `[Theory]` durumları tek test sayılır (pytest'teki parametrize gibi:
bir durum kalırsa test kalmış sayılır). JUnit'teki sınıf adı ad alanıyla gelir; `sinif_adlari` eşler.
"""
from __future__ import annotations

import re

import tree_sitter_c_sharp
from tree_sitter import Language, Node, Parser

from app.motor.birim.denetim import DosyaDenetimi

CS = Language(tree_sitter_c_sharp.language())

TEST_YOLU = re.compile(r"^tests/[A-Za-z_][A-Za-z0-9_]*Tests?\.cs$")
TEST_OZNITELIKLERI = {"Fact", "Theory", "FactAttribute", "TheoryAttribute"}
_TIPLER = {"class_declaration", "record_declaration", "struct_declaration"}
_AD_ALANLARI = {"namespace_declaration", "file_scoped_namespace_declaration"}
_BOS_TEKLI = {("True", "true"), ("False", "false"), ("Null", "null")}
_ESITLIK = {"Equal", "Same", "StrictEqual", "Equivalent"}
_YASAK_OZNITELIKLER = {"ExcludeFromCodeCoverage", "ExcludeFromCodeCoverageAttribute", "ModuleInitializer",
                       "ModuleInitializerAttribute"}
_YASAK_CAGRILAR = re.compile(r"\bEnvironment\s*\.\s*(Exit|FailFast)\s*\(")


def _ayristir(icerik: str) -> Node:
    return Parser(CS).parse(icerik.encode("utf-8")).root_node


def _metin(dugum: Node | None) -> str:
    return dugum.text.decode("utf-8", "replace") if dugum is not None else ""


def yol_duzelt(yol: str) -> str | None:
    """Ajanın verdiği yolu tests/ altına oturtur; kurala uymuyorsa None."""
    yol = (yol or "").strip().replace("\\", "/")
    while yol.startswith("./"):
        yol = yol[2:]
    if "/" not in yol:
        yol = "tests/" + yol
    return yol if TEST_YOLU.match(yol) else None


# ── Testleri bulma ───────────────────────────────────────────────────────

def _oznitelikler(dugum: Node) -> list[Node]:
    return [a for liste in dugum.children if liste.type == "attribute_list" for a in liste.named_children
            if a.type == "attribute"]


def _oznitelik_adi(a: Node) -> str:
    return _metin(a.child_by_field_name("name")).rsplit(".", 1)[-1]


def _test_mi(metot: Node) -> bool:
    return any(_oznitelik_adi(a) in TEST_OZNITELIKLERI for a in _oznitelikler(metot))


def _siniflar(kok: Node):
    """(sınıf zinciri ["Dis", "Ic"], ad alanı, sınıf düğümü) — iç içe sınıflar dahil."""
    def gez(dugum: Node, ad_alani: str | None, zincir: list[str]):
        dosya_ad_alani = ad_alani
        for cocuk in dugum.named_children:
            if cocuk.type == "file_scoped_namespace_declaration":
                dosya_ad_alani = _metin(cocuk.child_by_field_name("name"))
            elif cocuk.type == "namespace_declaration":
                ad = _metin(cocuk.child_by_field_name("name"))
                govde = cocuk.child_by_field_name("body")
                if govde is not None:
                    yield from gez(govde, f"{dosya_ad_alani}.{ad}" if dosya_ad_alani else ad, zincir)
            elif cocuk.type in _TIPLER:
                ad = _metin(cocuk.child_by_field_name("name"))
                yeni = zincir + [ad]
                yield yeni, dosya_ad_alani, cocuk
                govde = cocuk.child_by_field_name("body")
                if govde is not None:
                    yield from gez(govde, dosya_ad_alani, yeni)
    yield from gez(kok, None, [])


def _metotlar(sinif: Node) -> list[Node]:
    govde = sinif.child_by_field_name("body")
    return [m for m in (govde.named_children if govde is not None else []) if m.type == "method_declaration"]


def testleri_bul(kok: Node) -> list[tuple[str, Node, Node]]:
    """(test adı, metot düğümü, sınıf düğümü). Soyut sınıflardaki testler xUnit'te doğrudan çalışmaz; atlanır."""
    sonuc = []
    for zincir, _, sinif in _siniflar(kok):
        if any(_metin(c) == "abstract" for c in sinif.children if c.type == "modifier"):
            continue
        for m in _metotlar(sinif):
            if _test_mi(m):
                sonuc.append((".".join(zincir + [_metin(m.child_by_field_name("name"))]), m, sinif))
    return sonuc


def test_adlari(icerik: str, yol: str | None = None) -> list[str]:
    adlar = []
    for ad, _, _ in testleri_bul(_ayristir(icerik)):
        if ad not in adlar:
            adlar.append(ad)
    return adlar


def sinif_adlari(icerik: str) -> dict[str, str]:
    """JUnit'teki tam sınıf adı → dosyadaki sınıf zinciri: "StokTakip.Tests.DepoTests" → "DepoTests";
    iç içe sınıf "Ns.Dis+Ic" (ve "Ns.Dis.Ic") → "Dis.Ic"."""
    sonuc = {}
    for zincir, ad_alani, _ in _siniflar(_ayristir(icerik)):
        on = f"{ad_alani}." if ad_alani else ""
        sonuc[on + "+".join(zincir)] = ".".join(zincir)
        sonuc[on + ".".join(zincir)] = ".".join(zincir)
    return sonuc


def vaka_adi(isim: str, parametresiz: bool = True) -> str:
    """JUnit'teki metot adı: Theory'de "Metot(x: 1, y: \"a\")" → "Metot" (parametresiz)."""
    return re.sub(r"\(.*\)$", "", isim).strip() if parametresiz else isim


# ── Denetim ──────────────────────────────────────────────────────────────

def _tum(dugum: Node):
    for cocuk in dugum.named_children:
        yield cocuk
        yield from _tum(cocuk)


def _tum_hepsi(dugum: Node):
    for cocuk in dugum.children:
        yield cocuk
        yield from _tum_hepsi(cocuk)


def _cagri_adi(cagri: Node) -> str:
    """Assert.Equal(…) → "Assert.Equal"; Assert.Throws<T>(…) → "Assert.Throws"; Yardim() → "Yardim"."""
    f = cagri.child_by_field_name("function")
    if f is None:
        return ""
    if f.type == "member_access_expression":
        ad = f.child_by_field_name("name")
        if ad is not None and ad.type == "generic_name":
            ad = ad.named_children[0] if ad.named_children else ad
        return f"{_metin(f.child_by_field_name('expression'))}.{_metin(ad)}"
    if f.type == "generic_name":
        return _metin(f.named_children[0]) if f.named_children else ""
    return _metin(f)


def _assertler(govde: Node) -> list[Node]:
    return [d for d in _tum(govde) if d.type == "invocation_expression" and _cagri_adi(d).split(".")[0] == "Assert"]


def _argumanlar(cagri: Node) -> list[str]:
    liste = cagri.child_by_field_name("arguments")
    return [" ".join(_metin(a).split()) for a in (liste.named_children if liste is not None else []) if a.type == "argument"]


def _bos_assert(cagri: Node) -> bool:
    yontem = _cagri_adi(cagri).split(".")[-1]
    argumanlar = _argumanlar(cagri)
    if len(argumanlar) >= 1 and (yontem, argumanlar[0]) in _BOS_TEKLI:
        return True
    return yontem in _ESITLIK and len(argumanlar) >= 2 and argumanlar[0] == argumanlar[1]


def _yardimcilar(kok: Node) -> dict[str, Node]:
    """Test olmayan metotlar (ad → gövde): testin çağırdığı yardımcıdaki Assert de doğrulama sayılır."""
    sonuc = {}
    for _, _, sinif in _siniflar(kok):
        for m in _metotlar(sinif):
            govde = m.child_by_field_name("body")
            if not _test_mi(m) and govde is not None:
                sonuc[_metin(m.child_by_field_name("name"))] = govde
    return sonuc


def _dogrulama_var(govde: Node, yardimcilar: dict[str, Node], ziyaret: set[str] | None = None) -> tuple[bool, bool]:
    """(gerçek doğrulama var mı, yalnızca boş doğrulama mı)."""
    ziyaret = ziyaret or set()
    assertler = _assertler(govde)
    gercek = any(not _bos_assert(a) for a in assertler)
    bos = bool(assertler) and not gercek
    if gercek:
        return True, False
    for d in _tum(govde):
        if d.type == "invocation_expression":
            ad = _cagri_adi(d)
            if ad in yardimcilar and ad not in ziyaret:
                g, _ = _dogrulama_var(yardimcilar[ad], yardimcilar, ziyaret | {ad})
                if g:
                    return True, False
    return False, bos


def _hata_yutuluyor(govde: Node) -> bool:
    for d in _tum(govde):
        if d.type != "catch_clause":
            continue
        blok = d.child_by_field_name("body")
        if blok is None:
            return True
        if not any(x.type in ("throw_statement", "throw_expression") for x in _tum(blok)) and not _assertler(blok):
            return True
    return False


def _test_reddi(metot: Node, yardimcilar: dict[str, Node]) -> str | None:
    for a in _oznitelikler(metot):
        if _oznitelik_adi(a) in TEST_OZNITELIKLERI and re.search(r"\bSkip\s*=", _metin(a)):
            return "Skip ile atlanan test kabul edilmez."
    govde = metot.child_by_field_name("body")
    if govde is None:
        return "Gövdesi olmayan test."
    if _hata_yutuluyor(govde):
        return "Hatayı yutan try/catch (catch bloğunda Assert ya da throw yok)."
    gercek, bos = _dogrulama_var(govde, yardimcilar)
    if bos:
        return "Yalnızca boş doğrulama var (Assert.True(true), Assert.Equal(x, x) gibi)."
    if not gercek:
        return "Doğrulama yok: testte Assert kullanılmamış."
    return None


def _dosya_yasaklari(kok: Node, icerik: str) -> str | None:
    for d in _tum(kok):
        if d.type == "global_attribute" or (d.type == "attribute_list"
                                            and any(c.type == "attribute_target_specifier" for c in d.named_children)):
            return "Derleme düzeyinde öznitelik ([assembly: …]) yasak."
        if d.type == "attribute" and _oznitelik_adi(d) in _YASAK_OZNITELIKLER:
            return f"{_oznitelik_adi(d)} yasak (kapsama ile oynama ya da testlerden önce kod çalıştırma)."
    if _YASAK_CAGRILAR.search(icerik):
        return "Environment.Exit / Environment.FailFast yasak (test sürecini durdurur)."
    if re.search(r"coverlet", icerik, re.I):
        return "Kapsama aracına (coverlet) dokunmak yasak."
    return None


def _sozdizimi_hatasi(kok: Node, icerik: str) -> str | None:
    if not kok.has_error:
        return None
    hatali = next((d for d in [kok, *_tum_hepsi(kok)] if d.type == "ERROR" or d.is_missing), None)
    if hatali is None:
        return "sözdizimi hatası"
    satir = hatali.start_point[0] + 1
    satirlar = icerik.splitlines()
    metin = satirlar[satir - 1].strip() if satir <= len(satirlar) else ""
    neden = f"eksik `{hatali.type}`" if hatali.is_missing else "beklenmeyen ifade"
    return f"satır {satir}: {neden}" + (f" → {metin[:160]}" if metin else "")


def dosyayi_denetle(yol: str, icerik: str) -> DosyaDenetimi:
    kok = _ayristir(icerik)
    hata = _sozdizimi_hatasi(kok, icerik)
    if hata:
        return DosyaDenetimi(yol, icerik, sozdizimi_hatasi=hata)
    yasak = _dosya_yasaklari(kok, icerik)
    if yasak:
        return DosyaDenetimi(yol, icerik, dosya_reddi=yasak)
    yardimcilar = _yardimcilar(kok)
    reddedilenler, kalanlar = [], []
    for ad, metot, _ in testleri_bul(kok):
        neden = _test_reddi(metot, yardimcilar)
        if neden:
            if all(r["test"] != ad for r in reddedilenler):
                reddedilenler.append({"test": ad, "neden": neden})
        elif ad not in kalanlar:
            kalanlar.append(ad)
    yeni = testleri_cikar(icerik, {r["test"] for r in reddedilenler}) if reddedilenler else icerik
    if yeni is None:
        return DosyaDenetimi(yol, icerik, dosya_reddi="Reddedilen testler dosyadan ayrılamadı.", reddedilenler=reddedilenler)
    return DosyaDenetimi(yol, yeni, reddedilenler=reddedilenler, testler=kalanlar)


# ── Kaynak, kilit ve ayıklama ────────────────────────────────────────────

def _satir_araligi(dugum: Node) -> tuple[int, int]:
    return dugum.start_point[0] + 1, dugum.end_point[0] + 1


def fonksiyon_kaynagi(icerik: str, ad: str, yol: str | None = None) -> str | None:
    """Bir testin kaynağı (öznitelikleriyle, bütün satırlarıyla); yoksa None. Aynı adlı (overload) ilki."""
    test = next((m for a, m, _ in testleri_bul(_ayristir(icerik)) if a == ad), None)
    if test is None:
        return None
    bas, son = _satir_araligi(test)
    return "".join(icerik.splitlines(keepends=True)[bas - 1 : son])


def _belirtecler(kod: str) -> list[str]:
    kok = _ayristir(kod)
    return [_metin(d) for d in _tum_hepsi(kok) if d.child_count == 0 and d.type != "comment" and _metin(d)]


def ayni_test_mi(kod1: str | None, kod2: str | None, yol: str | None = None) -> bool:
    """İki test kaynağı anlamca aynı mı (boşluk ve yorum farkları sayılmaz)."""
    if kod1 is None or kod2 is None:
        return kod1 is kod2
    return _belirtecler(kod1) == _belirtecler(kod2)


def _derlenir_mi(icerik: str) -> bool:
    return not _ayristir(icerik).has_error


def fonksiyonu_koy(icerik: str, ad: str, kod: str, yol: str | None = None) -> str | None:
    """Testi verilen kaynakla değiştirir; dosyada yoksa kendi sınıfının sonuna (sınıf da yoksa dosyanın sonuna yeni
    bir sınıf içinde) ekler. Sonuç ayrıştırılamazsa None."""
    kok = _ayristir(icerik)
    if kok.has_error:
        return None
    satirlar = icerik.splitlines(keepends=True)
    if satirlar and not satirlar[-1].endswith("\n"):
        satirlar[-1] += "\n"
    kod_satirlari = kod.splitlines(keepends=True)
    if kod_satirlari and not kod_satirlari[-1].endswith("\n"):
        kod_satirlari[-1] += "\n"
    test = next((m for a, m, _ in testleri_bul(kok) if a == ad), None)
    if test is not None:
        bas, son = _satir_araligi(test)
        satirlar[bas - 1 : son] = kod_satirlari
    else:
        zincir = ad.split(".")[:-1]
        sinif = next((s for z, _, s in _siniflar(kok) if z == zincir), None)
        govde = sinif.child_by_field_name("body") if sinif is not None else None
        if govde is not None:
            kapanis = govde.end_point[0]  # "}" satırı (0 tabanlı)
            satirlar[kapanis:kapanis] = ["\n"] + kod_satirlari
        else:
            satirlar += ["\n", f"public class {zincir[-1] if zincir else 'CodeGuardTests'}\n", "{\n"] + kod_satirlari + ["}\n"]
    yeni = "".join(satirlar)
    return yeni if _derlenir_mi(yeni) else None


def testleri_cikar(icerik: str, adlar: set[str], yol: str | None = None) -> str | None:
    """Adı verilen testleri (metotları, öznitelikleriyle) dosyadan çıkarır. Sonuç ayrıştırılamazsa None."""
    if not adlar:
        return icerik
    kok = _ayristir(icerik)
    silinecek = []
    for ad, metot, _ in testleri_bul(kok):
        if ad in adlar:
            bas, son = _satir_araligi(metot)
            # Hemen üstündeki /// ve // yorumları da gider
            onceki = metot.prev_sibling
            while onceki is not None and onceki.type == "comment" and onceki.end_point[0] >= bas - 2:
                bas = onceki.start_point[0] + 1
                onceki = onceki.prev_sibling
            silinecek.append((bas, son))
    satirlar = icerik.splitlines(keepends=True)
    silinen: set[int] = set()
    for bas, son in silinecek:
        silinen.update(range(bas, son + 1))
    yeni = re.sub(r"\n{4,}", "\n\n\n", "".join(s for i, s in enumerate(satirlar, 1) if i not in silinen))
    return yeni if _derlenir_mi(yeni) else None


def cagri_ozeti(icerik: str, yol: str | None = None) -> list[tuple[str, set[str], set[tuple[str, str]]]]:
    """Her test için (adı, gövdesinde çağrılan adlar, HTTP istekleri): raporda birim başına test sayısı için.
    _d.Ekle(…) → "Ekle", Barkod.GecerliMi(…) → "GecerliMi", new Depo() → "Depo". Assert çağrıları sayılmaz."""
    sonuc = []
    kok = _ayristir(icerik)
    for ad, metot, _ in testleri_bul(kok):
        govde = metot.child_by_field_name("body")
        if govde is None:
            continue
        cagrilar = set()
        for d in _tum(govde):
            if d.type == "invocation_expression":
                tam = _cagri_adi(d)
                if tam and tam.split(".")[0] != "Assert":
                    cagrilar.add(tam.split(".")[-1])
            elif d.type == "object_creation_expression":
                tip = d.child_by_field_name("type")
                if tip is not None:
                    cagrilar.add(re.sub(r"<.*", "", _metin(tip)).rsplit(".", 1)[-1])
        sonuc.append((ad.lower(), cagrilar, set()))
    return sonuc


def yardimcilarla(icerik: str, test_kaynagi: str | None, yol: str | None = None) -> str | None:
    """Testin çağırdığı, aynı dosyadaki yardımcı metotların kaynağını teste ekler (bir düzey)."""
    if not test_kaynagi:
        return test_kaynagi
    kok = _ayristir(icerik)
    ekler = []
    for ad, govde in _yardimcilar(kok).items():
        if ad and re.search(rf"(?<![\w.]){re.escape(ad)}\s*\(", test_kaynagi):
            ekler.append(_metin(govde.parent))
    return "\n".join([test_kaynagi, *ekler])
