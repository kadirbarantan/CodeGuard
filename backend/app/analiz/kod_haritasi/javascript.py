"""Kod Haritası: JavaScript / TypeScript okuyucusu (tree-sitter, K4). Python okuyucusuyla aynı çıktı biçimi.

Birimler ve kimlikleri (belge 29'daki ekip kararı: `göreli/yol::TamAd`, iç içe adlar noktayla):
- function f() {} ve const f = () => {} / function () {}       → fonksiyon   src/fiyat.js::indirimUygula
- class Sepet { ekle() {} }                                   → sınıf ve metot  src/sepet.js::Sepet.ekle
  (yapıcı Sepet.constructor; sınıf alanındaki ok fonksiyonu ekle = () => {} de metottur)
- nesne değişmezindeki fonksiyonlar: const api = { getir() {} } → api.getir; module.exports = { yardim() {} } → yardim
- exports.f = function () {} / module.exports.f = …           → f
- isimsiz varsayılan dışa aktarım (export default function () {}, module.exports = () => {}) → default
- web yönlendiricisine verilen uç fonksiyonu: router.get('/yazilar/:id', function yaziGetir …) → yaziGetir;
  isimsizse "GET /yazilar/:id" (dekoratörlerde router.get('/yazilar/:id'), Python'daki uç dekoratörü gibi)
- get/set çifti: getter Sinif.ad, aynı adlı setter Sinif.set ad (V8'in fonksiyon adı gibi); başka bir aynı ad
  (static ile örnek üyesi, yeniden tanım) sonuna sıra alır: Sinif.ad (2)
- iç içe tanımlı fonksiyonlar: dis.ic (Python'daki gibi). Geri çağırma olarak verilen isimsiz fonksiyonlar birim
  değildir; dalları ve çağrıları içinde bulundukları birime sayılır.
TypeScript'te yalnızca türden ibaret tanımlar (interface, type, imza, overload bildirimi) birim değildir.

Belge metni: birimin hemen üstündeki JSDoc (/** … */). Dallar: if / else if / for / while / do / switch case /
catch / üçlü (?:). Hata yolları: throw ve web uçlarında res.status(4xx/5xx) ya da res.sendStatus(4xx/5xx).

Kodu çalıştırmaz; yalnızca okur. Sözdizimi hatalı dosyada da okunabilen kısım çıkarılır.
"""
from __future__ import annotations

import posixpath
import re

import tree_sitter_javascript
import tree_sitter_typescript
from tree_sitter import Language, Node, Parser

JS = Language(tree_sitter_javascript.language())
TS = Language(tree_sitter_typescript.language_typescript())
TSX = Language(tree_sitter_typescript.language_tsx())

UZANTILAR = (".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts")
_TS_UZANTILARI = (".ts", ".tsx", ".mts", ".cts")

# Node.js'in yerleşik modülleri (require('fs'), import 'node:path'): standart kütüphane sayılır
STANDART_KUTUPHANE = {
    "assert", "async_hooks", "buffer", "child_process", "cluster", "console", "constants", "crypto", "dgram",
    "diagnostics_channel", "dns", "domain", "events", "fs", "http", "http2", "https", "inspector", "module", "net",
    "os", "path", "perf_hooks", "process", "punycode", "querystring", "readline", "repl", "stream", "string_decoder",
    "sys", "test", "timers", "tls", "trace_events", "tty", "url", "util", "v8", "vm", "wasi", "worker_threads", "zlib",
}

BELGE_EN_FAZLA = 600
KOSUL_EN_FAZLA = 120

_FONKSIYON_DEGERLERI = {"arrow_function", "function_expression", "function", "generator_function"}
_FONKSIYON_BILDIRIMLERI = {"function_declaration", "generator_function_declaration"}
_SINIF_BILDIRIMLERI = {"class_declaration", "abstract_class_declaration"}
_SINIF_DEGERLERI = {"class"}
_ALANLAR = {"field_definition", "public_field_definition"}
_HTTP_METOTLARI = {"get", "post", "put", "patch", "delete", "all", "options", "head"}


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
    """(a > b) → a > b"""
    if dugum is not None and dugum.type == "parenthesized_expression" and dugum.named_children:
        return _metin(dugum.named_children[0])
    return _metin(dugum)


def _dizgi(dugum: Node | None) -> str | None:
    """'./a' ya da "./a" ya da `./a` (yer tutucusuz) → ./a"""
    if dugum is None or dugum.type not in ("string", "template_string"):
        return None
    if dugum.type == "template_string" and any(c.type == "template_substitution" for c in dugum.named_children):
        return None
    return _metin(dugum)[1:-1]


def _jsdoc(dugum: Node) -> Node | None:
    """Düğümün hemen üstündeki /** … */ yorumu (arada boş satır olmamalı)."""
    onceki = dugum.prev_named_sibling
    if onceki is None or onceki.type != "comment" or not _metin(onceki).startswith("/**"):
        return None
    return onceki if onceki.end_point[0] >= dugum.start_point[0] - 1 else None


def _belge_metni(yorum: Node | None) -> str | None:
    if yorum is None:
        return None
    ham = _metin(yorum)
    ham = re.sub(r"^/\*\*+", "", ham)
    ham = re.sub(r"\*+/$", "", ham)
    satirlar = [re.sub(r"^\s*\*\s?", "", s).rstrip() for s in ham.splitlines()]
    metin = "\n".join(satirlar).strip()
    if not metin:
        return None
    return metin if len(metin) <= BELGE_EN_FAZLA else metin[:BELGE_EN_FAZLA] + "…"


def kaynak_disi_mi(yol: str) -> str | None:
    """Haritaya ve kapsamaya girmeyen JS/TS dosyalarının nedeni (sandbox/js/calistir.js'teki KAPSAMA_DISI ile aynı)."""
    parcalar = yol.split("/")
    ad = parcalar[-1]
    if len(parcalar) > 1 and parcalar[0] in ("test", "tests", "coverage", "dist", "build", "out"):
        return f"{parcalar[0]}/ klasörü (test ya da derleme çıktısı); birim analizine girmedi."
    if any(p in ("__tests__", "__mocks__") for p in parcalar[:-1]) or re.search(r"\.(test|spec)\.[cm]?[jt]sx?$", ad):
        return "Test dosyası; birim analizine girmedi."
    if re.search(r"\.d\.[cm]?ts$", ad) or ad.endswith(".min.js"):
        return "Tür bildirimi ya da küçültülmüş dosya; birim analizine girmedi."
    if len(parcalar) == 1 and re.search(r"\.config\.[cm]?[jt]s$", ad):
        return "Ayar dosyası; birim analizine girmedi."
    return None


def _paket_adi(belirtec: str) -> str:
    """lodash/fp → lodash, @scope/ad/alt → @scope/ad, node:fs → fs"""
    belirtec = belirtec.removeprefix("node:")
    parcalar = belirtec.split("/")
    return "/".join(parcalar[:2]) if belirtec.startswith("@") and len(parcalar) > 1 else parcalar[0]


# ── İçe aktarmalar ───────────────────────────────────────────────────────

class JsCozucu:
    """Göreli bir modül belirtecini (./a, ../lib/b.js) projedeki dosyaya çevirir. Bütün dosyalarda ortaktır:
    varsayılan dışa aktarımların adları da burada toplanır (export default / module.exports = X)."""

    def __init__(self, dosyalar: set[str]):
        self.dosyalar = dosyalar
        self.varsayilanlar: dict[str, str] = {}

    def __call__(self, kaynak_dosya: str, belirtec: str) -> str | None:
        if not belirtec.startswith((".", "/")):
            return None
        taban = posixpath.normpath(posixpath.join(posixpath.dirname(kaynak_dosya), belirtec))
        adaylar = [taban, *(taban + u for u in UZANTILAR), *(f"{taban}/index{u}" for u in UZANTILAR)]
        kok, uzanti = posixpath.splitext(taban)
        if uzanti in (".js", ".jsx", ".mjs", ".cjs"):  # TypeScript'te './fiyat.js' yazılıp fiyat.ts kastedilir
            adaylar += [kok + u for u in _TS_UZANTILARI]
        return next((a for a in adaylar if a in self.dosyalar), None)


def _require_belirteci(dugum: Node | None) -> str | None:
    """require('x') çağrısıysa 'x'."""
    if dugum is None or dugum.type != "call_expression":
        return None
    fonksiyon, argumanlar = dugum.child_by_field_name("function"), dugum.child_by_field_name("arguments")
    if _metin(fonksiyon) != "require" or argumanlar is None or not argumanlar.named_children:
        return None
    return _dizgi(argumanlar.named_children[0])


def importlari_oku(kok: Node, yol: str, cozucu: JsCozucu) -> tuple[list[dict], dict[str, dict]]:
    """Dosyadaki içe aktarmalar (liste) ve koddaki adların nereden geldiği (tablo).

    tablo[ad] = {"dosya": yerel dosya ya da None, "ad": modüldeki ad ("default" ya da None = modülün kendisi),
                 "modul": belirteç, "goreli": bool, "paket": dış paketin adı ya da None}
    """
    liste, tablo = [], {}

    def kaydet(yerel_ad: str, belirtec: str, ad: str | None) -> None:
        goreli = belirtec.startswith((".", "/"))
        tablo[yerel_ad] = {"dosya": cozucu(yol, belirtec), "ad": ad, "modul": belirtec, "goreli": goreli,
                           "paket": None if goreli else _paket_adi(belirtec)}

    def dolas(dugum: Node) -> None:
        for d in dugum.named_children:
            if d.type == "import_statement":
                belirtec = _dizgi(d.child_by_field_name("source"))
                if belirtec is None:
                    continue
                yalniz_tur = any(c.type == "type" for c in d.children)  # import type {X} (TS)
                adlar = []
                for parca in (c for c in d.named_children if c.type == "import_clause"):
                    for c in parca.named_children:
                        if c.type == "identifier":
                            adlar.append("default")
                            if not yalniz_tur:
                                kaydet(_metin(c), belirtec, "default")
                        elif c.type == "namespace_import":
                            adlar.append("*")
                            ad_dugumu = next((x for x in c.named_children if x.type == "identifier"), None)
                            if ad_dugumu is not None and not yalniz_tur:
                                kaydet(_metin(ad_dugumu), belirtec, None)
                        elif c.type == "named_imports":
                            for ozel in (x for x in c.named_children if x.type == "import_specifier"):
                                asil = _metin(ozel.child_by_field_name("name"))
                                takma = _metin(ozel.child_by_field_name("alias")) or asil
                                adlar.append(asil)
                                if not yalniz_tur and not any(x.type == "type" for x in ozel.children):
                                    kaydet(takma, belirtec, asil)
                liste.append({"modul": belirtec, "adlar": adlar, "satir": _satir(d), "yerel": cozucu(yol, belirtec)})
            elif d.type == "export_statement" and d.child_by_field_name("source") is not None:
                belirtec = _dizgi(d.child_by_field_name("source"))
                if belirtec is not None:
                    liste.append({"modul": belirtec, "adlar": [], "satir": _satir(d), "yerel": cozucu(yol, belirtec)})
            elif d.type in ("lexical_declaration", "variable_declaration"):
                for bildirim in (c for c in d.named_children if c.type == "variable_declarator"):
                    ad_dugumu, deger = bildirim.child_by_field_name("name"), bildirim.child_by_field_name("value")
                    alt_ad = None
                    if deger is not None and deger.type == "member_expression":  # require('./x').y
                        alt_ad = _metin(deger.child_by_field_name("property"))
                        deger = deger.child_by_field_name("object")
                    belirtec = _require_belirteci(deger)
                    if belirtec is None or ad_dugumu is None:
                        continue
                    adlar = []
                    if ad_dugumu.type == "identifier":
                        adlar.append(alt_ad or "*")
                        kaydet(_metin(ad_dugumu), belirtec, alt_ad)
                    elif ad_dugumu.type == "object_pattern":
                        for c in ad_dugumu.named_children:
                            if c.type == "shorthand_property_identifier_pattern":
                                adlar.append(_metin(c))
                                kaydet(_metin(c), belirtec, _metin(c))
                            elif c.type == "pair_pattern":
                                asil = _metin(c.child_by_field_name("key"))
                                yerel = c.child_by_field_name("value")
                                if yerel is not None and yerel.type == "assignment_pattern":  # { a = 1 }
                                    yerel = yerel.child_by_field_name("left")
                                adlar.append(asil)
                                kaydet(_metin(yerel), belirtec, asil)
                    liste.append({"modul": belirtec, "adlar": adlar, "satir": _satir(d), "yerel": cozucu(yol, belirtec)})
            elif d.type == "expression_statement":
                cagri = d.named_children[0] if d.named_children else None
                belirtec = _require_belirteci(cagri)  # require('./kayit') yalnızca yan etki için
                if belirtec is not None:
                    liste.append({"modul": belirtec, "adlar": [], "satir": _satir(d), "yerel": cozucu(yol, belirtec)})

    dolas(kok)
    return liste, tablo


def disa_aktarimlari_oku(kok: Node) -> dict:
    """Dosyanın dışa aktardıkları: testler yalnızca bunlara erişebilir (Python'daki gibi her ada değil).

    {"tur": "esm" | "cjs" | None, "adlar": [adlı dışa aktarımlar], "varsayilan": ad | "default" | None}
    esm: export / import kullanıyor; cjs: module.exports / exports. Hiçbiri yoksa tur None.
    """
    tur, adlar, varsayilan = None, [], None

    def ekle(ad: str | None) -> None:
        if ad and ad not in adlar:
            adlar.append(ad)

    for d in kok.named_children:
        if d.type == "import_statement" and tur is None:
            tur = "esm"
        elif d.type == "export_statement":
            tur = "esm"
            varsayilan_mi = any(c.type == "default" for c in d.children)
            bildirim, deger = d.child_by_field_name("declaration"), d.child_by_field_name("value")
            if bildirim is not None:
                if bildirim.type in ("lexical_declaration", "variable_declaration"):
                    for b in (c for c in bildirim.named_children if c.type == "variable_declarator"):
                        ekle(_metin(b.child_by_field_name("name")))
                elif varsayilan_mi:
                    varsayilan = _metin(bildirim.child_by_field_name("name")) or "default"
                else:
                    ekle(_metin(bildirim.child_by_field_name("name")))
            elif deger is not None:
                varsayilan = (_metin(deger) if deger.type == "identifier"
                              else _metin(deger.child_by_field_name("name")) or "default")
            for liste in (c for c in d.named_children if c.type == "export_clause"):
                for ozel in (c for c in liste.named_children if c.type == "export_specifier"):
                    ad = _metin(ozel.child_by_field_name("alias")) or _metin(ozel.child_by_field_name("name"))
                    if ad == "default":
                        varsayilan = _metin(ozel.child_by_field_name("name"))
                    else:
                        ekle(ad)
        elif d.type == "expression_statement" and d.named_children and d.named_children[0].type == "assignment_expression":
            atama = d.named_children[0]
            sol, sag = _metin(atama.child_by_field_name("left")), atama.child_by_field_name("right")
            if sag is None:
                continue
            if sol in ("module.exports", "exports"):
                tur = "cjs"
                if sag.type == "object":
                    for oge in sag.named_children:
                        if oge.type == "shorthand_property_identifier":
                            ekle(_metin(oge))
                        elif oge.type in ("pair", "method_definition"):
                            anahtar = oge.child_by_field_name("key") or oge.child_by_field_name("name")
                            ekle(_dizgi(anahtar) or _metin(anahtar))
                elif sag.type == "identifier":
                    varsayilan = _metin(sag)
                else:
                    varsayilan = _metin(sag.child_by_field_name("name")) or "default"
            elif (eslesme := re.fullmatch(r"(?:module\.)?exports\.([A-Za-z_$][\w$]*)", sol)):
                tur = "cjs"
                ekle(eslesme.group(1))
    return {"tur": tur, "adlar": adlar, "varsayilan": varsayilan}


# ── Birimin içi ──────────────────────────────────────────────────────────

class _Govde:
    """Bir birimin gövdesindeki düğümler: başka birimlerin (iç içe tanımların) içine girmez."""

    def __init__(self, birim_dugumleri: set):
        self.birim_dugumleri = birim_dugumleri

    def dugumler(self, dugum: Node):
        for cocuk in dugum.named_children:
            if _anahtar(cocuk) in self.birim_dugumleri:
                continue
            yield cocuk
            yield from self.dugumler(cocuk)

    def hepsi(self, govde: Node):
        """Gövdenin kendisi ve içindekiler (x => a ? b : c gibi ifade gövdelerinde gövde de bir dal ya da çağrıdır)."""
        yield govde
        yield from self.dugumler(govde)


def _kosul_basligi(d: Node) -> str:
    """for (let i = 0; i < n; i++) başlığı: gövdeden önceki metin, for ve parantezler olmadan."""
    govde = d.child_by_field_name("body")
    ham = _metin(d)[: (govde.start_byte - d.start_byte) if govde is not None else None]
    return _tek_satir(re.sub(r"^for\s*(await\s*)?\(|\)\s*$", "", ham.strip()))


def _dallar(govde: Node, gezgin: _Govde) -> list[dict]:
    """Karar noktaları; Python okuyucusundaki biçim. "govde": koşul doğruyken çalışan satırlar, "degilse": else."""
    dallar = []
    for d in gezgin.hepsi(govde):
        if d.type == "if_statement":
            sonuc, alternatif = d.child_by_field_name("consequence"), d.child_by_field_name("alternative")
            dal = {
                "satir": _satir(d),
                "tur": "else if" if d.parent is not None and d.parent.type == "else_clause" else "if",
                "kosul": _tek_satir(_parantezsiz(d.child_by_field_name("condition"))),
                "govde": _araligi(sonuc) if sonuc is not None else _araligi(d),
            }
            # else bloğu zincirin son if'ine aittir: koşul yanlışken çalışan satırlar
            if alternatif is not None and alternatif.named_children and alternatif.named_children[0].type != "if_statement":
                dal["degilse"] = _araligi(alternatif.named_children[0])
            dallar.append(dal)
        elif d.type == "for_statement":
            dallar.append({"satir": _satir(d), "tur": "for", "kosul": _kosul_basligi(d),
                           "govde": _araligi(d.child_by_field_name("body"))})
        elif d.type == "for_in_statement":
            dallar.append({"satir": _satir(d), "tur": "for", "kosul": _kosul_basligi(d),
                           "govde": _araligi(d.child_by_field_name("body"))})
        elif d.type == "while_statement":
            dallar.append({"satir": _satir(d), "tur": "while", "kosul": _tek_satir(_parantezsiz(d.child_by_field_name("condition"))),
                           "govde": _araligi(d.child_by_field_name("body"))})
        elif d.type == "do_statement":
            dallar.append({"satir": _satir(d), "tur": "do-while", "kosul": _tek_satir(_parantezsiz(d.child_by_field_name("condition"))),
                           "govde": _araligi(d.child_by_field_name("body"))})
        elif d.type in ("switch_case", "switch_default"):
            kosul = _tek_satir(_metin(d.child_by_field_name("value"))) if d.type == "switch_case" else "default"
            dallar.append({"satir": _satir(d), "tur": "case", "kosul": kosul, "govde": _araligi(d)})
        elif d.type == "catch_clause":
            parametre, blok = d.child_by_field_name("parameter"), d.child_by_field_name("body")
            dallar.append({"satir": _satir(d), "tur": "catch", "kosul": _tek_satir(_metin(parametre)) or "tüm hatalar",
                           "govde": _araligi(blok) if blok is not None else _araligi(d)})
        elif d.type == "ternary_expression":
            sonuc, alternatif = d.child_by_field_name("consequence"), d.child_by_field_name("alternative")
            dal = {"satir": _satir(d), "tur": "?:", "kosul": _tek_satir(_metin(d.child_by_field_name("condition"))),
                   "govde": _araligi(sonuc) if sonuc is not None else _araligi(d)}
            if alternatif is not None:
                dal["degilse"] = _araligi(alternatif)
            dallar.append(dal)
    return dallar


def _hata_ozeti(ifade: Node | None) -> str:
    """throw new RangeError('x') → "RangeError: x"; throw hata → "hata (yeniden fırlatılıyor)"."""
    if ifade is None:
        return "throw"
    if ifade.type == "new_expression":
        ad = _metin(ifade.child_by_field_name("constructor"))
        argumanlar = ifade.child_by_field_name("arguments")
        ilk = argumanlar.named_children[0] if argumanlar is not None and argumanlar.named_children else None
        mesaj = _dizgi(ilk) if ilk is not None else None
        if mesaj is None and ilk is not None:
            mesaj = _metin(ilk)
        return _tek_satir(f"{ad}: {mesaj}" if mesaj else ad)
    if ifade.type == "identifier":
        return f"{_metin(ifade)} (yakalanan hata yeniden fırlatılıyor)"
    return _tek_satir(_metin(ifade))


def _http_hatasi(d: Node) -> tuple[int, str] | None:
    """res.status(404).json({...}) ya da res.sendStatus(500): (kod, kısa açıklama). 400'ün altıysa None."""
    fonksiyon = d.child_by_field_name("function")
    if fonksiyon is None or fonksiyon.type != "member_expression":
        return None
    ozellik = _metin(fonksiyon.child_by_field_name("property"))
    argumanlar = d.child_by_field_name("arguments")
    if ozellik not in ("status", "sendStatus") or argumanlar is None or not argumanlar.named_children:
        return None
    ilk = argumanlar.named_children[0]
    if ilk.type != "number" or not _metin(ilk).isdigit() or int(_metin(ilk)) < 400:
        return None
    aciklama = ""
    zincir = d.parent  # res.status(400).json(...) → üstteki çağrının argümanı
    if zincir is not None and zincir.type == "member_expression" and zincir.parent is not None and zincir.parent.type == "call_expression":
        ust_arg = zincir.parent.child_by_field_name("arguments")
        if ust_arg is not None and ust_arg.named_children:
            arg = ust_arg.named_children[0]
            aciklama = _dizgi(arg) or _metin(arg)
    return int(_metin(ilk)), _tek_satir(aciklama, 80)


def _hata_yollari(govde: Node, gezgin: _Govde) -> list[dict]:
    yollar = []
    for d in gezgin.hepsi(govde):
        if d.type == "throw_statement":
            ifade = d.named_children[0] if d.named_children else None
            yollar.append({"satir": _satir(d), "ifade": _tek_satir(_metin(ifade)) or "throw", "ozet": _hata_ozeti(ifade)})
        elif d.type == "call_expression" and (http := _http_hatasi(d)):
            kod, aciklama = http
            yollar.append({"satir": _satir(d), "ifade": _tek_satir(_metin(d)), "ozet": f"{kod} {aciklama}".strip()})
    return yollar


def _cagrilar(govde: Node, gezgin: _Govde) -> list[str]:
    adlar = []
    for d in gezgin.hepsi(govde):
        if d.type == "call_expression":
            hedef = d.child_by_field_name("function")
        elif d.type == "new_expression":
            hedef = d.child_by_field_name("constructor")
        else:
            continue
        if hedef is not None and hedef.type in ("identifier", "member_expression") and "(" not in _metin(hedef):
            ad = _tek_satir(_metin(hedef), 80)
            if ad not in adlar and ad != "require":
                adlar.append(ad)
    return adlar


def _imza(ad: str, tanim: Node, onekler: list[str]) -> str:
    parametreler = tanim.child_by_field_name("parameters")
    if parametreler is None and tanim.child_by_field_name("parameter") is not None:  # x => …
        metin = f"({_metin(tanim.child_by_field_name('parameter'))})"
    else:
        metin = _tek_satir(_metin(parametreler), 200) if parametreler is not None else "()"
        metin = re.sub(r",?\s*\)$", ")", re.sub(r"^\(\s+", "(", metin))  # çok satırlı yazımı toparla
    donus = tanim.child_by_field_name("return_type")
    on = "".join(f"{o} " for o in onekler)
    yildiz = "*" if any(c.type == "*" for c in tanim.children) else ""
    return f"{on}{yildiz}{ad}{metin}" + (_tek_satir(_metin(donus), 80) if donus is not None else "")


def _onekler(dugum: Node) -> list[str]:
    """static, async, get, set gibi değiştiriciler (yazıldıkları sırayla)."""
    return [_metin(c) for c in dugum.children if not c.is_named and _metin(c) in ("static", "async", "get", "set")]


# ── Dosya ────────────────────────────────────────────────────────────────

class JsDosyasi:
    """Tek bir JS/TS dosyasının ham haritası. Bağımlılıklar bütün dosyalar okunduktan sonra çözülür."""

    def __init__(self, yol: str, kaynak: bytes, cozucu: JsCozucu):
        self.yol = yol
        self.cozucu = cozucu
        uzanti = posixpath.splitext(yol)[1]
        dil = TSX if uzanti == ".tsx" else (TS if uzanti in _TS_UZANTILARI else JS)
        self.agac = Parser(dil).parse(kaynak)
        self.kok = self.agac.root_node
        self.satir_sayisi = kaynak.count(b"\n") + (0 if kaynak.endswith(b"\n") or not kaynak else 1)
        self.belge = self._dosya_belgesi()
        self.importlar, self.ad_tablosu = importlari_oku(self.kok, yol, cozucu)
        self.disa_aktarim = disa_aktarimlari_oku(self.kok)
        self.birimler: list[dict] = []
        self._tanimlar: list[tuple[dict, Node]] = []  # (birim, fonksiyon ya da sınıf düğümü)
        self._kapsam(self.kok, ust=None, ust_duzey=True)
        gezgin = _Govde({_anahtar(t) for _, t in self._tanimlar})
        for birim, tanim in self._tanimlar:
            if birim["tur"] == "sinif":
                continue
            govde = tanim.child_by_field_name("body")
            birim["dallar"] = _dallar(govde, gezgin) if govde is not None else []
            birim["hata_yollari"] = _hata_yollari(govde, gezgin) if govde is not None else []
            birim["cagrilar"] = _cagrilar(govde, gezgin) if govde is not None else []

    def _dosya_belgesi(self) -> str | None:
        """Dosyanın başındaki yorum (ardından boş satır geliyorsa; yoksa ilk birimin JSDoc'udur)."""
        cocuklar = [c for c in self.kok.named_children if c.type != "hash_bang_line"]
        if not cocuklar or cocuklar[0].type != "comment" or not _metin(cocuklar[0]).startswith("/*"):
            return None
        sonraki = cocuklar[1] if len(cocuklar) > 1 else None
        if sonraki is not None and sonraki.start_point[0] <= cocuklar[0].end_point[0] + 1:
            return None
        return _belge_metni(cocuklar[0])

    # Birimleri bulma

    def _kapsam(self, dugum: Node, ust: dict | None, ust_duzey: bool) -> None:
        """Bir kapsamdaki (dosya, fonksiyon gövdesi) bildirimler: fonksiyonlar, sınıflar, fonksiyon değerli değişkenler."""
        for cocuk in dugum.named_children:
            self._bildirim(cocuk, cocuk, ust, ust_duzey)

    def _bildirim(self, dugum: Node, kapsayan: Node, ust: dict | None, ust_duzey: bool) -> None:
        tur = dugum.type
        if tur in _FONKSIYON_BILDIRIMLERI:
            self._fonksiyon_ekle(_metin(dugum.child_by_field_name("name")), dugum, kapsayan, ust)
        elif tur in _SINIF_BILDIRIMLERI:
            self._sinif_ekle(_metin(dugum.child_by_field_name("name")), dugum, kapsayan, ust)
        elif tur in ("lexical_declaration", "variable_declaration"):
            for bildirim in (c for c in dugum.named_children if c.type == "variable_declarator"):
                ad_dugumu, deger = bildirim.child_by_field_name("name"), bildirim.child_by_field_name("value")
                if ad_dugumu is None or ad_dugumu.type != "identifier" or deger is None:
                    continue
                # Tek bildirimli satırda belge ve aralık bütün satırı kapsar (const f = … ;)
                kap = kapsayan if len(dugum.named_children) == 1 else bildirim
                self._deger(_metin(ad_dugumu), deger, kap, ust, ust_duzey)
        elif tur == "export_statement":
            bildirim, deger = dugum.child_by_field_name("declaration"), dugum.child_by_field_name("value")
            if bildirim is not None:
                self._bildirim(bildirim, kapsayan, ust, ust_duzey)
                ad_dugumu = bildirim.child_by_field_name("name")
                if any(c.type == "default" for c in dugum.children) and ad_dugumu is not None:  # export default class X
                    self.cozucu.varsayilanlar.setdefault(self.yol, _metin(ad_dugumu))
            elif deger is not None:  # export default …
                isimsiz = "default" if deger.type in _FONKSIYON_DEGERLERI | _SINIF_DEGERLERI else ""
                ad = _metin(deger.child_by_field_name("name")) or isimsiz
                if ad:
                    self._deger(ad, deger, kapsayan, ust, ust_duzey)
                    self.cozucu.varsayilanlar.setdefault(self.yol, ad)
                elif deger.type == "identifier":  # export default Sepet;
                    self.cozucu.varsayilanlar.setdefault(self.yol, _metin(deger))
        elif tur == "expression_statement" and ust_duzey and dugum.named_children:
            ifade = dugum.named_children[0]
            if ifade.type == "assignment_expression":
                self._atama(ifade, kapsayan, ust)
            elif ifade.type == "call_expression":
                self._rota(ifade, kapsayan)

    def _rota(self, cagri: Node, kapsayan: Node) -> None:
        """router.get('/yol', ara, function ad (req, res) {…}) gibi uç kayıtları: verilen fonksiyonlar birimdir."""
        fonksiyon, argumanlar = cagri.child_by_field_name("function"), cagri.child_by_field_name("arguments")
        if fonksiyon is None or fonksiyon.type != "member_expression" or argumanlar is None:
            return
        metot = _metin(fonksiyon.child_by_field_name("property"))
        args = argumanlar.named_children
        yol = _dizgi(args[0]) if args else None
        if metot not in _HTTP_METOTLARI or yol is None:
            return
        rota = f"{_metin(fonksiyon)}('{yol}')"
        for arg in args[1:]:
            if arg.type not in _FONKSIYON_DEGERLERI:
                continue
            ad = _metin(arg.child_by_field_name("name")) or f"{metot.upper()} {yol}"
            birim = self._fonksiyon_ekle(ad, arg, kapsayan if len(args) == 2 else arg, None, imza_adi=ad, kisa_ad=ad)
            if rota not in birim["dekoratorler"]:
                birim["dekoratorler"].insert(0, rota)

    def _atama(self, atama: Node, kapsayan: Node, ust: dict | None) -> None:
        """module.exports = …, exports.f = …, module.exports.f = …"""
        sol, sag = _metin(atama.child_by_field_name("left")), atama.child_by_field_name("right")
        if sag is None:
            return
        if sol in ("module.exports", "exports"):
            if sag.type == "object":
                self._nesne(sag, onek="", ust=ust)
            elif sag.type in _FONKSIYON_DEGERLERI | _SINIF_DEGERLERI:
                ad = _metin(sag.child_by_field_name("name")) or "default"
                self._deger(ad, sag, kapsayan, ust, True)
                self.cozucu.varsayilanlar.setdefault(self.yol, ad)
            elif sag.type == "identifier":  # module.exports = Sepet;
                self.cozucu.varsayilanlar.setdefault(self.yol, _metin(sag))
            return
        eslesme = re.fullmatch(r"(?:module\.)?exports\.([A-Za-z_$][\w$]*)", sol)
        if eslesme and sag.type in _FONKSIYON_DEGERLERI | _SINIF_DEGERLERI:
            self._deger(eslesme.group(1), sag, kapsayan, ust, True)

    def _deger(self, ad: str, deger: Node, kapsayan: Node, ust: dict | None, ust_duzey: bool) -> None:
        if deger.type in _FONKSIYON_DEGERLERI:
            self._fonksiyon_ekle(ad, deger, kapsayan, ust)
        elif deger.type in _SINIF_DEGERLERI:
            self._sinif_ekle(ad, deger, kapsayan, ust)
        elif deger.type == "object" and ust_duzey and ust is None:
            self._nesne(deger, onek=f"{ad}.", ust=None)

    def _nesne(self, nesne: Node, onek: str, ust: dict | None) -> None:
        """Nesne değişmezindeki fonksiyonlar: { getir() {}, kaydet: () => {}, sil: function () {} }"""
        for oge in nesne.named_children:
            if oge.type == "method_definition":
                ad = _metin(oge.child_by_field_name("name"))
                self._fonksiyon_ekle(f"{onek}{ad}", oge, oge, ust, imza_adi=ad, onekler=_onekler(oge))
            elif oge.type == "pair":
                deger = oge.child_by_field_name("value")
                anahtar = oge.child_by_field_name("key")
                ad = _dizgi(anahtar) or _metin(anahtar)
                if deger is not None and deger.type in _FONKSIYON_DEGERLERI and re.fullmatch(r"[A-Za-z_$#][\w$]*", ad or ""):
                    self._fonksiyon_ekle(f"{onek}{ad}", deger, oge, ust, imza_adi=ad)

    def _birim(self, ad: str, tanim: Node, kapsayan: Node, ust: dict | None, tur: str, imza: str,
               kisa_ad: str | None = None) -> dict:
        tam_ad = taban = f"{ust['tam_ad']}.{ad}" if ust else ad
        sira = 2
        while any(b["tam_ad"] == tam_ad for b in self.birimler):  # aynı adlı statik ve örnek üyesi, yeniden tanım
            tam_ad, sira = f"{taban} ({sira})", sira + 1
        govde = tanim.child_by_field_name("body")
        dekoratorler = [_tek_satir(_metin(c).lstrip("@")) for c in (*tanim.named_children, *kapsayan.named_children)
                        if c.type == "decorator"]
        ilk = kapsayan  # sınıf gövdesinde metodun üstündeki @dekoratörler kardeş düğümdür; JSDoc onların üstündedir
        while ilk.prev_named_sibling is not None and ilk.prev_named_sibling.type == "decorator":
            ilk = ilk.prev_named_sibling
            dekoratorler.insert(0, _tek_satir(_metin(ilk).lstrip("@")))
        belge_yorumu = _jsdoc(ilk)
        bas = belge_yorumu.start_point[0] + 1 if belge_yorumu is not None else _satir(ilk)
        birim = {
            "id": f"{self.yol}::{tam_ad}",
            "dosya": self.yol,
            "ad": kisa_ad or ad.rsplit(".", 1)[-1],
            "tam_ad": tam_ad,
            "tur": tur,
            "imza": imza,
            "satirlar": [bas, kapsayan.end_point[0] + 1],
            "govde_satirlari": _araligi(govde) if govde is not None else _araligi(tanim),
            "dekoratorler": list(dict.fromkeys(dekoratorler)),
            "belge": _belge_metni(belge_yorumu),
        }
        self.birimler.append(birim)
        self._tanimlar.append((birim, tanim))
        return birim

    def _fonksiyon_ekle(self, ad: str, tanim: Node, kapsayan: Node, ust: dict | None,
                        imza_adi: str | None = None, onekler: list[str] | None = None, kisa_ad: str | None = None) -> dict:
        tur = "metot" if ust is not None and ust["tur"] == "sinif" else "fonksiyon"
        onek = onekler if onekler is not None else _onekler(tanim)
        birim = self._birim(ad, tanim, kapsayan, ust, tur, _imza(imza_adi or ad.rsplit(".", 1)[-1], tanim, onek), kisa_ad)
        if tur == "metot":
            ust["metotlar"].append(birim["id"])
        govde = tanim.child_by_field_name("body")
        if govde is not None and govde.type == "statement_block":
            self._kapsam(govde, birim, ust_duzey=False)
        return birim

    def _sinif_ekle(self, ad: str, tanim: Node, kapsayan: Node, ust: dict | None) -> None:
        miras = next((c for c in tanim.named_children if c.type == "class_heritage"), None)
        imza = f"class {ad}" + (f" {_tek_satir(_metin(miras), 200)}" if miras is not None else "")
        birim = self._birim(ad, tanim, kapsayan, ust, "sinif", imza)
        birim["metotlar"] = []
        govde = tanim.child_by_field_name("body")
        uyeler = govde.named_children if govde is not None else []
        getterlar = {_metin(u.child_by_field_name("name")) for u in uyeler if u.type == "method_definition" and "get" in _onekler(u)}
        for uye in uyeler:
            if uye.type == "method_definition" and uye.child_by_field_name("body") is not None:
                uye_adi = _metin(uye.child_by_field_name("name"))
                onekler = _onekler(uye)
                # get/set çifti aynı adı taşır; setter'a V8'in verdiği ad: "set toplam" (kimlikler tekil kalsın)
                kimlik_adi = f"set {uye_adi}" if "set" in onekler and uye_adi in getterlar else uye_adi
                self._fonksiyon_ekle(kimlik_adi, uye, uye, birim, imza_adi=uye_adi, onekler=onekler)
            elif uye.type in _ALANLAR:
                deger = uye.child_by_field_name("value")
                ad_dugumu = uye.child_by_field_name("property") or uye.child_by_field_name("name")
                if deger is not None and deger.type in _FONKSIYON_DEGERLERI and ad_dugumu is not None:
                    self._fonksiyon_ekle(_metin(ad_dugumu), deger, uye, birim, onekler=_onekler(uye) + _onekler(deger))

    # Bağımlılıklar (bütün dosyalar okunduktan sonra)

    def dis_modul(self, cagri: str) -> str | None:
        """Çağrı proje dışındaki bir pakete gidiyorsa paketin adı (ör. axios.get → axios, fs.readFileSync → fs)."""
        kayit = self.ad_tablosu.get(cagri.split(".")[0])
        if kayit is None or kayit["dosya"] is not None or kayit["goreli"]:
            return None
        return kayit["paket"]

    def yerel_hedef(self, cagri: str, birim: dict, tanimlar: dict[str, set[str]]) -> str | None:
        """Çağrının projedeki karşılığı (birim id'si); bulunamazsa None."""
        parcalar = cagri.split(".")
        kendi = tanimlar.get(self.yol, set())
        if parcalar[0] == "this" and len(parcalar) == 2:
            if birim["tur"] == "metot":
                sinif = birim["tam_ad"].rsplit(".", 1)[0]
                if f"{sinif}.{parcalar[1]}" in kendi:
                    return f"{self.yol}::{sinif}.{parcalar[1]}"
            return None
        if len(parcalar) == 1 and f"{birim['tam_ad']}.{parcalar[0]}" in kendi:  # iç içe tanımlı fonksiyon
            return f"{self.yol}::{birim['tam_ad']}.{parcalar[0]}"
        if ".".join(parcalar) in kendi and parcalar[0] not in self.ad_tablosu:
            return f"{self.yol}::{'.'.join(parcalar)}"
        kayit = self.ad_tablosu.get(parcalar[0])
        if kayit is None or kayit["dosya"] is None:
            return None
        hedef_dosya = kayit["dosya"]
        hedefte = tanimlar.get(hedef_dosya, set())
        adaylar = []
        if kayit["ad"] not in (None, "default"):  # { f } = require(…) / import { f } from …
            adaylar.append(".".join([kayit["ad"], *parcalar[1:]]))
        else:
            varsayilan = self.cozucu.varsayilanlar.get(hedef_dosya)
            if varsayilan:  # module.exports = Sepet / export default class Sepet
                adaylar.append(".".join([varsayilan, *parcalar[1:]]))
            if kayit["ad"] is None and len(parcalar) > 1:  # const fiyat = require(…); fiyat.f()
                adaylar.append(".".join(parcalar[1:]))
        return next((f"{hedef_dosya}::{a}" for a in adaylar if a in hedefte), None)

