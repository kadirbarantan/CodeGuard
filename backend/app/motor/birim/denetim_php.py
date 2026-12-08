"""PHP test dosyalarının statik denetimi (K6 "hile önleme") ve test ayıklama: denetim.py'nin PHPUnit karşılığı.

Aynı arayüz (denetim.py dosya uzantısına göre buraya yönlendirir):
- **Yol:** yalnızca `tests/<Ad>Test.php`; dosyadaki test sınıfının adı dosyanın adıyla aynı olmalı (PHPUnit 10+ bunu
  ister; aynı adlı iki sınıf da böylece önlenir). Ajan proje dosyalarına yazamaz (K6-1). Ortak hazırlık setUp()'ta.
- **Sözdizimi:** tree-sitter hata düğümü varsa dosya "hızlı düzeltme" için ajana döner. Yüklenemeyen dosyalar (olmayan
  sınıftan türeme gibi) sandbox'ta dışarıda bırakılır ve "toplama" hatası olur.
- **Dosya düzeyindeki yasaklar:** kapsama ile oynama (`@codeCoverageIgnore`, `#[CodeCoverageIgnore]`, pcov / xdebug
  fonksiyonları), süreci durdurma (`exit`, `die`).
- **Test düzeyinde ret (K6-2):**
  - atlama: `markTestSkipped`, `markTestIncomplete`;
  - doğrulama yok: `$this->assert…` / `self::assert…` / `expectException…` kullanılmamış (aynı sınıftaki yardımcı
    metotlardaki doğrulamalar da sayılır);
  - yalnızca boş doğrulama: `assertTrue(true)`, `assertFalse(false)`, `assertNull(null)`, `assertSame($x, $x)`;
  - hatayı yutan try/catch: `catch` bloğunda doğrulama, `fail` ya da `throw` yok.

Test adı: `<Sınıf>::<metot>` (PHPUnit'in yazdığı gibi, ad alanı olmadan): `DesiTest::testYukariYuvarlanir`. Test
metotları: public ve adı `test` ile başlayan, ya da `#[Test]` / `@test` ile işaretli metotlar. Data provider durumları
tek test sayılır (bir durum kalırsa test kalmış sayılır). JUnit'teki sınıf adı ad alanıyla gelir; `sinif_adlari` eşler.
"""
from __future__ import annotations

import posixpath
import re

import tree_sitter_php
from tree_sitter import Language, Node, Parser

from app.motor.birim.denetim import DosyaDenetimi

PHP = Language(tree_sitter_php.language_php())

TEST_YOLU = re.compile(r"^tests/[A-Za-z_][A-Za-z0-9_]*Test\.php$")
_DOGRULAMA = re.compile(r"^(assert\w+|expectException\w*|expectNotToPerformAssertions)$")
_ATLAMA = {"markTestSkipped", "markTestIncomplete"}
_BOS_TEKLI = {("assertTrue", "true"), ("assertFalse", "false"), ("assertNull", "null")}
_ESITLIK = {"assertSame", "assertEquals", "assertEqualsCanonicalizing", "assertEqualsIgnoringCase"}
_YASAK_FONKSIYONLAR = re.compile(r"\b(pcov_\w+|xdebug_\w+)\s*\(", re.I)


def _ayristir(icerik: str) -> Node:
    return Parser(PHP).parse(icerik.encode("utf-8")).root_node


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

def _tum(dugum: Node):
    for cocuk in dugum.named_children:
        yield cocuk
        yield from _tum(cocuk)


def _tum_hepsi(dugum: Node):
    for cocuk in dugum.children:
        yield cocuk
        yield from _tum_hepsi(cocuk)


def _siniflar(kok: Node):
    """(sınıf adı, ad alanı, sınıf düğümü). Ad alanı bloğunun içindekiler dahil."""
    ad_alani = None
    for cocuk in kok.named_children:
        if cocuk.type == "namespace_definition":
            ad_alani = _metin(cocuk.child_by_field_name("name")) or None
            govde = cocuk.child_by_field_name("body")
            if govde is not None:
                for c in govde.named_children:
                    if c.type == "class_declaration":
                        yield _metin(c.child_by_field_name("name")), ad_alani, c
        elif cocuk.type == "class_declaration":
            yield _metin(cocuk.child_by_field_name("name")), ad_alani, cocuk


def _metotlar(sinif: Node) -> list[Node]:
    govde = sinif.child_by_field_name("body")
    return [m for m in (govde.named_children if govde is not None else []) if m.type == "method_declaration"]


def _phpdoc(dugum: Node) -> str:
    onceki = dugum.prev_sibling
    return _metin(onceki) if onceki is not None and onceki.type == "comment" and _metin(onceki).startswith("/**") else ""


def _oznitelik_adlari(dugum: Node) -> list[str]:
    return [_metin(a.named_children[0]).rsplit("\\", 1)[-1] for liste in dugum.named_children
            if liste.type == "attribute_list" for grup in liste.named_children for a in grup.named_children
            if a.type == "attribute" and a.named_children]


def _public_mi(metot: Node) -> bool:
    gorunurluk = next((_metin(c) for c in metot.named_children if c.type == "visibility_modifier"), "public")
    return gorunurluk == "public"


def _test_mi(metot: Node) -> bool:
    ad = _metin(metot.child_by_field_name("name"))
    if not _public_mi(metot) or metot.child_by_field_name("body") is None:
        return False
    return ad.startswith("test") or "Test" in _oznitelik_adlari(metot) or bool(re.search(r"@test\b", _phpdoc(metot)))


def testleri_bul(kok: Node) -> list[tuple[str, Node, Node]]:
    """(test adı, metot düğümü, sınıf düğümü). Soyut sınıflardaki testler PHPUnit'te doğrudan çalışmaz; atlanır."""
    sonuc = []
    for ad, _, sinif in _siniflar(kok):
        if any(c.type == "abstract_modifier" for c in sinif.named_children):
            continue
        for m in _metotlar(sinif):
            if _test_mi(m):
                sonuc.append((f"{ad}::{_metin(m.child_by_field_name('name'))}", m, sinif))
    return sonuc


def test_adlari(icerik: str, yol: str | None = None) -> list[str]:
    adlar = []
    for ad, _, _ in testleri_bul(_ayristir(icerik)):
        if ad not in adlar:
            adlar.append(ad)
    return adlar


def sinif_adlari(icerik: str) -> dict[str, str]:
    """JUnit'teki tam sınıf adı (noktalı) → dosyadaki sınıf adı: "KargoTakip.Testler.DesiTest" → "DesiTest"."""
    sonuc = {}
    for ad, ad_alani, _ in _siniflar(_ayristir(icerik)):
        sonuc[ad] = ad
        if ad_alani:
            sonuc[f"{ad_alani.replace(chr(92), '.')}.{ad}"] = ad
    return sonuc


def vaka_adi(isim: str, parametresiz: bool = True) -> str:
    """JUnit'teki metot adı: data provider'da "testX with data set #1" → "testX" (parametresiz)."""
    return re.sub(r"\s+with data set .*$", "", isim).strip() if parametresiz else isim


# ── Denetim ──────────────────────────────────────────────────────────────

def _cagri_adi(d: Node) -> tuple[str, str]:
    """(kapsam, ad): $this->assertSame → ("$this", "assertSame"); self::assertTrue → ("self", "assertTrue")."""
    if d.type in ("member_call_expression", "nullsafe_member_call_expression"):
        return _metin(d.child_by_field_name("object")), _metin(d.child_by_field_name("name"))
    if d.type == "scoped_call_expression":
        return _metin(d.child_by_field_name("scope")), _metin(d.child_by_field_name("name"))
    if d.type == "function_call_expression":
        return "", _metin(d.child_by_field_name("function")).lstrip("\\")
    return "", ""


_KENDI = {"$this", "self", "static", "parent"}


def _kendi_cagrilari(govde: Node) -> list[tuple[str, Node]]:
    """Test sınıfının kendi metot çağrıları: (ad, düğüm). Assert sınıfı (PHPUnit\\Framework\\Assert::…) da sayılır."""
    sonuc = []
    for d in _tum(govde):
        kapsam, ad = _cagri_adi(d)
        if ad and (kapsam in _KENDI or kapsam.rsplit("\\", 1)[-1] in ("Assert", "TestCase")):
            sonuc.append((ad, d))
    return sonuc


def _argumanlar(cagri: Node) -> list[str]:
    liste = cagri.child_by_field_name("arguments")
    return [" ".join(_metin(a).split()) for a in (liste.named_children if liste is not None else []) if a.type == "argument"]


def _bos_dogrulama(ad: str, cagri: Node) -> bool:
    argumanlar = _argumanlar(cagri)
    if argumanlar and (ad, argumanlar[0].lower()) in _BOS_TEKLI:
        return True
    return ad in _ESITLIK and len(argumanlar) >= 2 and argumanlar[0] == argumanlar[1]


def _yardimcilar(sinif: Node) -> dict[str, Node]:
    return {_metin(m.child_by_field_name("name")): m.child_by_field_name("body") for m in _metotlar(sinif)
            if not _test_mi(m) and m.child_by_field_name("body") is not None}


def _dogrulama_var(govde: Node, yardimcilar: dict[str, Node], ziyaret: frozenset = frozenset()) -> tuple[bool, bool]:
    """(gerçek doğrulama var mı, yalnızca boş doğrulama mı)."""
    cagrilar = _kendi_cagrilari(govde)
    dogrulamalar = [(ad, d) for ad, d in cagrilar if _DOGRULAMA.match(ad)]
    gercek = any(not _bos_dogrulama(ad, d) for ad, d in dogrulamalar)
    if gercek:
        return True, False
    for ad, _ in cagrilar:
        if ad in yardimcilar and ad not in ziyaret:
            g, _ = _dogrulama_var(yardimcilar[ad], yardimcilar, ziyaret | {ad})
            if g:
                return True, False
    return False, bool(dogrulamalar)


def _hata_yutuluyor(govde: Node) -> bool:
    for d in _tum(govde):
        if d.type != "catch_clause":
            continue
        blok = d.child_by_field_name("body")
        if blok is None:
            return True
        if any(x.type == "throw_expression" for x in _tum(blok)):
            continue
        if any(_DOGRULAMA.match(ad) or ad == "fail" for ad, _ in _kendi_cagrilari(blok)):
            continue
        return True
    return False


def _test_reddi(metot: Node, yardimcilar: dict[str, Node]) -> str | None:
    govde = metot.child_by_field_name("body")
    if govde is None:
        return "Gövdesi olmayan test."
    if any(ad in _ATLAMA for ad, _ in _kendi_cagrilari(govde)):
        return "markTestSkipped / markTestIncomplete ile atlanan test kabul edilmez."
    if _hata_yutuluyor(govde):
        return "Hatayı yutan try/catch (catch bloğunda doğrulama, fail ya da throw yok)."
    gercek, bos = _dogrulama_var(govde, yardimcilar)
    if bos:
        return "Yalnızca boş doğrulama var (assertTrue(true), assertSame($x, $x) gibi)."
    if not gercek:
        return "Doğrulama yok: testte assert ya da expectException kullanılmamış."
    return None


def _dosya_yasaklari(kok: Node, icerik: str) -> str | None:
    for d in _tum(kok):
        if d.type == "exit_statement" or (d.type == "function_call_expression"
                                          and _metin(d.child_by_field_name("function")).lower() in ("exit", "die")):
            return "exit / die yasak (test sürecini durdurur)."
        if d.type == "comment" and "@codeCoverageIgnore" in _metin(d):
            return "@codeCoverageIgnore yasak (kapsama ile oynama)."
        if d.type == "attribute" and d.named_children and _metin(d.named_children[0]).rsplit("\\", 1)[-1] in (
                "CodeCoverageIgnore", "CoversNothing"):
            return "Kapsamayı kapatan öznitelik yasak."
    if _YASAK_FONKSIYONLAR.search(icerik):
        return "Kapsama aracına (pcov / xdebug) dokunmak yasak."
    if re.search(r"\b(exit|die)\s*[(;]", icerik):
        return "exit / die yasak (test sürecini durdurur)."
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


def siniflara_bol(icerik: str) -> dict[str, str] | None:
    """Birden çok test sınıfı tek dosyaya yazıldıysa her sınıfı kendi dosyasına ayırır ({tests/<Sınıf>.php: içerik}).

    PHPUnit dosya başına adı dosyayla aynı tek sınıfı yükler; model sınıfları tek dosyada toplarsa dosya reddedilip
    turlar boşa gitmesin diye ayırmayı kod yapar. Yalnızca sade biçimde: dosya düzeyinde `<?php`, noktalı virgüllü
    `namespace`, `use` ve adı Test ile biten sınıflar. Başka bir şey varsa (yardımcı sınıf, fonksiyon, süslü parantezli
    ad alanı, sözdizimi hatası) None döner ve dosya eski kuralla denetlenir.
    """
    kok = _ayristir(icerik)
    if kok.has_error:
        return None
    siniflar, ilk = [], None
    for cocuk in kok.named_children:
        if cocuk.type == "class_declaration":
            siniflar.append(cocuk)
            ilk = cocuk.start_byte if ilk is None else ilk
        elif cocuk.type == "namespace_definition":
            if cocuk.child_by_field_name("body") is not None or ilk is not None:
                return None
        elif cocuk.type in ("namespace_use_declaration", "php_tag", "comment", "declare_statement"):
            if ilk is not None and cocuk.type != "comment":
                return None
        else:
            return None
    adlar = [_metin(c.child_by_field_name("name")) for c in siniflar]
    if len(siniflar) < 2 or len(set(adlar)) != len(adlar) or not all(TEST_YOLU.match(f"tests/{ad}.php") for ad in adlar):
        return None
    ham = icerik.encode("utf-8")
    bas = ham[:ilk].decode("utf-8").rstrip() + "\n\n"
    return {f"tests/{ad}.php": bas + ham[c.start_byte:c.end_byte].decode("utf-8") + "\n" for ad, c in zip(adlar, siniflar)}


def dosyayi_denetle(yol: str, icerik: str) -> DosyaDenetimi:
    kok = _ayristir(icerik)
    hata = _sozdizimi_hatasi(kok, icerik)
    if hata:
        return DosyaDenetimi(yol, icerik, sozdizimi_hatasi=hata)
    yasak = _dosya_yasaklari(kok, icerik)
    if yasak:
        return DosyaDenetimi(yol, icerik, dosya_reddi=yasak)
    beklenen = posixpath.splitext(posixpath.basename(yol))[0]
    siniflar = [ad for ad, _, _ in _siniflar(kok)]
    if beklenen not in siniflar:
        return DosyaDenetimi(yol, icerik, dosya_reddi=f"Test sınıfının adı dosyanın adıyla aynı olmalı: class {beklenen} "
                                                      f"extends TestCase (dosyada: {', '.join(siniflar) or 'sınıf yok'}).")
    reddedilenler, kalanlar = [], []
    for ad, metot, sinif in testleri_bul(kok):
        neden = _test_reddi(metot, _yardimcilar(sinif))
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

def _bas_satir(metot: Node) -> int:
    """Metodun başladığı satır; hemen üstündeki PHPDoc (@dataProvider gibi) testin parçasıdır."""
    onceki = metot.prev_sibling
    if onceki is not None and onceki.type == "comment" and _metin(onceki).startswith("/**") \
            and onceki.end_point[0] >= metot.start_point[0] - 1:
        return onceki.start_point[0] + 1
    return metot.start_point[0] + 1


def fonksiyon_kaynagi(icerik: str, ad: str, yol: str | None = None) -> str | None:
    test = next((m for a, m, _ in testleri_bul(_ayristir(icerik)) if a == ad), None)
    if test is None:
        return None
    return "".join(icerik.splitlines(keepends=True)[_bas_satir(test) - 1 : test.end_point[0] + 1])


def _belirtecler(kod: str) -> list[str]:
    kok = _ayristir(kod if kod.lstrip().startswith("<?php") else "<?php\n" + kod)
    return [_metin(d) for d in _tum_hepsi(kok) if d.child_count == 0 and d.type != "comment" and _metin(d)]


def ayni_test_mi(kod1: str | None, kod2: str | None, yol: str | None = None) -> bool:
    if kod1 is None or kod2 is None:
        return kod1 is kod2
    return _belirtecler(kod1) == _belirtecler(kod2)


def _derlenir_mi(icerik: str) -> bool:
    return not _ayristir(icerik).has_error


def fonksiyonu_koy(icerik: str, ad: str, kod: str, yol: str | None = None) -> str | None:
    """Testi verilen kaynakla değiştirir; yoksa kendi sınıfının sonuna ekler. Sonuç ayrıştırılamazsa None."""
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
        satirlar[_bas_satir(test) - 1 : test.end_point[0] + 1] = kod_satirlari
    else:
        sinif_adi = ad.split("::")[0]
        sinif = next((s for a, _, s in _siniflar(kok) if a == sinif_adi), None)
        govde = sinif.child_by_field_name("body") if sinif is not None else None
        if govde is None:
            return None
        kapanis = govde.end_point[0]
        satirlar[kapanis:kapanis] = ["\n"] + kod_satirlari
    yeni = "".join(satirlar)
    return yeni if _derlenir_mi(yeni) else None


def testleri_cikar(icerik: str, adlar: set[str], yol: str | None = None) -> str | None:
    if not adlar:
        return icerik
    silinen: set[int] = set()
    for ad, metot, _ in testleri_bul(_ayristir(icerik)):
        if ad in adlar:
            silinen.update(range(_bas_satir(metot), metot.end_point[0] + 2))
    satirlar = icerik.splitlines(keepends=True)
    yeni = re.sub(r"\n{4,}", "\n\n\n", "".join(s for i, s in enumerate(satirlar, 1) if i not in silinen))
    return yeni if _derlenir_mi(yeni) else None


def cagri_ozeti(icerik: str, yol: str | None = None) -> list[tuple[str, set[str], set[tuple[str, str]]]]:
    """Her test için (adı, gövdesinde çağrılan adlar, HTTP istekleri): raporda birim başına test sayısı için.
    Desi::hesapla(…) → "hesapla", $g->iptal() → "iptal", new Gonderi() → "Gonderi", teslimTarihi() → "teslimTarihi".
    Test sınıfının kendi doğrulama metotları sayılmaz."""
    sonuc = []
    for ad, metot, _ in testleri_bul(_ayristir(icerik)):
        govde = metot.child_by_field_name("body")
        if govde is None:
            continue
        cagrilar = set()
        for d in _tum(govde):
            kapsam, isim = _cagri_adi(d)
            if isim and not (kapsam in _KENDI and (_DOGRULAMA.match(isim) or isim in ("fail", *_ATLAMA))):
                cagrilar.add(isim.rsplit("\\", 1)[-1])
            if d.type == "object_creation_expression":
                tip = next((c for c in d.named_children if c.type in ("name", "qualified_name")), None)
                if tip is not None:
                    cagrilar.add(_metin(tip).rsplit("\\", 1)[-1])
        sonuc.append((ad.lower(), cagrilar, set()))
    return sonuc


def yardimcilarla(icerik: str, test_kaynagi: str | None, yol: str | None = None) -> str | None:
    """Testin çağırdığı, aynı sınıftaki yardımcı metotların kaynağını teste ekler (bir düzey)."""
    if not test_kaynagi:
        return test_kaynagi
    ekler = []
    for _, _, sinif in _siniflar(_ayristir(icerik)):
        for ad, govde in _yardimcilar(sinif).items():
            if ad and re.search(rf"(?:\$this->|self::|static::){re.escape(ad)}\s*\(", test_kaynagi):
                ekler.append(_metin(govde.parent))
    return "\n".join([test_kaynagi, *ekler])
