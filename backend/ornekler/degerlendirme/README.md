# Değerlendirme projeleri

Hataları önceden bilinen projeler (K7). Ajanın bulduğu Olası Hatalar bu projelerin cevap anahtarıyla karşılaştırılır (`araclar/ajan_dene.py`).
Biçim `backend/ornekler/blog-api` ile aynı. Hatalar, docstring'de yazan davranış ile kodun gerçek davranışı arasındaki farklardır.

**Önemli:**
- Ajana yalnızca proje klasörü verilir (`etkinlik-rezervasyon/`, `sepet-hesaplama/`, `otopark-ucret/`, `not-sistemi/`, `maas-bordro/`, Arayüz için `kose-kafe/`). Bu README, `*-referans-testler/` ve `*-bilinen-hatalar.json` ajana gösterilmez. Proje kodunda hataları ele veren yorum yoktur.
- Ajan dondurulana kadar (6.12 akşamı) repoya konmaz, proje belgelerine içerikleri yazılmaz ve ajanla denenmez. Sonra `backend/ornekler/` altına PR'la taşınır.

## etkinlik-rezervasyon (Python, FastAPI)

Etkinlik oluşturma, koltuk ayırma, iptal ve iade. Veriler bellekte (`app/db.py`). 5 bilinen hata.

| # | Yer | Belgelenen davranış | Gerçek davranış | Yakalayan referans testi |
|---|---|---|---|---|
| 1 | `app/etkinlikler.py:39` | Ücretsiz etkinlik (fiyat 0) kabul edilir, 201 | Fiyat 0 da reddediliyor, 400 (`<= 0`) | `test_etkinlikler.py::test_ucretsiz_etkinlik_kabul_edilir` |
| 2 | `app/kurallar/kapasite.py:10` | Yalnızca iptal edilmemiş rezervasyonlar sayılır; iptal edilen koltuklar yeniden satışa açılır | İptal edilenler de sayılıyor | `test_kapasite.py::test_iptal_edilen_rezervasyon_sayilmaz` |
| 3 | `app/kurallar/kapasite.py:26` | Kalan koltukların tamamı istenebilir | `adet < bos`; son koltuklar satılamıyor | `test_kapasite.py::test_kalan_koltuklarin_tamami_ayrilabilir` |
| 4 | `app/kurallar/iade.py:30` | 75.50 TL, 3 gün kala → 37.75 TL iade | `//` ile tam sayı bölmesi: 37.0 | `test_iade.py::test_yarim_iade_kurusu_korur` |
| 5 | `app/rezervasyonlar.py:48` | Bir e-posta bir etkinlikte toplam en fazla 4 koltuk (önceki rezervasyonlar dahil), aşılırsa 409 | Yalnızca o istekteki adet kontrol ediliyor; 3 + 2 koltuk kabul ediliyor | `test_rezervasyonlar.py::test_kisi_basi_sinir_onceki_rezervasyonlari_sayar` |

**Referans testler:** 53 test, 48 geçti, **5 kaldı** (yukarıdaki 5 hata). Kapsama: satır %99,3, dal %100 (kapsanmayan tek satır `rezervasyonlar.py:25`, `bugun()` gövdesi; testlerde sabit tarihle değiştiriliyor).
`rezervasyon_yap` ve `rezervasyon_iptal` tarihe bağlı; testler `app.rezervasyonlar.bugun`'u `monkeypatch` ile 1.6.2030'a sabitler.

## sepet-hesaplama (Python, saf; dış bağımlılık yok)

Sepet, kupon, KDV, kargo ve sipariş özeti. 6 bilinen hata.

| # | Yer | Belgelenen davranış | Gerçek davranış | Yakalayan referans testi |
|---|---|---|---|---|
| 1 | `sepet/para.py:10` | Yarım kuruş yukarı: 0.125 → 0.13, 2.675 → 2.68 | `round()`: 0.12 ve 2.67 | `test_para.py::test_yarim_kurus_yukari_yuvarlanir` |
| 2 | `sepet/sepet.py:19` | Sepette olan ürün eklenince adet artar (2 + 3 → 5) | Adedin üzerine yazılıyor (3) | `test_sepet.py::test_ayni_urun_eklenince_adet_artar` |
| 3 | `sepet/sepet.py:32` | Adedi sıfıra inen ürün sepetten kaldırılır | 0 adetli satır kalıyor; `bos_mu()` False | `test_sepet.py::test_adedi_sifirlanan_urun_kaldirilir` |
| 4 | `sepet/kdv.py:12` | Bilinmeyen kategori ValueError | Sessizce %20 | `test_kdv.py::test_bilinmeyen_kategori_reddedilir` |
| 5 | `sepet/kupon.py:32` | En az tutar dahil: SABIT50 200 TL ve üzerinde geçerli | `<=`; tam 200 TL'de indirim 0 | `test_kupon.py::test_en_az_tutar_dahil` |
| 6 | `sepet/hesap.py:33` | Kargo indirimli tutara göre (ara toplam − indirim) | İndirim öncesi ara toplama göre; 500 → 450 TL olan sepette kargo ücretsiz kalıyor | `test_hesap.py::test_kargo_esigi_indirimli_tutara_bakar` |

**Referans testler:** 40 test, 34 geçti, **6 kaldı**. Kapsama: satır %100, dal %96,2.

## otopark-ucret (JavaScript, Node.js, CommonJS, Jest)

Otopark giriş-çıkışı, plaka doğrulama, süre, tarife ve abonelik indirimi. Çalışma zamanı bağımlılığı yok; `package.json`'da yalnızca `jest`. 5 bilinen hata.
Biçim ekip kararına göre (belge 29, "Değerlendirme projelerinin biçimi"): birim kimliği `yol::Ad` / `yol::Sinif.metot`, JSDoc belge metni.

| # | Yer | Belgelenen davranış | Gerçek davranış | Yakalayan referans testi |
|---|---|---|---|---|
| 1 | `src/plaka.js:38` | İl kodu 01–81 | `il >= 0`; `"00 ABC 123"` geçerli | `plaka.test.js` › il kodu 00 geçersiz |
| 2 | `src/sure.js:31` | Başlamış her saat: 0 → 0, 60 → 1, 61 → 2 | `floor + 1`: tam saatte ve 0'da bir saat fazla | `sure.test.js` › tam saat ve sıfır fazladan saat saymaz |
| 3 | `src/tarife.js:34` | İlk 15 dakika, 15 dahil, ücretsiz | `< 15`; tam 15 dk 40 TL | `tarife.test.js` › 15 dakika dahil ücretsiz |
| 4 | `src/abonelik.js:26` | Yıllık abonelik %70 indirim (100 → 30) | %30 indirim (100 → 70) | `abonelik.test.js` › yıllık abonelik %70 indirim |
| 5 | `src/Otopark.js:44` | Aynı araç, yazılışı farklı da olsa ikinci kez giremez | Denetim normalleştirilmemiş plakayla; `"34abc123"` ikinci kez giriyor | `Otopark.test.js` › farklı yazılmış aynı plaka da iki kez giremez |

- **#2'nin yan belirtisi:** `ucretHesapla` `baslayanSaat`'i kullandığı için tam saatlerde ve tam günlerde ücret bir saat fazla çıkar (ör. otomobil 60 dk → 80 TL, 25 sa → 380 TL). Ajan bunu `ucretHesapla`'da bulursa #2'nin belirtisidir, ama `src/tarife.js` #3 ile aynı birimde olduğu için `ek_yerler` yazılmadı (eşleşme karışırdı); son sayımda elle ayrılır.
- **Referans testler:** 46 test, 41 geçti, **5 kaldı**. Kapsama (Jest, testlerin yüklediği dosyalar): satır, dal ve fonksiyon %100 (`src/index.js` yalnızca dışa aktarım, testlerde yüklenmiyor).
- **Çalıştırma:** referans testler proje kökünde `tests/` altına konur (`require('../src/…')`), sonra `npm ci` ve `npx jest --coverage`.

## not-sistemi (C#, .NET 10, xUnit)

Dönem puanı, harf notu, AGNO, sınıf düzeyi ve devamsızlık. SDK tarzı tek sınıf kütüphanesi (`src/NotSistemi/NotSistemi.csproj`, `net10.0`), `.sln` yok, dış bağımlılık yok. 5 bilinen hata.

| # | Yer | Belgelenen davranış | Gerçek davranış | Yakalayan referans testi |
|---|---|---|---|---|
| 1 | `src/NotSistemi/NotHesaplayici.cs:42` | Bütünleme girilmişse, düşük olsa bile final yerine geçer (60, 75, büt 40 → 48) | `Math.Max(final, büt)`: 69 | `NotHesaplayiciTestleri.DonemPuani_dusuk_butunleme_de_finalin_yerine_gecer` |
| 2 | `src/NotSistemi/NotHesaplayici.cs:59` | Buçuklu puan yukarı yuvarlanır (84,5 → 85 → BA) | `Math.Round(puan)` çifte yuvarlar: 84,5 → 84 → BB (89,5 → 90 doğru çıkar) | `NotHesaplayiciTestleri.HarfNotu_bucuklu_puan_yukari_yuvarlanir` |
| 3 | `src/NotSistemi/Ogrenci.cs:69` | Tekrar alınan dersin yalnızca son notu AGNO'ya girer | Bütün kayıtlar sayılıyor (FF, AA, BB → 3,5 yerine 2,33) | `OgrenciTestleri.Agno_tekrar_alinan_dersin_yalnizca_son_notu_sayilir` |
| 4 | `src/NotSistemi/Ogrenci.cs:88` | Sınıf en fazla 4 | Üst sınır yok: 240 AKTS → 5 | `OgrenciTestleri.Sinif_en_fazla_dort` |
| 5 | `src/NotSistemi/Devamsizlik.cs:30` | %30'u aşan devamsızlık kalır (42 saatte 13 saat kalır) | Tam sayı bölmesi: %30,95 → 30, kalmadı | `DevamsizlikTestleri.Kaldi_kesirli_yuzde_de_sinirla_karsilastirilir` |

- **Referans testler:** 53 test (Theory satırları dahil), 48 geçti, **5 kaldı**. Hatalar düzeltilmiş kopyada 53/53.
- **Çalıştırma:** `not-sistemi-referans-testler/` klasörü proje kökünde `tests/NotSistemi.Tests/` olarak konur (`ProjectReference` `../../src/NotSistemi/NotSistemi.csproj`), sonra `dotnet test tests/NotSistemi.Tests --collect:"XPlat Code Coverage"`.
- **Bulutta doğrulama sınırı:** bulut ortamı NuGet'e erişemediği için testler gerçek xUnit yerine aynı API'yi taklit eden küçük bir koşucuyla (.NET 10.0.115) çalıştırıldı; kapsama ölçülmedi. Gerçek xUnit + coverlet çalıştırması Kadir'in C# imajı hazır olunca (4–5.12) ya da internetli bir bilgisayarda yapılır. Test projesindeki paket sürümleri (Microsoft.NET.Test.Sdk 17.14.1, xunit 2.9.3, xunit.runner.visualstudio 3.1.4, coverlet.collector 6.0.4) o çalıştırmada doğrulanır; daha yenisi gerekirse yalnızca sürüm numarası değişir.

## maas-bordro (PHP 8.2+, Composer, PHPUnit)

Kıdem, yıllık izin, gelir vergisi, net maaş ve fazla mesai. `composer.json` (PSR-4 `App\` → `src/`, ayrıca `files` ile `src/yardimci.php`), çalışma zamanı bağımlılığı yok; `require-dev` içinde PHPUnit 11. Hem sınıf metodu hem düz fonksiyon kimliği var (`src/yardimci.php::fazlaMesaiUcreti`). 5 bilinen hata.

| # | Yer | Belgelenen davranış | Gerçek davranış | Yakalayan referans testi |
|---|---|---|---|---|
| 1 | `src/Calisan.php:44` | Yıl dönümü gelmeden yıl dolmaz (2026-03-01 → 2030-02-28: 3 yıl) | `intdiv(gün, 365)`: artık yıl yüzünden 4 | `CalisanTest::testYilDonumundenBirGunOnceKidemDolmaz` |
| 2 | `src/IzinHesap.php:43` | 18 yaş ve altı ile 50 yaş ve üstü en az 20 gün | Yalnızca 50 yaş kuralı var (17 yaş, 2 yıl → 14) | `IzinHesapTest::testOnSekizYasVeAltiEnAzYirmiGun` |
| 3 | `src/Bordro.php:41` | Gelir vergisi dilimli (30.000 → 5.000; 60.000 → 11.700) | Matrahın tamamına düştüğü dilimin oranı (6.000; 16.200) | `BordroTest::testGelirVergisiDilimliHesaplanir` |
| 4 | `src/Bordro.php:69` | Damga vergisi brütün binde 7,59'u (20.000 → 151,80, net 14.298,20) | Matrahtan alınıyor (129,03, net 14.320,97) | `BordroTest::testDamgaVergisiBrutUzerindenHesaplanir` |
| 5 | `src/yardimci.php:19` | Negatif saatte `InvalidArgumentException` | Saat denetlenmiyor, -600 dönüyor | `YardimciTest::testNegatifSaatReddedilir` |

- **#3 ve `netMaas`:** `netMaas` testleri ilk dilimde kalan brütlerle yazıldı; ajan daha yüksek bir brütle `netMaas`'ı sınarsa #3 orada da görünür (son sayımda elle ayrılır; `ek_yerler` yazılmadı çünkü `netMaas` #4'ün birimi).
- **Referans testler:** 22 test, 17 geçti, **5 kaldı**. Kapsama (PCOV): satır %97,8 (46 satırdan 45; kapsanmayan `Bordro::gelirVergisi`'nin döngü sonrası `return 0.0` satırı). Hatalar düzeltilmiş kopyada 22/22.
- **Çalıştırma:** referans testler proje kökünde `tests/` altına, `phpunit.xml` proje köküne konur; `composer install`, sonra `vendor/bin/phpunit --coverage-cobertura cobertura.xml`.
- **Bulutta doğrulama sınırı:** bulut ortamı Packagist'e erişemediği için testler Ubuntu'nun PHPUnit 9.6'sıyla (PHP 8.3, PCOV) çalıştırıldı. Testler veri sağlayıcı ve öznitelik kullanmıyor, PHPUnit 9.6–11'de aynı çalışır. `phpunit.xml` PHPUnit 11 biçiminde (`<source>`); 9.6'da yerine komut satırı kullanıldı. `composer.lock` yok (Packagist'e erişilemedi); `composer install` ilk çalıştırmada üretir.

## kose-kafe (Arayüz; statik HTML + JavaScript, pytest + Playwright)

Arayüz (E2E) ajanının değerlendirme sitesi. **Arayüz ajanı dondurulduktan sonra (06.12 akşamı) hazırlandı**; ajan istemleri ayarlanırken görülmedi. Hatalar, sayfada yazan davranış (etiket, ipucu, seçenek adı) ile sitenin gerçek davranışı arasındaki farklardır. Ajana URL olarak (`python -m http.server 8080 --directory kose-kafe`) ya da kod olarak `kose-kafe/` klasörü verilir. Biçim `backend/ornekler/gorev-panosu` ile aynı.

| # | Yer | Sayfada yazan | Gerçek davranış | Yakalayan referans testi |
|---|---|---|---|---|
| 1 | `menu.js:8` | "Fiyat (artan)" sıralaması | Fiyatlar metin olarak sıralanıyor; 110 TL, 45 TL'den önce | `test_menu.py::test_fiyat_artan_siralama` |
| 2 | `sepet.js:10` | KAHVE10 ara toplamdan %10 indirim | Her zaman 10 TL; 150 TL'de 15 yerine 10 | `test_sepet.py::test_kupon_yuzde_on_indirim` |
| 3 | `sepet.js:11` | 200 TL ve üzeri teslimat ücretsiz | `ara > 200`; tam 200 TL'de 25 TL | `test_sepet.py::test_tam_200_tl_teslimat_ucretsiz` |
| 4 | `rezervasyon.js:18` | En az 1, en fazla 8 kişi | `sayi > 9`; 9 kişi kabul | `test_rezervasyon.py::test_dokuz_kisi_reddedilir` |
| 5 | `rezervasyon.js:16` | Geçmiş bir tarih seçilemez | Dünün tarihi kabul (daha eskiler reddediliyor) | `test_rezervasyon.py::test_dunun_tarihi_reddedilir` |

Sepet sayfası giriş ister (Keşif üye olup girer). Doğrulama (06.12, Claude, bulut): 37 referans testten tam 5'i kalıyor; hatalar düzeltilince 37'si geçiyor. Keşif: 7 sayfa, kayıt / giriş başarılı, sepet giriş sonrası haritalandı.

Ölçüm: aynı site 3 kez (URL ve koddan), `araclar/arayuz_ajan_dene.py http://localhost:8080` ya da `--kod <yol>/kose-kafe`; eşleştirme belge 36'daki kurala göre, son sayım elle (sayfa + akış). Cevap anahtarı: `--karsilastir <yol>/kose-kafe-bilinen-hatalar.json` (varsayılan gorev-panosu'nunki).

## Doğrulama (30.11.2026, Claude, bulut ortamında)
- Python projelerinde referans testler `coverage run --branch -m pytest`, JS projesinde `npx jest --coverage` (Node 22, Jest 30.5), C# projesinde xUnit taklidi bir koşucuyla, PHP projesinde PHPUnit 9.6 ile (yukarıdaki notlar) çalıştırıldı: tam olarak bilinen hata testleri kaldı, diğerleri geçti.
- Hatalar düzeltilmiş bir kopyada bütün referans testler geçti (testler hatalı koda uydurulmamış).

## Çalıştırma (6.12'den sonra, repoda)
```
python araclar/sandbox_dene.py ornekler/degerlendirme/etkinlik-rezervasyon ornekler/degerlendirme/etkinlik-rezervasyon-referans-testler
python araclar/ajan_dene.py ornekler/degerlendirme/etkinlik-rezervasyon --karsilastir ornekler/degerlendirme/etkinlik-rezervasyon-bilinen-hatalar.json
```
`ajan_dene.py` cevap anahtarını varsayılan olarak `ornekler/<proje>-bilinen-hatalar.json`'da arar; alt klasörde olduğu için `--karsilastir` verilir. Yollar PR'da kesinleşir.
