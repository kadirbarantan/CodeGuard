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

## stok-takip (C#, .NET 8; xUnit)

C# birim ajanının geliştirme (ayarlama) projesi; değerlendirmede kullanılmaz. `.csproj` + 5 sınıf, davranışlar `///` belgelerinde.

### Bilinen hatalar
| # | Yer | Hata |
|---|---|---|
| 1 | `Barkod.cs:23` `Barkod.GecerliMi` | Kontrol basamağı 0 olan geçerli barkod reddediliyor (mod 10 alınmıyor). |
| 2 | `Depo.cs:34` `Depo.Dus` | Stoğun tamamı düşülemiyor (`>=` yerine `>`). |
| 3 | `FiyatHesaplayici.cs:16` `KdvDahil` | Yarım kuruş çifte yuvarlanıyor (0,625 → 0,62). |
| 4 | `IndirimKurali.cs:14` `IndirimYuzdesi` | Tam 50 adette %10 yerine %5. |
| 5 | `SonKullanma.cs:7` `SatilabilirMi` | Son kullanma günü satılamıyor. |

Makine okunur hâli `stok-takip-bilinen-hatalar.json`. Referans testler (`stok-takip-referans-testler/`, xUnit): yalnızca bu 5 hatanın testleri kalmalı.

```
python araclar/sandbox_dene.py ornekler/stok-takip ornekler/stok-takip-referans-testler --dil csharp
```

## kargo-takip (PHP 8.2+, Composer / PSR-4; PHPUnit)

PHP birim ajanının geliştirme (ayarlama) projesi; değerlendirmede kullanılmaz. `composer.json` (dış paket yok, PSR-4 + `autoload.files`), 4 sınıf ve bir fonksiyon dosyası; davranışlar PHPDoc (`/** */`) belgelerinde.

### Bilinen hatalar
| # | Yer | Hata |
|---|---|---|
| 1 | `src/Desi.php:22` `Desi::hesapla` | Desi yukarı değil en yakına yuvarlanıyor (2,1 → 2). |
| 2 | `src/UcretTarifesi.php:31` `UcretTarifesi::ucret` | Başlamış desi sayılmıyor (2,5 desi: 79 yerine 67 TL). |
| 3 | `src/TakipNumarasi.php:16` `TakipNumarasi::gecerliMi` | Küçük harfli "tr" öneki geçersiz sayılıyor. |
| 4 | `src/Gonderi.php:50` `Gonderi::iptal` | Dağıtımdaki gönderi iptal edilebiliyor. |
| 5 | `src/fonksiyonlar.php:23` `teslimTarihi()` | Cumartesi iş günü sayılıyor. |

Makine okunur hâli `kargo-takip-bilinen-hatalar.json` (birim adları `src/Desi.php::Desi.hesapla`, fonksiyon `src/fonksiyonlar.php::teslimTarihi`). Referans testler (`kargo-takip-referans-testler/`, PHPUnit): 25 test, yalnızca bu 5 hatanın testleri kalmalı; kapsama satır %100 (dal ölçülmez).

```
python araclar/sandbox_dene.py ornekler/kargo-takip ornekler/kargo-takip-referans-testler --dil php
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

Sitedeki örnek rapordaki (frontend mock) JavaScript hataları bu projede yok. Arayüz testi (Faz 5) için ayrı bir geliştirme sitesi eklendi: aşağıdaki gorev-panosu.

## gorev-panosu (statik HTML + JavaScript; Arayüz testi, belge 33)

Arayüz (E2E) ajanının geliştirme sitesi: blog-api'nin arayüzdeki karşılığı. Kayıt, giriş, görev ekleme / tamamlama /
silme / filtreleme ve iletişim formu. Sunucu tarafı yok; veriler tarayıcının yerel deposunda. Ajanın istemleri bu
siteye bakılarak ayarlanabilir; **değerlendirmede kullanılmaz** (değerlendirme sitesi ayrı, ajan donana kadar repoya girmez).

Açmak için (backend klasöründe): `python -m http.server 8080 --directory ornekler/gorev-panosu` → http://localhost:8080

Hatalar, sayfada yazan davranış (etiket, ipucu, düğme ya da yazı) ile sitenin gerçek davranışı arasındaki farklardır:
arayüzde "kahin" sayfanın kendi metnidir. Kodda hataları ele veren yorum yok.

| # | Sayfa · akış | Sayfada yazan | Gerçek davranış | Yer | Yakalayan referans testi |
|---|---|---|---|---|---|
| 1 | `/kayit.html` · Kayıt olma | Şifre "En az 8 karakter olmalı." | 6–7 karakterlik şifre kabul ediliyor | `kayit.js:12` | `test_kayit.py::test_sekiz_karakterden_kisa_sifre_reddedilir` |
| 2 | `/gorevler.html` · Görev tamamlama | "N görev kaldı" | Tamamlananlar da sayılıyor (2 görevden 1'i bitince "2 görev kaldı") | `gorevler.js:20` | `test_gorevler.py::test_kalan_sayisi_yalnizca_tamamlanmamislari_sayar` |
| 3 | `/gorevler.html` · Filtreleme | "Tamamlanan" filtresi | Tamamlanmamış görevleri gösteriyor | `gorevler.js:29` | `test_gorevler.py::test_tamamlanan_filtresi_yalnizca_tamamlananlari_gosterir` |
| 4 | `/` · Gezinme | Menüde "İletişim" | `iletisim.htm`'e gidiyor (404); diğer sayfaların menüsü doğru | `index.html:16` | `test_gezinme.py::test_ana_sayfadan_iletisim` |
| 5 | `/iletisim.html` · Form gönderme | "Mesaj *" ve "* ile işaretli alanlar zorunludur." | Boş mesaj gönderiliyor, teşekkür yazısı çıkıyor | `iletisim.js:17` | `test_iletisim.py::test_bos_mesaj_reddedilir` |

- **#4 Keşif'te de görünür:** Sayfa Haritası'nda kırık bağlantı olarak (`/iletisim.htm`, HTTP 404, bağlantı veren `/`).
- **Referans testler** (`gorev-panosu-referans-testler/`, pytest + Playwright): 27 test, 22 geçti, **5 kaldı**.
  Hatalar düzeltilmiş kopyada 27/27. Etkileşim kapsamı %89,3 (28 öğeden 25'i; kapsanmayan: "Tümü" düğmesi,
  menüdeki "Görevlerim" ve "Kayıt ol").
- **Cevap anahtarı** `gorev-panosu-bilinen-hatalar.json`: birimdeki alanlara ek olarak `sayfa` ve `akis`
  (Arayüz'de yakalanan hata sayfa ve akışla eşleştirilir; ayrıntı belge 33).

```
python -m http.server 8080 --directory ornekler/gorev-panosu      # ayrı pencerede
python araclar/arayuz_dene.py http://localhost:8080 ornekler/gorev-panosu-referans-testler
```
