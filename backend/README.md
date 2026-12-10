# Backend

FastAPI uygulaması. Şu an olanlar:

- E-posta + şifreyle kayıt ve giriş, profil kaydı, şifre sıfırlama (`../docs/sifre-sifirlama.md`); GitHub (GitHub App, `../docs/github-app.md`) ve Google ile giriş (`../docs/google-oauth.md`).
- PostgreSQL veritabanı.
- Test çalıştırma: kod yükleme (klasör / .zip / tek dosya, örnek proje ya da URL), canlı akış (WebSocket), durdurma, rapor, Geçmiş Testlerim.
- GitHub repo erişimi (GitHub App): repo · dal · dosya seçimi, Bağlam Çözümleyici, seçilen dosyaları indirip test etme. Kurulum: `../docs/github-app.md`.
- **Sahte motor (geçici):** gerçek test ajanı yazılana kadar canlı akış adımlarını ve raporu sitenin mock verileriyle üretir. Gerçek motor (Faz 3–4) geldiğinde yalnızca `app/sahte_motor` değişir; uçlar aynı kalır.

Uçların ve verilerin biçimi: `../docs/api-sozlesmesi.md`. Gerçek motor: sandbox (`sandbox/`, `app/motor/sandbox.py`), örnek proje (`ornekler/`), Kod Haritası (`app/analiz/`) ve birim ajanı (`app/motor/birim/`, Faz 4). Birim ajanı şimdilik deneme betiğiyle çalışıyor; siteye bağlanması sıradaki adım (bkz. Claude projesi belge 18 ve 25).

## Gerekenler

- Python 3.11 ya da üstü
- Docker Desktop (veritabanı ve sandbox için; açık olmalı)

## İlk kurulum (bir kez)

Komutlar `backend` klasöründe çalıştırılır.

```bash
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # macOS/Linux: cp .env.example .env  → JWT_SECRET'ı doldur
docker compose up -d            # veritabanını başlat
alembic upgrade head            # tabloları kur
```

`JWT_SECRET` üretmek için: `python -c "import secrets; print(secrets.token_urlsafe(48))"`

Şifre sıfırlama e-postası için ayar gerekmez: `SMTP_*` satırları boşsa bağlantı uvicorn penceresine yazılır. Gerçek e-posta (Gmail uygulama şifresi) için: `../docs/sifre-sifirlama.md`.

GitHub sekmesini gerçek GitHub'la denemek için ayrıca kendi GitHub App'ini oluştur ve `GITHUB_APP_*` satırlarını doldur: `../docs/github-app.md`. Doldurmazsan diğer her şey çalışır; yalnızca GitHub sekmesi "ayarlar eksik" der.

## Her çalışmada

```bash
.venv\Scripts\activate
docker compose up -d            # Docker Desktop açıksa veritabanı birkaç saniyede kalkar
uvicorn app.main:app --reload --reload-dir app --port 8000
```

- API belgesi (uçları tarayıcıdan denemek için): http://localhost:8000/docs
- Kurulum kontrolü: http://localhost:8000/saglik → `{"api": "çalışıyor", "veritabani": "bağlı"}`

### Test çalıştırmayı denemek (`/docs`)

1. `POST /auth/giris` ile giriş yap, yanıttaki `token`'ı kopyala.
2. Sayfanın sağ üstündeki **Authorize** düğmesine bas, token'ı yapıştır (başına `Bearer` yazmadan) ve Authorize de. Artık bütün uçlar bu token'la çağrılır.
3. `POST /runs` → Try it out.
   - `secim`: `{"kaynak": "kod", "alan": "web", "dil": "python", "tur": ["birim"], "ornek": "blog-api"}` (örnek projeyle; dosya seçme)
   - ya da `"ornek"` olmadan `dosyalar`'a bir .zip seç.
4. Yanıttaki `runId` ile canlı akışı terminalde izle: `python araclar/canli_izle.py <runId> <token>`
5. Bitince `GET /runs/{run_id}/rapor` ve `GET /runs` (geçmiş).

Frontend'i gerçek backend'le çalıştırmak için `frontend/.env` dosyasına `VITE_API_URL=http://localhost:8000` yaz. Yazmazsan frontend mock veriyle çalışır.

## Sandbox (test motoru, Faz 3)

Kullanıcının kodu ve testler bu makinede değil, ağı kapalı ve sınırlı Docker kapsayıcılarında çalışır. Kurallar ve ayrıntı: `sandbox/README.md`.

```bash
docker build -t codeguard-sandbox-python:1 sandbox/python      # imajı kur (bir kez)
python araclar/sandbox_dene.py ornekler/blog-api ornekler/blog-api-referans-testler
python araclar/sandbox_dene.py ornekler/blog-api sandbox/python/guvenlik-testleri
```

İlki 31 test çalıştırır, bilinen 6 hata yüzünden 6'sı kalır (`ornekler/README.md`). İkincisinde 8 testin hepsi geçmelidir.

JS/TS imajı (Node 22, Jest; birim ajanı JS/TS projelerde bunu kullanır):

```bash
docker build -t codeguard-sandbox-js:2 sandbox/js              # imajı kur (bir kez; :1 kurulduysa :2'yi de kur)
python araclar/sandbox_dene.py sandbox/js/guvenlik-testleri sandbox/js/guvenlik-testleri --dil js
python araclar/sandbox_dene.py ornekler/otopark ornekler/otopark-referans-testler
```

Güvenlik testlerinin 8'i de geçmelidir. otopark'ta 56 testten bilinen 5 hata yüzünden 5'i kalır.

C# imajı (.NET 10 SDK, xUnit, coverlet; ~1,5 GB):

```bash
docker build -t codeguard-sandbox-csharp:2 sandbox/csharp      # imajı kur (bir kez)
python araclar/sandbox_dene.py sandbox/csharp/guvenlik-testleri/proje sandbox/csharp/guvenlik-testleri/testler --dil csharp
```

Güvenlik testlerinin 9'u da geçmeli, kapsama %100 olmalı.

PHP imajı (PHP 8.3, PHPUnit 11, pcov; satır kapsaması, dal ölçülmez):

```bash
docker build -t codeguard-sandbox-php:1 sandbox/php      # imajı kur (bir kez)
python araclar/sandbox_dene.py sandbox/php/guvenlik-testleri/proje sandbox/php/guvenlik-testleri/testler --dil php
```

Güvenlik testlerinin 9'u da geçmeli, kapsama %100 olmalı.

## Arayüz testi: sandbox ve UI ajanları (Faz 5, belge 33 ve 36)
Keşif ve Arayüz (E2E) testleri ayrı bir imajda çalışır: Python + Playwright + Chromium (~1 GB, D diskindeki Docker verisine).
```
docker build -t codeguard-sandbox-playwright:3 sandbox/playwright   # imajı kur (bir kez; eski etiket kurulduysa :3 kısa sürer)
docker build -t codeguard-sandbox-playwright:6 sandbox/playwright   # Erişilebilirlik taraması + görme simülasyonu (belge 53, 61; :4 yerine, kısa sürer)
docker build -t codeguard-sandbox-playwright:5 sandbox/playwright   # Kullanılabilirlik ölçümü (belge 58; ux kipi, kısa sürer)
python -m http.server 8080 --directory ornekler/gorev-panosu        # geliştirme sitesi (ayrı pencerede)
python araclar/arayuz_dene.py http://localhost:8080 ornekler/gorev-panosu-referans-testler
python araclar/arayuz_ajan_dene.py http://localhost:8080 --sahte   # UI ajanları, anahtarsız (sahte senaryo)
python araclar/arayuz_ajan_dene.py http://localhost:8080           # UI ajanları, Gemini ile
```
- Keşif siteyi gezer (forma dokunmadan) ve Sayfa Haritası'nı çıkarır: sayfalar, etkileşimli öğeler, formlar, kırık bağlantılar, konsol hataları.
- Testler pytest + Playwright (Python). Kapsayıcının ağı açıktır ama tarayıcı yalnızca hedef sitenin adresine istek atabilir; diğer istekler durdurulur. Bilgisayardaki site (`localhost`) kapsayıcıdan `host.docker.internal` ile görülür, adres kendiliğinden çevrilir.
- Sonuçta: geçen / kalan testler, kalan her testin süzülmüş hatası (satır, hata, adres, yakın DOM) ve etkileşim kapsamı (sayfa bazında, kapsanmayan öğelerle).
- UI ajanları (`app/motor/arayuz`): UI Keşif → UI Planlayıcı → UI Test Yazıcı → UI Doğrulayıcı, en fazla 3 tur. Sitede yalnızca Arayüz + site adresi (URL) seçimiyle çalışır (`MOTOR=gercek`); koddan başlatma sonraki adım.

## Kod Haritası (test motoru, Faz 3)

Kodu çalıştırmadan okur (tree-sitter) ve her fonksiyon, metot ve sınıf için bir kart çıkarır: imza, satırlar, belge metni, dallar, hata yolları, bağımlılıklar, risk (K4). Docker gerekmez.

```bash
python araclar/kod_haritasi_dene.py ornekler/blog-api                 # özet ve birim listesi
python araclar/kod_haritasi_dene.py ornekler/blog-api --ajan          # Planlayıcı ajanın göreceği metin
python araclar/kod_haritasi_dene.py ornekler/blog-api --birim app/posts.py::create_post   # bir birimin kaynağı
python araclar/sandbox_dene.py ornekler/blog-api ornekler/blog-api-referans-testler --geri-bildirim
python araclar/kod_haritasi_dene.py ../frontend/src --dil js       # JavaScript/TypeScript okuyucusu
```

Sonuncusu sandbox sonucunu haritayla birleştirir: "satır 42-43 çalışmadı" yerine "`list_posts`: `except ValueError` hiç tetiklenmedi; bu yol 400 döndürüyor" der. Ajan bir sonraki turda bunu görür.

## Birim ajanı (test motoru, Faz 4)

Planlayıcı → Test Yazıcı → Doğrulayıcı döngüsü (LangGraph, K9): Planlayıcı Kod Haritası'ndan plan çıkarır, Test Yazıcı pytest (Python) ya da Jest (JavaScript/TypeScript) testleri yazar, Doğrulayıcı testleri sandbox'ta çalıştırıp kapsanmayan dalları ve kalan testleri geri bildirir. En fazla 4 tur; kodun belgelenen davranıştan saptığı yerler Olası Hata olarak işaretlenir (K6). Docker Desktop açık olmalı.

```bash
python araclar/ajan_dene.py ornekler/blog-api --sahte    # API anahtarı olmadan, önceden yazılmış yanıtlarla (akışı dener)
python araclar/gemini_dene.py                            # Gemini bağlantısı (1 istek)
python araclar/ajan_dene.py ornekler/blog-api            # Gemini ile (.env: GEMINI_API_KEY, GEMINI_MODEL)
python araclar/ajan_dene.py ornekler/blog-api --tek-atis # K7 karşılaştırması: tek tur, geri bildirim ve düzeltme yok
python araclar/ajan_dene.py ornekler/otopark --sahte     # JavaScript (Jest); dil package.json'dan anlaşılır (--dil js)
python araclar/ajan_dene.py ornekler/stok-takip --sahte  # C# (xUnit); dil .csproj'dan anlaşılır (--dil csharp)
python araclar/ajan_dene.py ornekler/kargo-takip --sahte # PHP (PHPUnit); dil composer.json'dan anlaşılır (--dil php)
```

- Gemini anahtarı: Google AI Studio → Get API key. `.env`'e `GEMINI_API_KEY=` satırı olarak yazılır; commit edilmez, kimseyle paylaşılmaz.
- Ücretsiz katmanda günlük istek sınırı var: bir çalıştırma ~5–8 istek. Varsayılan model günlük kotası geniş olan `gemini-3.5-flash-lite`.
- Ücretsiz katmanda gönderilen kod Google ürünlerini geliştirmek için kullanılabilir; yalnızca örnek ya da açık kaynak kodla dene.
- Çıktılar `ajan-ciktilari/<tarih-saat>-<proje>/` altında: son testler, `sonuc.json`, model çağrılarının günlüğü, istemler ve sandbox'ın ham çıktıları (GitHub'a gönderilmez).

**Ölçüm (K7, `araclar/olcum.py`):** değerlendirme projelerinde (`ornekler/degerlendirme/<proje>/` + `<proje>-bilinen-hatalar.json`) ajanı döngü ve tek atış kiplerinde 3'er kez çalıştırır, sonuçları toplar. Kaldığı yerden devam eder (aynı komut yeniden çalıştırılır).

```bash
python araclar/olcum.py --tekrar 1          # önce her proje × kip bir kez
python araclar/olcum.py                     # 3 tekrara tamamla
python araclar/olcum.py --yeniden-eksik     # model hatasıyla (kota, 503) yarıda kalanları yeniden çalıştır
python araclar/olcum.py --klasor ornekler --sahte --tekrar 1 --cikti olcum-sonuclari/deneme  # kota harcamadan dene
```

Çıktılar `olcum-sonuclari/k7/` altında (GitHub'a gönderilmez): `olcum.csv` (her çalıştırma bir satır), `ozet.md` (proje × kip, dil ve genel ortalamalar), `elle-inceleme.md` (bilinen listede olmayan ve belirsiz Olası Hatalar; tezdeki son sayım için elle sınıflandırılır).

### Siteyi gerçek motorla çalıştırmak (Faz 4 adım 11)
Varsayılan olarak site sahte motorla çalışır (örnek verilerle). Gerçek ajan için `.env`'e şunu ekle ve uvicorn'u yeniden başlat:
```
MOTOR=gercek
```
- Gerekenler: Docker Desktop açık, sandbox imajı kurulu (yukarıda), `GEMINI_API_KEY` dolu.
- Birim testi **Python**, **JavaScript / TypeScript**, **C#** ve **PHP** projelerde (kod yükleme, GitHub ya da "Örnek projeyle dene"); her dilin sandbox imajı gerekir (yukarıda).
- **Kullanılabilirlik** (`app/motor/ux/`, belge 58) ve **Erişilebilirlik** (`app/motor/erisim/`, belge 53): site adresiyle (URL) ya da yüklenen koddaki statik siteyle, tek başına ya da başka türlerle birlikte; rapor parçalara ayrılır. Kullanılabilirlik `codeguard-sandbox-playwright:5` ister; Gemini anahtarı yoksa (ya da `AJAN_LLM=sahte`) bulgular ölçüm şablonlarıyla yazılır. Geliştirme sitesi `ornekler/ux-gelistirme` (5 bilinen sorun).
- **Arayüz testi** `app/motor/arayuz/`'a bağlı (yalnızca Arayüz ya da Birim + Arayüz). Arayüz testi hazır olana kadar bu seçimler de "henüz desteklenmiyor" der. Birim + Arayüz'de önce birim, sonra arayüz çalışır; rapor tek parça olur.
- Gemini anahtarı olmadan denemek için `AJAN_LLM=sahte`: yalnızca "Örnek projeyle dene" çalışır, yanıtlar `ornekler/sahte-ajan/<örnek>` senaryosundan gelir (Docker yine gerekir). Site şimdilik blog-api'yi gösterir; JS, C# ve PHP örnekleri API'den denenir (`"ornek": "otopark"`, `"ornek": "stok-takip"`, `"ornek": "kargo-takip"`).
- Aynı anda tek test çalışır; ikinci test "Sıra" adımıyla bekler.
- Her çalıştırmanın ajan çıktıları `yuklemeler/<runId>/` altında: `sonuc.json` (ölçüm için), istemler, sandbox çıktıları.
- Testler bitince İçgörü Ajanı tek istekle kodu yorumlar ve testlerin ulaşamadığı satırları açıklar (Kod Yorumu ve Kod sekmeleri). Yanıt alınamazsa rapor kodun belge metinleriyle kalır.

### Sunumda Vercel'deki siteden gerçek motor
Backend bu bilgisayarda çalışır, Cloudflare Quick Tunnel ona herkese açık bir HTTPS adresi verir, Vercel'deki site o adrese bağlanır. Adım adım: `docs/sunum-yayini.md` (`.env`: `EK_SITE_ADRESLERI`, `KAYIT_IZINLI_EPOSTALAR`).

## Tabloyu değiştirince

`app/modeller.py`'yi değiştirdikten sonra:

```bash
alembic revision --autogenerate -m "ne değişti"   # alembic/versions altına yeni göç dosyası
alembic upgrade head
```

Üretilen göç dosyası commit'e eklenir. Diğer kişi `git pull` sonrası yalnızca `alembic upgrade head` çalıştırır.

## Klasörler

```
docker-compose.yml     geliştirme veritabanı (PostgreSQL 17)
alembic.ini, alembic/  veritabanı göçleri
araclar/
├── canli_izle.py      bir testin canlı akışını terminalde izler
├── ornek_veri_uret.mjs  sahte motorun örnek verisini frontend mock'larından üretir
├── sandbox_dene.py    bir projeyi ve testleri sandbox'ta çalıştırıp sonucu yazar (--geri-bildirim)
├── kod_haritasi_dene.py  bir projenin Kod Haritası'nı yazar
├── ajan_dene.py       birim ajanını bir projede çalıştırır (--sahte: anahtarsız)
├── arayuz_dene.py     bir sitede Keşif'i ve (verilirse) Playwright testlerini çalıştırır; etkileşim kapsamını yazar
├── arayuz_ajan_dene.py  UI ajanlarını bir sitede çalıştırır (--sahte: anahtarsız), bilinen hatalarla karşılaştırır
└── gemini_dene.py     Gemini anahtarını ve bağlantısını dener
ornekler/              hataları önceden bilinen örnek projeler (blog-api, otopark, stok-takip, kargo-takip; Arayüz için gorev-panosu), referans testleri, bilinen hata listesi, sahte ajan senaryosu
sandbox/               sandbox imajları (python/ ve js/: Dockerfile, araçlar, kapsayıcı içi betik; playwright/: Arayüz testi imajı,
                       Keşif ve test betiği, pytest eklentisi codeguard_ui.py, öğe anahtarı betiği anahtar.js)
app/
├── main.py            FastAPI uygulaması, CORS, /saglik; açılışta yarım kalan testleri kapatır
├── ayarlar.py         .env okuma
├── db.py              veritabanı bağlantısı (SQLAlchemy)
├── posta.py           e-posta gönderimi (SMTP; ayar yoksa uvicorn penceresine yazar)
├── modeller.py        tablolar: kullanicilar, calistirmalar, olaylar, raporlar, sifre_sifirlamalar
├── calistirma/        test çalıştırma
│   ├── router.py      POST /runs, /runs/{id}/durdur, /rapor, /dosya, /kalite, GET /runs
│   ├── canli.py       WS /runs/{id}/olaylar (canlı akış)
│   ├── secim.py       test seçiminin kuralları
│   ├── yukleme.py     güvenli yükleme ve zip açma (5 MB / 200 dosya)
│   └── kayit.py       çalıştırma, olay ve rapor kayıtları
├── github/            GitHub repo erişimi (GitHub App)
│   ├── router.py      GET /github/repolar, /dallar, /agac · POST /github/baglam
│   ├── uygulama.py    App JWT'si (.pem) → kurulum token'ı
│   ├── repo.py        repo, dal, ağaç, dosya içeriği; test için zip arşivini indirip açma
│   └── baglam.py      Bağlam Çözümleyici (manifestler + import grafiği)
├── sahte_motor/       GEÇİCİ: adımları ve raporu mock verilerle üretir
│   ├── motor.py       çalıştırma döngüsü
│   ├── olaylar.py     canlı akış adımları (frontend runEvents.js ile aynı)
│   ├── rapor.py       rapor (frontend api.js getReport ile aynı)
│   └── ornek_veri.json  frontend mock'larından üretilir, elle düzenlenmez
├── motor/             gerçek test motoru (Faz 3–4)
│   ├── gercek_motor.py  sitenin "Testi Başlat"ını ajanlara bağlar (MOTOR=gercek; sahte motorla aynı calistir(run_id));
│   │                  Birim + Arayüz'de önce birim, sonra arayüz; sıra, Durdur, canlı akış, ilerleme çubuğu
│   ├── icgoru.py      İçgörü Ajanı: Kod Yorumu ve kapsanmayan satırların açıklaması (tek istek)
│   ├── rapor.py       ajanın sonucunu sitenin rapor biçimine çevirir
│   ├── sandbox.py     testleri Docker kapsayıcısında K5 kurallarıyla çalıştırır (Oturum: kurulum bir kez, test her tur)
│   ├── llm.py         dil modeli katmanı: Gemini, sahte model, dakikalık sınır, yeniden deneme, token tavanı ve günlük
│   ├── birim/         birim ajanı (LangGraph): graf.py düğümler, istemler.py, araclar.py, denetim.py hile denetimi,
│   │                  dogrulayici.py sandbox + geri bildirim, sahte_senaryo.py
│   └── arayuz/        Arayüz (E2E) testi: UI Planlayıcı → UI Test Yazıcı → UI Doğrulayıcı (gercek_motor'un çağırdığı
│                      dört fonksiyon __init__.py'de: desteklenmiyor, hazirlik_eksigi, arayuz_testi, arayuz_raporu);
│                      tarayici.py Playwright sandbox'ı (Keşif, test), kapsama.py etkileşim kapsamı
├── analiz/            Kod Haritası ve Standardizasyon Katmanı (Faz 3)
│   ├── standart.py    JUnit / Cobertura çıktılarını kısa özete çevirir
│   ├── kod_haritasi/  Kod Haritası (K4): __init__.py ortak kısım, python.py ve javascript.py (JS/TS) okuyucuları (tree-sitter)
│   └── geri_bildirim.py  kapsamayı haritayla birleştirip ajana Türkçe geri bildirim üretir
└── auth/
    ├── eposta.py      /auth/kayit, /auth/giris
    ├── sifre_sifirlama.py  /auth/sifre-sifirla, /sifre-sifirla/kontrol, /sifre-yenile
    ├── sifre.py       şifre özetleme (Argon2id)
    ├── github.py      ESKİ OAuth App girişi; 27.11.2026'dan beri siteden çağrılmıyor (github_app.py kullanılıyor)
    ├── github_app.py  /auth/github-app/kur, /callback, /bilet (GitHub ile giriş + GitHub sekmesi: repo erişimi)
    ├── google.py      /auth/google/login, /auth/google/callback (OpenID Connect + PKCE)
    ├── pencere.py     açılır pencerenin son sayfası (sonucu FRONTEND_URL'e iletir)
    ├── oturum.py      /auth/me, /auth/me/profil; şifre değişmeden önceki oturumları reddeder
    ├── token.py       CodeGuard JWT üretme/çözme
    └── kullanicilar.py  kullanıcı deposu (veritabanı)
```

## Sorun çıkarsa

- **"Testi Başlat"a basınca test açılmıyorsa:** butonun altındaki kırmızı kutuyu oku; mesaj orada, seçimini değiştirene kadar kalır. Docker mesajıysa Docker Desktop'ı aç ve balina simgesi "Engine running" diyene kadar bekle. "Sunucuda beklenmeyen bir hata oluştu" diyorsa uvicorn penceresindeki `ERROR: Beklenmeyen hata` satırı ve altındaki traceback nedeni söyler. "Sunucuya ulaşılamadı" diyorsa backend kapalıdır ya da `frontend/.env.local`'daki `VITE_API_URL` yanlıştır. "Sunucu yanıt vermiyor" diyorsa ya da canlı akışa adım gelmiyorsa uvicorn penceresi fareyle seçim modunda kalmış olabilir: pencerede Enter'a bas (klasik PowerShell penceresinde kalıcı çözüm: başlığa sağ tık → Özellikler → "Hızlı Düzenleme Modu"nu kapat). uvicorn "Waiting for application startup."ta kalırsa 20 sn sonra pencereye "Timeout (0:00:20)!" ve takıldığı satırlar yazılır; bunları paylaş. 29.11'deki takılmanın nedeni veritabanı bağlantısıydı: Windows'ta `localhost` önce IPv6'ya gidiyor ve bağlantı asılı kalıyordu. Backend artık `127.0.0.1`'e bağlanıyor (`.env`'de `localhost` yazsa da) ve veritabanına 10 sn'de bağlanamazsa hata veriyor.

- **Test "Ajanlar çalışıyor"da takılıyorsa ya da backend kendi kendine yeniden başlıyorsa:** uvicorn'u `--reload-dir app` ile başlattığından emin ol. Bu olmadan `--reload`, yüklenen kodlardaki `.py` dosyalarını (backend/yuklemeler) da izler; Python projesi yüklenince backend yeniden başlar ve test yarıda kalır.

- `/saglik` "bağlanamadı" diyorsa: Docker Desktop açık mı, `docker compose ps` ile `db` çalışıyor mu?
- 5432 portu doluysa (bilgisayarda ayrıca PostgreSQL kuruluysa): `docker-compose.yml`'de `127.0.0.1:5433:5432` yap, `.env`'deki adreste de portu `5433` yap.

## Notlar

- Yüklenen kodlar `backend/yuklemeler/<runId>/kaynak` altında durur (GitHub'a gönderilmez). GitHub'dan seçilen dosyalar da aynı yere, repodaki yollarıyla açılır.
- Sunucu yeniden başlarsa (`--reload` dahil) yarıda kalan testler "hata" olarak kapatılır; testi yeniden başlatmak gerekir.
- Frontend mock'ları (`frontend/src/mock`) değişirse sahte motorun verisini yenile (repo kökünde, frontend'de `npm install` yapılmışken): `node backend/araclar/ornek_veri_uret.mjs`
