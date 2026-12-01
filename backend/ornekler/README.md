# Örnek projeler

Hataları önceden bilinen küçük projeler. İki işe yarar:

1. **Sitedeki "Örnek projeyle dene"** (`secim.ornek = "blog-api"`): gerçek motor bu projeyi test eder.
2. **Değerlendirme (K7):** sistemin bilinen hataları bulup bulmadığı ve tek atış LLM ile karşılaştırması bu projelerde ölçülür.

**Önemli:** Ajana yalnızca proje klasörü (`blog-api/`) verilir. Bu README, `blog-api-referans-testler/`, `blog-api-bilinen-hatalar.json` ve `sahte-ajan/` ajana gösterilmez; yoksa cevapları görmüş olur. Proje kodunda da hataları ele veren yorum yoktur.

## otopark (JavaScript, CommonJS; Jest)

JS/TS birim ajanının geliştirme projesi (blog-api'nin JavaScript karşılığı): bir otoparkın araç giriş-çıkışı ve ücret
hesabı (`otopark/src/`). Bağımlılığı yok ama `package.json` ve kilit dosyası var; sandbox'ın kurulum aşaması da denenir.
Hatalar, JSDoc'ta yazan davranış ile kodun gerçek davranışı arasındaki farklardır. İstemler bu projeye bakılarak
ayarlanabilir; **değerlendirmede kullanılmaz** (JS değerlendirme projesi ayrı, ajan donana kadar repoya girmez).
Ajana yalnızca `otopark/` verilir; aşağıdaki tablo, referans testler, cevap anahtarı ve sahte senaryo gösterilmez.

| # | Yer | Belgelenen davranış | Gerçek davranış | Yakalayan referans testi |
|---|---|---|---|---|
| 1 | `src/tarife.js:47` | İlk 15 dakika (15 dahil) ücretsiz | Tam 15 dakikada 1 saatlik ücret (40 TL) alınıyor | `tarife.test.js` · `ucretHesapla › tam 15 dakika ücretsiz` |
| 2 | `src/abonelik.js:37` | Sonuç kuruşa yuvarlanır (45 TL yıllık abonelikte 29,25) | Tam liraya yuvarlanıyor (29) | `abonelik.test.js` · `indirimliUcret › sonuç kuruşa yuvarlanır` |
| 3 | `src/plaka.js:33` | İl kodu 01–81 | 81 (Düzce) geçersiz sayılıyor | `plaka.test.js` · `plakaGecerliMi › en büyük il kodu 81 geçerli` |
| 4 | `src/otopark.js:40` | Araç sayısı kapasiteye eşitse araç alınmaz, `false` döner | Bir araç fazla alınıyor | `otopark.test.js` · `Otopark › aracGir › dolu otoparka araç alınmaz` |
| 5 | `src/otopark.js:57` | Çıkışta plaka girişteki gibi tek biçime getirilir | Düzeltilmeden aranıyor; `"34 abc 123"` ile giren araç çıkamıyor ("Araç bulunamadı") | `otopark.test.js` · `Otopark › aracCik › çıkışta plaka girişteki gibi düzeltilir` |

- **Referans testler** (`otopark-referans-testler/`, Jest): 56 test, 51 geçti, **5 kaldı**. Hatalar düzeltilmiş kopyada
  56/56. Kapsama: satır %98,7, dal %94,5. Kapsanmayanlar bilerek bırakıldı: `aracGir`'deki `return false` (hata 4
  yüzünden bu satıra ancak içeride kapasiteden fazla araç varken ulaşılır) ve iki varsayılan parametre (`zaman = new Date()`).
- **Cevap anahtarı** `otopark-bilinen-hatalar.json` (blog-api'dekiyle aynı alanlar): `ajan_dene.py` yakalananları sayar.
- **Sahte ajan** `sahte-ajan/otopark/`: Jest testleriyle akışın tamamı (hızlı düzeltmeler, hile denetimi, `test.each`,
  Olası Hata). Beklenen: 4 tur, 48 test, 5 Olası Hata, bilinen 5 hatanın 5'i. Site şimdilik yalnızca blog-api'yi
  gösterir; otopark API'den denenir (`"ornek": "otopark"`).

```
python araclar/sandbox_dene.py ornekler/otopark ornekler/otopark-referans-testler --geri-bildirim
python araclar/ajan_dene.py ornekler/otopark --sahte
```

## blog-api (Python, FastAPI)

Yazılar ve kullanıcılar bellekte tutulan küçük bir blog servisi. Hatalar, fonksiyonların belge metninde (docstring) yazan davranış ile kodun gerçek davranışı arasındaki farklardır. Ajan da "beklenen davranışı" buradan çıkarmak zorunda: tezdeki "oracle sorunu".

### Bilinen hatalar

| # | Yer | Belgelenen davranış | Gerçek davranış | Yakalayan referans testi |
|---|---|---|---|---|
| 1 | `app/posts.py:27` | Yalnızca boşluktan oluşan başlık 400 döner | `"   "` kabul ediliyor, 201 dönüyor (`strip()` yok) | `test_posts.py::test_bosluktan_olusan_baslik_reddedilir` |
| 2 | `app/posts.py:32` | Her yazıya benzersiz kimlik verilir | Kimlik `len(db) + 1`; bir yazı silinince aynı kimlik tekrar veriliyor | `test_posts.py::test_silmeden_sonra_kimlikler_benzersiz_kalir` |
| 3 | `app/pagination.py:16` | Son sayfadan büyük sayfa ValueError fırlatır | Sessizce boş liste dönüyor; bu yüzden `list_posts`'taki 400 yolu hiç çalışmıyor | `test_pagination.py::test_son_sayfadan_sonrasi_hata_verir` |
| 4 | `app/core/security.py:16` | `verify_password` hata fırlatmaz, False döner | 8 karakterden kısa şifrede ValueError fırlatıyor | `test_security.py::test_kisa_sifre_dogrulamada_false_doner` |
| 5 | `app/utils/slug.py:11` | Türkçe harfler Latin karşılıklarına döner (`"Çay Saati"` → `"cay-saati"`) | Türkçe harfler siliniyor (`"ay-saati"`) | `test_slug.py::test_turkce_harfler_latin_karsiliklarina_doner` |
| 6 | `app/core/config.py:15` | `PAGE_SIZE` sayı değilse ya da 1'den küçükse varsayılan (10) | Sayı değilse ValueError, `0` ya da negatifse o değer dönüyor | `test_config.py::test_sayi_olmayan_deger_varsayilana_doner` |

Satır numaraları hatanın görüldüğü satırdır. Kod değişirse bu tablo da güncellenir.

### Referans testler (`blog-api-referans-testler/`)

Elle yazılmış, sonucu bilinen testler. Sandbox'ın doğru çalıştığını göstermek ve ileride ajanın testleriyle karşılaştırmak için:

```
python araclar/sandbox_dene.py ornekler/blog-api ornekler/blog-api-referans-testler
```

Beklenen sonuç: 31 test, 25 geçti, **6 kaldı** (yukarıdaki 6 hata). Kapsama: satır %96,7, dal %90,6.
Kapsanmayan satırlar bilerek bırakıldı (ör. `is_debug`, uzun içerikli `ozet`); ajanın tamamlaması beklenen yerler.

### Bilinen hata listesi ve sahte ajan

- `blog-api-bilinen-hatalar.json`: yukarıdaki tablonun makine okunur hâli. `araclar/ajan_dene.py` çalıştırma sonunda ajanın Olası Hatalarını bununla karşılaştırır ("6 hatadan 4'ü yakalandı"; K7). Kod değişirse tabloyla birlikte güncellenir.
- `sahte-ajan/blog-api/`: önceden yazılmış ajan yanıtları. Birim ajanının akışını API anahtarı olmadan dener: `python araclar/ajan_dene.py ornekler/blog-api --sahte`. Gerçek bir dil modeli değildir; ayrıntı klasördeki README'de.

### Henüz olmayanlar

Sitedeki örnek rapordaki (frontend mock) JavaScript ve arayüz hataları bu projede henüz yok. Arayüz testi (Faz 5) için projeye basit bir web arayüzü eklenince onlar da eklenecek.
