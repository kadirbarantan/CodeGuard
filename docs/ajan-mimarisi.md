# CodeGuard — Ajan Mimarisi

> Sürüm: 10.12.2026. Bu belge mimarinin bütününü, ortak katmanları, **birim testi ajanını** ve Kullanılabilirlik
> testini anlatır (yazan: Kadir). **Arayüz (E2E) testi ve Erişilebilirlik taraması** ayrı bölümdedir:
> [`ajan-mimarisi-arayuz.md`](ajan-mimarisi-arayuz.md) (yazan: Hümeyra). Başarım sonuçları:
> [`basarim-raporu.md`](basarim-raporu.md). Frontend ↔ backend sözleşmesi: [`api-sozlesmesi.md`](api-sozlesmesi.md).

## 1. Genel bakış

Kullanıcı kodunu yükler (ya da GitHub'dan seçer, ya da site adresini girer), dili ve test türlerini seçer. Seçilen
her tür için bir ajan akışı çalışır; sonuçlar tek bir rapora toplanır.

| Test türü | Girdi | Ajanlar | Çalıştırma ortamı | Ölçüt |
|---|---|---|---|---|
| **Birim** | kaynak kod (Python, JS/TS, C#, PHP) | Planlayıcı → Test Yazıcı → Doğrulayıcı (döngü) + İçgörü | dile özgü sandbox (pytest, Jest, xUnit, PHPUnit) | satır / dal kapsaması, Olası Hata |
| **Arayüz (E2E)** | site adresi ya da koddaki statik site | UI Keşif → UI Planlayıcı → UI Test Yazıcı → UI Doğrulayıcı (döngü) | Playwright sandbox | etkileşim kapsamı, Olası Hata |
| **Erişilebilirlik** | site adresi ya da statik site | kurala dayalı tarama + Erişilebilirlik Yorumcu | Playwright sandbox (axe-core) | WCAG 2.2 AA uyumu, ihlaller |
| **Kullanılabilirlik** | site adresi ya da statik site | UX Tarayıcı (ölçüm) + UX Yorumcu | Playwright sandbox | UX skoru (okuma deseni, renk), bulgular |

Ortak ilke (**Planla – Uygula – Doğrula**, K9): LLM plan yapar ve test yazar; **doğrulama hiçbir zaman LLM
tahminine dayanmaz**, sandbox'ın gerçek çıktısına (test sonucu, kapsama, ölçüm) dayanır. LLM'in kararları
(ör. "bu test kodun hatasını gösteriyor") kilitler ve denetimlerle sınırlanır.

```
                        ┌──────────────────────── Gerçek motor (app/motor/gercek_motor.py) ────────────────────────┐
Site (React) ──POST /runs──▶ sıra → seçim yönlendirme ──▶ Birim alt grafı ──▶ Arayüz alt grafı ──▶ UX ──▶ Erişilebilirlik
     ▲                                     │                    │                  │            │           │
     └──── WebSocket canlı akış ◀── olaylar (adım, metrik, ilerleme)  ◀──────────────────────────────────────┘
     └──── GET /runs/{id}/rapor ◀── rapor çevirici (app/motor/rapor.py; tek parça ya da `parcalar`)
```

## 2. Ortak katmanlar

### 2.1 Gerçek motor ve yönlendirme (`app/motor/gercek_motor.py`)
- `POST /runs` önce **desteklenmiyor** (ör. başlatma komutu isteyen uygulama) ve **hazırlık** (Docker açık mı, imaj
  kurulu mu, Gemini anahtarı var mı) denetimlerini yapar; eksik varsa test hiç başlamaz, nedeni 400 / 503 ile döner.
- Çalıştırmalar bir sıraya girer; her çalıştırma ayrı bir iş parçacığında, ayrı bir klasörde yürür. **Durdur** her
  model isteği ve sandbox çağrısından önce denetlenir.
- Sıra: **Birim → Arayüz** (kod testleri; ikisi birlikte seçilirse tek parça rapor), ardından site denetimleri
  **Kullanılabilirlik → Erişilebilirlik**. Kod testi ve site denetimi birlikte seçilirse rapor **parçalara** ayrılır
  (`parcalar: kod, ux, erisim`); bir parça başarısız olursa öbürleri yine verilir. Plan çubuğu payları: kod
  testleri %0–80, site denetimleri kalan pay.
- Her ajan adımı bir **olay** üretir (ajan adı, tür, mesaj, tur, metrikler, ilerleme); olaylar veritabanına yazılır
  ve WebSocket'le siteye akar (bağlantı koparsa `sonSira`'dan devam eder).

### 2.2 LLM katmanı (`app/motor/llm.py`)
- Sağlayıcıdan bağımsız arayüz: `LLMIstemcisi` → `Konusma.gonder(metin, zorunlu araçlar, görseller)` → `Yanit`
  (metin + araç çağrıları). Gerçek sağlayıcı **Gemini** (`google-genai`), denemeler için **sahte sağlayıcı**
  (önceden yazılmış senaryolar; anahtarsız, uçtan uca).
- Ajanlar yanıtlarını serbest metinle değil **araç çağrısıyla** (tool calling, JSON şemalı) verir: `save_plan`,
  `write_tests`, `get_source`, `save_commentary`, `save_ux_findings` …; istek, hangi aracın çağrılması gerektiğini
  belirtebilir (zorunlu araç).
- **Sınırlar:** dakikada en çok istek (`GEMINI_DAKIKA_ISTEK`), çalıştırma başına **token tavanı** (200.000); tavan ya
  da günlük kota dolarsa o ana kadarki sonuçla rapora geçilir ve rapor **"Sonuç eksik"** olarak işaretlenir.
  Sunucu hatasında (5xx) artan aralıklarla yeniden deneme (`GEMINI_SUNUCU_SABIR_DK`).
- Her istek ve token sayısı çalıştırma klasörüne günlüklenir (`llm-gunlugu.jsonl`, istemler); token tasarrufu
  kullanıcıya gösterilmez, ölçümde kullanılır.

### 2.3 Sandbox (`app/motor/sandbox.py`, `backend/sandbox/`, K5)
- Kullanıcı kodu sunucuda **hiç çalışmaz**: her çalıştırmada dilin imajından geçici bir Docker kapsayıcısı açılır,
  iş bitince silinir. İmajlar: `python:1` (pytest, coverage.py), `js:2` (Jest, istanbul), `csharp:2` (.NET 10,
  xUnit, coverlet), `php:1` (PHP 8.3, PHPUnit 11, pcov), `playwright` (Arayüz / site denetimleri).
- **İki aşama:** (1) *kurulum*: bağımlılıklar bir Docker hacmine kurulur; ağ yalnızca burada açık, paketlerin kendi
  kurulum betikleri çalışmaz (`--ignore-scripts`, `--no-scripts`); (2) *test* (her tur): **ağ kapalı**, kök dosya
  sistemi ve kaynak kod salt okunur, root olmayan kullanıcı, Linux yetkileri kapalı; CPU 1, bellek 512 MB,
  256 süreç, test başına 10 sn, tur başına 60 sn. C#'ta derleme ayrı kapsayıcıda (1 GB, 180 sn).

### 2.4 Kod Haritası (`app/analiz/kod_haritasi/`, K4)
- **tree-sitter** ile dört dilin kaynağı okunur (LLM yok): dosyalar, birimler (fonksiyon / metot,
  kimlik `dosya::Sinif.metot`), imzalar, belge metinleri (docstring, JSDoc, XML doc, PHPDoc), dallar (if / else,
  `?:`, switch, try / catch), hata yolları, içe aktarmalar. Planlayıcı'nın girdisi ve kapsama geri bildiriminin
  sözlüğüdür.

### 2.5 Standardizasyon Katmanı (`app/analiz/standart.py`, `geri_bildirim.py`, K12)
- Test araçlarının ham çıktısı ortak biçimlerden okunur (**JUnit XML** ve **Cobertura XML**; dört dilin test aracı da
  üretir), kısa bir özete çevrilir: geçen / kalan testler ve kısaltılmış hata mesajları, satır ve dal kapsaması.
- **Geri bildirim:** kapsanmayan satırlar Kod Haritası'yla birleştirilir: "`list_posts`: satır 42'deki
  `except ValueError` hiç tetiklenmedi; bu yol 400 döndürüyor". Ajan ham günlüğü değil bunu görür; ham çıktı ile
  geri bildirimin boyutu her turda kaydedilir (örnek bir çalıştırmada 25.633 → 3.159 karakter, %88 küçülme).

## 3. Birim testi ajanı (`app/motor/birim/`)

### 3.1 Akış (LangGraph alt grafı, `graf.py`)
```
analiz → planla → yaz → doğrula ─┬─ devam  → yaz  (sonraki tur; en çok 4 tur)
                                 ├─ düzelt → yaz  (aynı tur, hızlı düzeltme)
                                 └─ bitir  → son  (son test seti 3 kez çalıştırılır, kararsızlar ayıklanır)
```
- **Analiz:** Kod Haritası çıkarılır; sandbox kurulumu (bağımlılıklar) bir kez yapılır. Test edilebilir birim yoksa
  durulur.
- **Planlayıcı Ajan** (1 istek, `save_plan`): birim başına senaryolar (olağan durum, sınır değerleri, hata yolları)
  ve her senaryonun beklentisinin **belgeye** (docstring vb.) dayanıp dayanmadığı. Planlayıcı'nın atladığı, belgesi
  olan birimler plana deterministik olarak eklenir.
- **Test Yazıcı Ajan** (tur başına 1 istek + gerekirse kaynak): planlanan birimlerin kaynağını, mevcut testleri ve
  geri bildirimi görür; `write_tests` ile dosya yazar (`files`), kalan testler için karar verir: **`suspected_bugs`**
  (kodda hata: gerekçe + belge dayanağı), **`fixed_tests`** (testin kendi hatası: gerekçe), işareti geri çekme
  (`retracted_bugs`). Gerekirse `get_source` ile başka bir birimin kaynağını ister.
- **Doğrulayıcı** (deterministik): testleri statik denetimden geçirir (3.3), sandbox'ta çalıştırır, sonucu
  standartlaştırır ve karar verir:
  - sözdizimi / toplama (içe aktarma) hatası → **hızlı düzeltme** (tur başına en çok 2, tur sayılmaz);
  - kapsanmamış kod ya da kararsız kalan test varsa → sonraki tur;
  - test edilebilir kodun tamamı kapsandı ve kalan test yoksa, tur sınırı, **2 tur üst üste ilerleme yok** ya da
    token tavanı → bitir.
- **Son:** son test seti 3 kez çalıştırılır; her seferde aynı sonucu vermeyen (kararsız) testler çıkarılır. Son
  turda hâlâ kalan ve işaretlenmemiş testler rapordan çıkarılır ("incelenecek testler" olarak listelenir).
- **Tek atış kipi** (ölçüm tabanı): aynı Planlayıcı ve ilk tur; çalıştırma sonucu ajana hiç dönmez.

### 3.2 Olası Hata ve kilitler (K6: "test koda uydurulmaz")
Bir test kaldığında iki olasılık vardır: kod hatalı ya da test hatalı. Ajanın en kolay yolu beklentiyi kodun
davranışına uydurmaktır; bu, hatayı gizler. Bunu önleyen kurallar:
- **Olası Hata kilidi:** işaretlenen testin kaynağı saklanır; ajan sonraki turlarda değiştirir ya da silerse eski hâli
  geri konur. İşaret ancak `retracted_bugs` ile gerekçe yazılarak geri çekilebilir.
- **Kalan test kilidi:** kalan ve işaretlenmemiş bir test yalnızca `fixed_tests`'te gerekçe yazılırsa değiştirilebilir.
- **Beklenti kilidi:** test **beklenti uyuşmazlığıyla** kaldıysa (ör. `AssertionError`, `Failed asserting`) gerekçe de
  yetmez; değişiklik ancak aynı dosyada bir Olası Hata işaretlenirse kabul edilir. Testin kendi hatası olan mesajlar
  (içe aktarma, tanımsız ad, yanlış argüman sayısı …) her dil için ayrı tanınır (`testin_kendi_hatasi_mi`).
- Olası Hata'nın kanıtı her zaman çalışan bir testtir; gerekçe ve belge dayanağı rapora yazılır.

### 3.3 Hile denetimi (`denetim.py`, `denetim_js.py`, `denetim_cs.py`, `denetim_php.py`)
Testler çalıştırılmadan önce statik olarak (Python'da `ast`, diğerlerinde tree-sitter) denetlenir:
- **Yol:** yalnızca test klasörüne ve dilin adlandırma kuralına uyan dosyalar (`tests/test_<ad>.py`,
  `tests/<ad>.test.js`, `tests/<Ad>Tests.cs`, `tests/<Ad>Test.php`); ajan proje dosyalarına yazamaz.
- **Dosya yasakları:** kapsama aracıyla oynama, test çerçevesinin kancaları, `exit`, kapsama dışı bırakma işaretleri.
- **Test reddi:** doğrulama yok, yalnızca boş doğrulama (`assert True`), atlama (`skip`), hatayı yutan try / catch.
- Reddedilen test dosyadan çıkarılır, nedeni sonraki turda ajana bildirilir. PHP'de tek dosyaya yazılmış birden çok
  test sınıfı kendiliğinden ayrı dosyalara bölünür.

### 3.4 Dile özgü parçalar
Graf ve kurallar dört dilde aynıdır; değişenler: istemler (`istemler.py`; test çerçevesi, içe aktarma özeti, örnekler
soyut adlarla), test adı biçimi (`TestSinif::test_x`, `describe › test`, `Sinif.Metot`, `Sinif::testX`), hile
denetimi modülü, sandbox imajı ve Kod Haritası okuyucusu. PHP'de dal kapsaması ölçülmez (pcov), yalnızca satır.

### 3.5 İçgörü Ajanı (`app/motor/icgoru.py`)
Birim testi bittikten sonra tek istek (`save_commentary`): **Kod Yorumu** (proje özeti, dosya ve birim açıklamaları,
risk gerekçeleri) ve testlerin ulaşamadığı her yer için **neden ve hangi girdinin oraya ulaşacağı**. Başarısız olursa
Kod Haritası'ndaki deterministik içerikle devam edilir; test sonucu bu adıma bağlı değildir.

## 4. Kullanılabilirlik testi (`app/motor/ux/`)

Arayüz altyapısının (Playwright sandbox'ı, Keşif) üstünde, **ölçüm + yorum** ayrımıyla:
1. **UX Tarayıcı** (`sandbox/playwright/ux.py`, LLM yok): Keşif'in bulduğu en çok 8 sayfa masaüstü (1440 px) ve
   mobil (390 px) genişlikte açılır; ilk ekran görüntüsü, logo / menü / başlık / ana eylem butonu konumları, başlık
   hizaları, paragraf satır sayıları, metin / görsel alanı ve renkler (rolleriyle) ölçülür.
2. **Kurallar** (`olcum.py`, LLM yok): sayfa türü Z (görsel ağırlıklı) ya da F (metin ağırlıklı); okuma deseni
   denetimleri (logo sol üstte, başlıklar sağa yaslı değil, ana buton masaüstünde ve mobilde ilk ekranda, paragraf
   en çok 5 satır, uzun metinde ara başlık) ve renk denetimleri (palet, renk sayısı, aynı rengin farklı anlamlarda
   kullanılması, ana buton renginin tutarlılığı). **UX skoru = okuma deseni × 0,6 + renk uyumu × 0,4.** Başarısız her
   denetim kimlikli bir **bulgu adayı** olur.
3. **UX Yorumcu** (`yorumcu.py`, Gemini, görsel girdi): adaylar ve ekran görüntüleriyle her bulgunun başlığını,
   açıklamasını ve önerisini yazar. **Puan değiştiremez; adaya bağlı olmayan bulgu atılır; atladığı aday şablon
   metinle rapora girer.** Model yoksa ya da yanıt vermezse bulgular şablon metinle verilir.

Bu tasarım LLM'i yalnızca yorumcu olarak kullanır: sayılar ölçülebilir ve tekrar üretilebilir; aynı sitede Gemini'li
ve Gemini'siz çalıştırmanın skoru aynıdır.

## 5. Güvenlik ve dayanıklılık
- Kullanıcı kodu yalnızca ağı kapalı, sınırlı kapsayıcıda çalışır; testler ve kaynak salt okunur bağlanır.
- Ajan çıktıları güvenilmez sayılır: dosya yolları, boyutlar, test içerikleri denetlenir; sandbox çıktısı okunurken
  boyut sınırı uygulanır.
- Sırlar `.env`'de; sağlayıcı (GitHub / Google) token'ları saklanmaz, CodeGuard JWT'si üretilir. Sunumda backend
  internete açılırsa yeni hesap davetli e-postalarla sınırlanır (`docs/sunum-yayini.md`).
- Model hatası, kota ve token tavanı testi çökertmez: o ana kadarki sonuçla rapor verilir, "Sonuç eksik" uyarısıyla.

## 6. Kod haritası (dosyalar)
| Parça | Dosya |
|---|---|
| Gerçek motor, yönlendirme, sıra | `backend/app/motor/gercek_motor.py` |
| Rapor çevirici | `backend/app/motor/rapor.py` |
| LLM katmanı | `backend/app/motor/llm.py` |
| Sandbox çalıştırıcı | `backend/app/motor/sandbox.py`, `backend/sandbox/<dil>/` |
| Kod Haritası | `backend/app/analiz/kod_haritasi/` |
| Standardizasyon, geri bildirim | `backend/app/analiz/standart.py`, `geri_bildirim.py` |
| Birim ajanı | `backend/app/motor/birim/` (`graf.py`, `istemler.py`, `araclar.py`, `dogrulayici.py`, `denetim*.py`) |
| İçgörü Ajanı | `backend/app/motor/icgoru.py` |
| Arayüz, Erişilebilirlik | `backend/app/motor/arayuz/`, `backend/app/motor/erisim/` (bkz. `ajan-mimarisi-arayuz.md`) |
| Kullanılabilirlik | `backend/app/motor/ux/`, `backend/sandbox/playwright/ux.py` |
| Ölçüm | `backend/araclar/olcum.py`, `ajan_dene.py`, `arayuz_ajan_dene.py` |
