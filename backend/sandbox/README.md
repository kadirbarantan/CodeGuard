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
| Kurulumda yalnızca hazır paket (Python: wheel; JS: `npm --ignore-scripts`) | Paketlerin kendi kurulum kodu (`setup.py`, `postinstall`) çalışmasın |

Kurallar kapsayıcı başlatılırken `app/motor/sandbox.py` tarafından uygulanır. Her dilin imajı ayrı bir klasördedir: `python/` ve `js/` (JS/TS). İkisi de aynı çıktıyı üretir (`junit.xml`, `kapsama.xml`, `durum.json`); backend'deki Standardizasyon Katmanı dilden bağımsız okur. JS imajı ayrıca `kapsama.json`'ı (istanbul'un dal ayrıntısı) yazar: hangi dal yolunun hiç denenmediği buradan okunur (Python'da Cobertura'nın `missing-branches`'ı).

## İmaj nedir, kapsayıcı nedir?

- **İmaj** bir kalıptır: içinde yalnızca dil ve test araçları vardır (Python, pytest, coverage.py, mutmut). Bir kez kurulur.
- **Kapsayıcı** her test için bu kalıptan açılan geçici bir kopyadır. Kullanıcının kodu kapsayıcıya dışarıdan bağlanır, iş bitince kapsayıcı silinir.

## İmajları kurmak (bir kez, Docker Desktop açıkken)

`backend` klasöründe:

```
docker build -t codeguard-sandbox-python:1 sandbox/python
docker build -t codeguard-sandbox-js:2 sandbox/js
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

## Denemek

```
python araclar/sandbox_dene.py ornekler/blog-api ornekler/blog-api-referans-testler
python araclar/sandbox_dene.py ornekler/blog-api sandbox/python/guvenlik-testleri
```

- İlki örnek projenin referans testlerini çalıştırır: 31 test, 25 geçti, 6 kaldı (bilinen 6 hata, `ornekler/README.md`).
- İkincisi güvenlik kurallarını dener: 8 testin hepsi geçmeli. Biri kalırsa o kural uygulanmıyor demektir.

JS/TS imajının güvenlik kuralları (8 testin hepsi geçmeli) ve JS geliştirme projesinin referans testleri (56 test, bilinen 5 hata yüzünden 5'i kalır; `ornekler/README.md`):

```
python araclar/sandbox_dene.py sandbox/js/guvenlik-testleri sandbox/js/guvenlik-testleri --dil js
python araclar/sandbox_dene.py ornekler/otopark ornekler/otopark-referans-testler --geri-bildirim
```

`--dil` verilmezse test klasöründe `*.test.js` / `*.test.ts` varsa JS seçilir.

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
```
