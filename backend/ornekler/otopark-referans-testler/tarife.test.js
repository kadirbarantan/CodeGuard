const { saatlikUcret, ucretHesapla } = require('../src/tarife');

describe('saatlikUcret', () => {
  test.each([
    ['otomobil', 40],
    ['motosiklet', 20],
    ['minibus', 60],
  ])('%s için %d TL', (tur, beklenen) => {
    expect(saatlikUcret(tur)).toBe(beklenen);
  });

  test('bilinmeyen araç türünde TypeError', () => {
    expect(() => saatlikUcret('kamyon')).toThrow(TypeError);
  });

  test('nesnenin kendi alanı olmayan adlar araç türü sayılmaz', () => {
    expect(() => saatlikUcret('toString')).toThrow(TypeError);
  });
});

describe('ucretHesapla', () => {
  test('ilk 15 dakikanın altı ücretsiz', () => {
    expect(ucretHesapla(0)).toBe(0);
    expect(ucretHesapla(14)).toBe(0);
  });

  test('tam 15 dakika ücretsiz', () => {
    // Bilinen hata 1: belge "15 dakika dahil ücretsiz" diyor, kod 15 dakikada 1 saatlik ücret alıyor
    expect(ucretHesapla(15)).toBe(0);
  });

  test('her başlamış saat tam sayılır', () => {
    expect(ucretHesapla(16)).toBe(40);
    expect(ucretHesapla(60)).toBe(40);
    expect(ucretHesapla(61)).toBe(80);
  });

  test('günde en fazla 8 saatlik ücret', () => {
    expect(ucretHesapla(10 * 60)).toBe(8 * 40);
  });

  test('24 saati aşan sürede her gün ayrı hesaplanır', () => {
    expect(ucretHesapla(30 * 60)).toBe((8 + 6) * 40);
  });

  test('araç türü saatlik ücreti belirler', () => {
    expect(ucretHesapla(120, 'motosiklet')).toBe(40);
  });

  test('gece girişinde %25 indirim', () => {
    expect(ucretHesapla(120, 'otomobil', true)).toBe(60);
  });

  test('negatif süre RangeError', () => {
    expect(() => ucretHesapla(-1)).toThrow(RangeError);
  });

  test('sayı olmayan süre RangeError', () => {
    expect(() => ucretHesapla('60')).toThrow(RangeError);
  });
});
