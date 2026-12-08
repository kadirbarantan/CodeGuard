# Sahte ajan senaryosu: stok-takip (C#, xUnit)

Gerçek bir dil modeli değildir. Ajanın yanıtları önceden yazılmıştır; C# birim ajanının akışını **API anahtarı ve
kota harcamadan** denemek içindir (otopark senaryosunun C# karşılığı):

```
python araclar/ajan_dene.py ornekler/stok-takip --sahte
```

Denenenler: plan → xUnit testleri → sandbox (`codeguard-sandbox-csharp:2`: derleme + test) → geri bildirim →
Olası Hata işaretleme → son 3 kez çalıştırma. Bilerek konan sorunlar:

- `tur1/BarkodTests.cs`: sözdizimi hatası (eksik parantez) → Test Yazıcı içinde hızlı düzeltme (`tur1-sozdizimi/`).
- `tur1/DepoTests.cs`: olmayan bir metodu (`Depo.Sil`) çağırıyor → derlenmez, sandbox dosyayı dışarıda bırakır
  (toplama hatası) → hızlı düzeltme (`tur1-toplama/`).
- `tur1/FiyatHesaplayiciTests.cs`: Assert'siz bir test → hile denetimi reddeder.
- `tur1/IndirimKuraliTests.cs`: `[Theory]` tablosunda 50 adet satırı kalır (bütün tablo tek test sayılır).
- `tur2/`: tablo bölünür (`duzeltilenler.json` → `fixed_tests`; beklenti uyuşmazlığıyla kalan test, aynı dosyada
  Olası Hata işaretlendiği için kabul edilir, belge 44), kalan testler Olası Hata olarak işaretlenir
  (`olasi_hatalar.json`), kapsanmayan dallar için testler eklenir. `olasi_hatalar.json`'daki test ve birim adları
  bilerek farklı biçimlerde yazıldı (tam ad, ad alanlı ad, dosya yollu anahtar, yalnızca metot, `::` ayracı); hepsi
  doğru teste bağlanmalı.

Beklenen sonuç: 5 Olası Hata, bilinen 5 hatanın 5'i yakalanır, kapsama ~%100.
Tek atışta (`--tek-atis`) sözdizimi hatalı dosya kaydedilmez, derlenmeyen dosya düzeltilmez ve hiçbir hata Olası
Hata olarak işaretlenmez.
