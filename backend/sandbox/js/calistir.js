/*
 * CodeGuard JS/TS sandbox'ı: kapsayıcının İÇİNDE çalışan betik (K5). Python imajındaki calistir.py'nin karşılığı.
 *
 * Bu dosya imaja kopyalanır ve her kapsayıcıda root olmayan kullanıcıyla çalışır.
 * Backend tarafı (app/motor/sandbox.py) kapsayıcıyı şu klasörlerle başlatır:
 *
 *   kurulum:  /kaynak          kullanıcının kodu (salt okunur; yalnızca package.json ve kilit dosyası okunur)
 *             /bagimliliklar   projenin node_modules'u buraya kurulur (Docker hacmi, yazılabilir)
 *   test:     /proje           projenin kopyası (salt okunur); node_modules ve tests klasörleri boş bağlama noktası
 *             /proje/tests     çalıştırılacak testler (salt okunur)
 *             /proje/node_modules  kurulumdaki hacim (salt okunur)
 *             /cikti           sonuç dosyaları (yazılabilir)
 *
 * Testler projenin içindeymiş gibi durur: tests/sepet.test.js içinden require('../src/sepet') çalışır.
 * Python'da kaynak ve testler ayrı bağlanır (PYTHONPATH); JS'de göreli require bu düzeni gerektirir.
 *
 * İki kip vardır:
 *
 *   kurulum   Projenin bağımlılıklarını kurar (npm ci; kilit dosyası yoksa npm install). Ağ yalnızca bu aşamada
 *             açıktır. Paketlerin kurulum betikleri (postinstall vb.) çalıştırılmaz: --ignore-scripts.
 *   test      /proje/tests'teki testleri Jest ile çalıştırır, satır ve dal kapsamasını ölçer.
 *
 * "test" kipinin /cikti'ya yazdıkları (Python imajıyla aynı sözleşme; app/analiz/standart.py okur):
 *
 *   junit.xml       test sonuçları (JUnit XML; junit-raporcu.js yazar)
 *   kapsama.xml     kapsama (Cobertura XML; Jest'in istanbul raporcusu)
 *   kapsama.json    dal ayrıntısı (istanbul JSON): hangi yolun hiç denenmediği. Cobertura'da JS için yalnızca
 *                   "1/2 dal" yazar; Python'daki missing-branches'ın karşılığı buradan çıkarılır (standart.py).
 *   durum.json      adımların çıkış kodları ve süreleri
 *   .ilerleme.json  bekçi için o ana kadarki sonuçlar ve süren test (junit-raporcu.js yazar)
 */
'use strict';

const fs = require('fs');
const path = require('path');
const { spawn, spawnSync } = require('child_process');

const KAYNAK = '/kaynak';
const BAGIMLILIKLAR = '/bagimliliklar';
const PROJE = '/proje';
const CIKTI = '/cikti';
const ARACLAR = '/opt/codeguard';

// Tek bir testin en fazla süresi (sn). Kapsayıcının toplam süresi ayrıca backend'de sınırlanır.
const TEST_BASINA_SURE_SN = Number(process.env.CODEGUARD_TEST_SURE_SN || '10');
// Bekçi: bir test bu kadar sn daha sürerse Jest durdurulur (senkron sonsuz döngüde Jest'in kendi sınırı işlemez)
const BEKCI_PAYI_SN = 5;

const UZANTILAR = '{js,jsx,mjs,cjs,ts,tsx,mts,cts}';

// Kapsamaya yalnızca kaynak kod girer: testler, bağımlılıklar, derleme çıktıları ve ayar dosyaları girmez
const KAPSAMA_DISI = [
  '!**/node_modules/**',
  '!{test,tests}/**',
  '!**/__tests__/**',
  '!**/__mocks__/**',
  `!**/*.{test,spec}.${UZANTILAR}`,
  '!**/*.d.ts',
  '!**/*.min.js',
  '!{coverage,dist,build,out}/**',
  '!**/.*/**',
  `!*.config.${UZANTILAR}`,
];

function npmYolu() {
  // Resmî Node imajında npm, node'un yanındaki lib/node_modules/npm'de durur
  return path.join(path.dirname(process.execPath), '..', 'lib', 'node_modules', 'npm', 'bin', 'npm-cli.js');
}

function kurulum() {
  const paket = path.join(KAYNAK, 'package.json');
  if (!fs.existsSync(paket)) {
    console.log('Kurulum gerekmiyor: package.json yok.');
    return 0;
  }
  // npm, node_modules'u package.json'ın yanına kurar. /kaynak salt okunur olduğu için kurulum hacmin içindeki
  // geçici bir klasörde yapılır, sonra node_modules'un içeriği hacmin köküne taşınır: testte hacim
  // /proje/node_modules olarak bağlanır.
  const calisma = path.join(BAGIMLILIKLAR, '.kurulum');
  fs.rmSync(calisma, { recursive: true, force: true });
  fs.mkdirSync(calisma, { recursive: true });
  fs.copyFileSync(paket, path.join(calisma, 'package.json'));
  const kilit = ['package-lock.json', 'npm-shrinkwrap.json'].find((ad) => fs.existsSync(path.join(KAYNAK, ad)));
  if (kilit) {
    fs.copyFileSync(path.join(KAYNAK, kilit), path.join(calisma, kilit));
  }
  const komut = kilit ? ['ci'] : ['install', '--no-package-lock'];
  console.log(`Bağımlılıklar kuruluyor (npm ${komut[0]}${kilit ? `, ${kilit}` : ', kilit dosyası yok'})...`);
  const sonuc = spawnSync(
    process.execPath,
    [npmYolu(), ...komut, '--ignore-scripts', '--no-audit', '--no-fund', '--no-update-notifier', '--loglevel=warn'],
    { cwd: calisma, stdio: 'inherit' },
  );
  if (sonuc.status !== 0) {
    return sonuc.status ?? 1;
  }
  const moduller = path.join(calisma, 'node_modules');
  if (fs.existsSync(moduller)) {
    for (const ad of fs.readdirSync(moduller)) {
      fs.renameSync(path.join(moduller, ad), path.join(BAGIMLILIKLAR, ad));
    }
  }
  fs.rmSync(calisma, { recursive: true, force: true });
  return 0;
}

function jestAyari() {
  const coz = (ad) => require.resolve(ad, { paths: [ARACLAR] });
  return {
    rootDir: PROJE,
    // Kök projenin tamamı: hiç çağrılmayan kaynak dosyalar da kapsamada %0 olarak görünsün (Python'daki --source).
    // Çalıştırılan testler yalnızca tests/ altındakiler; projenin kendi testleri (src/x.test.js) çalışmaz.
    roots: ['<rootDir>'],
    testMatch: [`<rootDir>/tests/**/*.{test,spec}.${UZANTILAR}`],
    testEnvironment: 'node',
    // Projenin kendi Jest ve Babel ayarları kullanılmaz: çıktı sözleşmesi her projede aynı kalsın.
    // ES modülleri (import/export) CommonJS'e çevrilir, TypeScript'in türleri silinir (tür denetimi yapılmaz).
    transform: {
      '\\.[cm]?[jt]sx?$': [
        coz('babel-jest'),
        {
          babelrc: false,
          configFile: false,
          presets: [[coz('@babel/preset-typescript'), { allowDeclareFields: true }]],
          plugins: [coz('@babel/plugin-transform-modules-commonjs')],
        },
      ],
    },
    collectCoverage: true,
    coverageProvider: 'babel',
    collectCoverageFrom: [`**/*.${UZANTILAR}`, ...KAPSAMA_DISI],
    coverageDirectory: CIKTI,
    coverageReporters: [
      ['cobertura', { file: 'kapsama.xml', projectRoot: PROJE }],
      ['json', { file: 'kapsama.json' }],
    ],
    reporters: ['default', [path.join(ARACLAR, 'junit-raporcu.js'), { dosya: path.join(CIKTI, 'junit.xml'), kok: PROJE }]],
    testTimeout: TEST_BASINA_SURE_SN * 1000,
    cache: false,
    watchman: false,
    ci: true, // yeni snapshot yazılmaz (kök salt okunur; ilk çalıştırmada "geçen" snapshot testi hile olurdu)
    passWithNoTests: true,
  };
}

function jsonOku(dosya) {
  try {
    return JSON.parse(fs.readFileSync(dosya, 'utf-8'));
  } catch {
    return null; // henüz yok ya da tam o anda yazılıyor
  }
}

async function test() {
  const durum = {};
  const baslangic = Date.now();
  const ilerlemeDosyasi = path.join(CIKTI, '.ilerleme.json');
  const jest = spawn(
    process.execPath,
    [path.join(ARACLAR, 'node_modules', 'jest', 'bin', 'jest.js'), '--config', JSON.stringify(jestAyari()), '--runInBand'],
    { cwd: PROJE, stdio: 'inherit', env: { ...process.env, NODE_ENV: 'test' } },
  );
  // Bekçi (pytest-timeout'un karşılığı): süren test sınırı aşarsa Jest durdurulur, o ana kadarki sonuçlar yazılır
  let durdurulan = null;
  const bekci = setInterval(() => {
    const suren = jsonOku(ilerlemeDosyasi)?.suren;
    if (suren && Date.now() - suren.baslangic > (TEST_BASINA_SURE_SN + BEKCI_PAYI_SN) * 1000) {
      durdurulan = suren;
      jest.kill('SIGKILL');
    }
  }, 500);
  const [kod, sinyal] = await new Promise((coz) => jest.on('close', (k, s) => coz([k, s])));
  clearInterval(bekci);
  durum.jest_cikis_kodu = kod;
  durum.jest_sinyal = sinyal;
  durum.jest_sure_sn = Math.round((Date.now() - baslangic) / 10) / 100;
  if (durdurulan) {
    const { junitMetni } = require(path.join(ARACLAR, 'junit-raporcu.js'));
    const ilerleme = jsonOku(ilerlemeDosyasi) || { dosyalar: {} };
    ilerleme.dosyalar[durdurulan.dosya] ??= { vakalar: [], sure: 0 };
    ilerleme.dosyalar[durdurulan.dosya].vakalar.push({
      ad: durdurulan.ad,
      durum: 'kaldi',
      sure: (Date.now() - durdurulan.baslangic) / 1000,
      metin:
        `Zaman aşımı: test ${TEST_BASINA_SURE_SN} sn içinde bitmedi ve durduruldu (senkron sonsuz döngü olabilir). ` +
        'Bu dosyanın sonraki testleri ve sonraki test dosyaları çalışmadı; kapsama ölçülemedi.',
    });
    fs.writeFileSync(path.join(CIKTI, 'junit.xml'), junitMetni(ilerleme), 'utf-8');
    durum.bekci_durdurdu = `${durdurulan.dosya}::${durdurulan.ad}`;
  }
  durum.kapsama_var = fs.existsSync(path.join(CIKTI, 'kapsama.xml'));
  fs.writeFileSync(path.join(CIKTI, 'durum.json'), JSON.stringify(durum, null, 2), 'utf-8');
  // Testlerin geçip kalması burada hata sayılmaz; sonucu backend junit.xml'den okur.
  return 0;
}

async function main() {
  const kip = process.argv[2] || '';
  if (kip === 'kurulum') return kurulum();
  if (kip === 'test') return test();
  console.error('Kullanım: calistir.js kurulum | test');
  return 2;
}

main().then((kod) => {
  process.exitCode = kod;
});
