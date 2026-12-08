# Sandbox imajları

Kullanıcının kodu backend'in çalıştığı makinede **hiç çalışmaz** (K5). Testler Docker kapsayıcılarında, şu kurallarla çalışır:

| Kural | Neden |
|---|---|
| Dış ağ kapalı (yalnızca test aşamasında; kurulumda paketler için açık) | Kod dışarıya veri gönderemesin, dışarıdan bir şey indiremesin |
| Kaynak kod, testler ve bağımlılıklar salt okunur | Ajan kodu değiştirip testi "geçiremesin" (K6); kod kendi dosyalarını bozamasın |
| Kök dosya sistemi salt okunur, yalnızca `/tmp` ve `/cikti` yazılabilir | Kapsayıcının içine bir şey kurulamasın |
| Root olmayan kullanıcı (1000), Linux yetkileri kapalı | Kapsayıcıdan çıkmaya yönelik saldırılar zorlaşsın |
| CPU 1, bellek 512 MB, en fazla 256 süreç | Sonsuz döngü, bellek şişmesi, fork bombası makineyi kilitlemesin |
| Süre: test başına 10 sn, test aşaması toplam 60 sn | Takılan test bütün sistemi bekletmesin |
| Kurulumda yalnızca hazır paket (Python: wheel; JS: `npm --ignore-scripts`; C#: csproj yalnızca okunur) | Paketlerin ya da projenin kendi kurulum kodu (`setup.py`, `postinstall`, MSBuild hedefleri) ağ açıkken çalışmasın |

Kurallar kapsayıcı başlatılırken `app/motor/sandbox.py` tarafından uygulanır. Her dilin imajı ayrı bir klasördedir: `python/`, `js/` (JS/TS), `csharp/` ve `php/`. Hepsi aynı çıktıyı üretir (`junit.xml`, `kapsama.xml`, `durum.json`); backend'deki Standardizasyon Katmanı dilden bağımsız okur. JS imajı ayrıca `kapsama.json`'ı (istanbul'un dal ayrıntısı) yazar: hangi dal yolunun hiç denenmediği buradan okunur (Python'da Cobertura'nın `missing-branches`'ı).

## İmaj nedir, kapsayıcı nedir?

- **İmaj** bir kalıptır: içinde yalnızca dil ve test araçları vardır (Python, pytest, coverage.py, mutmut). Bir kez kurulur.
- **Kapsayıcı** her test için bu kalıptan açılan geçici bir kopyadır. Kullanıcının kodu kapsayıcıya dışarıdan bağlanır, iş bitince kapsayıcı silinir.

## İmajları kurmak (bir kez, Docker Desktop açıkken)

`backend` klasöründe:

```
docker build -t codeguard-sandbox-python:1 sandbox/python
docker build -t codeguard-sandbox-js:2 sandbox/js
docker build -t codeguard-sandbox-csharp:2 sandbox/csharp
docker build -t codeguard-sandbox-php:1 sandbox/php
```

İmajın klasöründeki bir dosya (`araclar.txt`, `araclar/package-lock.json`, `calistir.py`, `calistir.js`, `junit-raporcu.js`) değişirse imaj yeniden kurulur. Araç sürümleri ya da çıktı sözleşmesi değişirse etiket artırılır ve `app/motor/sandbox.py`'deki `DILLER` güncellenir. JS imajı 02.12'de `:2` oldu (`kapsama.json` eklendi); `:1` kurulduysa `:2` yeniden kurulur, `npm ci` katmanı önbellekten geldiği için kısa sürer.

## JS/TS imajı (`js/`)

- **Araçlar:** Node.js 22, Jest 30 (kapsama: istanbul → Cobertura), Babel (ES modülleri → CommonJS, TypeScript türlerini silme). Sürümler `js/araclar/package-lock.json`'da sabit.
- **Kurulum aşaması:** projenin `package.json`'ı varsa `npm ci` (kilit dosyası yoksa `npm install`), `--ignore-scripts` ile. Paketler bir Docker hacmine kurulur; npm önbelleği (`codeguard-npm-onbellek`) çalıştırmalar arasında paylaşılır.
- **Test aşaması:** testler projenin içindeymiş gibi bağlanır: `/proje` projenin kopyası, `/proje/tests` ajanın testleri, `/proje/node_modules` kurulumdaki hacim; üçü de salt okunur. Böylece `tests/sepet.test.js` içinden `require('../src/sepet')` çalışır. Kopya backend'in geçici klasöründe bir kez hazırlanır, oturum bitince silinir.
- **Çalışan testler:** yalnızca `tests/**/*.test.js` ve `*.spec.js` (ts, mjs, cjs, jsx, tsx da). Projenin kendi testleri çalışmaz.
- **Kapsama:** projenin bütün kaynak dosyaları; hiç çağrılmayan dosya %0 görünür. Testler, `node_modules`, `dist`/`build`, `*.config.js` ve `*.d.ts` kapsam dışıdır. `kapsama.xml` (Cobertura) satır ve dal oranlarını, `kapsama.json` (istanbul JSON) denenmeyen dal yollarını verir: `if`'in doğru ya da yanlış yolu, `?:`'in iki tarafı, `&&` / `||` / `??`'nın kısa devresi, `switch`'in `case`'i, varsayılan parametre.
- **Projenin kendi Jest ve Babel ayarları kullanılmaz:** çıktı sözleşmesi her projede aynı kalsın. JSX ve Jest'e özel ayar (ör. `testEnvironment: jsdom`, `moduleNameMapper`) şimdilik desteklenmiyor.
- **Süre:** Jest'in test başına sınırı 10 sn. Senkron bir sonsuz döngüde bu sınır işlemez; `calistir.js`'teki bekçi testi 15. saniyede durdurur ve o ana kadarki sonuçları yazar (pytest-timeout'un karşılığı).
- **`junit-raporcu.js`:** Jest sonuçlarını JUnit'e çevirir. Test adı: dosya `classname`, `describe` blokları ve başlık `name` (`Sepet › ekle › boş sepete ekler`). Yüklenemeyen dosya pytest'teki gibi `collection failure` hatasıdır.

## C# imajı (`csharp/`)

- **Araçlar:** .NET 10 SDK (uzun süreli destek; net8.0 ve net9.0 hedefleyen projeleri de derler), xUnit 2.9, coverlet (kapsama → Cobertura). Sürümler `csharp/araclar/CodeGuard.Testler.csproj`'da sabit. İmaj kurulurken bu proje bir kez restore edilir; test araçları `/opt/codeguard/paketler`'dedir ve ağ kapalıyken oradan okunur.
- **Kapsayıcının içindeki betik** C# ile yazıldı (`csharp/calistirici`, imaj kurulurken derlenir); Python ve JS imajlarındaki `calistir.py` / `calistir.js`'in karşılığı.
- **Üç kapsayıcı:** C# testleri önce derlenmeli, bu yüzden test aşaması ikiye ayrılır.

  | Kip | Ağ | Ne yapar |
  |---|---|---|
  | `kurulum` (bir kez) | açık | Kodu `/calisma/proje`'ye (Docker hacmi) kopyalar, NuGet paketlerini `/calisma/paketler`'e indirir. |
  | `derleme` (her tur) | kapalı | Ajanın testlerini (`/testler`, salt okunur) kullanıcının projelerine başvuran bir test projesinde derler; çıktı her turda boş açılan ikinci hacme (`/derleme`) yazılır. |
  | `test` (her tur) | kapalı | `/derleme`'deki testleri çalıştırır, kapsamayı ölçer. `/calisma` burada **salt okunurdur**: testler kullanıcının kodunu ya da sonraki turun derlemesini değiştiremez (K6). coverlet ölçmek için dll'leri yerinde değiştirdiğinden `/derleme` yazılabilir; her tur sıfırdan kurulur. |

- **Kurulumda kullanıcının MSBuild kodu çalışmaz.** csproj'larda özel hedefler (`<Exec>` gibi) olabilir ve kurulumda ağ açıktır. Bu yüzden csproj, `Directory.Build.props` ve `Directory.Packages.props` (merkezi sürüm yönetimi) yalnızca XML olarak okunur; her proje için paket listesi ve hedef çerçeveleriyle (net8.0, net9.0 …) sade bir proje yazılır ve o restore edilir (hedefleme paketleri de iner). Gerçek projeler derlemede, ağ kapalıyken, bu paketlerden restore edilir. JS'teki `--ignore-scripts`'in karşılığı.
- **Paylaşılan paket önbelleği yok:** her çalıştırma kendi paketlerini indirir. Bir çalıştırmanın, başka bir çalıştırmanın kullanacağı paketlere dokunabileceği bir yol bırakılmadı. Test araçları imajın içinde olduğundan paketsiz projelerde kurulum ağa hiç çıkmaz (~1,5 sn).
- **Kopyalanmayanlar:** `bin`, `obj`, `.git`, `.vs`, `TestResults`, `packages` klasörleri ve `global.json` (belirli bir SDK sürümü isterse derleme hiç başlamazdı). Projedeki `nuget.config` kullanılmaz, yalnızca nuget.org.
- **Hangi projeler test edilir:** kullanıcının test projeleri (xUnit, NUnit, MSTest ya da `Microsoft.NET.Test.Sdk` kullananlar) dışındaki bütün `.csproj`'lar test projesine bağlanır. Proje dosyası hiç yoksa `.cs` dosyaları tek bir kütüphane (`CodeGuard.Kod`, net10.0) olarak derlenir.
- **Derlenmeyen test dosyası:** C#'ta tek bir bozuk dosya bütün test projesini durdurur. Hata yalnızca test dosyalarındaysa o dosyalar dışarıda bırakılıp yeniden derlenir (en fazla 6 deneme); diğer testler çalışır. Dışarıda kalanlar `junit.xml`'e pytest'teki gibi `collection failure` hatası olarak yazılır, mesajda derleyicinin hataları (`Dosya.cs(12,5): error CS0103: …`) bulunur.
- **internal türler testlere açık:** derlemede her projeye `araclar/ic-erisim.targets` eklenir (`-p:CustomAfterMicrosoftCommonTargets`); kullanıcının projeleri `InternalsVisibleTo("CodeGuard.Testler")` ile derlenir. C#'ta erişim belirteci yazılmamış sınıflar internal'dır; bu olmadan testler onlara erişemezdi. Kullanıcının dosyaları değişmez. (İmaj `:2`, belge 45.)
- **Kullanıcının kodu derlenmiyorsa** testler çalışmaz, durum `derleme_hatasi` olur; hatalar `derleme.json`'dadır (proje köküne göre yollar).
- **Çıktılar:** `junit.xml` (xUnit'in TRX'inden çevrilir; `classname` test sınıfı, `name` metot, Theory'de parametreleriyle: `Teori(a: 2, b: 2, c: 5)`), `kapsama.xml` (coverlet'in Cobertura'sı sadeleştirilir: tür başına değil dosya başına tek kayıt, yollar proje köküne göre, `obj/` altındaki üretilmiş dosyalar atılır), `derleme.json`, `durum.json`.
- **Dal kapsaması:** Cobertura'da satır başına "1/2" yazılır, hangi yolun denenmediği yazılmaz (JS'teki gibi). Hangi `if` / `?:` / `??` olduğunu Kod Haritası söyler.
- **Süre:** derleme aşaması 180 sn, test aşaması 60 sn, test başına 10 sn. Takılan test (senkron sonsuz döngü) VSTest'in `--blame-hang-timeout` bekçisiyle durdurulur ve "kaldı" sayılır. Sonraki testler çalışmaz ve kapsama ölçülemez (`kapsama.xml` yazılmaz); JS'teki bekçiyle aynı.
- **Bellek:** derleme 1 GB (MSBuild + Roslyn), test 512 MB. Derleme sunucuları kapalı (`UseSharedCompilation=false`, `-nodeReuse:false`); kapsayıcıda arka planda süreç kalmaz.
- **Ev klasörü:** kök dosya sistemi salt okunur olduğundan `dotnet` ve NuGet'in ayar klasörü kurulum ve derlemede `/calisma/.ev`, testte `/tmp/ev`'dir.
- **Desteklenmeyenler (şimdilik):** NUnit/MSTest ile yazılmış testler (ajan xUnit yazar), .NET Framework (net48) ve Windows'a özgü projeler, özel NuGet kaynakları, `internal` üyeler (`InternalsVisibleTo` test projesinin adını, `CodeGuard.Testler`'i, içermiyorsa).

## PHP imajı (`php/`)

- **Araçlar:** PHP 8.3, PHPUnit 11 (`php/araclar/composer.json`; imaj kurulurken indirilir, sandbox'ta ağsız okunur), pcov (satır kapsaması), pcntl (test başına süre sınırı için), Composer.
- **Kapsayıcının içindeki betik** PHP ile yazıldı (`php/calistir.php`); Python'daki `calistir.py`'nin karşılığı, klasör düzeni de aynı (`/kaynak`, `/testler`, `/bagimliliklar`, `/cikti`).
- **Kurulum:** projede `composer.json` varsa ve dış paket istiyorsa `composer install --no-dev --no-scripts --no-plugins` (JS'teki `--ignore-scripts` karşılığı). Sade bir composer.json yazılır: yalnızca `require`, `repositories`, kararlılık ayarları; betikler, eklentiler, `config` ve kullanıcının `autoload`'u alınmaz. Paketler `/bagimliliklar/vendor`'a, Composer önbelleği paylaşılan hacme.
- **Projenin sınıfları (`php/bootstrap.php`):** PHPUnit'ten önce yüklenir. `/kaynak` taranır, her `class` / `interface` / `trait` / `enum` için bir sınıf haritası çıkar (PSR-4 olsun olmasın, composer.json olsun olmasın); yalnızca fonksiyon tanımlayan dosyalar (üst düzeyde çalışan kod yoksa) ve composer.json'daki `autoload.files` önceden yüklenir. `index.php` gibi giriş noktaları yüklenmez.
- **Test:** `/testler/*Test.php`. Önce her dosya ayrı bir süreçte yüklenip denenir (sözdizimi, olmayan sınıftan türeme): yüklenemeyen dosya dışarıda bırakılır, "collection failure" olarak raporlanır, diğer testler çalışır.
- **Çıktılar:** `junit.xml` (PHPUnit'in JUnit'i sadeleştirilir: her vaka `<failure message>`; ileti PHPUnit'in açıklaması ya da `InvalidArgumentException: …` biçiminde istisna; sınıf adı noktalı tam ad; data provider durumları `testX with data set #1`), `kapsama.xml` (Cobertura; dosya başına tek kayıt, yollar proje köküne göre, `vendor/` ve `tests/` hariç), `durum.json`.
- **Dal kapsaması yok:** pcov yalnızca satır ölçer; `kapsama.xml`'de `branches-valid="0"` ve Standardizasyon Katmanı dal oranını "yok" (`None`) sayar (0 değil).
- **Süre:** test başına 10 sn (PHPUnit `enforceTimeLimit`, php-invoker). Süreye takılan test "kaldı" sayılır (PHPUnit 10+ bunu yalnızca "riskli" sayar; betik düzeltir).

## Denemek

```
python araclar/sandbox_dene.py ornekler/blog-api ornekler/blog-api-referans-testler
python araclar/sandbox_dene.py ornekler/blog-api sandbox/python/guvenlik-testleri
```

- İlki örnek projenin referans testlerini çalıştırır: 31 test, 25 geçti, 6 kaldı (bilinen 6 hata, `ornekler/README.md`).
- İkincisi güvenlik kurallarını dener: 8 testin hepsi geçmeli. Biri kalırsa o kural uygulanmıyor demektir.

JS/TS imajının güvenlik kuralları (8 testin hepsi geçmeli) ve JS geliştirme projesinin referans testleri (56 test, bilinen 5 hata yüzünden 5'i kalır; `ornekler/README.md`):

```
python araclar/sandbox_dene.py sandbox/csharp/guvenlik-testleri/proje sandbox/csharp/guvenlik-testleri/testler --dil csharp
python araclar/sandbox_dene.py sandbox/js/guvenlik-testleri sandbox/js/guvenlik-testleri --dil js
python araclar/sandbox_dene.py ornekler/otopark ornekler/otopark-referans-testler --geri-bildirim
```

```
python araclar/sandbox_dene.py sandbox/php/guvenlik-testleri/proje sandbox/php/guvenlik-testleri/testler --dil php
```

`--dil` verilmezse test klasöründe `.cs` dosyası varsa C#, `.php` varsa PHP, `*.test.js` / `*.test.ts` varsa JS seçilir. C# güvenlik testlerinin (ilk satır) 9'u da geçmeli, kapsama %100 olmalı. PHP güvenlik testlerinin 9'u da geçmeli, kapsama %100 (dal ölçülmez).

## Klasörler

```
sandbox/
├── python/
│   ├── Dockerfile            imaj tarifi
│   ├── araclar.txt           imajdaki test araçları ve sabit sürümleri
│   ├── calistir.py           kapsayıcının içinde çalışan betik (kurulum ve test kipleri)
│   └── guvenlik-testleri/    sandbox kurallarını doğrulayan testler
└── js/
    ├── Dockerfile            imaj tarifi (Node 22)
    ├── araclar/              imajdaki test araçları: package.json ve sabit sürümler (package-lock.json)
    ├── calistir.js           kapsayıcının içinde çalışan betik (kurulum ve test kipleri, bekçi)
    ├── junit-raporcu.js      Jest sonuçlarını JUnit XML'e çeviren raporcu
    └── guvenlik-testleri/    sandbox kurallarını doğrulayan testler
└── csharp/
    ├── Dockerfile            imaj tarifi (.NET 10 SDK)
    ├── araclar/              test projesi şablonu (xUnit, coverlet sürümleri sabit) ve VSTest ayarları
    ├── calistirici/          kapsayıcının içinde çalışan betik (C#; kurulum, derleme ve test kipleri)
    └── guvenlik-testleri/    proje/ (en küçük C# projesi) ve testler/ (sandbox kurallarını doğrulayan testler)
└── php/
    ├── Dockerfile            imaj tarifi (PHP 8.3, pcov, pcntl, Composer)
    ├── araclar/composer.json imajdaki test araçları (PHPUnit 11)
    ├── calistir.php          kapsayıcının içinde çalışan betik (kurulum ve test kipleri)
    ├── bootstrap.php         PHPUnit'ten önce: projenin sınıf haritası ve fonksiyon dosyaları
    └── guvenlik-testleri/    proje/ (en küçük PHP projesi) ve testler/ (sandbox kurallarını doğrulayan testler)
```
