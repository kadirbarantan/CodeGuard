# Sahte ajan senaryosu: kargo-takip (PHP, PHPUnit)

Gerçek bir dil modeli değildir. Ajanın yanıtları önceden yazılmıştır; PHP birim ajanının akışını **API anahtarı ve
kota harcamadan** denemek içindir (otopark ve stok-takip senaryolarının PHP karşılığı):

```
python araclar/ajan_dene.py ornekler/kargo-takip --sahte
```

Denenenler: plan → PHPUnit testleri → sandbox (`codeguard-sandbox-php:1`) → geri bildirim → Olası Hata işaretleme →
son 3 kez çalıştırma. Bilerek konan sorunlar:

- `tur1/DesiTest.php`: sözdizimi hatası (eksik noktalı virgül) → Test Yazıcı içinde hızlı düzeltme (`tur1-sozdizimi/`).
- `tur1/GonderiTest.php`: `TestCase` yanlış yazılmış (`TestCas`) → dosya yüklenemez, sandbox dışarıda bırakır
  (toplama hatası) → hızlı düzeltme (`tur1-toplama/`).
- `tur1/UcretTarifesiTest.php`: doğrulamasız bir test → hile denetimi reddeder; data provider'da 2,5 desi durumu
  kalır (bütün tablo tek test sayılır).
- `tur2/`: tablo bölünür (`duzeltilenler.json` → `fixed_tests`; beklenti uyuşmazlığıyla kalan test, aynı dosyada
  Olası Hata işaretlendiği için kabul edilir, belge 44), kalan testler Olası Hata olarak işaretlenir
  (`olasi_hatalar.json`; test ve birim adları bilerek farklı biçimlerde: `Sınıf::metot`, dosya yollu anahtar,
  ad alanlı ad, `Sınıf.metot`, yalnızca metot; birimde `Sınıf::metot` ve ad alanlı fonksiyon), kapsanmayan dallar
  için testler eklenir.

Beklenen sonuç: 5 Olası Hata, bilinen 5 hatanın 5'i yakalanır, satır kapsaması %100 (dal ölçülmez).
