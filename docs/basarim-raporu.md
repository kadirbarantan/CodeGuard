# CodeGuard — Başarım Raporu

> Sürüm: 11.12.2026 (taslak). Birim, Arayüz, Erişilebilirlik ve Kullanılabilirlik ölçümleri tamam. Ölçülen ajan
> sürümleri: birim `birim-donduruldu` (`e518b2b`), Arayüz `6361833`, Erişilebilirlik `7a0688c`.
> Ayrıntılı kayıtlar: proje belgeleri 41 (Arayüz), 51 ve 55 (birim), 65 (Kullanılabilirlik), 66 (Erişilebilirlik).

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
2. aşamada Erişilebilirlik Yorumcu (Gemini; görme simülasyonu, anlam denetimi; bulgu toplanan bir öğeye
dayanmazsa atılır). Geliştirme sitesi `erisim-deneme`: 1. aşamada 12/12, 2. aşamada 16/16 bilinen sorun;
gorev-panosu ve kose-kafe'de yanlış alarm 0 (belge 53, 61).

**Değerlendirme sitesi:** `cinaralti-kutuphane` (6 sayfa, statik; Hümeyra'nın sohbeti hazırladı). Erişilebilirlik
motoru önce main `7a0688c`'de donduruldu, site sonra yazıldı; ölçüm sırasında motora dokunulmadı. 20 bilinen hata:
12'si kurala dayalı denetimlerin, 5'i yalnızca Yorumcu'nun kapsamında, 3'ü motorun kapsamı dışında (bilerek kondu).
2 sayfa hatasız (yanlış alarm denetimi). Hata → denetim eşlemesi ölçümden önce yazıldı
(`cinaralti-kutuphane-eslesme.json`); tespitler öğe düzeyinde eşleştirildi (`araclar/erisim_olcum.py`).
3 çalıştırma, `gemini-3.8-flash`, 11.12.2026.

| Ölçüt | Sonuç (3 tekrarda aynı) |
|---|---|
| Yakalanan bilinen hata (raporda) | **15 / 20**; kapsamdaki 17 hatanın 15'i (%88) |
| — kurala dayalı kapsamdakiler | 11 / 12 |
| — yalnızca Yorumcu'nun kapsamındakiler | 4 / 5 (model 5'ini de buldu; 1'i kilitte atıldı, aşağıda) |
| Kapsam dışı hatalar | 0 / 3 (beklendiği gibi) |
| Yanlış alarm (hatasız sayfalarda / listede olmayan tespit) | 0 / 0 |
| WCAG uyumu | %30 (rapordaki 15 ihlal türü) |
| Süre, token | 76–88 sn; ~33 500 token (tek Yorumcu isteği) |

| No | Hata (WCAG) | Denetim | Sonuç |
|---|---|---|---|
| 1 | Görselde alt yok (1.1.1) | axe-core | 3/3 |
| 2 | Düşük kontrastlı metin (1.4.3) | axe-core | 3/3 |
| 3 | Durdurulamayan kayan bant (2.2.2) | Hareket | 3/3 |
| 4 | Alt metni dosya adı (1.1.1) | Yorumcu (anlam) | 3/3 |
| 5 | Yabancı dilde paragraf işaretsiz (3.1.2) | — | Kapsam dışı |
| 6 | Sayfa dili yok (3.1.1) | axe-core | 3/3 |
| 7 | Odak görünmüyor (2.4.7) | Klavye | 3/3 |
| 8 | Videoda altyazı yok (1.2.2) | Medya | 3/3 |
| 9 | Bilgi yalnızca renkle (1.4.1) | Yorumcu (görme simülasyonu) | 3/3 |
| 10 | "Devamı" bağlantıları (2.4.4) | Yorumcu (anlam) | 3/3 |
| 11 | Yalnızca yer tutucu metinli arama kutusu (3.3.2) | axe-core / Yorumcu | **Kaçtı** |
| 12 | Klavyeyle ulaşılamayan öğe (2.1.1) | Klavye | 3/3 |
| 13 | Adsız simge düğmeler (4.1.2) | axe-core | 3/3 |
| 14 | 320 px'te yatay kaydırma (1.4.10) | Yeniden akış | 3/3 |
| 15 | İçeriği anlatmayan başlık (2.4.6) | Yorumcu (anlam) | **Kaçtı** (model buldu, kilit attı) |
| 16 | Görsel sıra ≠ okuma sırası (1.3.2) | — | Kapsam dışı |
| 17 | Klavye tuzağı (2.1.2) | Klavye | 3/3 |
| 18 | Form hatası duyurulmuyor (4.1.3) | Form | 3/3 |
| 19 | Belirsiz alan etiketi (3.3.2) | Yorumcu (anlam) | 3/3 |
| 20 | Uyarısız süre sınırı (2.2.1) | — | Kapsam dışı |

**Kaçan iki hata:**
- *11:* axe-core yer tutucu metni (placeholder) erişilebilir ad saydığı için alanı etiketli kabul ediyor; Yorumcu
  da (alanın etiketi boş, ipucu dolu olarak verildi) bunu sorun saymadı.
- *15:* Yorumcu üç tekrarda da başlığı doğru buldu, ama bulgu `element: "h2"` ile geldi. Tarayıcı başlıkları
  seçicisiz topluyor (`erisim.py`, `ANLAM_JS` → `basliklar`), kilit ise bulgunun toplanan öğelerden birine
  dayanmasını istiyor; bu yüzden başlık türündeki bulgular hiçbir zaman kilitten geçemiyor (her tekrarda "atılan 1"
  bu bulgu). Motor dondurulduğu için düzeltilmedi; olduğu gibi raporlandı.

**Bulgular:** Kurala dayalı tarama belirlenimci ve kapsamındaki hatalarda tam yakına yakın (11/12); Yorumcu
kuralların ölçemediği anlam ve renk hatalarının 4/5'ini ekledi, üç tekrarda aynı sonucu verdi ve yanlış alarm
üretmedi. Kilit uydurma bulguyu engellerken, toplanan veride seçicisi olmayan doğru bir bulguyu da düşürdü (UX'teki
eleme sorununa benzer, bölüm 6).

## 6. Kullanılabilirlik (UX) testi

Kurala dayalı ölçüm (okuma deseni Z / F, renk uyumu; UX skoru = desen × 0,6 + renk × 0,4) ve bulguların metnini
yazan UX Yorumcu (Gemini, görsel girdi; puan değiştiremez, ölçümsüz bulgu atılır). Geliştirme sitesi
`ux-gelistirme`: 5/5 bilinen sorun, yanlış alarm 0, skor 51; sorunları düzeltilmiş kopyada skor 100 (belge 58).

**Değerlendirme sitesi:** `atlas-spor` (4 sayfa; Hümeyra hazırladı, UX kurallarına bakılmadan). 5 bilinen sorun;
5. sorun (iletişim formunda "Tamam" düğmesinin formu silmesi) denetlenen kural türlerinin dışında. Bilinen sorun →
denetim eşlemesi ölçümden önce yazıldı (`atlas-spor-eslesme.json`). 3 çalıştırma, `gemini-3.5-flash-lite`,
11.12.2026; ajan sürümü main `59f902a` (değerlendirme sitesine bakılarak hiçbir değişiklik yapılmadı).

| Ölçüt | Sonuç (3 tekrarda aynı) |
|---|---|
| UX skoru | 60 (okuma deseni 74, renk uyumu 38) |
| Raporda görünen bulgu | 4; hepsi bilinen bir soruna denk (yanlış alarm 0) |
| Yakalanan bilinen sorun (raporda) | 3 / 5 (kural kapsamındaki 4 sorunun 3'ü) |
| Yakalanan bilinen sorun (ölçüm adaylarında) | 4 / 5 |
| Süre | ~16 sn (ölçüm + Yorumcu), ~6 800 token |

| No | Sorun | Sonuç |
|---|---|---|
| 1 | Ana eylem düğmesi ilk ekranda değil | **Kaçtı** (aşağıda) |
| 2 | Logo sağ üstte | 3/3 |
| 3 | `programlar.html`'de 13 satırlık paragraf, ara başlık yok | 3/3 |
| 4 | Kırmızı hem ana düğme, hem uyarı, hem rozet; ana düğme rengi sayfadan sayfaya değişiyor | 3/3 |
| 5 | Belirsiz form düğmeleri | Kapsam dışı (beklendiği gibi bulunmadı) |

**1. sorun neden kaçtı (iki neden):**
- *Kural:* masaüstünde "ana düğme ilk ekranda" denetimi yalnızca Z desenli sayfalarda yapılır. Ana sayfa metin
  ağırlıklı olduğu için F sayıldı; düğme ilk ekranın 97 px altındaydı ama denetlenmedi.
- *Hata:* mobil ölçüm sorunu yakaladı (düğme 3 sayfada mobil ilk ekranın altında, bu yüzden "Genel" aday). UX
  Yorumcu'ya mobil ekran görüntüsü yalnızca sayfaya bağlı adaylarda gönderiliyor (`yorumcu.py`, `_gorseller`);
  "Genel" adayda gönderilmedi. Yorumcu yalnızca masaüstü görüntülerini görünce doğru bulguyu her tekrarda
  "ölçüm geçersiz" diye eledi. Karar (Kadir, 11.12): ölçüm sonucu olduğu gibi raporlanır, düzeltme yapılmadı.

**Bulgular:** Kurala dayalı ölçüm belirlenimci (3 tekrar birebir aynı); dil modelinin değiştirebildiği tek şey
bulguların metni ve elenmesi. Yanlış alarm çıkmaması kanıt zorunluluğundan (ölçümsüz bulgu atılır). Buna karşılık
eleme yetkisi, model eksik bağlamla çalıştığında doğru bir bulguyu da düşürebiliyor: ölçüm 4 bilinen sorunu yakaladı, rapora 3'ü girdi.

## 7. Sınırlılıklar
- **Az sayıda proje ve tekrar:** birimde dil başına 1–2 proje, proje × kip başına 3 çalıştırma; Arayüz'de tek site.
  Sonuçlar eğilim gösterir, istatistiksel genelleme için yeterli değildir.
- **Bilinen hatalar yapay:** hatalar bilerek bırakıldı; gerçek projelerdeki hata dağılımını temsil etmeyebilir.
- **Elle sayım:** otomatik eşleştirme bazı bulguları ayıramadı; son sayım iki kişilik ekip tarafından elle yapıldı.
- **Kapsama kuralı:** Olası Hata testleri kapsamaya sayılmadığı için hatası çok olan birim düşük kapsamalı görünür
  (maas-bordro %69,6: `netMaas`'ın bütün testleri hata yüzünden Olası Hata).
- **Model:** ücretsiz / ucuz model (`flash-lite`) kullanıldı; daha güçlü bir modelle sonuçlar değişebilir.
  Model çıktısı belirlenimci değil.
- **Erişilebilirlik:** tek değerlendirme sitesi; hataları WCAG ölçütlerine göre motoru geliştiren aynı sohbet
  hazırladı (bağımsız bir test seti değil). Site yazılırken yalnızca kurala dayalı bir deneme taraması yapıldı ve
  yalnızca istenmeden oluşan iki hatayı (simge düğme rengi, video genişliği) gidermek için kullanıldı; hata listesi
  ve eşleşme değişmedi. Ekran okuyucuyla elle deneme yapılmadı.
- **Kullanılabilirlik:** tek değerlendirme sitesi; yalnızca ölçülebilir düzen ve renk kuralları (okuma deseni,
  ana düğme, paragraf, renk), etkileşim ve içerik anlaşılırlığı (ör. belirsiz düğme adları) denetlenmez.
- **Kapsam dışı:** başlatma komutu ya da derleme isteyen web uygulamalarında Arayüz / site denetimleri; Oyun, Mobil
  alanları; mutasyon puanı.

## 8. Yeniden üretmek
```bash
# backend klasöründe; Docker açık, imajlar kurulu (backend/README.md)
python araclar/olcum.py --tekrar 3                       # birim: 5 proje × döngü / tek atış × 3
python araclar/arayuz_ajan_dene.py --kod ornekler/degerlendirme/kose-kafe \
       --karsilastir ornekler/degerlendirme/kose-kafe-bilinen-hatalar.json   # Arayüz (3 kez)
python araclar/ux_olcum.py                               # Kullanılabilirlik: atlas-spor × 3
python araclar/erisim_olcum.py                           # Erişilebilirlik: cinaralti-kutuphane × 3
```
Çıktılar `olcum-sonuclari/k7/`, `olcum-sonuclari/ux/`, `olcum-sonuclari/erisim/` (`ozet.md`, `olcum.csv`, `elle-inceleme.md`) ve `ajan-ciktilari/` altında.
