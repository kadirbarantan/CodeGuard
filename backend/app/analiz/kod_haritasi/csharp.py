"""Kod Haritası: C# okuyucusu (tree-sitter, K4). Python ve JS/TS okuyucularıyla aynı çıktı biçimi.

Birimler ve kimlikleri (belge 29'daki ekip kararı: `göreli/yol::TamAd`, iç içe adlar noktayla; ad alanı kimliğe girmez):
- class / record / struct Depo { void Dus() {} }              → sınıf ve metot   Depo.cs::Depo.Dus
- yapıcı: Depo.Depo; statik yapıcı da aynı adı alır, sonuna sıra eklenir: Depo.Depo (2)
- gövdeli özellik (get { … } / => …): Depo.Toplam (otomatik özellik { get; set; } birim değildir)
- iç içe sınıf: Dis.Ic.Metot; yerel fonksiyon: Depo.Dus.Yardimci (Python'daki iç içe fonksiyon gibi)
- aşırı yüklenmiş (overload) metotlar: Depo.Ekle, Depo.Ekle (2) …
- interface, abstract / extern / partial imza (gövdesiz) birim değildir. Lambda'lar birim değildir; dalları ve
  çağrıları içinde bulundukları birime sayılır.
- private (erişim belirteci yazılmamış üyeler dahil) metotlar birimdir ama testten doğrudan çağrılamaz:
  "erisim": "private" (harita_cikar bunları test edilebilir saymaz; public metotlar üzerinden kapsanırlar).

Belge metni: birimin hemen üstündeki /// XML belge yorumu; etiketler sade metne çevrilir
(<summary>, <param name="x"> → "x: …", <returns> → "Döner: …", <exception cref="T"> → "Hata (T): …").
Dallar: if / else if / for / foreach / while / do / switch case / switch ifadesi kolu / catch / üçlü (?:).
Hata yolları: throw (deyim ve ifade).

Kodu çalıştırmaz; yalnızca okur. Sözdizimi hatalı dosyada da okunabilen kısım çıkarılır.
"""
from __future__ import annotations

import re

import tree_sitter_c_sharp
from tree_sitter import Language, Node, Parser

CS = Language(tree_sitter_c_sharp.language())

UZANTILAR = (".cs",)

# Ad alanı öneki standart kütüphaneyse dış modül sayılmaz
STANDART_KUTUPHANE = {"System", "Microsoft"}

BELGE_EN_FAZLA = 600
KOSUL_EN_FAZLA = 120

_TIP_BILDIRIMLERI = {"class_declaration", "record_declaration", "struct_declaration", "record_struct_declaration"}
_AD_ALANLARI = {"namespace_declaration", "file_scoped_namespace_declaration"}
_UYE_METOTLARI = {"method_declaration", "constructor_declaration", "operator_declaration",
                  "conversion_operator_declaration", "destructor_declaration"}

# K1: oyun motoru tabanından türeyen sınıflar birim testine uygun değildir (Humble Object önerilir)
MOTOR_TABANLARI = {"MonoBehaviour": "UnityEngine", "ScriptableObject": "UnityEngine",
                   "Node": "Godot", "Node2D": "Godot", "Node3D": "Godot", "Control": "Godot"}
MOTOR_AD_ALANLARI = {"UnityEngine", "Godot", "Microsoft.Xna.Framework"}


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


def _belge_yorumlari(dugum: Node) -> list[Node]:
    """Düğümün hemen üstündeki ardışık /// yorumları (arada boş satır olmamalı)."""
    yorumlar: list[Node] = []
    alt = dugum
    onceki = dugum.prev_sibling
    while onceki is not None and onceki.type == "comment" and _metin(onceki).startswith("///") \
            and onceki.end_point[0] >= alt.start_point[0] - 1:
        yorumlar.insert(0, onceki)
        alt, onceki = onceki, onceki.prev_sibling
    return yorumlar


def _xml_sade(ham: str) -> str:
    ham = re.sub(r"<see(?:also)?\s+(?:cref|langword|href)=\"([^\"]*)\"\s*/>", lambda m: m.group(1).split(":")[-1], ham)
    ham = re.sub(r"<paramref\s+name=\"([^\"]*)\"\s*/>", r"\1", ham)
    ham = re.sub(r"<typeparamref\s+name=\"([^\"]*)\"\s*/>", r"\1", ham)
    ham = re.sub(r"<param\s+name=\"([^\"]*)\"\s*>", r"\n\1: ", ham)
    ham = re.sub(r"<exception\s+cref=\"(?:T:)?([^\"]*)\"\s*>", r"\nHata (\1): ", ham)
    ham = re.sub(r"<returns>", "\nDöner: ", ham)
    ham = re.sub(r"<remarks>", "\n", ham)
    ham = re.sub(r"</?[A-Za-z][^>]*>", "", ham)
    ham = ham.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
    return "\n".join(" ".join(s.split()) for s in ham.splitlines() if s.strip()).strip()


def _belge_metni(yorumlar: list[Node]) -> str | None:
    if not yorumlar:
        return None
    ham = " ".join(re.sub(r"^///\s?", "", _metin(y)).strip() for y in yorumlar)
    # Satırlar birleşti; etiket sınırlarında yeni satır açılır (_xml_sade)
    metin = _xml_sade(ham)
    if not metin:
        return None
    return metin if len(metin) <= BELGE_EN_FAZLA else metin[:BELGE_EN_FAZLA] + "…"


def _belirtecler(dugum: Node) -> list[str]:
    return [_metin(c) for c in dugum.children if c.type == "modifier"]


def _erisim(dugum: Node, ust: dict | None) -> str:
    """Testten erişim: public / internal (aynı derlemede değil ama InternalsVisibleTo ile açılabilir) / private."""
    belirtec = set(_belirtecler(dugum))
    if "public" in belirtec:
        return "public" if (ust is None or ust.get("erisim") in ("public", None)) else ust["erisim"]
    if "internal" in belirtec or ("protected" in belirtec and "private" not in belirtec):
        return "internal" if "internal" in belirtec else "protected"
    if belirtec & {"private"} or ust is not None:
        return "private"
    return "internal"  # üst düzey tip, belirteçsiz → internal


def kaynak_disi_mi(yol: str) -> str | None:
    """Birim sayılmayan C# dosyaları (sandbox'taki derleme dışıyla aynı): testler ve üretilmiş kod."""
    parcalar = yol.split("/")
    ad = parcalar[-1]
    if any(p.lower() in ("tests", "test") for p in parcalar[:-1]) or re.search(r"Tests?\.cs$", ad):
        return "Test dosyası; birim analizine girmez."
    if re.search(r"\.(g|g\.i|designer|generated)\.cs$", ad, re.I) or ad in ("AssemblyInfo.cs", "GlobalUsings.cs"):
        return "Üretilmiş ya da derleme ayarı dosyası; birim analizine girmez."
    return None


# ── Gövde gezintisi ──────────────────────────────────────────────────────

class _Govde:
    """Bir birimin gövdesindeki düğümler: başka birimlerin (yerel fonksiyon, iç içe tip) içine girmez."""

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


def _baslik(d: Node, govde_alani: str = "body") -> str:
    """for (int i = 0; i < n; i++) / foreach (var x in l) başlığı: gövdeden önceki metin, anahtar sözcük ve parantez olmadan."""
    govde = d.child_by_field_name(govde_alani)
    ham = _metin(d)[: (govde.start_byte - d.start_byte) if govde is not None else None]
    return _tek_satir(re.sub(r"^(for|foreach|await\s+foreach)\s*\(|\)\s*$", "", ham.strip()))


def _dallar(govde: Node, gezgin: _Govde) -> list[dict]:
    """Karar noktaları; Python okuyucusundaki biçim. "govde": koşul doğruyken çalışan satırlar."""
    dallar = []
    for d in gezgin.hepsi(govde):
        t = d.type
        if t == "if_statement":
            sonuc = d.child_by_field_name("consequence")
            ust = d.parent
            else_if = ust is not None and ust.type == "if_statement" and ust.child_by_field_name("alternative") == d
            dallar.append({"satir": _satir(d), "tur": "else if" if else_if else "if",
                           "kosul": _tek_satir(_metin(d.child_by_field_name("condition"))),
                           "govde": _araligi(sonuc) if sonuc is not None else _araligi(d)})
        elif t in ("for_statement", "foreach_statement"):
            dallar.append({"satir": _satir(d), "tur": "for" if t == "for_statement" else "foreach",
                           "kosul": _baslik(d), "govde": _araligi(d.child_by_field_name("body") or d)})
        elif t == "while_statement":
            dallar.append({"satir": _satir(d), "tur": "while",
                           "kosul": _tek_satir(_metin(d.child_by_field_name("condition"))),
                           "govde": _araligi(d.child_by_field_name("body") or d)})
        elif t == "do_statement":
            dallar.append({"satir": _satir(d), "tur": "do-while",
                           "kosul": _tek_satir(_metin(d.child_by_field_name("condition"))),
                           "govde": _araligi(d.child_by_field_name("body") or d)})
        elif t == "switch_section":
            etiketler = [c for c in d.named_children if c.type not in ("block",) and not c.type.endswith("_statement")]
            kosul = ", ".join(_tek_satir(_metin(e)) for e in etiketler) or "default"
            dallar.append({"satir": _satir(d), "tur": "case", "kosul": _tek_satir(kosul), "govde": _araligi(d)})
        elif t == "switch_expression_arm":
            desen = d.named_children[0] if d.named_children else None
            dallar.append({"satir": _satir(d), "tur": "case", "kosul": _tek_satir(_metin(desen)), "govde": _araligi(d)})
        elif t == "catch_clause":
            bildirim = next((c for c in d.named_children if c.type == "catch_declaration"), None)
            blok = d.child_by_field_name("body")
            dallar.append({"satir": _satir(d), "tur": "catch",
                           "kosul": _tek_satir(_metin(bildirim).strip("()")) or "tüm hatalar",
                           "govde": _araligi(blok) if blok is not None else _araligi(d)})
        elif t == "conditional_expression":
            sonuc = d.child_by_field_name("consequence")
            dal = {"satir": _satir(d), "tur": "?:", "kosul": _tek_satir(_metin(d.child_by_field_name("condition"))),
                   "govde": _araligi(sonuc) if sonuc is not None else _araligi(d)}
            alternatif = d.child_by_field_name("alternative")
            if alternatif is not None:
                dal["degilse"] = _araligi(alternatif)
            dallar.append(dal)
    return dallar


def _hata_ozeti(ifade: Node | None) -> str:
    """throw new ArgumentException("Adet pozitif olmalı.") → ArgumentException: Adet pozitif olmalı."""
    if ifade is None:
        return "yakalanan hata yeniden fırlatılır"
    if ifade.type == "object_creation_expression":
        tip = _metin(ifade.child_by_field_name("type"))
        argumanlar = ifade.child_by_field_name("arguments")
        mesaj = next((c for c in (argumanlar.named_children if argumanlar is not None else [])
                      if c.named_children and c.named_children[0].type in ("string_literal", "verbatim_string_literal",
                                                                            "interpolated_string_expression")), None)
        if mesaj is not None:
            return _tek_satir(f"{tip}: {_metin(mesaj.named_children[0]).strip('@$')[1:-1]}")
        return tip
    return _tek_satir(_metin(ifade))


def _hata_yollari(govde: Node, gezgin: _Govde) -> list[dict]:
    yollar = []
    for d in gezgin.hepsi(govde):
        if d.type in ("throw_statement", "throw_expression"):
            ifade = d.named_children[0] if d.named_children else None
            yollar.append({"satir": _satir(d), "ifade": _tek_satir(_metin(d)), "ozet": _hata_ozeti(ifade)})
    return yollar


def _cagrilar(govde: Node, gezgin: _Govde) -> list[str]:
    """Çağrılan adlar: Adet, Barkod.GecerliMi, this.Ekle, _stok.TryGetValue; new Depo() → Depo (yapıcı)."""
    cagrilar = []
    for d in gezgin.hepsi(govde):
        hedef = None
        if d.type == "invocation_expression":
            hedef = d.child_by_field_name("function")
            if hedef is not None and hedef.type == "generic_name":
                hedef = hedef.named_children[0] if hedef.named_children else None
        elif d.type == "object_creation_expression":
            hedef = d.child_by_field_name("type")
            if hedef is not None and hedef.type == "generic_name":
                hedef = hedef.named_children[0] if hedef.named_children else None
            if hedef is not None and hedef.type in ("identifier", "qualified_name"):
                ad = _metin(hedef).rsplit(".", 1)[-1]
                cagri = f"new {ad}"
                if cagri not in cagrilar:
                    cagrilar.append(cagri)
            continue
        if hedef is None or hedef.type not in ("identifier", "member_access_expression"):
            continue
        metin = re.sub(r"<[^<>()]*>", "", _metin(hedef))  # Liste.Bos<int>() → Liste.Bos
        if "(" in metin or "[" in metin or not metin or metin == "nameof":
            continue
        metin = re.sub(r"\s+", "", metin)
        if metin not in cagrilar:
            cagrilar.append(metin)
    return cagrilar


def _imza(dugum: Node, ad: str | None = None) -> str:
    """Okunur imza: GecerliMi(string? barkod): bool, static · Depo(int kapasite) · Toplam: decimal (özellik)."""
    t = dugum.type
    if t in _TIP_BILDIRIMLERI:
        govde = dugum.child_by_field_name("body")
        bas = next((c.start_byte for c in dugum.children if c.type not in ("attribute_list", "modifier")), dugum.start_byte)
        son = govde.start_byte if govde is not None else dugum.end_byte
        return _tek_satir(dugum.text[bas - dugum.start_byte : son - dugum.start_byte].decode("utf-8", "replace").strip(), 200)
    ad = ad or _metin(dugum.child_by_field_name("name"))
    belirtec = set(_belirtecler(dugum))
    ek = [b for b in ("static", "abstract", "virtual", "override", "async") if b in belirtec]
    if t in ("property_declaration", "indexer_declaration"):
        parametre = _metin(dugum.child_by_field_name("parameters"))
        govde = f"{ad}{parametre}: {_metin(dugum.child_by_field_name('type'))} (özellik)"
    else:
        parametre = _metin(dugum.child_by_field_name("parameters")) or "()"
        donus = dugum.child_by_field_name("returns") or dugum.child_by_field_name("type")
        tip_parametreleri = next((c for c in dugum.named_children if c.type == "type_parameter_list"), None)
        govde = f"{ad}{_metin(tip_parametreleri)}{parametre}" + (f": {_metin(donus)}" if donus is not None else "")
    return _tek_satir(govde + (", " + " ".join(ek) if ek else ""), 200)


def _oznitelikler(dugum: Node) -> list[str]:
    return [_tek_satir(_metin(a)) for liste in dugum.children if liste.type == "attribute_list"
            for a in liste.named_children if a.type == "attribute"]


# ── Dosya ────────────────────────────────────────────────────────────────

class CsDosyasi:
    """Tek bir C# dosyasının ham haritası. Bağımlılıklar bütün dosyalar okunduktan sonra çözülür."""

    def __init__(self, yol: str, kaynak: bytes, cozucu=None):
        self.yol = yol
        self.agac = Parser(CS).parse(kaynak)
        self.kok = self.agac.root_node
        self.satir_sayisi = kaynak.count(b"\n") + (0 if kaynak.endswith(b"\n") or not kaynak else 1)
        self.belge = None
        self.importlar: list[dict] = []
        self.ad_alani: str | None = None
        self.ad_alanlari: list[str] = []
        self.birimler: list[dict] = []
        self._tanimlar: list[tuple[dict, Node]] = []
        self._motor_tipleri: set[str] = set()
        self._kapsam(self.kok, ust=None, ad_alani=None)
        gezgin = _Govde({_anahtar(t) for _, t in self._tanimlar})
        for birim, tanim in self._tanimlar:
            if birim["tur"] == "sinif":
                continue
            govdeler = _govdeler(tanim)
            birim["dallar"] = [d for g in govdeler for d in _dallar(g, gezgin)]
            birim["hata_yollari"] = [h for g in govdeler for h in _hata_yollari(g, gezgin)]
            cagrilar = []
            for g in govdeler:
                cagrilar += [c for c in _cagrilar(g, gezgin) if c not in cagrilar]
            sinif = birim.get("_tip")
            if sinif in self._motor_tipleri:  # motor tabanından türeyen sınıfın metotları (K1)
                cagrilar.append("__motor__")
            birim["cagrilar"] = cagrilar

    # Okuma

    def _kapsam(self, dugum: Node, ust: dict | None, ad_alani: str | None) -> None:
        for cocuk in dugum.named_children:
            t = cocuk.type
            if t == "using_directive":
                self._using(cocuk)
            elif t in _AD_ALANLARI:
                ad = _metin(cocuk.child_by_field_name("name"))
                tam = f"{ad_alani}.{ad}" if ad_alani else ad
                if tam not in self.ad_alanlari:
                    self.ad_alanlari.append(tam)
                self.ad_alani = self.ad_alani or tam
                govde = cocuk.child_by_field_name("body")
                self._kapsam(govde if govde is not None else cocuk, ust, tam)
            elif t == "declaration_list" and ust is None:
                self._kapsam(cocuk, ust, ad_alani)
            elif t in _TIP_BILDIRIMLERI:
                self._tip_ekle(cocuk, ust, ad_alani)
            elif t == "global_statement":  # üst düzey deyimler (Program.cs): birim değil
                continue

    def _using(self, dugum: Node) -> None:
        takma = dugum.child_by_field_name("name")  # using Takma = Ad.Alani;
        ad = next((c for c in dugum.named_children if c.type in ("identifier", "qualified_name")
                   and (takma is None or _anahtar(c) != _anahtar(takma))), None)
        if ad is None:
            return
        statik = any(c.type == "static" for c in dugum.children)
        self.importlar.append({
            "modul": _metin(ad), "adlar": [_metin(takma)] if takma is not None else [],
            "satir": _satir(dugum), "yerel": None, **({"statik": True} if statik else {}),
        })

    def _birim(self, ad: str, tanim: Node, ust: dict | None, tur: str, imza: str, kisa_ad: str | None = None) -> dict:
        tam_ad = taban = f"{ust['tam_ad']}.{ad}" if ust else ad
        sira = 2
        while any(b["tam_ad"] == tam_ad for b in self.birimler):  # aşırı yükleme, statik yapıcı
            tam_ad, sira = f"{taban} ({sira})", sira + 1
        yorumlar = _belge_yorumlari(tanim)
        bas = _satir(yorumlar[0]) if yorumlar else _satir(tanim)
        govdeler = _govdeler(tanim)
        birim = {
            "id": f"{self.yol}::{tam_ad}",
            "dosya": self.yol,
            "ad": kisa_ad or ad,
            "tam_ad": tam_ad,
            "tur": tur,
            "imza": imza,
            "satirlar": [bas, tanim.end_point[0] + 1],
            "govde_satirlari": [_satir(govdeler[0]), govdeler[-1].end_point[0] + 1] if govdeler else _araligi(tanim),
            "dekoratorler": _oznitelikler(tanim),
            "belge": _belge_metni(yorumlar),
            "erisim": _erisim(tanim, ust if ust is not None and ust["tur"] == "sinif" else None)
                      if tur != "fonksiyon" else "private",
        }
        if "static" in _belirtecler(tanim):
            birim["statik"] = True
        self.birimler.append(birim)
        self._tanimlar.append((birim, tanim))
        return birim

    def _tip_ekle(self, tanim: Node, ust: dict | None, ad_alani: str | None) -> None:
        ad = _metin(tanim.child_by_field_name("name"))
        if not ad:
            return
        tabanlar = next((c for c in tanim.named_children if c.type == "base_list"), None)
        imza = _imza(tanim)
        birim = self._birim(ad, tanim, ust, "sinif", imza)
        birim["metotlar"] = []
        birim["ad_alani"] = ad_alani
        if tabanlar is not None:
            taban_adlari = {re.sub(r"<.*", "", _metin(c)).rsplit(".", 1)[-1] for c in tabanlar.named_children}
            if taban_adlari & set(MOTOR_TABANLARI):
                self._motor_tipleri.add(birim["tam_ad"])
        govde = tanim.child_by_field_name("body")
        for uye in (govde.named_children if govde is not None else []):
            t = uye.type
            if t in _UYE_METOTLARI and _govdeler(uye):
                uye_adi = _metin(uye.child_by_field_name("name")) or ad
                if t == "operator_declaration":
                    uye_adi = "op_" + _metin(uye.child_by_field_name("operator"))
                elif t == "destructor_declaration":
                    uye_adi = "~" + ad
                self._metot_ekle(uye_adi, uye, birim)
            elif t in ("property_declaration", "indexer_declaration") and _govdeler(uye):
                uye_adi = _metin(uye.child_by_field_name("name")) or "this[]"
                self._metot_ekle(uye_adi, uye, birim)
            elif t in _TIP_BILDIRIMLERI:
                self._tip_ekle(uye, birim, ad_alani)

    def _metot_ekle(self, ad: str, tanim: Node, sinif: dict) -> dict:
        birim = self._birim(ad, tanim, sinif, "metot", _imza(tanim, ad.split(" (")[0]))
        birim["_tip"] = sinif["tam_ad"]
        sinif["metotlar"].append(birim["id"])
        self._yerel_fonksiyonlar(tanim, birim, sinif)
        return birim

    def _yerel_fonksiyonlar(self, dugum: Node, ust: dict, sinif: dict) -> None:
        for g in _govdeler(dugum):
            for d in _altlar(g, {"local_function_statement"}):
                ad = _metin(d.child_by_field_name("name"))
                birim = self._birim(ad, d, ust, "fonksiyon", _imza(d))
                birim["_tip"] = sinif["tam_ad"]
                self._yerel_fonksiyonlar(d, birim, sinif)

    # Bağımlılıklar (bütün dosyalar okunduktan sonra)

    def dis_modul(self, cagri: str) -> str | None:
        """Motor tabanından türeyen sınıfın metotları motor modülünü kullanır (K1); diğer dış çağrılar
        C#'ta türden çözülemediği için ayrıca işaretlenmez."""
        if cagri == "__motor__":
            return next((u["modul"] for u in self.importlar if u["modul"] in MOTOR_AD_ALANLARI), "UnityEngine")
        return None

    def yerel_hedef(self, cagri: str, birim: dict, tanimlar: dict[str, set[str]]) -> str | None:
        """Çağrının projedeki karşılığı (birim id'si); bulunamazsa None. C#'ta tipler ad alanıyla bütün projede görünür."""
        if cagri == "__motor__":
            return None
        yapici = cagri.startswith("new ")
        parcalar = cagri[4:].split(".") if yapici else cagri.split(".")
        if parcalar and parcalar[0] in ("this", "base"):
            parcalar = parcalar[1:]
        if not parcalar:
            return None
        sinif = birim.get("_tip")
        kendi = tanimlar.get(self.yol, set())
        if yapici:
            aranan = [f"{parcalar[-1]}.{parcalar[-1]}"]
        elif len(parcalar) == 1:
            aranan = [f"{birim['tam_ad']}.{parcalar[0]}"] + ([f"{sinif}.{parcalar[0]}"] if sinif else [])
        else:
            aranan = [".".join(parcalar[-2:])]
        for ad in aranan:
            if ad in kendi:
                return f"{self.yol}::{ad}"
        for ad in aranan:
            for dosya, adlar in tanimlar.items():
                eslesen = ad if ad in adlar else next((a for a in adlar if a.endswith("." + ad)), None)
                if eslesen:
                    return f"{dosya}::{eslesen}"
        return None


def _govdeler(dugum: Node) -> list[Node]:
    """Birimin çalışan kodu: metot gövdesi ya da => ifadesi; özellikte erişimcilerin gövdeleri."""
    govde = dugum.child_by_field_name("body")
    if govde is not None:
        return [govde]
    deger = dugum.child_by_field_name("value")
    if deger is not None and deger.type == "arrow_expression_clause":
        return [deger]
    erisimciler = dugum.child_by_field_name("accessors")
    if erisimciler is not None:
        return [g for e in erisimciler.named_children
                if (g := e.child_by_field_name("body")) is not None]
    ok = next((c for c in dugum.named_children if c.type == "arrow_expression_clause"), None)
    return [ok] if ok is not None else []


def _altlar(dugum: Node, turler: set[str]):
    """Düğümün içindeki belirli türden düğümler (bulunanın içine girilmez; iç içe tip bildirimlerine de girilmez)."""
    for cocuk in dugum.named_children:
        if cocuk.type in turler:
            yield cocuk
        elif cocuk.type not in _TIP_BILDIRIMLERI:
            yield from _altlar(cocuk, turler)

