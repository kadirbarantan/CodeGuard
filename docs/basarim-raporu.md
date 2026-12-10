# CodeGuard — Başarım Raporu

> Sürüm: 10.12.2026 (taslak). Birim ve Arayüz ölçümleri tamam; Erişilebilirlik ve Kullanılabilirlik ölçümleri
> bekleniyor (bölüm 5, 6). Ölçülen ajan sürümleri: birim `birim-donduruldu` (`e518b2b`), Arayüz `6361833`.
> Ayrıntılı kayıtlar: proje belgeleri 41 (Arayüz), 51 ve 55 (birim).

## 1. Amaç ve sorular

CodeGuard, LLM ajanlarıyla test üretir: birimde **Planlayıcı → Test Yazıcı → Doğrulayıcı** döngüsü testleri yazar,
sandbox'ta çalıştırır, hata çıktısını ve kapsamayı geri besleyip testleri düzeltir; sonunda kalan testler için
"kodda hata (Olası Hata)" ya da "testin kendi hatası" kararını gerekçesiyle verir. Bu rapor üç soruyu cevaplar:

1. **Hata yakalama:** ajan, kodda bilerek bırakılmış hataların kaçını bulur, kaç yanlış alarm verir?
2. **Kapsama:** üretilen testler test edilebilir kodun ne kadarını çalıştırır?
3. **Döngünün katkısı:** çok adımlı döngü, aynı modelin testleri tek seferde yazmasına (tek atış) göre ne kazandırır,
   bedeli (token, süre) nedir?

## 2. Yöntem

### 2.1 Değerlendirme projeleri
- Ajanın istemleri ve kuralları **geliştirme projeleri** (blog-api, otopark, stok-takip, kargo-takip; Arayüz için
  gorev-panosu) üzerinde ayarlandı. Ölçüm, ayarlamada hiç kullanılmamış **değerlendirme projeleriyle** yapıldı
  (`backend/ornekler/degerlendirme/`). Projeleri ajanı ayarlayan kişi değil ekibin öbür üyesi hazırladı; ajan
  donduruldu, ölçümden sonra ajanda değişiklik yapılmadı.
- Her projede bilerek bırakılmış hatalar ve bir **cevap anahtarı** (`<proje>-bilinen-hatalar.json`: hata no, dosya,
  satır, birim, özet) ile bu hataları gösteren **referans testler** var; referans testler yalnızca bilinen hatalar
  yüzünden kalıyor, hatalar düzeltilince hepsi geçiyor (projeler gerçek sandbox imajlarında doğrulandı).

| Proje | Dil / test aracı | Bilinen hata |
|---|---|---|
| etkinlik-rezervasyon | Python / pytest | 5 |
| sepet-hesaplama | Python / pytest | 6 |
| otopark-ucret | JavaScript / Jest | 5 |
| not-sistemi | C# (.NET 10) / xUnit | 5 |
| maas-bordro | PHP 8.3 / PHPUnit | 5 |
| kose-kafe (Arayüz) | statik web sitesi / Playwright | 5 |

### 2.2 Kipler ve tekrar
- **Döngü:** CodeGuard'ın kendi akışı; en çok 4 tur (Arayüz'de 3), her turda kapsama ve test çıktısı geri bildirimi.
- **Tek atış (karşılaştırma tabanı):** aynı model, aynı istemlerle testleri bir kez yazar, bir kez çalıştırılır;
  düzeltme ve karar turu yoktur (`ajan_dene.py --tek-atis`).
- Model çıktısı çalıştırmadan çalıştırmaya değiştiği için her proje × kip **3 kez** çalıştırıldı (birimde
  5 × 2 × 3 = 30 çalıştırma; `araclar/olcum.py`). Model: birimde `gemini-3.5-flash-lite`, Arayüz'de
  `gemini-3.8-flash`; token tavanı 200.000. Model sunucu hatası (503) ölçümü yarıda bırakmasın diye
  `GEMINI_SUNUCU_SABIR_DK=10` (yalnızca yeniden deneme süresi; model çıktısını değiştirmez).

### 2.3 Ölçütler ve sayım
- **Yakalanan hata:** Olası Hata olarak gerekçesiyle bildirilen ve cevap anahtarındaki bir hatayla eşleşen bulgu.
  Bir hatanın birden çok belirtisi tek sayılır. Oran = yakalanan / bilinen hata.
- **Kalanlarla yakalanan:** son turda kalan (karar verilmemiş) testler de "hata bildirimi" sayılırsa. Tek atışta
  karar adımı olmadığı için iki kip bu sütunla karşılaştırılır.
- **Yanlış alarm:** bildirilen bulgunun arkasında koddaki bir hata yoksa (test yanlış).
- **Kapsama:** test edilebilir kodda satır kapsaması (Python ve JS'te dal kapsaması da); Olası Hata testleri
  kapsamaya sayılmaz. Arayüz'de satır yerine **etkileşim kapsamı** (Keşif'in bulduğu öğelerden testlerde
  kullanılanlar).
- **Sayım iki aşamalı:** önce otomatik eşleştirme (aynı birim ya da en çok 3 satır uzaklık), sonra otomatik
  eşleşmeyen ya da belirsiz her bulgu **elle** incelendi (kod, cevap anahtarı, testin kendisi; gerekiyorsa test
  düzeltilmiş koda karşı çalıştırıldı). Birimde 16 madde elle karara bağlandı (belge 55); Arayüz'de her Olası Hata
  sitenin hatalı ve düzeltilmiş sürümüne karşı çalıştırıldı (belge 41).

## 3. Birim testi sonuçları

### 3.1 Genel (30 çalıştırma, son sayım)

| Kip | Yakalanan (gerekçeli) | Kalanlarla yakalanan | Yanlış alarm (toplam / çalıştırma başı) | Satır kapsaması | Token (ort.) | İstek (ort.) | Süre (ort.) |
|---|---|---|---|---|---|---|---|
| **Döngü** | **53 / 78 (%68)** | 55 / 78 (%71) | **1 / 0,07** | **%89,3** | 63.572 | 6,2 | 121 sn |
| Tek atış | 4 / 78 (%5) | 52 / 78 (%67) | 8 / 0,53 | %69,6 | 14.947 | 2,0 | 43 sn |

78 = 26 bilinen hata × 3 tekrar.

### 3.2 Proje başına (ortalama; parantezde en düşük–en yüksek)

| Proje | Döngü: yakalanan | Döngü: kapsama | Tek atış: kalanlarla | Tek atış: kapsama | Döngü: süre |
|---|---|---|---|---|---|
| etkinlik-rezervasyon (Python) | 2,7 / 5 (1–4) | %100 | 2,3 / 5 (0–4) | %60,9 (0–97,4) | 104 sn |
| sepet-hesaplama (Python) | 4,3 / 6 (4–5) | %100 | 3,7 / 6 (3–4) | %92,6 | 62 sn |
| otopark-ucret (JS) | 3,3 / 5 (3–4) | %93,1 | 5,0 / 5 | %88,2 | 94 sn |
| not-sistemi (C#) | 3,0 / 5 (2–4) | %83,9 (62–97) | 2,0 / 5 (1–3) | %45,5 (19–60) | 287 sn |
| maas-bordro (PHP) | 4,3 / 5 (4–5) | %69,6 | 4,3 / 5 (4–5) | %60,9 | 56 sn |

Dile göre döngüde yakalama: Python %64, JS %67, C# %60, PHP %87.
Yanlış alarmlar: döngüde 1 (otopark-ucret: Türkçe büyük harf dönüşümünü hata sandı); tek atışta 8 (maas-bordro 4,
etkinlik-rezervasyon 3, otopark-ucret 1; hepsi testin kendi hatası: yanlış ad alanı, başarısız isteğin yanıtını
okuma, yanlış tarih / beklenti).

### 3.3 Bulgular
1. **Döngü, hatayı gerekçesiyle ayırıyor.** 15 döngü çalıştırmasında bilinen hataların %68'i Olası Hata olarak,
   gerekçesiyle bildirildi; yalnızca 1 yanlış alarm. Tek atışta model kalan bir testin kodun mu testin mi hatası
   olduğuna karar vermiyor (Olası Hata %5).
2. **Kalan her test hata sayılsa bile tek atış döngüyü geçemiyor:** %67 – %71, ama 8 kat yanlış alarmla
   (0,53 – 0,07 çalıştırma başına). Yani tek atışın "yakaladığı" hataları ayırmak kullanıcıya kalıyor.
3. **Kapsama:** döngü %89, tek atış %70. Fark en çok derleme / yükleme hatalarının düzeltilmesinden geliyor:
   C#'ta %84 – %46; etkinlik-rezervasyon'un bir tek atış çalıştırmasında testler hiç çalışamadı (%0).
4. **Bedel:** döngü ~4,3 kat token, ~3 kat istek, ~2,8 kat süre (ortalama 2 dakika; en uzunu C#, ~5 dakika).
5. **Değişkenlik yüksek:** aynı projede döngü bir çalıştırmada 1, başka birinde 4 hata buldu
   (etkinlik-rezervasyon). Bazı hatalar hiç bulunamadı (not-sistemi #4 sınıf üst sınırı, otopark-ucret #2 süre
   yuvarlama: döngüde 0/3) — ajan ilgili sınır değerini denemedi.

## 4. Arayüz (E2E) testi sonuçları

Site: kose-kafe (statik, 5 bilinen hata); 3 geçerli çalıştırma (2'si yüklenen koddan, 1'i URL ile),
`gemini-3.8-flash`, en çok 3 tur. Sayım elle (bölüm 2.3).

| Çalıştırma | Süre / tur / istek / token | Test (geçen, Olası Hata) | Etkileşim kapsamı | Geçerli yakalanan | Yanlış alarm |
|---|---|---|---|---|---|
| 1 (koddan) | 298 sn / 3 / 4 / 72.753 | 29 (26, 3) | 37/38 | 3/5 | 0 |
| 2 (koddan) | 263 sn / 3 / 4 / 70.899 | 28 (25, 3) | 38/39 | 1/5 | 2 |
| 3 (URL) | 516 sn / 3 / 4 / 99.695 | 27 (23, 4) | 36/39 | 2/5 | 0 |
| **Ortalama** | 359 sn / 3 / 4 / 81.116 | 28 | %95 | **2,0/5 (%40)** | 0,67 |

- Başlığı doğru ama kanıt testi geçersiz bulgular da sayılırsa 2,7/5 (%53).
- **Geliştirme sitesiyle fark:** ajanın ayarlandığı gorev-panosu'nda ortalama 4,7/5; görülmemiş sitede 2,0/5.
  Fark, istemlerin ayarlandığı siteye uyum (genelleme sınırı) olarak yorumlanıyor.
- Yanlış alarmların nedenleri: modelin "bugün"ü bilmemesi (geçmiş tarihi geçerli sandı); ayrı öğelerdeki metni tek
  metin gibi doğrulamak (Playwright locator seçimi).

## 5. Erişilebilirlik testi

Kurala dayalı tarama (axe-core, WCAG 2.2 AA; klavye, odak tuzağı, 320 px, form duyurusu, medya / hareket) ve
2. aşamada Erişilebilirlik Yorumcu (Gemini; görme simülasyonu, anlam denetimi). Geliştirme sitesi `erisim-deneme`:
1. aşamada 12/12, 2. aşamada 16/16 bilinen sorun; gorev-panosu ve kose-kafe'de yanlış alarm 0 (belge 53, 61).
**Değerlendirme sitesiyle ölçüm: bekleniyor** (Hümeyra).

## 6. Kullanılabilirlik (UX) testi

Kurala dayalı ölçüm (okuma deseni Z / F, renk uyumu; UX skoru = desen × 0,6 + renk × 0,4) ve bulguların metnini
yazan UX Yorumcu (Gemini, görsel girdi; puan değiştiremez, ölçümsüz bulgu atılır). Geliştirme sitesi
`ux-gelistirme`: 5/5 bilinen sorun, yanlış alarm 0, skor 51; sorunları düzeltilmiş kopyada skor 100 (belge 58).
**Değerlendirme sitesi (`atlas-spor`, 5 bilinen sorun, biri kuralların kapsamı dışında) ile 3 çalıştırma: bekleniyor.**

## 7. Sınırlılıklar
- **Az sayıda proje ve tekrar:** birimde dil başına 1–2 proje, proje × kip başına 3 çalıştırma; Arayüz'de tek site.
  Sonuçlar eğilim gösterir, istatistiksel genelleme için yeterli değildir.
- **Bilinen hatalar yapay:** hatalar bilerek bırakıldı; gerçek projelerdeki hata dağılımını temsil etmeyebilir.
- **Elle sayım:** otomatik eşleştirme bazı bulguları ayıramadı; son sayım iki kişilik ekip tarafından elle yapıldı.
- **Kapsama kuralı:** Olası Hata testleri kapsamaya sayılmadığı için hatası çok olan birim düşük kapsamalı görünür
  (maas-bordro %69,6: `netMaas`'ın bütün testleri hata yüzünden Olası Hata).
- **Model:** ücretsiz / ucuz model (`flash-lite`) kullanıldı; daha güçlü bir modelle sonuçlar değişebilir.
  Model çıktısı belirlenimci değil.
- **Kapsam dışı:** başlatma komutu ya da derleme isteyen web uygulamalarında Arayüz / site denetimleri; Oyun, Mobil
  alanları; mutasyon puanı.

## 8. Yeniden üretmek
```bash
# backend klasöründe; Docker açık, imajlar kurulu (backend/README.md)
python araclar/olcum.py --tekrar 3                       # birim: 5 proje × döngü / tek atış × 3
python araclar/arayuz_ajan_dene.py --kod ornekler/degerlendirme/kose-kafe \
       --karsilastir ornekler/degerlendirme/kose-kafe-bilinen-hatalar.json   # Arayüz (3 kez)
```
Çıktılar `olcum-sonuclari/k7/` (`ozet.md`, `olcum.csv`, `elle-inceleme.md`) ve `ajan-ciktilari/` altında.
