"""Kod Haritası: PHP okuyucusu (tree-sitter, K4). Python, JS/TS ve C# okuyucularıyla aynı çıktı biçimi.

Birimler ve kimlikleri (belge 29'daki ekip kararı: `göreli/yol::TamAd`, iç içe adlar noktayla; ad alanı kimliğe girmez):
- class / trait / enum Desi { function hesapla() {} }   → sınıf ve metot   src/Desi.php::Desi.hesapla
  (yapıcı Gonderi.__construct; statik metotlar da Sinif.metot)
- üst düzey (ad alanındaki) fonksiyon teslimTarihi()     → fonksiyon        src/fonksiyonlar.php::teslimTarihi
- interface ve abstract (gövdesiz) metotlar birim değildir. Kapanışlar (function () {}, fn () =>) birim değildir;
  dalları ve çağrıları içinde bulundukları birime sayılır.
- private ve protected metotlar birimdir ama testten doğrudan çağrılamaz: "erisim": "private" / "protected"
  (harita_cikar bunları test edilebilir saymaz; public metotlar üzerinden kapsanırlar). PHP'de belirteçsiz metot public'tir.

Belge metni: birimin hemen üstündeki PHPDoc (/** … */); etiketler sade metne çevrilir
(@param int $x açıklama → "x: açıklama", @return → "Döner: …", @throws T açıklama → "Hata (T): …").
Dallar: if / elseif / else if / for / foreach / while / do / switch case / match kolu / catch / üçlü (?:).
Hata yolları: throw (PHP 8'de ifade).

Kodu çalıştırmaz; yalnızca okur. Sözdizimi hatalı dosyada da okunabilen kısım çıkarılır.
"""
from __future__ import annotations

import re

import tree_sitter_php
from tree_sitter import Language, Node, Parser

PHP = Language(tree_sitter_php.language_php())

UZANTILAR = (".php",)

# PHP'nin yerleşik fonksiyon ve sınıfları paket değildir; dış paketler Composer'dan gelir (dis_modul çözmez)
STANDART_KUTUPHANE: set[str] = set()

BELGE_EN_FAZLA = 600
KOSUL_EN_FAZLA = 120

_TIPLER = {"class_declaration", "trait_declaration", "enum_declaration"}


# ── Yardımcılar ──────────────────────────────────────────────────────────

def _metin(dugum: Node | None) -> str:
    return dugum.text.decode("utf-8", "replace") if dugum is not None else ""


def _tek_satir(metin: str, en_fazla: int = KOSUL_EN_FAZLA) -> str:
    metin = " ".join(metin.split())
    return metin if len(metin) <= en_fazla else metin[: en_fazla - 1] + "…"


def _satir(dugum: Node) -> int:
    return dugum.start_point[0] + 1


def _araligi(dugum: Node) -> list[int]:
    return [dugum.start_point[0] + 1, dugum.end_point[0] + 1]


def _anahtar(dugum: Node) -> tuple[int, int, str]:
    return dugum.start_byte, dugum.end_byte, dugum.type


def _parantezsiz(dugum: Node | None) -> str:
    if dugum is not None and dugum.type == "parenthesized_expression" and dugum.named_children:
        return _metin(dugum.named_children[0])
    return _metin(dugum)


def _kisa_ad(ad: str) -> str:
    """\\KargoTakip\\Desi → Desi"""
    return ad.strip("\\").rsplit("\\", 1)[-1]


def _phpdoc(dugum: Node) -> Node | None:
    """Düğümün hemen üstündeki /** … */ yorumu (arada boş satır olabilir; arada kod olamaz)."""
    onceki = dugum.prev_sibling
    if onceki is not None and onceki.type == "comment" and _metin(onceki).startswith("/**"):
        return onceki
    return None


def _belge_metni(yorum: Node | None) -> str | None:
    if yorum is None:
        return None
    ham = re.sub(r"^/\*\*|\*/$", "", _metin(yorum).strip())
    satirlar = [re.sub(r"^\s*\*\s?", "", s).rstrip() for s in ham.splitlines()]
    parcalar: list[str] = []
    for s in satirlar:
        s = s.strip()
        if not s:
            continue
        if m := re.match(r"@param\s+(?:[^\s$]+\s+)?(?:\.\.\.)?&?\$(\w+)\s*(.*)", s):
            parcalar.append(f"\n{m.group(1)}: {m.group(2)}")
        elif m := re.match(r"@return\s+(\S+)\s*(.*)", s):
            parcalar.append(f"\nDöner: {m.group(2) or m.group(1)}")
        elif m := re.match(r"@throws\s+(\S+)\s*(.*)", s):
            parcalar.append(f"\nHata ({_kisa_ad(m.group(1))}): {m.group(2)}")
        elif s.startswith("@"):
            continue  # @var, @see, @deprecated …
        else:
            parcalar.append(" " + s)
    metin = "".join(parcalar)
    metin = "\n".join(" ".join(s.split()) for s in metin.splitlines() if s.strip()).strip()
    if not metin:
        return None
    return metin if len(metin) <= BELGE_EN_FAZLA else metin[:BELGE_EN_FAZLA] + "…"


def _erisim(dugum: Node) -> str:
    gorunurluk = next((_metin(c) for c in dugum.named_children if c.type == "visibility_modifier"), "public")
    return gorunurluk if gorunurluk in ("private", "protected") else "public"


def _statik_mi(dugum: Node) -> bool:
    return any(c.type == "static_modifier" for c in dugum.named_children)


def kaynak_disi_mi(yol: str) -> str | None:
    """Birim sayılmayan PHP dosyaları (sandbox'ın kapsama dışıyla aynı): testler ve bağımlılıklar."""
    parcalar = yol.split("/")
    if any(p.lower() in ("tests", "test") for p in parcalar[:-1]) or parcalar[-1].endswith("Test.php"):
        return "Test dosyası; birim analizine girmez."
    if "vendor" in parcalar[:-1]:
        return "Bağımlılık (vendor); birim analizine girmez."
    return None


# ── Gövde gezintisi ──────────────────────────────────────────────────────

class _Govde:
    """Bir birimin gövdesindeki düğümler: başka birimlerin (iç içe fonksiyon, sınıf) içine girmez."""

    def __init__(self, birim_dugumleri: set):
        self.birim_dugumleri = birim_dugumleri

    def dugumler(self, dugum: Node):
        for cocuk in dugum.named_children:
            if _anahtar(cocuk) in self.birim_dugumleri:
                continue
            yield cocuk
            yield from self.dugumler(cocuk)

    def hepsi(self, govde: Node):
        yield govde
        yield from self.dugumler(govde)


def _dallar(govde: Node, gezgin: _Govde) -> list[dict]:
    dallar = []
    for d in gezgin.hepsi(govde):
        t = d.type
        if t in ("if_statement", "else_if_clause"):
            sonuc = d.child_by_field_name("body")
            else_if = t == "else_if_clause" or (d.parent is not None and d.parent.type == "else_clause")
            dallar.append({"satir": _satir(d), "tur": "else if" if else_if else "if",
                           "kosul": _tek_satir(_parantezsiz(d.child_by_field_name("condition"))),
                           "govde": _araligi(sonuc) if sonuc is not None else _araligi(d)})
        elif t == "for_statement":
            baslik = "; ".join(_metin(d.child_by_field_name(a)) for a in ("initialize", "condition", "update"))
            dallar.append({"satir": _satir(d), "tur": "for", "kosul": _tek_satir(baslik),
                           "govde": _araligi(d.child_by_field_name("body") or d)})
        elif t == "foreach_statement":
            govde_d = d.child_by_field_name("body")
            ham = _metin(d)[: (govde_d.start_byte - d.start_byte) if govde_d is not None else None]
            dallar.append({"satir": _satir(d), "tur": "foreach",
                           "kosul": _tek_satir(re.sub(r"^foreach\s*\(|\)\s*:?\s*$", "", ham.strip())),
                           "govde": _araligi(govde_d or d)})
        elif t in ("while_statement", "do_statement"):
            dallar.append({"satir": _satir(d), "tur": "while" if t == "while_statement" else "do-while",
                           "kosul": _tek_satir(_parantezsiz(d.child_by_field_name("condition"))),
                           "govde": _araligi(d.child_by_field_name("body") or d)})
        elif t in ("case_statement", "default_statement"):
            kosul = _tek_satir(_metin(d.child_by_field_name("value"))) if t == "case_statement" else "default"
            dallar.append({"satir": _satir(d), "tur": "case", "kosul": kosul, "govde": _araligi(d)})
        elif t in ("match_conditional_expression", "match_default_expression"):
            kosul = (_tek_satir(_metin(d.child_by_field_name("conditional_expressions")))
                     if t == "match_conditional_expression" else "default")
            dallar.append({"satir": _satir(d), "tur": "case", "kosul": kosul, "govde": _araligi(d)})
        elif t == "catch_clause":
            blok = d.child_by_field_name("body")
            dallar.append({"satir": _satir(d), "tur": "catch",
                           "kosul": _tek_satir(_metin(d.child_by_field_name("type"))) or "tüm hatalar",
                           "govde": _araligi(blok) if blok is not None else _araligi(d)})
        elif t == "conditional_expression":
            sonuc = d.child_by_field_name("body")
            dal = {"satir": _satir(d), "tur": "?:", "kosul": _tek_satir(_metin(d.child_by_field_name("condition"))),
                   "govde": _araligi(sonuc) if sonuc is not None else _araligi(d)}
            alternatif = d.child_by_field_name("alternative")
            if alternatif is not None:
                dal["degilse"] = _araligi(alternatif)
            dallar.append(dal)
    return dallar


def _hata_ozeti(ifade: Node | None) -> str:
    """throw new InvalidArgumentException('Ölçüler pozitif olmalı.') → InvalidArgumentException: Ölçüler pozitif olmalı."""
    if ifade is None:
        return "throw"
    if ifade.type == "object_creation_expression":
        tip = next((c for c in ifade.named_children if c.type in ("name", "qualified_name")), None)
        argumanlar = next((c for c in ifade.named_children if c.type == "arguments"), None)
        ilk = argumanlar.named_children[0] if argumanlar is not None and argumanlar.named_children else None
        dizgi = ilk.named_children[0] if ilk is not None and ilk.named_children else None
        ad = _kisa_ad(_metin(tip)) if tip is not None else "Exception"
        if dizgi is not None and dizgi.type in ("string", "encapsed_string"):
            return _tek_satir(f"{ad}: {_metin(dizgi)[1:-1]}")
        return ad
    return _tek_satir(_metin(ifade))


def _hata_yollari(govde: Node, gezgin: _Govde) -> list[dict]:
    yollar = []
    for d in gezgin.hepsi(govde):
        if d.type == "throw_expression":
            ifade = d.named_children[0] if d.named_children else None
            yollar.append({"satir": _satir(d), "ifade": _tek_satir(_metin(d)), "ozet": _hata_ozeti(ifade)})
    return yollar


def _cagrilar(govde: Node, gezgin: _Govde) -> list[str]:
    """Çağrılan adlar: teslimTarihi, this.ilerle, Desi.hesapla, self.x; new Gonderi() → new Gonderi."""
    cagrilar = []

    def ekle(c: str) -> None:
        if c and c not in cagrilar:
            cagrilar.append(c)

    for d in gezgin.hepsi(govde):
        if d.type == "function_call_expression":
            f = d.child_by_field_name("function")
            if f is not None and f.type in ("name", "qualified_name"):
                ekle(_kisa_ad(_metin(f)))
        elif d.type in ("member_call_expression", "nullsafe_member_call_expression"):
            nesne, ad = d.child_by_field_name("object"), d.child_by_field_name("name")
            if nesne is not None and ad is not None and ad.type == "name" and _metin(nesne) == "$this":
                ekle(f"this.{_metin(ad)}")
        elif d.type == "scoped_call_expression":
            kapsam, ad = d.child_by_field_name("scope"), d.child_by_field_name("name")
            if kapsam is not None and ad is not None and ad.type == "name":
                k = _metin(kapsam)
                ekle(f"{'self' if k in ('self', 'static') else 'parent' if k == 'parent' else _kisa_ad(k)}.{_metin(ad)}")
        elif d.type == "object_creation_expression":
            tip = next((c for c in d.named_children if c.type in ("name", "qualified_name")), None)
            if tip is not None:
                ekle(f"new {_kisa_ad(_metin(tip))}")
    return [c for c in cagrilar if not c.startswith("parent.")]


def _imza(dugum: Node, ad: str) -> str:
    """Okunur imza: hesapla(float $en, float $boy, float $yukseklik): float, static · __construct(string $takipNo)."""
    parametre = _metin(dugum.child_by_field_name("parameters")) or "()"
    donus = dugum.child_by_field_name("return_type")
    ek = [b for b, var in (("static", _statik_mi(dugum)),
                           ("abstract", any(c.type == "abstract_modifier" for c in dugum.named_children))) if var]
    govde = f"{ad}{parametre}" + (f": {_metin(donus)}" if donus is not None else "")
    return _tek_satir(govde + (", " + " ".join(ek) if ek else ""), 200)


def _oznitelikler(dugum: Node) -> list[str]:
    return [_tek_satir(_metin(a)) for liste in dugum.named_children if liste.type == "attribute_list"
            for grup in liste.named_children for a in grup.named_children if a.type == "attribute"]


# ── Dosya ────────────────────────────────────────────────────────────────

class PhpDosyasi:
    """Tek bir PHP dosyasının ham haritası. Bağımlılıklar bütün dosyalar okunduktan sonra çözülür."""

    def __init__(self, yol: str, kaynak: bytes, cozucu=None):
        self.yol = yol
        self.agac = Parser(PHP).parse(kaynak)
        self.kok = self.agac.root_node
        self.satir_sayisi = kaynak.count(b"\n") + (0 if kaynak.endswith(b"\n") or not kaynak else 1)
        self.belge = None
        self.importlar: list[dict] = []
        self.ad_alani: str | None = None
        self.ad_alanlari: list[str] = []
        self.birimler: list[dict] = []
        self._tanimlar: list[tuple[dict, Node]] = []
        self._kapsam(self.kok)
        gezgin = _Govde({_anahtar(t) for _, t in self._tanimlar})
        for birim, tanim in self._tanimlar:
            if birim["tur"] == "sinif":
                continue
            govde = tanim.child_by_field_name("body")
            birim["dallar"] = _dallar(govde, gezgin) if govde is not None else []
            birim["hata_yollari"] = _hata_yollari(govde, gezgin) if govde is not None else []
            birim["cagrilar"] = _cagrilar(govde, gezgin) if govde is not None else []

    def _kapsam(self, dugum: Node) -> None:
        for cocuk in dugum.named_children:
            t = cocuk.type
            if t == "namespace_definition":
                ad = _metin(cocuk.child_by_field_name("name"))
                if ad and ad not in self.ad_alanlari:
                    self.ad_alanlari.append(ad)
                self.ad_alani = self.ad_alani or ad or None
                govde = cocuk.child_by_field_name("body")
                if govde is not None:  # namespace A { … }
                    self._kapsam(govde)
            elif t == "namespace_use_declaration":
                self._use(cocuk)
            elif t in _TIPLER:
                self._tip_ekle(cocuk)
            elif t == "function_definition":
                ad = _metin(cocuk.child_by_field_name("name"))
                if ad:
                    self._birim(ad, cocuk, None, "fonksiyon", _imza(cocuk, ad))

    def _use(self, dugum: Node) -> None:
        fonksiyon = any(_metin(c) in ("function", "const") for c in dugum.children if not c.is_named)
        for madde in dugum.named_children:
            if madde.type != "namespace_use_clause":
                continue
            ad = next((c for c in madde.named_children if c.type in ("qualified_name", "name")), None)
            takma = madde.child_by_field_name("alias")
            if ad is None:
                continue
            self.importlar.append({
                "modul": _metin(ad).lstrip("\\"), "adlar": [_metin(takma)] if takma is not None else [],
                "satir": _satir(dugum), "yerel": None, **({"fonksiyon": True} if fonksiyon else {}),
            })

    def _birim(self, ad: str, tanim: Node, ust: dict | None, tur: str, imza: str) -> dict:
        tam_ad = taban = f"{ust['tam_ad']}.{ad}" if ust else ad
        sira = 2
        while any(b["tam_ad"] == tam_ad for b in self.birimler):
            tam_ad, sira = f"{taban} ({sira})", sira + 1
        yorum = _phpdoc(tanim)
        bas = _satir(yorum) if yorum is not None else _satir(tanim)
        govde = tanim.child_by_field_name("body")
        birim = {
            "id": f"{self.yol}::{tam_ad}",
            "dosya": self.yol,
            "ad": ad,
            "tam_ad": tam_ad,
            "tur": tur,
            "imza": imza,
            "satirlar": [bas, tanim.end_point[0] + 1],
            "govde_satirlari": _araligi(govde) if govde is not None else _araligi(tanim),
            "dekoratorler": _oznitelikler(tanim),
            "belge": _belge_metni(yorum),
            "erisim": _erisim(tanim) if tur == "metot" else "public",
        }
        if tur == "metot" and _statik_mi(tanim):
            birim["statik"] = True
        self.birimler.append(birim)
        self._tanimlar.append((birim, tanim))
        return birim

    def _tip_ekle(self, tanim: Node) -> None:
        ad = _metin(tanim.child_by_field_name("name"))
        if not ad:
            return
        govde = tanim.child_by_field_name("body")
        bas = next((c.start_byte for c in tanim.children if c.type != "attribute_list"), tanim.start_byte)
        son = govde.start_byte if govde is not None else tanim.end_byte
        imza = _tek_satir(tanim.text[bas - tanim.start_byte : son - tanim.start_byte].decode("utf-8", "replace"), 200)
        birim = self._birim(ad, tanim, None, "sinif", imza)
        birim["metotlar"] = []
        birim["ad_alani"] = self.ad_alani
        if any(c.type == "abstract_modifier" for c in tanim.named_children):
            birim["soyut"] = True
        for uye in (govde.named_children if govde is not None else []):
            if uye.type == "method_declaration" and uye.child_by_field_name("body") is not None:
                uye_adi = _metin(uye.child_by_field_name("name"))
                m = self._birim(uye_adi, uye, birim, "metot", _imza(uye, uye_adi))
                m["_tip"] = birim["tam_ad"]
                birim["metotlar"].append(m["id"])

    # Bağımlılıklar (bütün dosyalar okunduktan sonra)

    def dis_modul(self, cagri: str) -> str | None:
        return None

    def yerel_hedef(self, cagri: str, birim: dict, tanimlar: dict[str, set[str]]) -> str | None:
        """Çağrının projedeki karşılığı (birim id'si); bulunamazsa None. Sınıflar ve fonksiyonlar bütün projede aranır."""
        sinif = birim.get("_tip")
        kendi = tanimlar.get(self.yol, set())
        if cagri.startswith("new "):
            aranan = [f"{cagri[4:]}.__construct"]
        elif cagri.startswith(("this.", "self.")):
            if not sinif:
                return None
            aranan = [f"{sinif}.{cagri.split('.', 1)[1]}"]
        elif "." in cagri:
            aranan = [cagri]
        else:
            aranan = [cagri]  # üst düzey fonksiyon
        for ad in aranan:
            if ad in kendi:
                return f"{self.yol}::{ad}"
        for ad in aranan:
            for dosya, adlar in tanimlar.items():
                if ad in adlar:
                    return f"{dosya}::{ad}"
        return None
