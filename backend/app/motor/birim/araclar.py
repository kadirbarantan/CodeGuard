"""Birim alt grafındaki ajanların araçları (function calling; K9).

K9'daki araç listesinin karşılıkları:
- get_code_map → Planlayıcı haritayı istemin içinde görür (ayrı istek harcamamak için).
- get_source   → `get_source`: Test Yazıcı bir ya da birkaç birimin kaynağını ister (K4 "Uygula").
- write_test   → `write_tests`: bütün dosyalar ve Olası Hata işaretleri tek çağrıda.
- run_tests    → Doğrulayıcı düğümü çalıştırır; ajan değil (doğrulama deterministik olmalı, K9).

Ücretsiz katmanda istek sayısı sınırlı olduğu için araçlar az sayıda çağrıyla iş görecek şekilde tasarlandı:
birden fazla birim tek get_source çağrısında, bütün dosyalar tek write_tests çağrısında.

Araçlar dile göre seçilir (plan_araci, kaynak_araci, yazma_araci): JS/TS sürümlerinde yalnızca örnekler ve yol
kuralı değişir (tests/<ad>.test.js, test adı "describe › test"). Python sürümleri aşağıdaki sabitlerdir.
"""
from __future__ import annotations

import copy

from app.motor.llm import Arac

PLAN_ARACI = Arac(
    ad="save_plan",
    aciklama="Test planını kaydeder. Her test edilebilir birim için öncelik ve senaryolar.",
    parametreler={
        "type": "object",
        "properties": {
            "units": {
                "type": "array",
                "description": "Test edilecek birimler, önce en önemlileri.",
                "items": {
                    "type": "object",
                    "properties": {
                        "unit": {"type": "string", "description": "Birim kimliği, haritadaki gibi: app/posts.py::create_post"},
                        "priority": {"type": "integer", "description": "1 en önemli, 3 en az önemli"},
                        "scenarios": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Kısa senaryolar: olağan durum, sınır değerler, her dal ve her hata yolu.",
                        },
                    },
                    "required": ["unit", "scenarios"],
                },
            },
            "order_note": {"type": "string", "description": "Test sırasının tek cümlelik gerekçesi (Türkçe)."},
            "setup_note": {
                "type": "string",
                "description": "Testlerin ortak hazırlığı: paylaşılan durum nasıl temizlenir, hangi taklitler (mock) gerekir.",
            },
        },
        "required": ["units"],
    },
)

KAYNAK_ARACI = Arac(
    ad="get_source",
    aciklama=("Projedeki birimlerin (fonksiyon, metot, sınıf) ya da dosyaların satır numaralı kaynak kodunu verir. "
              "İstemde kaynağı zaten verilmiş birimler için çağırma. Birden fazlasını tek çağrıda iste."),
    parametreler={
        "type": "object",
        "properties": {
            "unit_ids": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Birim kimlikleri (ör. app/posts.py::create_post, app/models/post.py::Post) ya da dosya yolları (ör. app/posts.py)",
            }
        },
        "required": ["unit_ids"],
    },
)

YAZMA_ARACI = Arac(
    ad="write_tests",
    aciklama=(
        "Test dosyalarını tests/ klasörüne kaydeder. Değiştirdiğin her dosyanın TAM içeriğini gönder; göndermediğin "
        "dosyalar olduğu gibi kalır, içeriği boş gönderilen dosya silinir. Kalan bir testin nedeni kodun belgelenen "
        "davranıştan sapmasıysa testi değiştirme, suspected_bugs ile Olası Hata olarak bildir."
    ),
    parametreler={
        "type": "object",
        "properties": {
            "files": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "tests/test_<modül>.py ya da tests/conftest.py"},
                        "content": {"type": "string", "description": "Dosyanın tam içeriği (pytest)."},
                    },
                    "required": ["path", "content"],
                },
            },
            "suspected_bugs": {
                "type": "array",
                "description": "Kodun hatalı olduğunu düşündüğün için kalan testler (Olası Hata).",
                "items": {
                    "type": "object",
                    "properties": {
                        "test": {"type": "string", "description": "Test fonksiyonunun adı, ör. test_bos_baslik_reddedilir"},
                        "unit": {"type": "string", "description": "Hatalı olduğunu düşündüğün birim, ör. app/posts.py::create_post"},
                        "line": {"type": "integer", "description": "Hatanın görüldüğü kaynak satırı"},
                        "title": {"type": "string", "description": "Kısa başlık (Türkçe)"},
                        "reason": {
                            "type": "string",
                            "description": "İki kısa cümle (Türkçe): belge ne söylüyor, test ne gözledi.",
                        },
                    },
                    "required": ["test", "unit", "reason"],
                },
            },
            "retracted_bugs": {
                "type": "array",
                "description": "Daha önce Olası Hata olarak işaretlediğin ama testin kendisi yanlış çıktığı için geri çektiğin testler.",
                "items": {
                    "type": "object",
                    "properties": {
                        "test": {"type": "string", "description": "Test fonksiyonunun adı"},
                        "reason": {"type": "string", "description": "Testin neden yanlış olduğu (Türkçe, bir cümle)"},
                    },
                    "required": ["test", "reason"],
                },
            },
            "fixed_tests": {
                "type": "array",
                "description": (
                    "Önceki turda kalan ve testin KENDİ hatası yüzünden değiştirdiğin testler (yanlış içe aktarma, yanlış çağrı, "
                    "eksik hazırlık). Gerekçesi yazılmayan değişiklikler geri alınır. Beklentiyi kodun davranışına uydurmak gerekçe sayılmaz."
                ),
                "items": {
                    "type": "object",
                    "properties": {
                        "test": {"type": "string", "description": "Test fonksiyonunun adı"},
                        "reason": {"type": "string", "description": "Testin neden yanlış olduğu (Türkçe, bir cümle)"},
                    },
                    "required": ["test", "reason"],
                },
            },
            "notes": {"type": "string", "description": "Bu turda ne yaptığın, bir iki cümle (Türkçe)."},
        },
        "required": ["files"],
    },
)


# ── JavaScript / TypeScript (Jest) ────────────────────────────────────────
# Örnekler bilerek soyut (<dosya>, <fonksiyon>): değerlendirme projelerine benzeyen somut adlar K7'yi şişirir.

_JS_BIRIM = "Birim kimliği, haritadaki gibi: src/<dosya>.js::<fonksiyon> (metot için src/<dosya>.js::<Sınıf>.<metot>)"
_JS_TEST = "Testin tam adı: describe başlıkları ve test başlığı \" › \" ile, ör. <Sınıf> › <metot> › boş girdide hata verir"


def _js(arac: Arac, degisiklikler: dict[tuple[str, ...], str], aciklama: str | None = None) -> Arac:
    """Python aracının kopyası; verilen JSON Schema yollarındaki açıklamalar değişir."""
    parametreler = copy.deepcopy(arac.parametreler)
    for yol, metin in degisiklikler.items():
        dugum = parametreler
        for anahtar in yol:
            dugum = dugum[anahtar]
        dugum["description"] = metin
    return Arac(ad=arac.ad, aciklama=aciklama or arac.aciklama, parametreler=parametreler)


PLAN_ARACI_JS = _js(PLAN_ARACI, {("properties", "units", "items", "properties", "unit"): _JS_BIRIM})
KAYNAK_ARACI_JS = _js(KAYNAK_ARACI, {
    ("properties", "unit_ids"): "Birim kimlikleri (ör. src/<dosya>.js::<fonksiyon>, src/<dosya>.js::<Sınıf>) ya da dosya "
                                "yolları (ör. src/<dosya>.js)",
})
YAZMA_ARACI_JS = _js(YAZMA_ARACI, {
    ("properties", "files", "items", "properties", "path"):
        "tests/<dosya>.test.js (TypeScript projede tests/<dosya>.test.ts)",
    ("properties", "files", "items", "properties", "content"): "Dosyanın tam içeriği (Jest).",
    ("properties", "suspected_bugs", "items", "properties", "test"): _JS_TEST,
    ("properties", "suspected_bugs", "items", "properties", "unit"):
        "Hatalı olduğunu düşündüğün birim, ör. src/<dosya>.js::<fonksiyon>",
    ("properties", "retracted_bugs", "items", "properties", "test"): _JS_TEST,
    ("properties", "fixed_tests", "items", "properties", "test"): _JS_TEST,
})



# ── C# (xUnit) ────────────────────────────────────────────────────────────

_CS_BIRIM = "Birim kimliği, haritadaki gibi: <Dosya>.cs::<Sınıf>.<Metot> (ad alanı olmadan)"
_CS_TEST = "Testin tam adı: test sınıfı ve metot noktayla, ör. <Sınıf>Tests.<Metot>_BosGirdide_HataVerir"

PLAN_ARACI_CS = _js(PLAN_ARACI, {("properties", "units", "items", "properties", "unit"): _CS_BIRIM})
KAYNAK_ARACI_CS = _js(KAYNAK_ARACI, {
    ("properties", "unit_ids"): "Birim kimlikleri (ör. <Dosya>.cs::<Sınıf>.<Metot>, <Dosya>.cs::<Sınıf>) ya da dosya "
                                "yolları (ör. <Klasör>/<Dosya>.cs)",
})
YAZMA_ARACI_CS = _js(YAZMA_ARACI, {
    ("properties", "files", "items", "properties", "path"): "tests/<Dosya>Tests.cs",
    ("properties", "files", "items", "properties", "content"): "Dosyanın tam içeriği (C#, xUnit).",
    ("properties", "suspected_bugs", "items", "properties", "test"): _CS_TEST,
    ("properties", "suspected_bugs", "items", "properties", "unit"):
        "Hatalı olduğunu düşündüğün birim, ör. <Dosya>.cs::<Sınıf>.<Metot>",
    ("properties", "retracted_bugs", "items", "properties", "test"): _CS_TEST,
    ("properties", "fixed_tests", "items", "properties", "test"): _CS_TEST,
})



# ── PHP (PHPUnit) ─────────────────────────────────────────────────────────

_PHP_BIRIM = "Birim kimliği, haritadaki gibi: <klasör>/<Dosya>.php::<Sınıf>.<metot> ya da fonksiyon için <klasör>/<dosya>.php::<fonksiyon>"
_PHP_TEST = "Testin tam adı: test sınıfı ve metot, PHPUnit'teki gibi, ör. <Sınıf>Test::test<Metot>BosGirdideHataVerir"

PLAN_ARACI_PHP = _js(PLAN_ARACI, {("properties", "units", "items", "properties", "unit"): _PHP_BIRIM})
KAYNAK_ARACI_PHP = _js(KAYNAK_ARACI, {
    ("properties", "unit_ids"): "Birim kimlikleri (ör. <klasör>/<Dosya>.php::<Sınıf>.<metot>, <klasör>/<Dosya>.php::<Sınıf>) "
                                "ya da dosya yolları (ör. <klasör>/<Dosya>.php)",
})
YAZMA_ARACI_PHP = _js(YAZMA_ARACI, {
    ("properties", "files", "items", "properties", "path"): "tests/<Dosya>Test.php",
    ("properties", "files", "items", "properties", "content"): "Dosyanın tam içeriği (PHP, PHPUnit).",
    ("properties", "suspected_bugs", "items", "properties", "test"): _PHP_TEST,
    ("properties", "suspected_bugs", "items", "properties", "unit"):
        "Hatalı olduğunu düşündüğün birim, ör. <klasör>/<Dosya>.php::<Sınıf>.<metot>",
    ("properties", "retracted_bugs", "items", "properties", "test"): _PHP_TEST,
    ("properties", "fixed_tests", "items", "properties", "test"): _PHP_TEST,
})


def plan_araci(dil: str = "python") -> Arac:
    return {"js": PLAN_ARACI_JS, "csharp": PLAN_ARACI_CS, "php": PLAN_ARACI_PHP}.get(dil, PLAN_ARACI)


def kaynak_araci(dil: str = "python") -> Arac:
    return {"js": KAYNAK_ARACI_JS, "csharp": KAYNAK_ARACI_CS, "php": KAYNAK_ARACI_PHP}.get(dil, KAYNAK_ARACI)


def yazma_araci(dil: str = "python") -> Arac:
    return {"js": YAZMA_ARACI_JS, "csharp": YAZMA_ARACI_CS, "php": YAZMA_ARACI_PHP}.get(dil, YAZMA_ARACI)
