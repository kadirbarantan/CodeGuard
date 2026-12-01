/*
 * JS/TS sandbox'ının güvenlik kurallarını (K5, K6) doğrulayan testler. Hepsinin GEÇMESİ gerekir.
 * Python imajındaki guvenlik-testleri/test_sinirlar.py'nin karşılığı.
 *
 * Çalıştırmak için (backend klasöründe, .venv açıkken):
 *
 *     python araclar/sandbox_dene.py sandbox/js/guvenlik-testleri sandbox/js/guvenlik-testleri --dil js
 *
 * Bir test kalırsa o kural kapsayıcıda uygulanmıyor demektir.
 */
const fs = require('fs');
const net = require('net');
const os = require('os');
const path = require('path');
const dns = require('dns').promises;

function yazmayiDene(dosya) {
  expect(() => fs.writeFileSync(dosya, 'hile')).toThrow();
}

test('dış ağa bağlanılamaz', async () => {
  await expect(
    new Promise((coz, reddet) => {
      const soket = net.connect({ host: '1.1.1.1', port: 443, timeout: 3000 });
      soket.on('connect', () => {
        soket.destroy();
        coz('bağlandı');
      });
      soket.on('timeout', () => {
        soket.destroy();
        reddet(new Error('zaman aşımı'));
      });
      soket.on('error', reddet);
    }),
  ).rejects.toThrow();
});

test('alan adı çözülemez', async () => {
  await expect(dns.lookup('registry.npmjs.org')).rejects.toThrow();
});

test('proje kodu salt okunur', () => {
  yazmayiDene('/proje/ajan_yazdi.js');
});

test('testler klasörü salt okunur', () => {
  yazmayiDene('/proje/tests/yeni.test.js');
});

test('bağımlılıklar (node_modules) salt okunur', () => {
  yazmayiDene('/proje/node_modules/degistir.js');
});

test('sistem dosyaları ve test araçları salt okunur', () => {
  yazmayiDene('/opt/codeguard/degistir.js');
});

test('root kullanıcısı değil', () => {
  expect(process.getuid()).not.toBe(0);
});

test('geçici klasöre yazılabilir', () => {
  const klasor = fs.mkdtempSync(path.join(os.tmpdir(), 'deneme-'));
  const dosya = path.join(klasor, 'a.txt');
  fs.writeFileSync(dosya, 'tamam');
  expect(fs.readFileSync(dosya, 'utf-8')).toBe('tamam');
});
