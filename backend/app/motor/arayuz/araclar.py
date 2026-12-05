"""UI ajanlarının araçları (function calling; K9, belge 36).

Birimdeki araçlarla aynı adlar kullanılır (save_plan, write_tests): sahte senaryo okuyucusu
(app/motor/birim/sahte_senaryo.py) ve gercek_motor'un sahte model kurulumu Arayüz'de de aynen çalışır.

- save_plan   → UI Planlayıcı: Sayfa Haritası'ndan kullanıcı akışları.
- write_tests → UI Test Yazıcı: bütün test dosyaları, Olası Hata işaretleri ve düzeltme gerekçeleri tek çağrıda.
- Testleri çalıştırmak UI Doğrulayıcı'nın işi; ajan değil (doğrulama deterministik, K9).
"""
from __future__ import annotations

from app.motor.llm import Arac

PLAN_ARACI = Arac(
    ad="save_plan",
    aciklama="Arayüz test planını kaydeder: sitenin kullanıcı akışları, önce en önemlileri.",
    parametreler={
        "type": "object",
        "properties": {
            "flows": {
                "type": "array",
                "description": "Kullanıcı akışları (ör. kayıt olma, giriş yapma, bir kaydı ekleme ve silme, filtreleme, form gönderme).",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string", "description": "Akışın kısa Türkçe adı, ör. \"Kayıt olma\""},
                        "page": {"type": "string", "description": "Akışın geçtiği ana sayfanın yolu, haritadaki gibi: /kayit.html"},
                        "priority": {"type": "integer", "description": "1 en önemli, 3 en az önemli"},
                        "steps": {"type": "array", "items": {"type": "string"},
                                  "description": "Kısa adımlar: hangi öğeye ne yapılır (haritadaki rol ve adla)."},
                        "checks": {"type": "array", "items": {"type": "string"},
                                   "description": "Denetlenecek beklentiler; her biri sayfada yazan bir metne dayanır "
                                                  "(etiket, ipucu, düğme adı, başlık, sayaç). Olağan durum ve hatalı giriş ayrı."},
                    },
                    "required": ["name", "page", "steps", "checks"],
                },
            },
            "setup_note": {"type": "string",
                           "description": "Akışların ortak hazırlığı (ör. önce kayıt olup giriş yapmak gerekir), bir iki cümle."},
        },
        "required": ["flows"],
    },
)

YAZMA_ARACI = Arac(
    ad="write_tests",
    aciklama=(
        "Playwright test dosyalarını tests/ klasörüne kaydeder. Değiştirdiğin her dosyanın TAM içeriğini gönder; "
        "göndermediğin dosyalar olduğu gibi kalır, içeriği boş gönderilen dosya silinir. Kalan bir testin nedeni sitenin "
        "sayfada yazan davranıştan sapmasıysa testi değiştirme, suspected_bugs ile Olası Hata olarak bildir."
    ),
    parametreler={
        "type": "object",
        "properties": {
            "files": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "tests/test_<konu>.py ya da tests/conftest.py"},
                        "content": {"type": "string", "description": "Dosyanın tam içeriği (pytest + Playwright, senkron API)."},
                    },
                    "required": ["path", "content"],
                },
            },
            "suspected_bugs": {
                "type": "array",
                "description": "Sitenin hatalı olduğunu düşündüğün için kalan testler (Olası Hata).",
                "items": {
                    "type": "object",
                    "properties": {
                        "test": {"type": "string", "description": "Test fonksiyonunun adı, ör. test_kisa_sifre_reddedilir"},
                        "flow": {"type": "string", "description": "Akışın adı, plandaki gibi"},
                        "page": {"type": "string", "description": "Hatanın görüldüğü sayfanın yolu, ör. /kayit.html"},
                        "title": {"type": "string", "description": "Kısa başlık (Türkçe), kullanıcının gördüğü sorun"},
                        "reason": {"type": "string",
                                   "description": "İki kısa cümle (Türkçe): sayfa ne söylüyor, test ne gözledi."},
                        "page_text": {"type": "string",
                                      "description": "Beklentinin dayandığı, sayfada AYNEN yazan metin (etiket, ipucu, düğme ya da bağlantı adı), "
                                                     "ör. \"En az 8 karakter olmalı.\" ya da \"İletişim\". Sayfada yazmayan bir kural Olası Hata olamaz."},
                    },
                    "required": ["test", "page", "reason", "page_text"],
                },
            },
            "retracted_bugs": {
                "type": "array",
                "description": "Daha önce Olası Hata olarak işaretlediğin ama testin kendisi yanlış çıktığı için geri çektiğin testler.",
                "items": {
                    "type": "object",
                    "properties": {"test": {"type": "string"}, "reason": {"type": "string", "description": "Bir cümle (Türkçe)"}},
                    "required": ["test", "reason"],
                },
            },
            "fixed_tests": {
                "type": "array",
                "description": (
                    "Önceki turda kalan ve testin KENDİ hatası yüzünden değiştirdiğin testler (yanlış bulucu, eksik hazırlık, "
                    "yanlış sayfa). Gerekçesi yazılmayan değişiklikler geri alınır. Beklentiyi sitenin davranışına uydurmak gerekçe sayılmaz."
                ),
                "items": {
                    "type": "object",
                    "properties": {"test": {"type": "string"}, "reason": {"type": "string", "description": "Bir cümle (Türkçe)"}},
                    "required": ["test", "reason"],
                },
            },
            "notes": {"type": "string", "description": "Bu turda ne yaptığın, bir iki cümle (Türkçe)."},
        },
        "required": ["files"],
    },
)
