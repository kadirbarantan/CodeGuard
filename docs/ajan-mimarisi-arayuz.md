# Ajan mimarisi — Arayüz (E2E) testi ve Erişilebilirlik taraması

> CodeGuard ajan mimarisi dokümanının Arayüz bölümü (yazan: Hümeyra, 09.12.2026). Birim bölümü ve ortak
> katmanlar (LLM istemcisi, sandbox, gerçek motor, rapor) bütün dokümanda Kadir'in bölümündedir; burada yalnızca
> Arayüz'e özgü olanlar anlatılır. Kod: `backend/app/motor/arayuz/`, `backend/app/motor/erisim/`,
> `backend/sandbox/playwright/`.

## 1. Amaç ve kapsam

Arayüz testi, bir web sitesini gerçek bir tarayıcıda (Chromium, Playwright) kullanıcı gibi gezip kullanıcı
akışları için uçtan uca (E2E) testler yazar, çalıştırır ve sitenin sayfada yazan davranıştan saptığı yerleri
**Olası Hata** olarak raporlar.

- **Girdi:** sitenin adresi (URL) ya da yüklenen / GitHub'dan seçilen koddaki statik site (`index.html`).
  Başlatma komutu ya da derleme gerektiren uygulamalar henüz desteklenmiyor.
- **Birlikte seçim:** Birim + Arayüz seçilirse önce birim testi, sonra aynı çalıştırmada Arayüz testi koşar; rapor tek parçadır.
- **Model:** Gemini (ölçümde `gemini-3.8-flash`). Model seçimi ve istek sınırları ortak LLM katmanındadır.
- **Çıktı:** Playwright test dosyaları (pytest, senkron API), akış bazında sonuçlar, Olası Hatalar, etkileşim kapsamı.

## 2. Genel akış

Birimdeki Planla–Uygula–Doğrula döngüsünün Arayüz karşılığı; LangGraph ile kurulmuş bir durum grafı (`graf.py`):

```mermaid
flowchart LR
    A[UI Keşif<br/>LLM yok] --> B[UI Planlayıcı Ajan<br/>save_plan]
    B --> C[UI Test Yazıcı Ajan<br/>write_tests]
    C -->|karar: bitir| E[Sonuç / Rapor]
    C --> D[UI Doğrulayıcı<br/>Standardizasyon Katmanı<br/>LLM yok]
    D -->|geri bildirim, karar: devam| C
    D -->|karar: bitir| E
```

| Düğüm | LLM | Görev | Girdi → Çıktı |
|---|---|---|---|
| **UI Keşif** | Hayır | Siteyi gezer, Sayfa Haritası çıkarır, LLM'siz hataları bulur | URL / site → `sayfa_haritasi.json`, Keşif bulguları |
| **UI Planlayıcı** | Evet | Kullanıcı akışlarını önceliklendirip test planı yapar | Sayfa Haritası + zorunlu beklentiler → plan (en fazla 12 akış) |
| **UI Test Yazıcı** | Evet | Plana göre Playwright testlerini yazar ve sonraki turlarda düzeltir | plan + harita + geri bildirim → test dosyaları, Olası Hata bildirimleri |
| **UI Doğrulayıcı** | Hayır | Testleri kapsayıcıda çalıştırır, sınıflar, geri bildirim yazar, döngü kararını verir | test dosyaları → sonuçlar, kapsama, geri bildirim, karar |

- **Tur sınırı:** en fazla 3 tur (`AJAN_EN_FAZLA_TUR`, Arayüz'de 3 ile sınırlı).
- **Döngünün bitme koşulları** (Doğrulayıcı'nın kararı):
  1. Tur sınırına ulaşıldı.
  2. Çözülmemiş test kalmadı, etkileşim kapsamı ≥ %90 ve geri bildirimde plan eksiği, "yalnızca görünürlük" testi ya da hiçbir testin açamadığı sayfa yok.
  3. Son turda ilerleme olmadı (kapsama, geçen test, çözülmemiş test ve Olası Hata sayılarının hiçbiri iyileşmedi).

## 3. Düğümler

### 3.1 UI Keşif (Sayfa Haritası)
- Playwright kapsayıcısında başlangıç sayfasından en fazla **2 bağlantı derinliğine**, en fazla **15 sayfaya** gider.
- Her sayfa için: başlık, erişilebilirlik ağacından etkileşimli öğeler (`rol:ad` anahtarıyla), formlar, sayfa metni, yönlendirmeler.
- **Giriş:** giriş isteyen sayfalar varsa uydurma bir hesapla kayıt olup giriş yapar ve o sayfaları da gezer.
- **LLM'siz bulgular** (doğrudan Olası Hata): kırık bağlantı (4xx/5xx), sayfa açılışında JavaScript konsol hatası, 5xx yanıt.
- Site açılamazsa test anlaşılır bir mesajla durur ("Siteye ulaşılamadı … Adres doğru mu, site açık mı?").

### 3.2 UI Planlayıcı Ajan
- Araç: `save_plan` (function calling). Her akış: ad, sayfa, öncelik (1–3), adımlar, beklentiler.
- **Kahin (oracle) = sayfada yazan metin.** Beklentiler sitenin kendi etiketlerine, ipuçlarına, düğme adlarına ve sayaçlarına dayanmak zorundadır. Model "olması gereken" davranışı tahmin etmez; sayfanın söylediğini denetler.
- **Zorunlu beklentiler** (`kurallar.py`): Sayfa Haritası'ndan kodla çıkarılır ve isteme eklenir. Böylece hatayı ortaya çıkaran girdiler şansa bırakılmaz. Bunlar genel test tasarımı teknikleridir:
  - *Sınır değeri:* "en az N karakter" için N−1 ile ret ve N ile kabul.
  - *Zorunlu alan:* `*` ile biten her alan ayrı testte, tek başına boş bırakılır.
  - *Filtre:* karışık durumdaki kayıtlarla her filtrede yalnızca uygun kayıtların kaldığı denetlenir.
  - *Durum / sayaç:* kayıt ekleyip durum değiştirince özet yazılarının uyduğu denetlenir.
  - *Karakter sayacı:* "0 / N" sayacının yazılanla birlikte değiştiği denetlenir.
- Model plan döndürmezse **yedek plan** kullanılır: formu olan her sayfa bir akış, artı sayfalar arası gezinme.

### 3.3 UI Test Yazıcı Ajan
- Araç: `write_tests`. Alanlar: `files` (değişen dosyaların tam içeriği), `suspected_bugs`, `fixed_tests` (gerekçeyle düzeltilen kalan testler), `retracted_bugs` (geri çekilen Olası Hatalar).
- Her testin belge metninin ilk satırı `Akış: <ad>` olmalıdır; raporda testler bu etiketle akışlara bağlanır.
- **Kilitler** (modelin testi sitenin hatalı davranışına uydurmasını önler):
  - *Olası Hata kilidi:* Olası Hata işaretli test, önce `retracted_bugs` ile geri çekilmeden değiştirilemez.
  - *Kalan test kilidi:* kalan bir test gerekçesiz değiştirilir ya da silinirse eski hâline döndürülür.
  - *Beklenti kilidi:* gerekçeli düzeltmede bile beklenen değer değiştiyse ya da doğrulama silindiyse düzeltme reddedilir. Gerekçede site hatası denmişse test Olası Hata olarak işaretlenir.
  - *page_text dayanağı:* Olası Hata bildiriminde verilen `page_text` sayfa metninde aynen geçmelidir. Sayfada yazmayan bir kural hata sayılmaz.
- **Hile denetimi** (`denetim.py`, birimdekinin Playwright karşılığı). Şu testler reddedilir:
  - atlanan testler (`skip` / `xfail`);
  - `expect(...)` ya da `assert` içermeyen testler;
  - boş `except` ile hata yutan testler.

  Sözdizimi hatalı dosya kaydedilmez. Yalnızca "görünür" diyen testler (davranış denetlemeyen) geri bildirimde ayrıca işaretlenir.

### 3.4 UI Doğrulayıcı · Standardizasyon Katmanı
- Ajan değildir. Testleri Playwright kapsayıcısında çalıştırır ve sonuçları üç sınıfa ayırır:
  - `gecti`;
  - `kaldi`: testin hatası ya da Olası Hata; hangisi olduğuna Test Yazıcı gerekçesiyle karar verir;
  - `calistirilamadi`: ortam sorunu. Bunlar sayfa yükleme zaman aşımı, `net::ERR_*`, tur süresinin dolması ve kapsayıcının çalışmamasıdır. Testin hatası sayılmaz, Olası Hata olmaz.
- **Yeniden deneme:** yükleme zaman aşımı, ağ hatası ve `wait_for_url` zaman aşımıyla kalan testler bir kez daha çalıştırılır.
- **Geri bildirim** (Standardizasyon): ham Playwright çıktısı kısaltılır; hata başına 500 karakter, DOM parçası başına 900 karakterle sınırlanır. Test Yazıcı'ya şu bölümler gider:
  - kalan testler ve nedenleri;
  - geri alınan değişiklikler;
  - Olası Hata işareti kalkan testler: geçen testler ve birden çok öğeyle eşleşen (strict mode) bulucular;
  - planda olup testi yazılmamış akışlar;
  - yalnızca görünürlük denetleyen testler;
  - kapsanmayan öğeler.
- **Etkileşim kapsamı** (`kapsama.py`), birimdeki satır kapsamasının Arayüz karşılığıdır: testlerin tıkladığı, yazdığı ya da seçtiği öğeler bölü sitedeki etkileşimli öğeler. Payda, Sayfa Haritası'ndaki öğelerle testler sırasında görünen öğelerden oluşur; buna giriş sonrası açılan sayfalar ve sonradan eklenen satırlar da girer. Birçok sayfada tekrarlanan öğeler (menü, logo) tek bir "(ortak)" satırında sayılır.

## 4. Sandbox (çalıştırma ortamı)

Keşif de testler de Docker kapsayıcısında çalışır. İmaj `codeguard-sandbox-playwright:3`: Python, pytest, Playwright ve Chromium.

| Kural | Değer |
|---|---|
| Kullanıcı | root olmayan (1000), `cap_drop=ALL`, salt okunur kök dosya sistemi, tmpfs |
| Kaynak | 1 GB bellek, 1 CPU, 512 süreç |
| Süre | Keşif 180 sn; bir turun testleri 300 sn; test başına 30 sn; adım başına 5 sn |
| Ağ (URL) | `bridge`; kapsayıcıdan kullanıcının bilgisayarındaki siteye `host.docker.internal` ile |
| Ağ (koddan) | **`none`**: statik site kapsayıcının içinde sunulur (`/site` salt okunur), kod dışarıya istek atamaz |
| Bağlama | `/cikti` (sonuçlar), `/testler` (salt okunur), `/site` (salt okunur) |

- Durdur'a basılırsa ya da süre dolarsa kapsayıcı durdurulur; her durumda silinir.
- Kapsayıcı içi betik `sandbox/playwright/calistir.py`: `kesif` ve `test` kipleri. Öğe anahtarı `anahtar.js`.

## 5. Siteye bağlanma ve rapor

- Gerçek motor (`app/motor/gercek_motor.py`) Arayüz'e dört fonksiyonla bağlanır: `desteklenmiyor`, `hazirlik_eksigi`, `arayuz_testi`, `arayuz_raporu`. Sıra, Durdur, canlı akış ve plan çubuğu ortak katmandadır.
- **Canlı akış:** her düğüm bir adım yayımlar (ajan adı, tür, tur). Metrikler: etkileşim kapsamı, geçen test, Olası Hata, çalıştırılamayan test.
- **Rapor alanları** (Arayüz kısmı):
  - akışlar (`gecti`, `kaldi`, `calistirilamadi`);
  - test dosyaları (kod ve test başına sonuç);
  - Olası Hatalar (`kaynak: test | kesif`, sayfa, akış, gerekçe, test, adres);
  - etkileşim kapsamı ve kapsanmayan öğeler;
  - plan, turlar ve bitiş nedeni, düzeltilen ve geri alınan testler.
- **Eksik sonuç:** model hatası (kota, 503) olursa rapor "Sonuç eksik" ile işaretlenir; değerlendirilemeyen testler ayrıca sayılır. Sitede sarı uyarı kutusu çıkar. Kota ve 503 için `GEMINI_SUNUCU_SABIR_DK` ile artan aralıklarla yeniden denenir.

## 6. Başarım (K7) özeti

Ölçüm yöntemi: bir bulgu ancak ajanın testi **hatalı sitede kalıp düzeltilmiş sitede geçiyorsa** geçerli sayılır. Son sayım elle yapıldı. Ajan 06.12'de donduruldu (main `6361833`); ölçüm o sürümle yapıldı.

| Site | Çalıştırma | Geçerli yakalama (5 bilinen hata) | Yanlış alarm |
|---|---|---|---|
| Geliştirme sitesi (gorev-panosu; ajan buna bakılarak ayarlandı) | URL 3, koddan 1 | URL: 5, 5, 4 → ortalama **4,7/5**; koddan 5/5 | koddan 1 |
| Değerlendirme sitesi (kose-kafe; ajan görmedi) | 3 (2 koddan, 1 URL) | 3, 1, 2 → ortalama **2,0/5 (%40)**; başlık doğru sayılırsa 2,7/5 | 3 çalıştırmada toplam 2 |

**Sınırlılıklar:**
1. Model bugünün tarihini bilmiyor; tarihe bağlı kurallarda yanlış alarm çıkabiliyor.
2. Ayrı öğelerdeki metni tek metin gibi doğrulamak (Playwright bulucu seçimi) geçersiz kanıta yol açıyor.
3. Otomatik eşleştirme aynı sayfadaki hataları ayıramıyor; bu yüzden son sayım elle yapıldı.
4. Ölçüm 3 çalıştırma ve tek site ile sınırlı.
5. Geliştirme ve değerlendirme siteleri arasındaki fark (4,7 → 2,0), ayarlama sitesine aşırı uyumu ve genelleme sınırını gösteriyor.

Ölçüm sonrası istem değişikliği yapılmadı, çünkü yapılırsa ölçüm geçersiz olur.

## 7. Erişilebilirlik taraması (aynı altyapı, ajan değil)

Erişilebilirlik testi Arayüz'ün Keşif'ini ve sandbox'ını kullanır, ancak **LLM kullanmaz**: kurala dayalı bir WCAG 2.2 AA tarayıcısıdır (`app/motor/erisim/`, kapsayıcıda `sandbox/playwright/erisim.py`, imaj `:4`).

```mermaid
flowchart LR
    K[Keşif<br/>sayfalar, giriş] --> T[Sayfa başına denetimler]
    T --> R[Rapor çevirici<br/>ölçütler, ihlaller, uyum %]
    subgraph T[Sayfa başına denetimler]
      A1[axe-core 4.14.1]
      A2[Klavye: Tab sırası, odak görünürlüğü,<br/>tuzak, ulaşılamayan öğe]
      A3[320 px yeniden akış]
      A4[Form hatası duyurusu]
      A5[Altyazı, durdurulamayan hareket]
    end
```

- **Denetimler:**
  - axe-core kuralları;
  - klavye: Tab ile gezinti, odaklı ve odaksız stil karşılaştırması, aynı öğede takılma (tuzak), Tab'a girmeyen tıklanabilir öğeler;
  - 320 px genişlikte yatay kayma;
  - boş gönderilen formun hata metninin canlı bölgede ya da `aria-invalid` ile duyurulması;
  - altyazısız video;
  - "hareketi azalt" ayarı açıkken de süren, durdurulamayan sonsuz animasyon.
- **Rapor:**
  - 28 WCAG ölçütü `gecti / kaldi / uygulanmaz` olarak işaretlenir;
  - uyum % = geçen / denetlenen; %100, otomatik denetlenen ölçütlerde sorun bulunmadığı anlamına gelir, tam uyum belgesi değildir;
  - ihlaller önem derecesi ve engel grubuyla verilir: görme, az görme, hareket, işitme, bilişsel;
  - klavye tablosu ve kontrast ölçümleri yer alır;
  - koddan testte ihlaller kaynak dosyadaki satıra bağlanır.
- **Doğrulama:** 12 bilinen hatalı geliştirme sitesinde (`ornekler/erisim-deneme`) koddan ve URL ile 12/12 bulundu. Hatasız iki sitede yanlış alarm çıkmadı.
- **Sonraki aşama:** Gemini ile anlam denetimleri (alt metin ve bağlantı metni anlamlı mı) ve görme simülasyonu; Lighthouse.

## 8. Dosyalar

| Dosya | İçerik |
|---|---|
| `app/motor/arayuz/__init__.py` | gerçek motora bağlanan dört fonksiyon, `statik_site_bul` |
| `app/motor/arayuz/graf.py` | LangGraph döngüsü, kilitler, döngü kararı, sonuç derleme |
| `app/motor/arayuz/istemler.py`, `araclar.py` | istemler; `save_plan`, `write_tests` araç tanımları |
| `app/motor/arayuz/kurallar.py` | Sayfa Haritası'ndan zorunlu beklentiler |
| `app/motor/arayuz/denetim.py` | dosya adı, sözdizimi, hile denetimi, akış etiketi, test anahtarları |
| `app/motor/arayuz/dogrulayici.py` | çalıştırma, sınıflama, yeniden deneme, geri bildirim |
| `app/motor/arayuz/kapsama.py` | etkileşim kapsamı |
| `app/motor/arayuz/tarayici.py` | kapsayıcı çalıştırıcı, sınırlar, ağ |
| `app/motor/erisim/` | erişilebilirlik raporu çevirici, WCAG kural tablosu |
| `sandbox/playwright/` | Dockerfile, `calistir.py` (Keşif / test), `erisim.py`, `baslat.py`, `anahtar.js`, `axe.min.js` |
