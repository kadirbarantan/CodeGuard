# Sahte ajan senaryosu: otopark (JavaScript, Jest)

Gerçek bir dil modeli değildir. Ajanın yanıtları önceden yazılmıştır; JS birim ajanının akışını **API anahtarı ve
kota harcamadan** denemek içindir (blog-api senaryosunun JS karşılığı):

```
python araclar/ajan_dene.py ornekler/otopark --sahte
```

Denenenler: plan → Jest testleri → sandbox (`codeguard-sandbox-js:2`) → geri bildirim (istanbul'un dal ayrıntısıyla)
→ Olası Hata işaretleme → son 3 kez çalıştırma. Bilerek konan sorunlar:

- `tur1/plaka.test.js`: sözdizimi hatası (eksik parantez) → Test Yazıcı içinde hızlı düzeltme (`tur1-sozdizimi/`).
- `tur1/otopark.test.js`: olmayan bir modülü (`../src/otoparklar`) içe aktarıyor → Jest dosyayı yükleyemez →
  hızlı düzeltme (`tur1-toplama/`).
- `tur1/abonelik.test.js`: `expect`'siz bir test → hile denetimi reddeder.
- `tur1/tarife.test.js`: `test.each` tablosunda 15 dakika satırı kalır (bütün tablo tek test sayılır).
- `tur2/`: tablo bölünür (`duzeltilenler.json` → `fixed_tests`, gerekçeli düzeltme), kalan testler Olası Hata olarak
  işaretlenir (`olasi_hatalar.json`), kapsanmayan dallar için testler eklenir. `olasi_hatalar.json`'daki test adları
  bilerek farklı biçimlerde yazıldı (tam ad, yalnızca başlık, `>` ayracı, dosya yollu anahtar, Jest'in boşluklu tam adı);
  hepsi doğru teste bağlanmalı.

Beklenen sonuç: 4 tur, 48 test (43 geçti, 5 Olası Hata), bilinen 5 hatanın 5'i yakalanır, kapsama ~%99.
Tek atışta (`--tek-atis`) sözdizimi hatalı dosya kaydedilmez, yüklenemeyen dosya düzeltilmez ve hiçbir hata
Olası Hata olarak işaretlenmez.

`icgoru.json`: İçgörü Ajanı'nın yanıtı (Kod Yorumu ve testlerin ulaşamadığı yerler); site gerçek motorla ve
`AJAN_LLM=sahte` ile çalışırken kullanılır.
