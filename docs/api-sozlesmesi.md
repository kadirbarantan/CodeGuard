# API sözleşmesi (frontend ↔ backend)

Frontend'in `frontend/src/services/api.js` dosyasındaki her fonksiyonun backend'de hangi uca karşılık geldiğini ve verilerin biçimini tanımlar. Mock veriler bu biçimin örnekleridir. Backend aynı alanları aynı adlarla döndürür, böylece arayüz değişmez.

- **Durum:** ✅ backend'de hazır · ⏳ sıradaki adımlarda yazılacak (son güncelleme: 29.11.2026)
- **Adres:** yerelde `http://localhost:8000`. Frontend bu adresi `VITE_API_URL`'den okur; tanımlı değilse mock çalışır.
- **Biçim:** istek ve yanıtlar JSON. Alan adları frontend'deki gibi (`runId`, `profilTamam`, `maxRounds` …).
- **Giriş gereken uçlar:** `Authorization: Bearer <token>` başlığı. Token, kayıt ya da girişte döner (CodeGuard JWT, 7 gün).
- **Hata:** `{ "detail": "Kullanıcıya gösterilebilecek Türkçe mesaj" }`.
  - Durum kodları: 400 geçersiz istek, 401 giriş gerekli / hatalı, 404 bulunamadı (başkasının çalıştırması da 404), 409 çakışma, 413 yükleme çok büyük, 503 sunucu kurulumu eksik (ör. Docker kapalı).
  - 422 alan doğrulama hatasıdır; `detail` bir liste olur. Frontend formları aynı kuralları zaten kendisi denetlediği için normalde görülmez.
  - 500 beklenmeyen sunucu hatasıdır: yine `{ "detail": "Sunucuda beklenmeyen bir hata oluştu (HataTürü). Ayrıntı uvicorn penceresinde." }` döner ve CORS başlığı taşır; site mesajı gösterebilir (ayrıntı uvicorn penceresine yazılır). Site yalnızca sunucuya hiç ulaşamazsa "Sunucuya ulaşılamadı" der.
- Her kullanıcı yalnızca kendi çalıştırmalarını görür.

## 1. Kimlik ve profil

| api.js | Uç | Durum |
|---|---|---|
| `register(ad, eposta, sifre)` | `POST /auth/kayit` `{ ad, eposta, sifre }` → 201 kullanıcı + `token` · 409 e-posta kayıtlı · 403 kayıt davetli e-postalarla sınırlı | ✅ |
| `login(eposta, sifre)` | `POST /auth/giris` `{ eposta, sifre }` → 200 kullanıcı + `token` · 401 | ✅ |
| (sayfa yenilenince) | `GET /auth/me` → kullanıcı | ✅ |
| `updateProfile(eposta, profil)` | `PUT /auth/me/profil` `{ ad, meslek, digerMeslek, diller }` → kullanıcı | ✅ |
| `githubIleGiris()` (giriş penceresi) | `GET /auth/github-app/kur?giris=1` (açılır pencere, GitHub App, yalnızca kimlik) → token → `/auth/me` | ✅ (27.11'den beri GitHub App; eski `/auth/github/login` kullanılmıyor) |
| `githubBaglan()` (GitHub sekmesi, giriş yok) | `GET /auth/github-app/kur` (açılır pencere, GitHub App) → token → `/auth/me` | ✅ |
| `githubHesabiBagla()`, `githubRepoErisimiVer()` (girişli) | `POST /auth/github-app/bilet` → `{ bilet }` (5 dk) → `GET /auth/github-app/kur?bilet=` (açılır pencere) → token → `/auth/me` | ✅ |
| `googleIleGiris()` | `GET /auth/google/login` (açılır pencere) → token → `/auth/me` | ✅ |
| `forgotPassword(eposta)` | `POST /auth/sifre-sifirla` `{ eposta }` → her durumda `{ ok: true }` (kayıtlı olup olmadığı sezdirilmez) · 429 aynı IP'den 15 dk'da 10'dan fazla istek | ✅ (28.11) |
| `sifreBaglantisiKontrol(anahtar)` (yeni şifre ekranı açılınca) | `POST /auth/sifre-sifirla/kontrol` `{ anahtar }` → `{ eposta: "h***@ornek.com" }` · 400 geçersiz/süresi dolmuş/kullanılmış | ✅ (28.11) |
| `sifreYenile(anahtar, sifre)` | `POST /auth/sifre-yenile` `{ anahtar, sifre }` → kullanıcı + `token` · 400 geçersiz · 422 şifre < 8 | ✅ (28.11) |

**Şifre sıfırlama** (ayrıntı `docs/sifre-sifirlama.md`): e-postadaki bağlantı `FRONTEND_URL/#sifre-sifirla=<anahtar>` (30 dk, tek kullanımlık; yeni istek eskisini iptal eder). Şifre değişince o ana kadar verilmiş bütün token'lar 401 olur (WebSocket'te 4401). Yalnızca GitHub/Google ile açılmış hesaplar da bu yolla şifre belirleyebilir.

**Kurallar:** şifre en az 8 karakter. E-posta küçük harfe çevrilerek saklanır. Aynı e-postayla ikinci kayıt 409 döner. GitHub/Google'ın doğruladığı e-posta var olan bir hesapla eşleşirse o hesaba bağlanır. GitHub/Google ile açılmış (şifresiz) hesapla şifre girişi 401 döner. Sunucuda `KAYIT_IZINLI_EPOSTALAR` doluysa yalnızca listedeki e-postalar yeni hesap açabilir: e-posta kaydı 403, GitHub / Google ile ilk giriş açılır pencerede aynı mesaj ("Bu sunucuda yeni hesap yalnızca davetli e-postalarla açılabiliyor…"); var olan hesaba giriş ve bağlanma etkilenmez (docs/sunum-yayini.md).

**Kullanıcı nesnesi:**
```json
{
  "ad": "Hümeyra",
  "eposta": "humeyra@ornek.com",
  "meslek": "web", "digerMeslek": "", "diller": ["python", "js"],
  "profilTamam": true,
  "github": { "kullaniciAdi": "humeyra-gh", "repoErisimi": true },
  "google": null,
  "token": "…"
}
```
- `token` yalnızca kayıt/giriş yanıtında var.
- `github.repoErisimi`: GitHub App kurulu mu (kullanıcı repolarına erişim verdi mi). GitHub sekmesinin durum 3 / 4 ayrımı.
- `meslek`, `digerMeslek` ve `diller` profil doldurulunca gelir. `meslek`: `oyun | web | mobil | genel | diger`. `diller`: `csharp | python | js | php`. `digerMeslek` yalnızca meslek `diger` ise dolu (en fazla 100 karakter).

## 2. Test çalıştırma

| api.js | Uç | Durum |
|---|---|---|
| `startRun(config)` | `POST /runs` (multipart) → 201 `{ runId }` | ✅ |
| `subscribeRun(runId, onEvent)` | `WS /runs/{runId}/olaylar` | ✅ |
| `stopRun(runId)` | `POST /runs/{runId}/durdur` → `{ ok: true }` | ✅ |
| `getReport(runId)` | `GET /runs/{runId}/rapor` → rapor · 409 henüz bitmedi ya da hata | ✅ |
| `getFileSource(runId, yol)` | `GET /runs/{runId}/dosya?yol=app/posts.py` → `{ yol, kod }` | ✅ |
| `getQualityScore(runId)` | `GET /runs/{runId}/kalite` → `{ kaliteSkoru }` (hesaplanıyorsa `null`, frontend birkaç saniyede bir tekrar sorar) | ✅ |
| `getHistory()` | `GET /runs` → geçmiş listesi (en yeni ilk, en fazla 50) | ✅ |

> **Motor seçimi (29.11.2026):** testi hangi motorun çalıştıracağı `backend/.env`'deki `MOTOR` ile seçilir. Biçimler ikisinde de aynıdır.
> - `MOTOR=sahte` (varsayılan): adımlar ve rapor sitenin mock verileriyle üretilir (`backend/app/sahte_motor`). Docker ve Gemini gerekmez.
> - `MOTOR=gercek`: test ajanları (`backend/app/motor/gercek_motor.py`). **Birim testi Python, JavaScript / TypeScript, C# ve PHP projelerde** (JS/TS 02.12'den beri, testler Jest ile; C# 08.12'den beri, SDK tarzı .NET projeleri, testler xUnit ile; PHP 08.12'den beri, düz sınıflar ve fonksiyonlar, testler PHPUnit ile, yalnızca satır kapsaması: `coverage.dal` `null`); diğer seçimler test başlamadan 400 döner (bölüm 2.1). Aynı anda tek test çalışır, sonrakiler sırada bekler.
> - **Arayüz testi (30.11.2026):** `tur` içinde `arayuz` varsa (yalnızca Arayüz ya da Birim + Arayüz) seçim `backend/app/motor/arayuz`'a gider. Arayüz testi hazır olana kadar 400 `"Bu seçim henüz desteklenmiyor: … Arayüz testi …"` döner. Birim + Arayüz tek çalıştırmadır: önce birim, sonra arayüz; rapor tek parça (bölüm 2.3).

### 2.1 `POST /runs`: başlat
`multipart/form-data`, iki alan:
- `secim`: JSON metni
  ```json
  {
    "kaynak": "kod",
    "alan": "web", "dil": "python",
    "tur": ["birim", "arayuz"],
    "digerMetin": "", "url": "", "baslatmaKomutu": "",
    "ornek": null
  }
  ```
  - `ornek: "blog-api"`: dosya yüklemeden sunucudaki örnek projeyle test ("Örnek projeyle dene"). O zaman `dosyalar` gönderilmez, dil örnek projenin dili olur (blog-api: python; `"otopark"`: js, `"stok-takip"`: csharp ve `"kargo-takip"`: php, JS, C# ve PHP birim ajanlarının geliştirme projeleri, site şimdilik göstermiyor).
  - `kaynak`: `kod | url | github`.
  - `tur`: en az bir öğe, `birim | arayuz | kullanilabilirlik | erisilebilirlik` (K22).
  - Kurallar arayüzdekiyle aynı (`config/testStratejileri.js`): şimdilik yalnızca `web` alanı; `url` kaynağında `birim` olmaz, `dil` boştur ve adres http(s) olmalı; `kod` kaynağında `dil` zorunlu; `diger` alanında `digerMetin` zorunlu. Kurala uymayan seçim 400 döner, `detail` kullanıcıya gösterilebilir Türkçe mesajdır.
- `dosyalar`: yalnızca `kaynak = kod` iken. Bir ya da birden fazla dosya:
  - **Klasör seçildiyse:** her dosya ayrı parça, dosya adı **göreli yol** (`blog-api/app/posts.py`). Tarayıcıda `formData.append('dosyalar', dosya, dosya.webkitRelativePath)`.
  - **.zip ya da tek dosya:** tek parça.
  - **Sınırlar (K5):** toplam 5 MB, 200 dosya (zip açılmış hâliyle). `node_modules`, `bin`, `obj`, `venv`, `.venv`, `.git`, `__pycache__` atlanır. Aşılırsa 413.
  - Bütün dosyalar tek bir üst klasördeyse (`blog-api/...`) proje adı o klasörün adı olur; zipte üst klasör yoksa zip'in adı.
  - Bu üst klasör kaydedilirken atılır (`kaynak/app/...`). **Klasörün kendisi bir Python paketiyse** (kökünde `__init__.py` varsa, ör. `kutuphane/`) korunur: `kaynak/kutuphane/...`. Atılsa paketin adı kaybolur, paket içi import'lar kırılır ve testler toplanamaz (29.11).
  - **Güvenlik:** `../`, mutlak yol ve sürücü harfi içeren yollar 400 ile reddedilir; zipteki sembolik bağlantılar atlanır; şifreli zip kabul edilmez. Dosyalar yalnızca çalıştırmanın kendi klasörüne (`backend/yuklemeler/<runId>/kaynak`) yazılır.
- `kaynak = github` için `secim` içinde ek alan: `github: { repo, dal, commit, secilenler: [yol…] }` ve `dosyalar` gönderilmez (bölüm 3). ✅
- **Gerçek motorda (`MOTOR=gercek`) ek hatalar** (dosyalar kaydedilmeden, test başlamadan):
  - 400 `"Bu seçim henüz desteklenmiyor: …"`: başlatma komutlu uygulamada Kullanılabilirlik ya da Erişilebilirlik seçildiyse (ikisi de gerçek motorda URL ya da statik siteyle, tek başına ya da başka türlerle birlikte çalışır; mesajı `app/motor/ux` ve `app/motor/erisim` verir); Arayüz seçiminde (URL ya da kod) mesajı `app/motor/arayuz` verir. Mesaj neyin kaldırılacağını söyler; frontend `detail`'i "Testi Başlat" butonunun altında gösterir (kullanıcı seçimini değiştirene kadar kalır).
  - 503: sunucu kurulumu eksikse (Docker Desktop kapalı, sandbox imajı yok, `GEMINI_API_KEY` boş; `AJAN_LLM=sahte` iken örnek proje dışında bir proje). Docker denetimi en fazla 20 sn sürer; Docker yanıt vermezse (uyanıyor ya da takılmış) 503 "Docker 20 saniyede yanıt vermedi…" döner, istek sitenin 30 sn'lik sınırına düşmez.

### 2.2 `WS /runs/{runId}/olaylar`: canlı akış
- Tarayıcı WebSocket'e başlık ekleyemediği için bağlandıktan sonraki **ilk mesaj** `{ "token": "…" }` olur (10 sn içinde).
- Kapatma kodları: 4400 ilk mesaj gelmedi ya da bozuk · 4401 token geçersiz · 4404 test yok ya da başkasının.
- Sunucu önce o ana kadarki olayları sırayla, sonra yenilerini gönderir. Sayfa yenilenince akış baştan oynar. Kaldığı yerden devam için ilk mesaja `"sonSira": 7` eklenebilir.
- **Adım olayı**, `mock/runEvents.js` ile aynı:
  ```json
  {
    "type": "agent_step", "sira": 3,
    "agent": "Test Yazıcı Ajan", "kind": "LLM · Tur 1",
    "message": "pytest ile 46 birim testi yazıldı.",
    "round": 1, "maxRounds": 4,
    "grup": "Birim + Arayüz",
    "metrics": { "coverage": 34, "uiCovered": 0, "uiTotal": 24, "passed": 41, "bugs": 0 }
  }
  ```
  - `grup` yalnızca birden fazla test grubu seçiliyse gelir: `Birim + Arayüz | Kullanılabilirlik | Erişilebilirlik | Ortak`.
  - `metrics` birikimlidir (son olaydaki değer geçerlidir). Kullanılabilirlikte `{ ux, desen, renk, bulgu }`, erişilebilirlikte `{ uyum, lighthouse, ihlal, kritik }`.
  - Yalnızca denetim seçildiyse `round` ve `maxRounds` 1 olur.
  - **Gerçek motorda** her adımda ek alan `ilerleme` (0–1) gelir; sitedeki plan çubuğu bunu kullanır (sahte motorda yoktur, plan olay sayısından kestirilir). Ajan adları: `Planlayıcı Ajan`, `Test Yazıcı Ajan`, `Doğrulayıcı · Standardizasyon Katmanı`, `İçgörü Ajanı` (Kod Yorumu ve içgörüler), son adım `Raporlayıcı`; başka test çalışıyorsa ilk adım `Sıra` (bekliyor).
  - **Arayüz adımları** (gerçek motor): `UI Planlayıcı …`, `UI Test Yazıcı …`, `UI Doğrulayıcı …` adları birimdeki karşılıkları gibi ilerletir; adım kendi `ilerleme`sini taşıyabilir. Birim + Arayüz'de çubuğun ilk yarısı birim, ikinci yarısı arayüz; arayüz adımlarının `metrics`'inde kod kapsaması birimden gelir, `passed`, `bugs` ve `calistirilamadi` birimle toplanır. `Raporlayıcı` en sonda bir kez gelir.
- **Bitiş:** `{ "type": "done", "runId": "…" }`. Ardından frontend raporu ister.
- **Durduruldu:** `{ "type": "durduruldu" }` (Durdur'a basıldıktan sonra bağlantı açıksa).
- **Kurulum / başlatma hatası (K5):** `{ "type": "hata", "durum": "kurulumHatasi", "mesaj": "requirements.txt kurulamadı: …" }`.

### 2.3 Rapor
Biçim mock dosyalarıyla birebir aynı. Alanların tam listesi oradadır:
- **Kod testleri** (birim ve/veya arayüz): `mock/report.js`.
  - Ana alanlar: `proje`, `alan`, `dil`, `tur`, `tarih`, `turSayisi`, `ilkCoverage`, `ilkEtkilesim`, `coverage { testEdilebilir, toplam }`, `etkilesim { kapsanan, toplam }`, `testSayisi { birim, arayuz }`, `kaliteSkoru`, `dosyalar`, `icgoruler`, `akislar`, `sayfalar`, `olasiHatalar`, `testDosyalari`, `kodYorumu`.
  - Test sonucu durumu (K24): `durum: gecti | kaldi | calistirilamadi`, `calistirilamadi` ise `neden`.
  - `dosyalar[]` içinde kaynak kod gelmez; `GET /runs/{id}/dosya` ile istenir.
- **Kullanılabilirlik:** `mock/uxReport.js`. Gerçek motorda (10.12, belge 58) aynı biçim: `ux { skor, desen, renk }` (skor = desen × 0,6 + renk × 0,4, kurala dayalı ölçüm), `sayfalar [{ yol, desen: "Z" | "F", uyum, not }]`, `palet`, `renkNotu`, `bulgular [{ onem, baslik, sayfa, aciklama, oneri }]` (metni UX Yorumcu yazar; her bulgu bir ölçüme bağlı), ayrıca `eksik`, `uyari`. **Erişilebilirlik:** `mock/erisimReport.js`. Gerçek motorda Erişilebilirlik raporu aynı biçimdedir; `ozet.lighthouse` ve `simulasyon` `null` (henüz ölçülmüyor), kaynak koddan testte `ihlaller[].kaynak` `{dosya, satir, kod}` (`duzeltme` yok).
- **Birden fazla grup seçildiyse** (K22): `{ ...seçim, runId, tur: [...], turSayisi, parcalar: [{ id: "kod" | "ux" | "erisim", ad, rapor }] }`. Tek grup seçildiyse doğrudan o grubun raporu döner. Gerçek motor da (Birim / Arayüz + Kullanılabilirlik / Erişilebilirlik) bu biçimi kullanır; sıra kod → ux → erisim. Bir site denetimi tamamlanamazsa o parça `{ tur, durum: "hata", hata }` olur, öbür parçalar korunur (kod testi yoksa ve hepsi başarısızsa test `hata` ile biter). Birim + Arayüz'de arayüz testi çalıştırılamazsa birim raporu `eksik: true` ve nedeni yazan `uyari` ile verilir (10.12, belge 57).
- **URL ile testte** kaynak kod yoktur: `coverage: null`, `dosyalar: []`, birim sonuçları yok.
- **Gerçek motorun raporu** (29.11; Birim testi Python, JS/TS, C# ya da PHP, tek grup; Birim + Arayüz'de arayüz alanları aynı rapora eklenir: `etkilesim`, `ilkEtkilesim`, `akislar`, `sayfalar`, `testSayisi.arayuz`, `olasiHatalar` ve `testDosyalari`'nda `tur: "arayuz"` kayıtları):
  - `coverage { testEdilebilir, toplam, dal }` tam sayıdır (aşağı yuvarlanır). `etkilesim: { kapsanan: 0, toplam: 0 }`, `akislar: []`, `sayfalar: []`.
  - `olasiHatalar[]`: `{ tur: "birim", baslik, konum: "dosya:satır", dosya, satir, gerekce, test }`.
  - `testDosyalari[]`: ajanın yazdığı test dosyaları (`kod` dahil), sonuçlar son 3 çalıştırmadan.
  - `kodYorumu`: dal, hata yolu, bağımlılık ve risk Kod Haritası'ndan. Proje, dosya ve birim açıklamaları ile risk gerekçeleri İçgörü Ajanı'ndan (`kaynak: "llm"`, 30.11). Ajan yanıt veremezse açıklamalar kodun belge metinlerinden gelir (`kaynak: "harita"`). İçgörü Ajanı ciddi bir sorun (güvenlik, veri kaybı) gördüğünde birimin `risk`ini `yuksek` yapabilir. Birimde `testSayisi` kestirilemezse `null`.
  - `icgoruler`: kapsanmayan satırların açıklaması İçgörü Ajanı'ndan; yoksa Kod Haritası'ndaki dal ve hata yolu bilgisinden.
  - `kaliteSkoru: null`, `kaliteDurumu: "yok"`: mutasyon testi henüz yok; frontend "Henüz yok" gösterir ve kalite ucunu sormaz.
  - Ek alanlar (sitede henüz gösterilmiyor): `motor: "gercek"`, `model`, `bitisNedeni`, `incelenecekTestler` (son turda hâlâ kalan ama Olası Hata olarak işaretlenmediği için çıkarılan testler, `{ test, mesaj }`; testin hangi birimi denediği tahmin edilebildiyse ek olarak `birim`, `dosya`, `satir`, `birim_tahmini: true`), `duzeltilenTestler`.
  - **Sonuç eksik (09.12):** `eksik: true` ve `uyari` (kullanıcıya gösterilecek Türkçe metin): yapay zekâ modeli (kota, sunucu hatası) yanıt vermediği için ajan erken durdu; sayılar eksik olabilir. Sitede Test Özeti'nde sarı "Sonuç eksik" kutusu. Arayüz raporunda 05.12'den (belge 39), birim raporunda 09.12'den beri (`bitisNedeni` ajanın olağan bitiş nedenlerinden biri değilse). Eksik değilse `eksik: false`, `uyari: null`.
  - `GET /runs/{id}/dosya`: test edilen projenin kendi dosyası; yalnızca rapordaki `dosyalar`'da listelenen yollar verilir.
- **Gerçek motorda Arayüz raporu** (`app/motor/arayuz`, belge 36–40; yalnızca Arayüz ya da Birim + Arayüz):
  - Kaynak: site adresi (`kaynak: "url"`) ya da yüklenen koddaki **statik site** (kökte ya da alt klasörde `index.html`; ağı kapalı kapsayıcıda sunulur). Başlatma komutu ya da derleme isteyen uygulamalar henüz desteklenmiyor.
  - Yalnızca Arayüz'de satır kapsaması yoktur: `coverage: null`, `ilkCoverage: null`, `dosyalar: []`; sitede kapsama yerine etkileşim kapsamı (`etkilesim { kapsanan, toplam }`, `ilkEtkilesim`) gösterilir, Kod sekmesi gizlenir.
  - `akislar[]`: `{ ad, sayfa, durum: "gecti" | "kaldi" | "calistirilamadi", neden? }`. Testi olmayan akış rapora girmez.
  - `sayfalar[]`: sayfa başına etkileşim kapsamı.
  - `olasiHatalar[]` (`tur: "arayuz"`): `{ baslik, konum (sayfa), sayfa, akis, gerekce, test?, kaynak: "test" | "kesif", adres? }`. `kaynak: "kesif"`: Keşif sırasında görülen sorun (kırık bağlantı, konsol hatası …); `test` olmayabilir.
  - `testDosyalari[]` (`tur: "arayuz"`, yol `tests/arayuz/...`): `sonuclar { gecti, kaldi, calistirilamadi }`, `calistirilamayanlar [{ test, neden }]`, `kod`.
  - Ek alanlar: `bitisNedeni`, `eksik`, `uyari`, `incelenecekTestler` (son turda kalıp Olası Hata denmeyen testler).

### 2.4 Geçmiş: `GET /runs`
`mock/history.js` ile aynı biçimde bir liste:
```json
[{ "runId": "…", "proje": "blog-api", "kaynak": "kod", "url": "", "durum": "tamamlandi",
   "alan": "web", "dil": "python", "tur": ["birim", "arayuz"],
   "coverage": 94, "uxSkor": null, "erisimSkor": null, "tarih": "26.10.2026" }]
```
`durum`: `bekliyor | calisiyor | tamamlandi | durduruldu | kurulumHatasi | hata`. Frontend şimdilik `tamamlandi` ve `kurulumHatasi`'nı gösteriyor. `hata` ve `kurulumHatasi`'nda ek alan `hata` (açıklama) gelir. Sunucu yeniden başlarsa yarıda kalan testler `hata` olur.

## 3. GitHub repo erişimi (✅ 27.11.2026, GitHub App; kurulum: `docs/github-app.md`)
Hepsi giriş ister. Biçimler api.js'teki mock'la aynı.

| api.js | Uç | Yanıt |
|---|---|---|
| `getGithubRepolari()` | `GET /github/repolar` | `[{ ad: "sahip/repo", gizli, dil }]` (`dil`: `python \| js \| csharp \| php \| null`) |
| `getGithubDallari(repo)` | `GET /github/dallar?repo=` | `[{ ad, commit }]` (varsayılan dal ilk; `commit` kısa SHA) |
| `getGithubAgaci(repo, dal)` | `GET /github/agac?repo=&dal=` | `[{ yol, boyut }]` (yalnızca dosyalar; içerik indirilmez) |
| `getGithubBaglami(repo, dal, secilenler, tur)` | `POST /github/baglam` `{ repo, dal, secilenler, tur }` | `{ baglam: [{ yol, neden }], tumRepo }` |

- **410:** kullanıcı repolarına erişim vermemiş ya da App'i GitHub'da kaldırmış. Site "Repolarına erişim ver" adımına döner. Backend kurulum kaydını siler.
- **404:** repo/dal yok ya da erişim verilmemiş. **502:** GitHub'a ulaşılamadı. **429:** GitHub istek sınırı.
- **Test başlatma (`POST /runs`, `kaynak: "github"`):** backend dalın son commit'ini zip arşivi olarak indirir (git clone değil). Hedef dosyalar + bağlam `yuklemeler/<runId>/kaynak/` altına, repodaki yollarıyla açılır. 5 MB / 200 dosya sınırı aynıdır. Bağlam backend'de yeniden hesaplanır; sitenin gönderdiği listeye güvenilmez. Kaydedilen `secim.github`:
  - `commit`: indirilen commit'in tam SHA'sı;
  - `secilenler`: **hedef dosyalar** (repoda bulunanlar). Testler bunlara yazılır, kapsama bunlarda ölçülür;
  - `baglam`: otomatik eklenen dosyalar. Çalışması için gerekir, test edilmez.

  **Motor için (Kadir):** kod yüklemede klasördeki her dosya hedeftir; GitHub'da yalnızca `secim.github.secilenler` hedeftir.
- Seçilen dosyaların hiçbiri dalda yoksa 409 (dal güncellenmiş olabilir).

## 4. Veritabanı karşılıkları (`backend/app/modeller.py`)
| Tablo | Ne tutar |
|---|---|
| `kullanicilar` | hesap, şifre özeti (Argon2id), GitHub/Google bağlantısı, GitHub App kurulumu (`github_kurulum_id`, göç 0002), `sifre_degisme` (göç 0003), `profil` (JSON) |
| `sifre_sifirlamalar` | şifre sıfırlama bağlantıları: anahtarın SHA-256 özeti, bitiş, kullanıldı mı (göç 0003) |
| `calistirmalar` | `runId`, sahibi, `proje`, `secim` (JSON), `durum`, `ozet` (geçmiş listesindeki skorlar), `hata` |
| `olaylar` | canlı akış olayları, `sira` ile (sayfa yenilenince tekrar oynatmak için) |
| `raporlar` | getReport'un döndürdüğü nesnenin tamamı (JSON), `kalite_skoru` |

## 5. Frontend bağlantısı (✅ 26.11.2026)
`frontend/src/services/api.js` iki modda çalışır: `VITE_API_URL` tanımlıysa (ör. `frontend/.env.local`) yukarıdaki uçlara gider, değilse mock veriyle çalışır.
- **Yükleme:** `dosyaOlcum.js` seçilen dosyaları göreli yollarıyla tutar (`dosya.dosyalar: [{ yol, dosya }]`); `startRun` bunları `dosyalar` olarak gönderir. "Örnek projeyle dene"de dosya yerine `secim.ornek = "blog-api"`.
- **Token:** giriş/kayıt yanıtındaki `token`, kullanıcıyla birlikte `localStorage`'daki `kullanici`'ya yazılır; her istekte `Authorization: Bearer` olarak eklenir. Sayfa açılınca `GET /auth/me` ile doğrulanır.
- **Oturum düşmesi:** herhangi bir uçtan 401 (giriş/kayıt hariç) ya da WebSocket 4401 gelirse `codeguard:oturum-dustu` olayı yayılır; App çıkış yapar, giriş penceresini açar ve "Oturumun sona erdi" bildirimi gösterir. Test başlatırken düştüyse girişten sonra test kendiliğinden başlar.
- **Canlı akış:** WebSocket; bağlantı koparsa `sonSira` ile en fazla 3 kez yeniden bağlanır. `hata` ya da beklenmedik `durduruldu` gelirse ana ekrana dönülür ve mesaj bildirim olarak gösterilir.
- **Hata mesajları:** backend'in `detail` metni gösterilir: giriş penceresinde (ör. "E-posta ya da şifre hatalı."), profil formunda, test başlatmada ve raporu açarken sağ alttaki bildirimde.
- **Kalite skoru:** `GET /runs/{id}/kalite` 2 sn'de bir sorulur (en fazla ~1 dk).
- **Geçmiş:** `durduruldu`, `hata`, `calisiyor` durumları ayrı rozetle gösterilir; tamamlanmamış teste tıklanınca rapor yerine açıklaması (`hata` alanı) çıkar.
- **CORS:** backend yalnızca `.env`'deki `FRONTEND_URL`'den (varsayılan `http://localhost:5173`) gelen tarayıcı isteklerini kabul eder; siteyi `127.0.0.1` değil `localhost` adresinden aç.
- Henüz yok: şifre sıfırlama (gerçek modda "henüz hazır değil" mesajı), GitHub repo seçimi (bölüm 3).
