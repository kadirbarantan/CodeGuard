"""Gerçek test motoru (Faz 3–4).

- sandbox.py: testleri ağı kapalı Docker kapsayıcılarında çalıştırır (K5).
- llm.py: dil modeli katmanı (Gemini ya da sahte model; sınırlar, yeniden deneme, token tavanı).
- birim/: birim ajanı, LangGraph ile Planlayıcı → Test Yazıcı → Doğrulayıcı döngüsü (K6, K9).
- gercek_motor.py: sitenin "Testi Başlat"ını birim ajanına bağlar; sahte motorla aynı `calistir(run_id)` (belge 27).
- icgoru.py: İçgörü Ajanı; tek istekle Kod Yorumu (proje, dosya, birim açıklamaları, risk gerekçeleri) ve içgörüler (belge 28).
- rapor.py: ajanın sonucunu sitenin rapor biçimine çevirir (İçgörü Ajanı yanıt veremezse deterministik içerikle).

Hangi motorun çalışacağı .env'deki MOTOR ile seçilir: sahte (varsayılan) ya da gercek.
"""
