# Arayüz testinin sahte senaryosu (geliştirme sitesi: gorev-panosu)

Anahtarsız deneme içindir (`backend/.env`: `MOTOR=gercek`, `AJAN_LLM=sahte`). UI Planlayıcı ve UI Test Yazıcı'nın
yanıtları bu klasörden okunur (biçim: `app/motor/birim/sahte_senaryo.py`); Keşif ve UI Doğrulayıcı gerçektir
(Playwright kapsayıcısı). Yalnızca `ornekler/gorev-panosu` sitesiyle anlamlıdır:

    python -m http.server 8080 --directory ornekler/gorev-panosu

- `plan.json`: UI Planlayıcı'nın akışları (`save_plan`).
- `tur1/`: ilk testler (18 test; 4'ü bilinen hatalar yüzünden kalır).
- `tur2/`: kalan 4 test ve yeni gezinme testi Olası Hata olarak işaretlenir (`olasi_hatalar.json`); kapsanmayan
  öğeler için testler eklenir. Beklenen sonuç: 5 bilinen hatanın 5'i, etkileşim kapsamı %100'e yakın, 2 tur.
