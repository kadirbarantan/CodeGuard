/*
 * Jest sonuçlarını JUnit XML'e çeviren raporcu (K5). calistir.js'teki Jest ayarı bunu kullanır.
 *
 * Hazır jest-junit paketi yerine bu dosya: Standardizasyon Katmanı (app/analiz/standart.py) pytest'in
 * JUnit biçimini okuyor; yüklenemeyen test dosyası orada "collection failure" hatasıdır. Bu raporcu aynı
 * işareti üretir, böylece Python ve JS aynı okuyucudan geçer.
 *
 * Biçim:
 *   <testcase classname="tests/sepet.test.js" name="Sepet › ekle › boş sepete ekler" file="..." time="0.003">
 *     - kalan test:     <failure message="kısa özet">hata metni</failure>
 *     - atlanan test:   <skipped/>  (test.skip, test.todo)
 *   Hiç yüklenemeyen dosya (sözdizimi hatası, bulunamayan modül):
 *   <testcase classname="" name="tests/bozuk.test.js"><error message="collection failure">hata</error></testcase>
 *
 * Test adı describe bloklarının ve testin başlığının " › " ile birleşimidir (Jest'in kendi gösterimi).
 *
 * Bekçi için ilerleme: her test başlarken ve bitince /cikti/.ilerleme.json güncellenir. Senkron bir sonsuz
 * döngüde Jest'in kendi süre sınırı işlemez (olay döngüsü kilitlenir); calistir.js bu dosyaya bakıp Jest'i
 * durdurur ve o ana kadarki sonuçlarla junit.xml'i yazar (pytest-timeout'un karşılığı).
 */
'use strict';

const fs = require('fs');
const path = require('path');

const ATLANAN = new Set(['pending', 'skipped', 'todo', 'disabled']);
const EN_FAZLA_METIN = 4000;

function temizle(metin) {
  return String(metin ?? '')
    .replace(/\u001b\[[0-9;]*[A-Za-z]/g, '') // ANSI renk kodları
    .replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F￾￿]/g, ''); // XML'de geçersiz karakterler
}

function xml(metin) {
  return temizle(metin)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

/** Hata metninin yığın izi, kod çerçevesi ve iç içe "cause" öncesindeki anlamlı satırları. */
function anlamliSatirlar(metin) {
  const satirlar = [];
  for (const ham of temizle(metin).split('\n')) {
    const satir = ham.trim();
    if (/^at\s/.test(satir) || /^>?\s*\d+\s*\|/.test(satir) || satir.startsWith('[cause]')) break;
    if (!satir || satir.startsWith('●')) continue;
    satirlar.push(satir);
  }
  return satirlar;
}

function ozet(metin) {
  return anlamliSatirlar(metin).join(' | ').slice(0, 1000);
}

/**
 * Ajanın ve raporun göreceği hata metni: mesaj, kod çerçevesi ve yalnızca test/proje kodundaki yığın satırları.
 * Jest'in kendi iç satırları (/opt/codeguard) atılır (pytest --tb=short gibi); /proje/ önekleri silinir.
 */
function hataMetni(metin, kok) {
  const onek = kok.endsWith('/') ? kok : `${kok}/`;
  return temizle(metin)
    .split('\n')
    .filter((satir) => !/^\s*at\s/.test(satir) || (satir.includes(onek) && !satir.includes('/node_modules/')))
    .join('\n')
    .split(onek)
    .join('')
    .trim()
    .slice(0, EN_FAZLA_METIN);
}

function vakaAdi(t) {
  return [...(t.ancestorTitles || []), t.title].join(' › ');
}

/** Jest'in bir test sonucunu (assertion result) ilerleme kaydına çevirir. */
function vaka(t, kok) {
  const kayit = { ad: vakaAdi(t), sure: (t.duration || 0) / 1000 };
  if (t.status === 'failed') {
    kayit.durum = 'kaldi';
    kayit.metin = hataMetni((t.failureMessages || []).join('\n\n'), kok);
  } else {
    kayit.durum = ATLANAN.has(t.status) ? 'atlandi' : 'gecti';
  }
  return kayit;
}

/** İlerleme kaydından JUnit XML: { dosyalar: { yol: { vakalar: [...], yuklenemedi?: metin, sure } } } */
function junitMetni(ilerleme) {
  const toplam = { tests: 0, failures: 0, errors: 0, skipped: 0, time: 0 };
  const takimlar = [];
  for (const [yol, dosya] of Object.entries(ilerleme.dosyalar || {})) {
    const sayi = { tests: 0, failures: 0, errors: 0, skipped: 0 };
    const satirlar = [];
    if (dosya.yuklenemedi !== undefined) {
      // Dosya hiç yüklenemedi: içindeki testler çalışmadı (pytest'teki "collection failure")
      satirlar.push(
        `    <testcase classname="" name="${xml(yol)}" file="${xml(yol)}" time="0">` +
          `<error message="collection failure">${xml(dosya.yuklenemedi)}</error></testcase>`,
      );
      sayi.tests += 1;
      sayi.errors += 1;
    }
    for (const v of dosya.vakalar || []) {
      const nitelikler = `classname="${xml(yol)}" name="${xml(v.ad)}" file="${xml(yol)}" time="${v.sure.toFixed(3)}"`;
      sayi.tests += 1;
      if (v.durum === 'kaldi') {
        sayi.failures += 1;
        satirlar.push(`    <testcase ${nitelikler}><failure message="${xml(ozet(v.metin))}">${xml(v.metin)}</failure></testcase>`);
      } else if (v.durum === 'atlandi') {
        sayi.skipped += 1;
        satirlar.push(`    <testcase ${nitelikler}><skipped/></testcase>`);
      } else {
        satirlar.push(`    <testcase ${nitelikler}/>`);
      }
    }
    for (const anahtar of Object.keys(sayi)) toplam[anahtar] += sayi[anahtar];
    toplam.time += dosya.sure || 0;
    takimlar.push(
      `  <testsuite name="${xml(yol)}" tests="${sayi.tests}" failures="${sayi.failures}" errors="${sayi.errors}" ` +
        `skipped="${sayi.skipped}" time="${(dosya.sure || 0).toFixed(3)}">\n${satirlar.join('\n')}\n  </testsuite>`,
    );
  }
  return (
    '<?xml version="1.0" encoding="UTF-8"?>\n' +
    `<testsuites name="jest" tests="${toplam.tests}" failures="${toplam.failures}" errors="${toplam.errors}" ` +
    `skipped="${toplam.skipped}" time="${toplam.time.toFixed(3)}">\n${takimlar.join('\n')}\n</testsuites>\n`
  );
}

class JunitRaporcu {
  constructor(_globalAyar, secenekler = {}) {
    this.dosya = secenekler.dosya || '/cikti/junit.xml';
    this.ilerlemeDosyasi = secenekler.ilerleme || path.join(path.dirname(this.dosya), '.ilerleme.json');
    this.kok = secenekler.kok || process.cwd();
    this.ilerleme = { dosyalar: {}, suren: null };
  }

  _yol(test) {
    return path.relative(this.kok, test.path || test.testFilePath).split(path.sep).join('/');
  }

  _kaydet() {
    fs.writeFileSync(this.ilerlemeDosyasi, JSON.stringify(this.ilerleme), 'utf-8');
  }

  onTestFileStart(test) {
    this.ilerleme.dosyalar[this._yol(test)] = { vakalar: [], sure: 0 };
    this._kaydet();
  }

  onTestCaseStart(test, bilgi) {
    this.ilerleme.suren = { dosya: this._yol(test), ad: vakaAdi(bilgi), baslangic: Date.now() };
    this._kaydet();
  }

  onTestCaseResult(test, sonuc) {
    const dosya = this.ilerleme.dosyalar[this._yol(test)];
    if (dosya) dosya.vakalar.push(vaka(sonuc, this.kok));
    this.ilerleme.suren = null;
    this._kaydet();
  }

  onTestFileResult(test, dosyaSonucu) {
    const yol = this._yol(test);
    const kayit = { vakalar: [], sure: 0 };
    if (dosyaSonucu.perfStats) kayit.sure = Math.max(0, dosyaSonucu.perfStats.end - dosyaSonucu.perfStats.start) / 1000;
    const testler = dosyaSonucu.testResults || [];
    if (dosyaSonucu.testExecError || (testler.length === 0 && dosyaSonucu.failureMessage)) {
      const hata = hataMetni(
        dosyaSonucu.testExecError?.message || dosyaSonucu.failureMessage || 'Test dosyası yüklenemedi.',
        this.kok,
      );
      // Standardizasyon bu metnin son dolu satırını hata nedeni olarak okur: yalnızca anlamlı satırlar kalır
      kayit.yuklenemedi = anlamliSatirlar(hata).join('\n') || hata;
    } else {
      kayit.vakalar = testler.map((t) => vaka(t, this.kok));
    }
    this.ilerleme.dosyalar[yol] = kayit;
    this.ilerleme.suren = null;
    this._kaydet();
  }

  onRunComplete() {
    fs.writeFileSync(this.dosya, junitMetni(this.ilerleme), 'utf-8');
  }
}

module.exports = JunitRaporcu;
module.exports.junitMetni = junitMetni;
